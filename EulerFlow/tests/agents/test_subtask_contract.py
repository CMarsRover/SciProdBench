# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Typed subtask contract: validation before dispatch, file check and auto-resume after."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from miroflow.agents import subtask_contract as sc
from miroflow.agents.base import BaseAgent
from miroflow.plan.schema import save_plan
from miroflow.utils.tool_utils import expose_sub_agents_as_tools

CONFIG = sc.ContractConfig(workdir="/app", roots=["/app", "/workspace"], require_sandbox=["compute-worker"])


def _args(**overrides) -> dict:
    return {"subtask": "fit the EIS data", "plan_item_id": "1", "deliverables": [],
            "sandbox_id": "sbx_1", **overrides}


def _problems(**overrides) -> str:
    return " | ".join(sc.parse(_args(**overrides), CONFIG, "compute-worker")[1])


# ── validation ────────────────────────────────────────────────────────────────

def test_paths_are_resolved_against_workdir_and_deduplicated():
    contract, problems = sc.parse(
        _args(deliverables=["results/fit.csv", "/app/results/fit.csv", "/app/coding/../results/a.json"]),
        CONFIG, "compute-worker",
    )
    assert not problems
    assert contract.deliverables == ["/app/results/fit.csv", "/app/results/a.json"]


def test_deliverables_must_be_given_but_may_be_empty():
    assert sc.parse(_args(), CONFIG, "compute-worker")[0].deliverables == []
    args = _args()
    del args["deliverables"]
    assert "`deliverables` is required" in " ".join(sc.parse(args, CONFIG, "compute-worker")[1])


def test_invalid_paths_are_rejected_with_the_working_directory_named():
    assert "outside /app / /workspace" in _problems(deliverables=["../etc/passwd"])
    assert "relative paths resolve against /app" in _problems(deliverables=["/tmp/x.csv"])
    assert "is a directory" in _problems(deliverables=["results/"])


def test_plan_item_must_exist_in_the_current_plan(tmp_path):
    plan_file = tmp_path / "plan.json"
    save_plan(str(plan_file), {"items": [{"id": "0", "description": "d", "status": "pending", "notes": ""}]})
    _, problems = sc.parse(_args(), CONFIG, "compute-worker", plan_file=str(plan_file))
    assert "'1' is not a top-level item of the current plan (items: 0)" in problems[0]
    assert not sc.parse(_args(plan_item_id="0"), CONFIG, "compute-worker", plan_file=str(plan_file))[1]


def test_sandbox_is_required_only_for_configured_workers():
    assert "needs a sandbox" in _problems(sandbox_id="")
    assert not sc.parse(_args(sandbox_id=""), CONFIG, "agent-worker")[1]


def test_tool_schema_switches_with_the_contract():
    tool = expose_sub_agents_as_tools(["compute-worker"], contract=CONFIG)[0]["tools"][0]
    assert tool["schema"]["required"] == ["subtask", "plan_item_id", "deliverables"]
    assert "sandbox_id" not in tool["schema"]["properties"]
    assert "relative to /app" in tool["description"]
    plain = expose_sub_agents_as_tools(["compute-worker"])[0]["tools"][0]
    assert plain["schema"]["required"] == ["subtask"]


# ── dispatch ──────────────────────────────────────────────────────────────────

class _Worker:
    """Fake worker; ``behaviour(ctx, run_index)`` decides what a run does."""

    runs: list = []
    behaviour = staticmethod(lambda ctx, n: {})

    async def run_as_mcp_tool(self, ctx, return_ctx_key):
        _Worker.runs.append(ctx)
        extra = _Worker.behaviour(ctx, len(_Worker.runs))
        history = list(ctx.get("message_history") or [{"role": "user", "content": ctx["task_description"]}])
        history.append({"role": "assistant", "content": "report"})
        self.last_run_ctx = {"message_history": history, **extra}
        self.last_system_prompt = "SYSTEM"
        return {"server_name": "compute-worker", "tool_name": "execute_subtask",
                "result": f"report {len(_Worker.runs)}"}


