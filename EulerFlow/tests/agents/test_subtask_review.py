# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Independent review inside dispatch: framework-built brief, verbatim findings, bounded fixes."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from miroflow.agents import subtask_review as sr
from miroflow.agents.base import BaseAgent
from miroflow.plan.schema import save_plan

TASK = "对主分界至少做左右两个邻近分界的敏感性分析。\n比较至少五个对数分布的正则化强度。"


def _review(findings, req_gaps=()):
    return "I checked the files.\n<review>\n" + json.dumps({"findings": findings, "req_gaps": list(req_gaps)}, ensure_ascii=False) + "\n</review>"


BLOCKING = {"id": "I-03", "severity": "blocking", "task_clause": "至少做左右两个邻近分界的敏感性分析",
            "evidence": "results/analysis_checks.csv rows GITT_12b/12c carry the same value",
            "problem": "only one alternative boundary is distinct", "fix": "add a boundary on the other side"}


# ── parsing and anchoring ─────────────────────────────────────────────────────

def test_blocking_needs_a_clause_from_the_task_and_evidence():
    invented = {**BLOCKING, "id": "X1", "task_clause": "figures must use a colour-blind palette"}
    no_evidence = {**BLOCKING, "id": "X2", "evidence": ""}
    note = {"id": "N1", "severity": "note", "problem": "axis label typo"}
    outcome = sr.parse_review(_review([BLOCKING, invented, no_evidence, note], ["REQ on DRT grid refinement"]), TASK)
    assert outcome.status == "revise"
    assert [f["id"] for f in outcome.blocking] == ["I-03"]
    demoted = {f["id"]: f.get("demoted") for f in outcome.notes}
    assert demoted == {"X1": "quoted clause not found in the task text", "X2": "no evidence given", "N1": None}
    assert outcome.req_gaps == ["REQ on DRT grid refinement"]


def test_clause_match_ignores_whitespace_but_not_content():
    assert sr.clause_in_task("至少做左右两个\n邻近分界 的敏感性分析", TASK)
    assert not sr.clause_in_task("至少做五个邻近分界的稳健性检验", TASK)


def test_no_findings_passes_and_garbage_is_an_error_not_a_pass():
    assert sr.parse_review(_review([]), TASK).status == "pass"
    assert sr.parse_review("<review><no_findings/></review>", TASK).status == "pass"
    assert sr.parse_review("looks good to me", TASK).status == "error"
    assert sr.parse_review("<review>it is fine</review>", TASK).status == "error"


def test_tagged_format_needs_no_escaping():
    text = """Done.
<review>
<finding id="I-03" severity="blocking">
<task_clause>至少做左右两个邻近分界的敏感性分析</task_clause>
<evidence>analysis_checks.csv: rows "GITT_12b" and "GITT_12c" both read 0.3387 {same}</evidence>
<problem>only one alternative boundary is distinct</problem>
<fix>add a boundary on the other side</fix>
</finding>
<finding id="N1" severity="note"><problem>axis label typo</problem></finding>
<req_gap>§3.2 "至少五个" regularization strengths</req_gap>
</review>"""
    outcome = sr.parse_review(text, TASK)
    assert [f["id"] for f in outcome.blocking] == ["I-03"]
    assert '"GITT_12b"' in outcome.blocking[0]["evidence"]
    assert [f["id"] for f in outcome.notes] == ["N1"]
    assert outcome.req_gaps == ['§3.2 "至少五个" regularization strengths']


