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

from miroflow.middleware.stall_guard import StallGuardMiddleware


def _mw(**overrides) -> StallGuardMiddleware:
    cfg = OmegaConf.create({"type": "StallGuardMiddleware", **overrides})
    return StallGuardMiddleware(cfg=cfg)


def _call(server_name: str, tool_name: str = "t") -> dict:
    return {"id": "c", "server_name": server_name, "tool_name": tool_name, "arguments": {}}


SEARCH = _call("tool-serper-search", "google_search")
PLAN = _call("plan-manager-mcp-server", "edit_plan")
WORKER = _call("agent-worker", "execute_subtask")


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
