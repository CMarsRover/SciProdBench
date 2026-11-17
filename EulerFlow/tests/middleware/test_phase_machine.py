# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for PhaseMachineMiddleware.

The orchestration protocol (plan → dispatch → review → revise → synthesize) is
driven by executed calls, verdict lines, the plan file and the budget — these
tests walk the machine with scripted model turns and no LLM.
"""

from __future__ import annotations

import pytest
from omegaconf import OmegaConf

from miroflow.middleware.phase_machine import Phase, PhaseMachineMiddleware
from miroflow.plan.schema import load_plan, save_plan

PLAN_SERVER = "plan-manager-mcp-server"
SANDBOX = "tool-code-sandbox"


def _mw(plan_file, **overrides) -> PhaseMachineMiddleware:
    cfg = {
        "type": "PhaseMachineMiddleware",
        "plan_file": str(plan_file),
        "workers": ["agent-worker", "compute-worker"],
        "max_worker_calls": 2,
        "revision_calls": 1,
        "max_gate_retries": 2,
        "phases": {
            "review": {"tools": [f"{SANDBOX}::review_bundle"]},
            "synthesize": {
                "tools": [f"{SANDBOX}::write_report"],
                "require_calls": [f"{SANDBOX}::write_report"],
            },
        },
        **overrides,
    }
    return PhaseMachineMiddleware(cfg=OmegaConf.create(cfg))


def _call(server: str, tool: str, **arguments) -> dict:
    return {"id": f"{server}-{tool}", "server_name": server, "tool_name": tool, "arguments": arguments}


def _worker(server: str, item_id: str, tool: str = "execute_subtask") -> dict:
    key = "instruction" if tool == "continue_subtask" else "subtask"
    return _call(server, tool, **{key: f"Do the work.\nPlan item ID: {item_id}"})


EDIT_PLAN = _call(PLAN_SERVER, "edit_plan")
REVIEW_READ = _call(SANDBOX, "review_bundle")
WRITE_REPORT = _call(SANDBOX, "write_report")


def _init_plan(plan_file, n: int = 2) -> None:
    save_plan(
        str(plan_file),
        {"items": [{"id": str(i), "description": f"item {i}", "status": "pending", "notes": ""} for i in range(n)]},
    )


def _item(plan_file, item_id: str) -> dict:
    return next(i for i in load_plan(str(plan_file))["items"] if i["id"] == item_id)


async def _turn(mw, session, calls, text="", results=None):
    """One model turn; executes the calls only if the gate lets them through."""
    result = await mw.after_model(None, calls, text, session)
    if not result.should_retry and calls:
        tools = [c for c in calls if c["server_name"] not in mw.workers]
        await mw.after_tool_calls_batch(
            tools, results or [(c["id"], {"result": "ok"}) for c in tools], session
        )
        await mw.after_turn(1, [], session)
    return result


def _phase(mw, session) -> Phase:
    return mw._state(session)["phase"]


@pytest.fixture
def plan_file(tmp_path):
    return tmp_path / "plan.json"


@pytest.mark.asyncio
async def test_plan_phase_blocks_workers_and_advances_once_plan_exists(plan_file):
    mw, session = _mw(plan_file), {}
    rejected = await _turn(mw, session, [_worker("agent-worker", "0")])
    assert rejected.should_retry and rejected.pop_assistant
    assert rejected.retry_reason == "phase_gate:plan"

    stalled = await _turn(mw, session, [], "I will plan three angles ...")
    assert stalled.retry_reason == "phase_stall:no_plan"

    _init_plan(plan_file)  # what the edit_plan call does
    assert not (await _turn(mw, session, [EDIT_PLAN])).should_retry
    assert _phase(mw, session) is Phase.DISPATCH


@pytest.mark.asyncio
async def test_dispatch_requires_open_plan_item_and_marks_it_in_progress(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])

    no_id = _call("agent-worker", "execute_subtask", subtask="search something")
    assert (await _turn(mw, session, [no_id])).retry_reason == "phase_gate:dispatch"
    unknown = await _turn(mw, session, [_worker("agent-worker", "7")])
    assert "Open items: 0, 1" in unknown.inject_message

    assert not (await _turn(mw, session, [_worker("agent-worker", "0")])).should_retry
    assert _item(plan_file, "0")["status"] == "in_progress"
    assert _phase(mw, session) is Phase.REVIEW
    assert mw._state(session)["worker_calls_used"] == 1


@pytest.mark.asyncio
async def test_budget_is_enforced_by_the_gate(plan_file):
    mw, session = _mw(plan_file, max_worker_calls=1), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    over = await _turn(mw, session, [_worker("agent-worker", "0"), _worker("agent-worker", "1")])
    assert over.should_retry and "only 1 remain" in over.inject_message
    assert mw._state(session)["worker_calls_used"] == 0


@pytest.mark.asyncio
async def test_review_pass_closes_item_and_returns_to_dispatch(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("agent-worker", "0")])

    # Workers cannot be called while a submission is under review.
    assert (await _turn(mw, session, [_worker("agent-worker", "1")])).retry_reason == "phase_gate:review"
    # Reading evidence keeps the phase; a reply without a verdict is a stall.
    await _turn(mw, session, [REVIEW_READ])
    assert _phase(mw, session) is Phase.REVIEW
    assert (await _turn(mw, session, [], "Looks fine.")).retry_reason == "phase_stall:no_verdict"

    done = await _turn(mw, session, [], "**VERDICT[0]: PASS** — numbers match the CSV")
    assert done.retry_reason == "phase_advance:dispatch"
    assert _item(plan_file, "0")["status"] == "done"
    assert _phase(mw, session) is Phase.DISPATCH  # item 1 still open, budget left


@pytest.mark.asyncio
async def test_revise_uses_reserved_call_then_unresolved_item_is_cancelled(plan_file):
    mw, session = _mw(plan_file, max_worker_calls=1), {}
    _init_plan(plan_file, n=1)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("compute-worker", "0")])

    await _turn(mw, session, [], "VERDICT[0]: REVISE - fit_summary.json missing")
    assert _phase(mw, session) is Phase.REVISE
    assert "DEFICIENCY: fit_summary.json missing" in _item(plan_file, "0")["notes"]
    assert "fit_summary.json missing" in mw._status(mw._state(session))

    # Only one item to revise, so the id may be omitted; the reserve pays for it.
    await _turn(mw, session, [_call("compute-worker", "continue_subtask", session_id="compute-worker#1", instruction="fix it")])
    state = mw._state(session)
    assert (state["worker_calls_used"], state["revision_calls_used"]) == (1, 1)
    assert _phase(mw, session) is Phase.REVIEW

    # Still failing with no budget of either kind left: closed as unresolved.
    await _turn(mw, session, [], "VERDICT[0]: REVISE - still missing")
    assert _item(plan_file, "0")["status"] == "cancelled"
    assert _phase(mw, session) is Phase.SYNTHESIZE


@pytest.mark.asyncio
async def test_verdict_alongside_plan_edit_is_committed_after_the_turn(plan_file):
    mw, session = _mw(plan_file, max_worker_calls=1), {}
    _init_plan(plan_file, n=1)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("agent-worker", "0")])
    result = await _turn(mw, session, [EDIT_PLAN], "VERDICT[0]: PASS")
    assert not result.should_retry
    assert _phase(mw, session) is Phase.SYNTHESIZE


@pytest.mark.asyncio
async def test_required_worker_blocks_synthesis_while_budget_remains(plan_file):
    mw, session = _mw(plan_file, required_workers=["compute-worker"]), {}
    _init_plan(plan_file, n=1)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("agent-worker", "0")])
    await _turn(mw, session, [], "VERDICT[0]: PASS")
    # No open items left, but compute-worker never ran.
    assert _phase(mw, session) is Phase.DISPATCH
    stalled = await _turn(mw, session, [], "Research is complete.")
    assert stalled.retry_reason == "phase_stall:no_dispatch"
    assert "compute-worker" in stalled.inject_message


@pytest.mark.asyncio
async def test_synthesize_requires_configured_call_before_exit(plan_file):
    mw, session = _mw(plan_file, max_worker_calls=1), {}
    _init_plan(plan_file, n=1)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("agent-worker", "0")])
    await _turn(mw, session, [], "VERDICT[0]: PASS")
    assert _phase(mw, session) is Phase.SYNTHESIZE

    assert (await _turn(mw, session, [_worker("agent-worker", "0")])).retry_reason == "phase_gate:synthesize"
    early = await _turn(mw, session, [], "Here is the report ...")
    assert early.retry_reason == "phase_stall:missing_required_call"

    # A failed write_report does not satisfy the gate.
    await _turn(mw, session, [WRITE_REPORT], results=[(WRITE_REPORT["id"], {"result": "[ERROR] bad path"})])
    assert (await _turn(mw, session, [], "Done.")).should_retry
    await _turn(mw, session, [WRITE_REPORT])
    assert not (await _turn(mw, session, [], "Report written.")).should_retry


@pytest.mark.asyncio
async def test_review_disabled_accepts_submission_and_skips_review(plan_file):
    mw, session = _mw(plan_file, review=False, max_worker_calls=1), {}
    _init_plan(plan_file, n=1)
    await _turn(mw, session, [EDIT_PLAN])
    await _turn(mw, session, [_worker("agent-worker", "0")])
    assert _item(plan_file, "0")["status"] == "done"
    assert _phase(mw, session) is Phase.SYNTHESIZE


@pytest.mark.asyncio
async def test_gate_is_bounded_and_fails_open(plan_file):
    mw, session = _mw(plan_file), {}
    bad = [_call(SANDBOX, "run_command")]
    assert (await _turn(mw, session, bad)).should_retry
    assert (await _turn(mw, session, bad)).should_retry
    assert not (await _turn(mw, session, bad)).should_retry  # max_gate_retries=2
    assert mw._state(session)["fail_open"] == 1


@pytest.mark.asyncio
async def test_stalled_phase_is_advanced_not_ended(plan_file):
    mw, session = _mw(plan_file), {}
    for _ in range(2):
        assert (await _turn(mw, session, [], "thinking")).retry_reason == "phase_stall:no_plan"
    advanced = await _turn(mw, session, [], "thinking")
    assert advanced.should_retry  # the run continues in the next phase
    assert _phase(mw, session) is Phase.SYNTHESIZE


@pytest.mark.asyncio
async def test_system_prompt_carries_only_the_current_phase(plan_file):
    mw, session = _mw(plan_file, phases={"plan": {"guidance": "PLAN-ONLY-TEXT"}, "review": {"guidance": "REVIEW-ONLY-TEXT"}}), {}
    prompt = await mw.before_llm_call("BASE", [], session)
    assert prompt.startswith("BASE") and "Current Phase: PLAN" in prompt
    assert "PLAN-ONLY-TEXT" in prompt and "REVIEW-ONLY-TEXT" not in prompt


# ── typed subtask contract: the machine reads worker outcomes ─────────────────

def _typed(server: str, item_id: str) -> dict:
    return _call(server, "execute_subtask", subtask="work", plan_item_id=item_id, deliverables=[])


async def _worker_turn(mw, session, calls, outcomes):
    """A dispatch turn whose worker results carry result['contract'] outcomes."""
    result = await mw.after_model(None, calls, "", session)
    assert not result.should_retry
    await mw.after_tool_calls_batch(
        calls, [(c["id"], {"result": "report", "contract": o}) for c, o in zip(calls, outcomes)], session
    )
    await mw.after_turn(1, [], session)


@pytest.mark.asyncio
async def test_rejected_call_spends_no_budget_and_stays_in_dispatch(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    await _worker_turn(mw, session, [_typed("compute-worker", "0")], [{"status": "rejected"}])
    assert mw._state(session)["worker_calls_used"] == 0
    assert _phase(mw, session) is Phase.DISPATCH
    assert _item(plan_file, "0")["status"] == "pending"


@pytest.mark.asyncio
async def test_missing_deliverables_skip_review_and_go_to_revise(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    await _worker_turn(
        mw, session, [_typed("compute-worker", "0")],
        [{"status": "completed", "missing": ["/app/results/fit.csv"]}],
    )
    assert _phase(mw, session) is Phase.REVISE  # no review turn was spent
    assert mw._state(session)["revising"] == {"0": "MECH: deliverables missing or empty: /app/results/fit.csv"}
    assert "DEFICIENCY: MECH" in _item(plan_file, "0")["notes"]


@pytest.mark.asyncio
async def test_reviewer_only_judges_what_the_framework_could_not(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    calls = [_typed("compute-worker", "0"), _typed("agent-worker", "1")]
    calls[1]["id"] = "second"
    await _worker_turn(mw, session, calls, [{"status": "aborted", "missing": None}, {"status": "completed", "missing": []}])
    assert _phase(mw, session) is Phase.REVIEW
    status = mw._status(mw._state(session))
    assert "Under review: 1." in status and "no verdict needed): 0." in status
    # The reviewer cannot overrule a mechanical failure.
    await _turn(mw, session, [], "VERDICT[0]: PASS\nVERDICT[1]: PASS")
    assert _item(plan_file, "1")["status"] == "done"
    assert list(mw._state(session)["revising"]) == ["0"]


@pytest.mark.asyncio
async def test_independent_review_verdict_is_final(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    calls = [_typed("compute-worker", "0"), _typed("compute-worker", "1")]
    calls[1]["id"] = "second"
    blocking = [{"id": "I-03", "problem": "only one alternative boundary is distinct"}]
    await _worker_turn(mw, session, calls, [
        {"status": "completed", "missing": [], "review": {"status": "pass"}},
        {"status": "completed", "missing": [], "review": {"status": "revise", "blocking": blocking}},
    ])
    # Both settled by the reviewer: the coordinator is not asked for a verdict.
    assert _phase(mw, session) is Phase.REVISE
    assert _item(plan_file, "0")["status"] == "done"
    assert mw._state(session)["revising"] == {"1": "REVIEW: [I-03] only one alternative boundary is distinct"}


@pytest.mark.asyncio
async def test_failed_review_run_falls_back_to_coordinator_review(plan_file):
    mw, session = _mw(plan_file), {}
    _init_plan(plan_file)
    await _turn(mw, session, [EDIT_PLAN])
    await _worker_turn(mw, session, [_typed("compute-worker", "0")],
                       [{"status": "completed", "missing": [], "review": {"status": "error"}}])
    assert _phase(mw, session) is Phase.REVIEW


def test_plan_file_follows_the_run_environment_not_the_stale_config(plan_file, monkeypatch):
    # load_config resolves ${oc.env:PLAN_FILE_PATH,./plan.json} before the runner
    # exports PLAN_FILE_PATH, so the configured value is a stale default.
    monkeypatch.setenv("PLAN_FILE_PATH", str(plan_file))
    _init_plan(plan_file)
    mw = _mw("./plan.json")
    assert mw.plan_file == str(plan_file) and mw._open_ids() == ["0", "1"]