def test_real_reviewer_output_with_unescaped_quotes_is_recovered():
    # First live run: Claude quoted task text with its quotation marks inside JSON
    # strings. Strict JSON rejected the block and two real blocking findings were lost.
    from pathlib import Path

    text = (Path(__file__).parent / "fixtures" / "reviewer_output_unescaped_quotes.txt").read_text(encoding="utf-8")
    task = "结果写入 `/app/results/`，图写入 `/app/results/figures/`。\n" \
           "python /app/coding/analyze.py --data-dir /app/data --out-dir /app/results"
    outcome = sr.parse_review(text, task)
    assert outcome.status == "revise"
    assert [f["id"] for f in outcome.blocking] == ["F1", "F2"]
    assert "No figures at all were produced" in outcome.blocking[0]["problem"]
    assert "至少两张支持核心判断的图" in outcome.blocking[0]["problem"]  # the quote that broke JSON
    assert [f["id"] for f in outcome.notes] == ["F3"]
    assert len(outcome.req_gaps) == 2 and outcome.req_gaps[1].startswith("§8.3")


# ── dispatch loop ─────────────────────────────────────────────────────────────

class _Agent:
    """Fake worker / reviewer; records the context of every run."""

    def __init__(self, log, reply):
        self.log, self.reply = log, reply

    async def run_as_mcp_tool(self, ctx, return_ctx_key):
        self.log.append(ctx)
        history = list(ctx.get("message_history") or [{"role": "user", "content": ctx["task_description"]}])
        history.append({"role": "assistant", "content": "report"})
        self.last_run_ctx = {"message_history": history}
        self.last_system_prompt = "SYSTEM"
        return {"server_name": "x", "tool_name": "execute_subtask", "result": self.reply(len(self.log))}


def _setup(tmp_path, reviews, rounds=1, workers=("compute-worker",)):
    worker_runs, reviewer_runs = [], []
    results = tmp_path / "results"
    results.mkdir()
    (results / "fit.csv").write_text("a,b\n1,2\n")
    reviewer_cfg = {"type": "reviewer"}
    plan_file = tmp_path / "plan.json"
    save_plan(str(plan_file), {"items": [
        {"id": "0", "description": "literature search", "status": "done", "notes": ""},
        {"id": "1", "description": "module A: audit + GITT", "status": "in_progress", "notes": ""},
        {"id": "1.0", "parent_id": "1", "description": "worker sub-item", "status": "pending", "notes": ""},
        {"id": "2", "description": "module B: EIS/DRT, figures, entry point", "status": "pending", "notes": ""},
    ]})

    def create(cfg, name=None):
        if cfg is reviewer_cfg:
            return _Agent(reviewer_runs, lambda n: reviews[n - 1])
        return _Agent(worker_runs, lambda n: f"worker report {n}")

    parent = SimpleNamespace(
        sub_agents={"compute-worker": {}, "agent-worker": {}},
        cfg={"worker_continuation": True,
             "subtask_contract": {"workdir": str(tmp_path), "roots": [str(tmp_path)], "check": "local"},
             "plan_file": str(plan_file),
             "subtask_review": {"agent": reviewer_cfg, "workers": list(workers), "rounds": rounds,
                                "dirs": [str(results)], "snapshot_root": str(tmp_path / "snap")}},
        create_sub_module=create,
        _aggregate_sub_agent_stats=lambda sub: None,
        _task_description=TASK,
    )
    return parent, worker_runs, reviewer_runs, results


def _execute(parent, server="compute-worker", **arguments):
    args = {"subtask": "COORDINATOR-TEXT", "plan_item_id": "1", "deliverables": ["results/fit.csv"],
            "acceptance": ["REQ-1"], **arguments}
    call = {"id": "c1", "server_name": server, "tool_name": "execute_subtask", "arguments": args}
    return asyncio.run(BaseAgent._make_sub_agent_dispatch(parent, None)(call))[1]


def test_brief_is_built_by_the_framework_from_task_snapshot_and_report(tmp_path):
    parent, _, reviewer_runs, _ = _setup(tmp_path, [_review([])])
    result = _execute(parent)
    brief = reviewer_runs[0]["task_description"]
    assert TASK in brief                                   # the framework's task copy, verbatim
    assert "a plan to audit, NOT the specification" in brief and "COORDINATOR-TEXT" in brief
    assert "worker report 1" in brief and brief.index(TASK) < brief.index("worker report 1")
    assert reviewer_runs[0].get("message_history") is None  # fresh context, not the worker's
    review = result["contract"]["review"]
    assert review["status"] == "pass" and review["runs"] == 1
    assert "independent_review: pass" in result["result"]


