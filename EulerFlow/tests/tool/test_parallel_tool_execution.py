# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for ToolManager.execute_tool_calls_batch parallel vs sequential paths.

Verifies the Commit 1 change: when parallel=True and >1 tool_call, wall-clock
should be ~max(per_call_latency) rather than sum.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from miroflow.tool.manager import ToolManager


def _make_calls(n: int) -> list[dict]:
    return [
        {
            "id": f"call-{i}",
            "server_name": "mock-server",
            "tool_name": "mock-tool",
            "arguments": {"i": i},
        }
        for i in range(n)
    ]


@pytest.fixture
def tm_parallel(monkeypatch):
    tm = ToolManager(server_configs=[], parallel_execution=True)

    async def fake_execute(server_name, tool_name, arguments):
        await asyncio.sleep(0.5)
        return {"server_name": server_name, "tool_name": tool_name, "result": arguments["i"]}

    monkeypatch.setattr(tm, "execute_tool_call", fake_execute)
    return tm


@pytest.fixture
def tm_sequential(monkeypatch):
    tm = ToolManager(server_configs=[], parallel_execution=False)

    async def fake_execute(server_name, tool_name, arguments):
        await asyncio.sleep(0.5)
        return {"server_name": server_name, "tool_name": tool_name, "result": arguments["i"]}

    monkeypatch.setattr(tm, "execute_tool_call", fake_execute)
    return tm


@pytest.mark.asyncio
async def test_parallel_path_is_concurrent(tm_parallel):
    """3 calls × 0.5s each should complete in ~0.5s when parallel."""
    calls = _make_calls(3)
    start = time.monotonic()
    results, exceeded = await tm_parallel.execute_tool_calls_batch(calls)
    elapsed = time.monotonic() - start

    assert not exceeded
    assert len(results) == 3
    # Concurrent: should be well under sum (1.5s) — give generous 1.0s ceiling
    assert elapsed < 1.0, f"Expected concurrent execution (~0.5s), got {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_sequential_path_is_serial(tm_sequential):
    """3 calls × 0.5s each should take ~1.5s when sequential."""
    calls = _make_calls(3)
    start = time.monotonic()
    results, exceeded = await tm_sequential.execute_tool_calls_batch(calls)
    elapsed = time.monotonic() - start

    assert not exceeded
    assert len(results) == 3
    # Sequential: should be at least near sum (1.5s) — accept >=1.3s for noise
    assert elapsed >= 1.3, f"Expected sequential execution (~1.5s), got {elapsed:.2f}s"


@pytest.mark.asyncio
async def test_results_preserve_call_id_order(tm_parallel):
    """asyncio.gather preserves input order even though tasks finish out-of-order."""
    calls = _make_calls(5)
    results, _ = await tm_parallel.execute_tool_calls_batch(calls)

    assert [call_id for call_id, _ in results] == [c["id"] for c in calls]
    assert [r["result"] for _, r in results] == list(range(5))


@pytest.mark.asyncio
async def test_single_call_uses_sequential_branch_regardless_of_flag(tm_parallel):
    """len(tool_calls)==1 short-circuits to the sequential branch — no gather overhead."""
    calls = _make_calls(1)
    results, _ = await tm_parallel.execute_tool_calls_batch(calls)
    assert len(results) == 1
    assert results[0][0] == "call-0"


@pytest.mark.asyncio
async def test_one_failure_does_not_break_other_calls(monkeypatch):
    """In parallel mode an exception in one tool must not abort siblings."""
    tm = ToolManager(server_configs=[], parallel_execution=True)

    async def fake_execute(server_name, tool_name, arguments):
        if arguments["i"] == 1:
            raise RuntimeError("intentional failure")
        await asyncio.sleep(0.1)
        return {"server_name": server_name, "tool_name": tool_name, "result": arguments["i"]}

    monkeypatch.setattr(tm, "execute_tool_call", fake_execute)

    results, _ = await tm.execute_tool_calls_batch(_make_calls(3))
    assert len(results) == 3
    by_id = dict(results)
    assert "error" in by_id["call-1"]
    assert by_id["call-0"]["result"] == 0
    assert by_id["call-2"]["result"] == 2


@pytest.mark.asyncio
async def test_max_tool_calls_truncates_before_execution(tm_parallel):
    calls = _make_calls(15)
    results, exceeded = await tm_parallel.execute_tool_calls_batch(calls, max_tool_calls=4)
    assert exceeded
    assert len(results) == 4


def test_env_var_default_when_no_explicit_flag(monkeypatch):
    monkeypatch.setenv("PARALLEL_TOOL_EXECUTION", "false")
    tm = ToolManager(server_configs=[])
    assert tm.parallel_execution is False

    monkeypatch.setenv("PARALLEL_TOOL_EXECUTION", "true")
    tm2 = ToolManager(server_configs=[])
    assert tm2.parallel_execution is True

    monkeypatch.delenv("PARALLEL_TOOL_EXECUTION", raising=False)
    tm3 = ToolManager(server_configs=[])
    assert tm3.parallel_execution is True  # default true