def _dispatch(tmp_path, behaviour, call_args, auto_resume=1):
    _Worker.runs, _Worker.behaviour = [], staticmethod(behaviour)
    parent = SimpleNamespace(
        sub_agents={"compute-worker": {"return_ctx_key": "summary"}},
        cfg={"worker_continuation": True, "subtask_contract": {
            "workdir": str(tmp_path), "roots": [str(tmp_path)], "check": "local",
            "auto_resume": auto_resume, "require_sandbox": ["compute-worker"]}},
        create_sub_module=lambda cfg, name=None: _Worker(),
        _aggregate_sub_agent_stats=lambda sub: None,
    )
    call = {"id": "c1", "server_name": "compute-worker", "tool_name": "execute_subtask", "arguments": call_args}
    _, result = asyncio.run(BaseAgent._make_sub_agent_dispatch(parent, None)(call))
    return parent, result


def test_invalid_contract_never_reaches_a_worker(tmp_path):
    _, result = _dispatch(tmp_path, lambda ctx, n: {}, {"subtask": "fit"})
    assert _Worker.runs == []
    assert result["contract"] == {"status": "rejected"}
    assert result["result"].startswith("[ERROR] Subtask rejected before dispatch")


def test_worker_receives_the_rendered_contract(tmp_path):
    _dispatch(tmp_path, lambda ctx, n: {}, _args(acceptance=["REQ-1: at least 5 strengths"]))
    task = _Worker.runs[0]["task_description"]
    assert "fit the EIS data" in task and "Plan item ID: 1" in task and "sandbox_id=sbx_1" in task
    assert "- REQ-1: at least 5 strengths" in task


def test_missing_deliverable_goes_back_to_the_same_worker(tmp_path):
    def behaviour(ctx, n):
        if n == 2:  # the resumed run produces the file
            (tmp_path / "fit.csv").write_text("a,b\n1,2\n")
        return {}

    parent, result = _dispatch(tmp_path, behaviour, _args(deliverables=["fit.csv"]))
    first, resumed = _Worker.runs
    # same conversation, plus the framework's file check as the follow-up
    assert resumed["message_history"][:2] == [
        {"role": "user", "content": first["task_description"]},
        {"role": "assistant", "content": "report"},
    ]
    assert f"- {tmp_path}/fit.csv" in resumed["message_history"][-1]["content"]
    assert resumed["system_prompt"] == "SYSTEM"
    assert result["contract"]["missing"] == [] and result["contract"]["auto_resumes"] == 1
    assert "deliverables: 1/1 present" in result["result"]
    assert result["result"].startswith("[worker_session_id: compute-worker#1]")
    # the session keeps the resumed conversation and the contract for later revisions
    session = parent._worker_sessions["compute-worker#1"]
    assert len(session["message_history"]) == 4 and session["contract"].deliverables == [f"{tmp_path}/fit.csv"]


def test_auto_resume_is_bounded_and_the_miss_is_reported(tmp_path):
    (tmp_path / "empty.csv").write_text("")  # an empty file is not a deliverable
    _, result = _dispatch(tmp_path, lambda ctx, n: {}, _args(deliverables=["fit.csv", "empty.csv"]))
    assert len(_Worker.runs) == 2
    assert result["contract"]["missing"] == [f"{tmp_path}/fit.csv", f"{tmp_path}/empty.csv"]
    assert "deliverables: 0/2 present" in result["result"] and f"missing: {tmp_path}/fit.csv" in result["result"]


def test_cut_short_worker_is_reported_not_resumed(tmp_path):
    _, result = _dispatch(tmp_path, lambda ctx, n: {"reached_limit": True}, _args(deliverables=["fit.csv"]))
    assert len(_Worker.runs) == 1
    assert result["contract"]["status"] == "reached_limit"
    assert "status: reached_limit" in result["result"]


def test_aborted_worker_carries_the_outcome(tmp_path):
    def boom(ctx, n):
        raise RuntimeError("Connection error.")

    _, result = _dispatch(tmp_path, boom, _args(deliverables=["fit.csv"]))
    assert result["contract"]["status"] == "aborted" and result["contract"]["missing"] is None
    assert "[ERROR] compute-worker aborted" in result["result"]