def test_snapshot_is_frozen_at_delivery(tmp_path):
    parent, _, _, results = _setup(tmp_path, [_review([])])
    snapshot = _execute(parent)["contract"]["review"]["snapshot"]
    (results / "fit.csv").write_text("changed after delivery")
    from pathlib import Path
    assert (Path(snapshot) / "results" / "fit.csv").read_text() == "a,b\n1,2\n"
    assert "results/fit.csv" in (Path(snapshot) / sr.MANIFEST).read_text()


def test_blocking_findings_go_verbatim_to_the_same_worker_then_are_rechecked(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, [_review([BLOCKING]), _review([])])
    result = _execute(parent)
    first, fix = worker_runs
    # same worker conversation; the follow-up is the reviewer's list, not coordinator prose
    assert fix["message_history"][0]["content"] == first["task_description"]
    followup = fix["message_history"][-1]["content"]
    for field in ("I-03", BLOCKING["task_clause"], BLOCKING["evidence"], BLOCKING["problem"], BLOCKING["fix"]):
        assert field in followup
    # the re-review sees its own earlier findings and the new worker report
    rebrief = reviewer_runs[1]["task_description"]
    assert "Re-review after a fix round" in rebrief and "I-03" in rebrief and "worker report 2" in rebrief
    review = result["contract"]["review"]
    assert (review["status"], review["runs"], review["fix_rounds"]) == ("pass", 2, 1)
    assert parent._worker_sessions["compute-worker#1"]["unresolved"] is None


def test_fix_rounds_are_bounded_and_unresolved_findings_follow_later_revisions(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, [_review([BLOCKING])] * 3)
    result = _execute(parent)
    assert (len(worker_runs), len(reviewer_runs)) == (2, 2)  # rounds=1: one fix, one re-review
    assert result["contract"]["review"]["status"] == "revise"
    assert "unresolved blocking findings" in result["result"] and "I-03" in result["result"]

    # A later coordinator revision cannot drop them: they are appended to its instruction.
    call = {"id": "c2", "server_name": "compute-worker", "tool_name": "continue_subtask",
            "arguments": {"session_id": "compute-worker#1", "instruction": "please tidy the plots"}}
    asyncio.run(BaseAgent._make_sub_agent_dispatch(parent, None)(call))
    revision = worker_runs[2]["message_history"][-1]["content"]
    assert "please tidy the plots" in revision and BLOCKING["problem"] in revision


def test_notes_reach_the_coordinator_but_not_the_worker(tmp_path):
    note = {"id": "N1", "severity": "note", "problem": "axis label typo"}
    parent, worker_runs, _, _ = _setup(tmp_path, [_review([note], ["missing REQ"])])
    result = _execute(parent)
    assert len(worker_runs) == 1
    assert "[review_notes]" in result["result"] and "axis label typo" in result["result"] and "missing REQ" in result["result"]


def test_unreviewed_workers_and_broken_reviews_do_not_block(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, ["The figures are missing.", "still prose"])
    assert _execute(parent, server="agent-worker", deliverables=[])["contract"]["review"] is None
    assert reviewer_runs == []
    result = _execute(parent)
    assert result["contract"]["review"]["status"] == "error"
    assert "judge this submission yourself" in result["result"]
    # ... but what the reviewer wrote is never dropped: the coordinator gets it verbatim.
    assert "[review_unparsed]" in result["result"] and "The figures are missing." in result["result"]
    assert len(worker_runs) == 2  # one run per call: unreadable findings trigger no fix round


