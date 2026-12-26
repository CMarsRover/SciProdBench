# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for StallGuardMiddleware.

Verifies the guard fires only in the zero-false-positive region:
no tool calls this turn AND the run has never made research progress.
"""

from __future__ import annotations

import pytest
from omegaconf import OmegaConf

from miroflow.middleware.stall_guard import (
    StallGuardMiddleware,
    looks_like_script_dump,
)


def _mw(**overrides) -> StallGuardMiddleware:
    cfg = OmegaConf.create({"type": "StallGuardMiddleware", **overrides})
    return StallGuardMiddleware(cfg=cfg)


def _call(server_name: str, tool_name: str = "t", arguments: dict | None = None) -> dict:
    return {
        "id": "c",
        "server_name": server_name,
        "tool_name": tool_name,
        "arguments": arguments or {},
    }


SEARCH = _call("tool-serper-search", "google_search")
PLAN = _call("plan-manager-mcp-server", "edit_plan")
WORKER = _call("agent-worker", "execute_subtask")
SANDBOX_CREATE = _call("tool-code-sandbox", "create_sandbox")
SANDBOX_RUN = _call("tool-code-sandbox", "run_command", {"command": "echo hi", "sandbox_id": "sbx_1"})
SANDBOX_WRITE = _call("tool-code-sandbox", "write_file")
WRITE_REPORT = _call("tool-code-sandbox", "write_report")
READ = _call("tool-reading", "read_file", {"uri": "file:/app/data/train_labels.csv"})
SCRIPT_DUMP = """```python
import csv
with open('/app/data/train_labels.csv') as f:
    pass
```
"""


@pytest.mark.asyncio
async def test_no_calls_zero_progress_triggers_retry_with_nudge():
    mw = _mw()
    session: dict = {}
    result = await mw.after_model(None, [], "I will first search ... next I will scrape ...", session)
    assert result.should_retry is True
    assert result.retry_reason == "stall_no_progress"
    assert result.inject_message  # a nudge is injected, not a silent pop


@pytest.mark.asyncio
async def test_research_call_then_no_calls_is_legit_completion():
    mw = _mw()
    session: dict = {}
    # turn 1: real research → progress recorded, no retry
    r1 = await mw.after_model(None, [SEARCH], "searching", session)
    assert r1.should_retry is False
    # turn 2: final text-only answer → must NOT be retried
    r2 = await mw.after_model(None, [], "Here is my final report.", session)
    assert r2.should_retry is False


@pytest.mark.asyncio
async def test_plan_only_call_does_not_count_as_progress():
    mw = _mw()
    session: dict = {}
    # plan edit is not research progress
    r1 = await mw.after_model(None, [PLAN], "registered angles", session)
    assert r1.should_retry is False  # has a call → never stall on this turn
    # then a no-call monologue → still treated as stall (this is the real bug)
    r2 = await mw.after_model(None, [], "next I will search", session)
    assert r2.should_retry is True
    assert r2.retry_reason == "stall_no_progress"


@pytest.mark.asyncio
async def test_sub_agent_dispatch_counts_as_progress():
    mw = _mw()
    session: dict = {}
    r1 = await mw.after_model(None, [WORKER], "dispatching worker", session)
    assert r1.should_retry is False
    r2 = await mw.after_model(None, [], "synthesis complete.", session)
    assert r2.should_retry is False  # main agent legitimately finished


@pytest.mark.asyncio
async def test_retry_is_bounded_by_max_stall_retries():
    mw = _mw(max_stall_retries=2)
    session: dict = {}
    # 2 stalls retried, 3rd falls through to allow the break
    assert (await mw.after_model(None, [], "plan...", session)).should_retry is True
    assert (await mw.after_model(None, [], "plan...", session)).should_retry is True
    assert (await mw.after_model(None, [], "plan...", session)).should_retry is False


@pytest.mark.asyncio
async def test_custom_non_progress_servers():
    # treat search as non-progress too → a search-only run is still a "stall"
    mw = _mw(non_progress_servers=["plan-manager-mcp-server", "tool-serper-search"])
    session: dict = {}
    await mw.after_model(None, [SEARCH], "searching", session)
    r = await mw.after_model(None, [], "next I will read", session)
    assert r.should_retry is True


@pytest.mark.asyncio
async def test_per_run_state_isolation_via_session_key():
    mw = _mw()
    s_a: dict = {}
    s_b: dict = {}
    # progress in run A must not leak into run B
    await mw.after_model(None, [SEARCH], "searching", s_a)
    assert (await mw.after_model(None, [], "done", s_a)).should_retry is False
    assert (await mw.after_model(None, [], "plan...", s_b)).should_retry is True


@pytest.mark.asyncio
async def test_sandbox_idle_nudge_after_create_then_search_only():
    mw = _mw(sandbox_idle_turns=2)
    session: dict = {}
    await mw.after_tool_calls_batch([SANDBOX_CREATE], [], session)
    await mw.after_turn(1, [], session)
    assert (await mw.after_model(None, [SEARCH], "more search", session)).should_retry is False
    await mw.after_turn(2, [], session)
    r = await mw.after_model(None, [SEARCH], "still searching", session)
    assert r.should_retry is True
    assert r.retry_reason == "stall_sandbox_idle"
    assert r.pop_assistant is True


@pytest.mark.asyncio
async def test_sandbox_idle_nudge_on_exit_without_run_command():
    mw = _mw(sandbox_idle_turns=1)
    session: dict = {}
    await mw.after_tool_calls_batch([SANDBOX_CREATE], [], session)
    await mw.after_turn(1, [], session)
    await mw.after_model(None, [SEARCH], "search", session)
    await mw.after_turn(2, [], session)
    r = await mw.after_model(None, [], "done", session)
    assert r.should_retry is True
    assert r.retry_reason == "stall_sandbox_idle"


@pytest.mark.asyncio
async def test_compute_worker_dispatch_counts_as_sandbox_use():
    # Coordinator: create sandbox, record it in the plan, then dispatch compute-worker
    # (what the nudge asks for) — the dispatch must not be popped as "idle".
    mw = _mw(sandbox_idle_turns=2)
    session: dict = {}
    await mw.after_tool_calls_batch([SANDBOX_CREATE], [], session)
    await mw.after_turn(1, [], session)
    await mw.after_model(None, [_call("plan-manager-mcp-server", "edit_plan")], "record id", session)
    await mw.after_turn(2, [], session)
    dispatch = _call("compute-worker", "execute_subtask", {"subtask": "sandbox_id=sbx_1 ..."})
    assert (await mw.after_model(None, [dispatch], "dispatch", session)).should_retry is False
    await mw.after_turn(3, [], session)
    assert (await mw.after_model(None, [SEARCH], "later search", session)).should_retry is False


@pytest.mark.asyncio
async def test_sandbox_run_command_clears_idle_guard():
    mw = _mw(sandbox_idle_turns=1)
    session: dict = {}
    # Real hook order per turn: after_model sees the calls (and records progress)
    # before after_tool_calls_batch and after_turn run.
    assert (await mw.after_model(None, [SANDBOX_CREATE], "create", session)).should_retry is False
    await mw.after_tool_calls_batch([SANDBOX_CREATE], [], session)
    await mw.after_turn(1, [], session)
    assert (await mw.after_model(None, [SANDBOX_RUN], "run", session)).should_retry is False
    await mw.after_tool_calls_batch([SANDBOX_RUN], [], session)
    await mw.after_turn(2, [], session)
    assert (await mw.after_model(None, [], "final report", session)).should_retry is False


def test_looks_like_script_dump():
    assert looks_like_script_dump(SCRIPT_DUMP) is True
    assert looks_like_script_dump("import csv\nprint(1)\n") is True
    assert looks_like_script_dump("Wrote /app/report.md.") is False
    assert looks_like_script_dump("## Conclusion\nThe gain is from noise.\n") is False


@pytest.mark.asyncio
async def test_read_then_script_dump_is_completion_without_harbor_flags():
    mw = _mw()
    session: dict = {}
    await mw.after_model(None, [READ], "reading", session)
    r = await mw.after_model(None, [], SCRIPT_DUMP, session)
    assert r.should_retry is False


@pytest.mark.asyncio
async def test_require_sandbox_blocks_read_then_exit():
    mw = _mw(require_sandbox_before_exit=True, max_sandbox_stall_retries=2)
    session: dict = {}
    await mw.after_model(None, [READ], "reading", session)
    r = await mw.after_model(None, [], "Wrote /app/report.md.", session)
    assert r.should_retry is True
    assert r.retry_reason == "stall_sandbox_never_used"


@pytest.mark.asyncio
async def test_reject_script_dump_even_after_sandbox_run():
    mw = _mw(reject_script_dump_exit=True, max_sandbox_stall_retries=2)
    session: dict = {}
    await mw.after_tool_calls_batch([SANDBOX_WRITE], [], session)
    r = await mw.after_model(None, [], SCRIPT_DUMP, session)
    assert r.should_retry is True
    assert r.retry_reason == "stall_script_dump_exit"


@pytest.mark.asyncio
async def test_require_write_report_after_sandbox():
    mw = _mw(require_write_report_before_exit=True, max_sandbox_stall_retries=2)
    session: dict = {}
    await mw.after_model(None, [SANDBOX_RUN], "running", session)
    await mw.after_tool_calls_batch([SANDBOX_RUN], [], session)
    r1 = await mw.after_model(None, [], "Wrote /app/report.md.", session)
    assert r1.should_retry is True
    assert r1.retry_reason == "stall_write_report_missing"
    await mw.after_model(None, [WRITE_REPORT], "writing report", session)
    await mw.after_tool_calls_batch([WRITE_REPORT], [], session)
    r2 = await mw.after_model(None, [], "Wrote /app/report.md.", session)
    assert r2.should_retry is False


@pytest.mark.asyncio
async def test_harbor_retries_when_file_read_is_followed_by_script_dump():
    mw = _mw(
        require_sandbox_before_exit=True,
        reject_script_dump_exit=True,
        require_write_report_before_exit=True,
        max_sandbox_stall_retries=3,
    )
    session: dict = {}
    await mw.after_model(None, [READ], "reading labels", session)
    r = await mw.after_model(None, [], SCRIPT_DUMP, session)
    assert r.should_retry is True
    assert r.retry_reason == "stall_script_dump_exit"


@pytest.mark.asyncio
async def test_harbor_exit_retries_are_bounded():
    mw = _mw(require_sandbox_before_exit=True, max_sandbox_stall_retries=2)
    session: dict = {}
    await mw.after_model(None, [READ], "reading", session)
    assert (await mw.after_model(None, [], "done", session)).should_retry is True
    assert (await mw.after_model(None, [], "done", session)).should_retry is True
    assert (await mw.after_model(None, [], "done", session)).should_retry is False


@pytest.mark.asyncio
async def test_mls_task_requires_custom_training_run(monkeypatch):
    monkeypatch.setenv("HARBOR_MLS_TASK", "1")
    mw = _mw(
        require_sandbox_before_exit=True,
        require_write_report_before_exit=True,
        max_sandbox_stall_retries=3,
    )
    session: dict = {}
    ls_cmd = _call(
        "tool-code-sandbox",
        "run_command",
        {"command": "ls /workspace/torchvision/references/seti_mls/", "sandbox_id": "s"},
    )
    await mw.after_model(None, [ls_cmd], "listing", session)
    await mw.after_tool_calls_batch([ls_cmd], [], session)
    r1 = await mw.after_model(None, [], "wrote report", session)
    assert r1.should_retry is True
    assert r1.retry_reason == "stall_mls_train_missing"
    train_cmd = _call(
        "tool-code-sandbox",
        "run_command",
        {
            "command": (
                "SETI_INPUT=/workspace/torchvision/references/seti_mls/data/"
                "visible_dev.npz ENV=visible SEED=42 python "
                "/workspace/torchvision/references/seti_mls/custom_training.py"
            ),
            "sandbox_id": "s",
        },
    )
    await mw.after_model(None, [train_cmd], "training", session)
    await mw.after_tool_calls_batch([train_cmd], [], session)
    r2 = await mw.after_model(None, [], "training finished", session)
    assert r2.should_retry is False


# ── worker mid-run stall: outputs named in the subtask still missing ─────────

SUBTASK = [
    {"role": "user", "content": "Write /app/coding/analyze.py and save /app/results/data_audit.json, /app/results/gitt_diffusion_proxy.csv."}
]


async def _progressed_worker(mw, session):
    await mw.before_llm_call("sys", SUBTASK, session)
    await mw.after_model(None, [SANDBOX_RUN], "", session)


@pytest.mark.asyncio
async def test_missing_outputs_block_prose_exit(monkeypatch):
    monkeypatch.setattr("miroflow.middleware.stall_guard._missing_in_container", lambda paths: paths[1:])
    mw = _mw(max_stall_retries=0, require_task_outputs_before_exit=True)
    session: dict = {}
    await _progressed_worker(mw, session)
    result = await mw.after_model(None, [], "I now understand the data; next I will write analyze.py.", session)
    assert result.should_retry is True
    assert result.retry_reason == "stall_missing_outputs"
    assert "/app/results/data_audit.json" in result.inject_message
    assert "/app/coding/analyze.py" not in result.inject_message


@pytest.mark.asyncio
async def test_existing_outputs_allow_exit(monkeypatch):
    monkeypatch.setattr("miroflow.middleware.stall_guard._missing_in_container", lambda paths: [])
    mw = _mw(max_stall_retries=0, require_task_outputs_before_exit=True)
    session: dict = {}
    await _progressed_worker(mw, session)
    assert (await mw.after_model(None, [], "The computation is complete.", session)).should_retry is False


@pytest.mark.asyncio
async def test_missing_output_retries_are_bounded(monkeypatch):
    monkeypatch.setattr("miroflow.middleware.stall_guard._missing_in_container", lambda paths: paths)
    mw = _mw(max_stall_retries=0, require_task_outputs_before_exit=True, max_missing_output_retries=2)
    session: dict = {}
    await _progressed_worker(mw, session)
    outcomes = [(await mw.after_model(None, [], "prose", session)).should_retry for _ in range(3)]
    assert outcomes == [True, True, False]


@pytest.mark.asyncio
async def test_missing_output_check_off_by_default(monkeypatch):
    monkeypatch.setattr("miroflow.middleware.stall_guard._missing_in_container", lambda paths: paths)
    mw = _mw()
    session: dict = {}
    await _progressed_worker(mw, session)
    assert (await mw.after_model(None, [], "prose", session)).should_retry is False


@pytest.mark.asyncio
async def test_subtask_without_output_paths_allows_exit(monkeypatch):
    monkeypatch.setattr("miroflow.middleware.stall_guard._missing_in_container", lambda paths: paths)
    mw = _mw(max_stall_retries=0, require_task_outputs_before_exit=True)
    session: dict = {}
    await mw.before_llm_call("sys", [{"role": "user", "content": "Explain the Nernst slope."}], session)
    await mw.after_model(None, [SANDBOX_RUN], "", session)
    assert (await mw.after_model(None, [], "done", session)).should_retry is False


def test_missing_in_container_fails_open_without_container(monkeypatch):
    from miroflow.middleware.stall_guard import _missing_in_container

    monkeypatch.delenv("HARBOR_SANDBOX_CONTAINER", raising=False)
    assert _missing_in_container(["/app/results/x.csv"]) == []
    monkeypatch.setenv("HARBOR_SANDBOX_CONTAINER", "no-such-container-xyz")
    assert _missing_in_container(["/app/results/x.csv"]) == []
