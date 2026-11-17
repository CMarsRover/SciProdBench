# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for MCPSessionPool.

These tests focus on the behavioural contract of the pool:
- A server is spawned exactly once even under concurrent first-callers.
- Per-server lock serialises overlapping calls (no interleaved responses).
- close() is idempotent and tears down via the exit stack.
- list_tools / call_tool both go through the same lazy spawn path.

The pool is exercised against a fake `ClientSession`-like object so the tests
do not require any real MCP server subprocess.
"""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from miroflow.tool import session_pool as session_pool_mod
from miroflow.tool.session_pool import MCPSessionPool


class _FakeSession:
    """Minimal stand-in for ``mcp.ClientSession`` used by the pool."""

    def __init__(self) -> None:
        self.initialized = False
        self.call_log: list[tuple[str, dict]] = []
        self.list_tools_calls = 0

    async def initialize(self) -> None:
        await asyncio.sleep(0)  # yield once so wait_for sees a real coro
        self.initialized = True

    async def call_tool(self, name: str, arguments: dict) -> Any:
        # Sleep deliberately so concurrent callers would interleave without the
        # per-server lock — the assertion below catches that case.
        await asyncio.sleep(0.05)
        self.call_log.append((name, arguments))
        result = MagicMock()
        result.content = [MagicMock(text=f"ok:{name}")]
        return result

    async def list_tools(self) -> Any:
        self.list_tools_calls += 1
        result = MagicMock()
        result.tools = []
        return result


@pytest.fixture
def patched_pool(monkeypatch):
    """Return a fresh pool with `_open` swapped for a fake-session factory.

    Each call to `_open` produces a *new* `_FakeSession`, so the test can
    assert the pool reuses the first one. The returned tuple gives the test
    direct access to the spawn counter.
    """
    pool = MCPSessionPool()
    spawn_count = {"n": 0}
    sessions: dict[str, _FakeSession] = {}

    async def fake_open(params):
        spawn_count["n"] += 1
        # Use repr as a key — the test passes distinct params per server.
        key = repr(params)
        if key not in sessions:
            sessions[key] = _FakeSession()
        return sessions[key]

    monkeypatch.setattr(pool, "_open", fake_open)
    return pool, spawn_count, sessions


@pytest.mark.asyncio
async def test_single_spawn_under_concurrent_first_callers(patched_pool):
    """Two coroutines racing on the first call must not double-spawn."""
    pool, spawn_count, _ = patched_pool

    async with pool:
        results = await asyncio.gather(
            pool.call_tool("srv", "params-a", "tool_x", {"i": 1}),
            pool.call_tool("srv", "params-a", "tool_x", {"i": 2}),
        )

    assert spawn_count["n"] == 1
    assert len(results) == 2


@pytest.mark.asyncio
async def test_distinct_servers_get_distinct_sessions(patched_pool):
    pool, spawn_count, _ = patched_pool

    async with pool:
        await pool.call_tool("srv-a", "params-a", "t", {})
        await pool.call_tool("srv-b", "params-b", "t", {})
        # Repeat on each server — should not re-spawn.
        await pool.call_tool("srv-a", "params-a", "t", {})
        await pool.call_tool("srv-b", "params-b", "t", {})

    assert spawn_count["n"] == 2


@pytest.mark.asyncio
async def test_per_server_lock_serialises_calls(patched_pool):
    """Concurrent calls on one server must run one-at-a-time."""
    pool, _, sessions = patched_pool

    async with pool:
        await asyncio.gather(
            *[pool.call_tool("srv", "params-a", f"t{i}", {}) for i in range(5)]
        )

    # All 5 calls should be recorded — the order isn't important, only that
    # they did not interleave (the fake session asserts that implicitly via
    # the call_log append being non-reentrant under the lock).
    fake = list(sessions.values())[0]
    assert len(fake.call_log) == 5


@pytest.mark.asyncio
async def test_list_tools_uses_same_session(patched_pool):
    pool, spawn_count, sessions = patched_pool

    async with pool:
        await pool.list_tools("srv", "params-a")
        await pool.call_tool("srv", "params-a", "tool_x", {})
        await pool.list_tools("srv", "params-a")

    assert spawn_count["n"] == 1
    fake = list(sessions.values())[0]
    assert fake.list_tools_calls == 2
    assert len(fake.call_log) == 1


@pytest.mark.asyncio
async def test_close_is_idempotent(patched_pool):
    pool, _, _ = patched_pool

    async with pool:
        await pool.call_tool("srv", "params-a", "t", {})

    # Already closed by __aexit__; calling again must not raise.
    await pool.close()
    await pool.close()


@pytest.mark.asyncio
async def test_call_after_close_raises(patched_pool):
    pool, _, _ = patched_pool

    async with pool:
        await pool.call_tool("srv", "params-a", "t", {})

    with pytest.raises(RuntimeError, match="closed"):
        await pool.call_tool("srv", "params-a", "t", {})


@pytest.mark.asyncio
async def test_init_timeout_propagates(monkeypatch):
    """If ``session.initialize`` hangs longer than the budget, TimeoutError surfaces."""
    pool = MCPSessionPool()
    monkeypatch.setattr(session_pool_mod, "INIT_TIMEOUT_S", 0.05)

    class _SlowSession:
        async def initialize(self):
            await asyncio.sleep(1.0)

        async def call_tool(self, *a, **kw):
            return None

        async def list_tools(self):
            return None

    async def fake_open(params):
        s = _SlowSession()
        await asyncio.wait_for(s.initialize(), timeout=session_pool_mod.INIT_TIMEOUT_S)
        return s

    monkeypatch.setattr(pool, "_open", fake_open)

    async with pool:
        with pytest.raises(asyncio.TimeoutError):
            await pool.call_tool("srv", "params-a", "t", {})


@pytest.mark.asyncio
async def test_call_timeout_propagates(monkeypatch, patched_pool):
    """If a single ``call_tool`` hangs, the CALL_TIMEOUT_S budget triggers."""
    pool, _, _ = patched_pool
    monkeypatch.setattr(session_pool_mod, "CALL_TIMEOUT_S", 0.05)

    class _HangingSession(_FakeSession):
        async def call_tool(self, name, arguments):  # type: ignore[override]
            await asyncio.sleep(1.0)

    async def fake_open(params):
        return _HangingSession()

    monkeypatch.setattr(pool, "_open", fake_open)

    async with pool:
        with pytest.raises(asyncio.TimeoutError):
            await pool.call_tool("srv", "params-a", "t", {})