def test_malformed_review_is_repaired_by_the_same_reviewer(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, ["Blocking: no figures. (no block)", _review([BLOCKING]), _review([])])
    result = _execute(parent)
    # the repair request continues the reviewer's own conversation, with no tools needed
    repair = reviewer_runs[1]
    assert repair["message_history"][-2] == {"role": "assistant", "content": "report"}
    assert "could not be read" in repair["message_history"][-1]["content"]
    # the recovered finding then travels the normal path: worker fixes, reviewer re-checks
    assert len(worker_runs) == 2 and "I-03" in worker_runs[1]["message_history"][-1]["content"]
    assert result["contract"]["review"]["status"] == "pass"


def test_brief_tells_the_reviewer_what_belongs_to_other_items(tmp_path):
    parent, _, reviewer_runs, _ = _setup(tmp_path, [_review([]), _review([])], workers=())
    _execute(parent, server="agent-worker", plan_item_id="0", deliverables=[])
    _execute(parent)  # item 1, compute-worker
    brief = reviewer_runs[1]["task_description"]
    breakdown = brief[brief.index("## 2. Work breakdown"):brief.index("## 3. The orchestrator")]
    assert "You are reviewing item 1 only" in breakdown
    assert "- item 1 [in_progress]  ← THE ITEM UNDER REVIEW: module A: audit + GITT" in breakdown
    # an item already dispatched: who did it and which files it owns
    assert "- item 0 [done]: literature search" in breakdown
    assert "done by agent-worker; declared deliverables: (none: the result is the worker's report)" in breakdown
    # an item still to come: its work must not be expected here
    assert "- item 2 [pending]: module B: EIS/DRT, figures, entry point" in breakdown
    assert "not dispatched yet — its work is not expected to exist in this delivery" in breakdown
    assert "1.0" not in breakdown  # worker sub-items are not part of the split


# ── a worker stopped at its turn limit ────────────────────────────────────────

def _cut_off(parent, worker_runs):
    """Make every worker run end at its turn limit."""
    create = parent.create_sub_module

    def create_cut_off(cfg, name=None):
        agent = create(cfg, name)
        if agent.log is worker_runs:
            run = agent.run_as_mcp_tool

            async def run_and_hit_limit(ctx, return_ctx_key):
                result = await run(ctx, return_ctx_key)
                agent.last_run_ctx["reached_limit"] = True
                return result

            agent.run_as_mcp_tool = run_and_hit_limit
        return agent

    parent.create_sub_module = create_cut_off


def test_cut_off_worker_is_not_reviewed_unless_configured(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, [_review([])])
    _cut_off(parent, worker_runs)
    result = _execute(parent)
    assert reviewer_runs == []
    assert result["contract"]["status"] == "reached_limit" and result["contract"]["review"] is None


def test_cut_off_worker_with_all_files_is_reviewed_when_configured(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, [_review([BLOCKING]), _review([])])
    parent.cfg["subtask_review"]["on_turn_limit"] = True
    _cut_off(parent, worker_runs)
    result = _execute(parent)
    # the reviewer is told the report was forced, and its findings go back to the same worker
    brief = reviewer_runs[0]["task_description"]
    assert "stopped at its turn limit" in brief and "worker report 1" in brief
    assert len(worker_runs) == 2 and BLOCKING["problem"] in worker_runs[1]["message_history"][-1]["content"]
    assert result["contract"]["status"] == "reached_limit"
    assert result["contract"]["review"]["status"] == "pass"


def test_cut_off_worker_with_missing_files_goes_to_the_coordinator(tmp_path):
    parent, worker_runs, reviewer_runs, _ = _setup(tmp_path, [_review([])])
    parent.cfg["subtask_review"]["on_turn_limit"] = True
    _cut_off(parent, worker_runs)
    result = _execute(parent, deliverables=["results/fit.csv", "results/absent.csv"])
    assert reviewer_runs == [] and len(worker_runs) == 1
    assert result["contract"]["missing"] == [f"{tmp_path}/results/absent.csv"]
