# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for MCPSessionPool.

These tests focus on the behavioural contract of the pool:
- A server is spawned exactly once even under concurrent first-callers.
- Per-server concurrency is bounded without serialising independent responses.
- close() is idempotent and tears down via the exit stack.
- list_tools / call_tool both go through the same lazy spawn path.

The pool is exercised against a fake `ClientSession`-like object so the tests
do not require any real MCP server subprocess.
"""

from __future__ import annotations

import asyncio
import ctypes
import os
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from mcp import StdioServerParameters

from miroflow.reliability import classify_exception
from miroflow.tool import manager as manager_mod
from miroflow.tool import session_pool as session_pool_mod
from miroflow.tool.manager import ToolManager
from miroflow.tool.session_pool import MCPSharedSessionClosedError, MCPSessionPool


FAKE_SERVER = Path(__file__).with_name("fake_stdio_mcp_server.py")


def _stdio_params(lifecycle_file: Path, plan_file: Path) -> StdioServerParameters:
    child_env = {
        name: os.environ[name]
        for name in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP")
        if name in os.environ
    }
    child_env.update(
        {
            "FAKE_MCP_LIFECYCLE_FILE": str(lifecycle_file),
            "PLAN_FILE_PATH": str(plan_file),
            "PYTHONUNBUFFERED": "1",
        }
    )
    return StdioServerParameters(
        command=sys.executable,
        args=[str(FAKE_SERVER)],
        env=child_env,
    )


def _events(lifecycle_file: Path, event: str) -> list[str]:
    if not lifecycle_file.exists():
        return []
    return [
        line
        for line in lifecycle_file.read_text(encoding="utf-8").splitlines()
        if line.startswith(f"{event}|")
    ]


def _started_pids(lifecycle_file: Path) -> list[int]:
    return [int(line.split("|", 2)[1]) for line in _events(lifecycle_file, "start")]


def _max_active_calls(lifecycle_file: Path) -> int:
    active_events = [
        line
        for line in lifecycle_file.read_text(encoding="utf-8").splitlines()
        if line.startswith("active:")
    ]
    return max(int(line.split("|", 1)[0].split(":", 1)[1]) for line in active_events)


def _process_is_running(pid: int) -> bool:
    if os.name == "nt":
        process_query_limited_information = 0x1000
        still_active = 259
        handle = ctypes.windll.kernel32.OpenProcess(  # type: ignore[attr-defined]
            process_query_limited_information, False, pid
        )
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(  # type: ignore[attr-defined]
                handle, ctypes.byref(exit_code)
            ):
                return False
            return exit_code.value == still_active
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)  # type: ignore[attr-defined]
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


async def _wait_for_event_count(
    lifecycle_file: Path, event: str, expected: int
) -> None:
    for _ in range(500):
        if len(_events(lifecycle_file, event)) >= expected:
            return
        await asyncio.sleep(0.02)
    assert len(_events(lifecycle_file, event)) >= expected


async def _wait_for_all_processes_to_exit(lifecycle_file: Path) -> None:
    pids = _started_pids(lifecycle_file)
    assert pids
    for _ in range(500):
        if not any(_process_is_running(pid) for pid in pids):
            return
        await asyncio.sleep(0.02)
    assert not any(_process_is_running(pid) for pid in pids)


@pytest.fixture(autouse=True)
def clear_schema_cache() -> None:
    clear = getattr(manager_mod, "clear_tool_schema_cache", None)
    if clear is not None:
        clear()
    yield
    if clear is not None:
        clear()


class _FakeSession:
    """Minimal stand-in for ``mcp.ClientSession`` used by the pool."""

    def __init__(self) -> None:
        self.initialized = False
        self.call_log: list[tuple[str, dict]] = []
        self.list_tools_calls = 0
        self.active_calls = 0
        self.max_active_calls = 0

    async def initialize(self) -> None:
        await asyncio.sleep(0)  # yield once so wait_for sees a real coro
        self.initialized = True

    async def call_tool(self, name: str, arguments: dict) -> Any:
        self.active_calls += 1
        self.max_active_calls = max(self.max_active_calls, self.active_calls)
        try:
            await asyncio.sleep(0.05)
            self.call_log.append((name, arguments))
            result = MagicMock()
            result.content = [MagicMock(text=f"ok:{name}")]
            return result
        finally:
            self.active_calls -= 1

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
async def test_per_server_calls_overlap(patched_pool):
    """One session must route independent request IDs concurrently."""
    pool, _, sessions = patched_pool

    async with pool:
        await asyncio.gather(
            *[pool.call_tool("srv", "params-a", f"t{i}", {}) for i in range(5)]
        )

    fake = list(sessions.values())[0]
    assert len(fake.call_log) == 5
    assert fake.max_active_calls > 1


@pytest.mark.asyncio
async def test_per_server_concurrency_is_bounded(monkeypatch):
    pool = MCPSessionPool(max_concurrency=2)
    fake = _FakeSession()

    async def fake_open(_params):
        return fake

    monkeypatch.setattr(pool, "_open", fake_open)
    async with pool:
        await asyncio.gather(
            *[pool.call_tool("srv", "params", f"t{i}", {}) for i in range(6)]
        )

    assert fake.max_active_calls == 2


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


@pytest.mark.asyncio
async def test_failed_call_gives_sibling_retryable_error_and_restarts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pool = MCPSessionPool()
    sibling_started = asyncio.Event()
    spawn_count = 0

    class _FailingSession(_FakeSession):
        async def call_tool(self, name, arguments):  # type: ignore[override]
            if name == "fail":
                await sibling_started.wait()
                raise RuntimeError("primary request failed")
            if name == "sibling":
                sibling_started.set()
                await asyncio.sleep(60.0)
            return await super().call_tool(name, arguments)

    async def fake_open(_params):
        nonlocal spawn_count
        spawn_count += 1
        return _FailingSession()

    monkeypatch.setattr(pool, "_open", fake_open)
    failed, sibling = await asyncio.wait_for(
        asyncio.gather(
            pool.call_tool("srv", "params", "fail", {}),
            pool.call_tool("srv", "params", "sibling", {}),
            return_exceptions=True,
        ),
        timeout=1.0,
    )

    assert type(failed) is RuntimeError
    assert isinstance(sibling, MCPSharedSessionClosedError)
    assert not isinstance(sibling, asyncio.CancelledError)
    assert classify_exception(sibling).retryable is True
    result = await pool.call_tool("srv", "params", "after-restart", {})
    assert result.content[0].text == "ok:after-restart"
    assert spawn_count == 2
    await pool.close()


@pytest.mark.asyncio
async def test_real_stdio_discovery_and_calls_spawn_once_per_manager(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    params = _stdio_params(lifecycle_file, tmp_path / "task-a-plan.json")
    monkeypatch.setattr(manager_mod, "USE_SESSION_POOL", True)
    manager = ToolManager(
        server_configs=[{"name": "fake", "params": params}],
        parallel_execution=True,
    )

    try:
        definitions = await manager.get_all_tool_definitions()
        started_at = time.monotonic()
        results = await asyncio.gather(
            *[
                manager._invoke_tool(
                    "fake",
                    params,
                    "echo",
                    {"value": f"v{i}", "delay_s": 0.25},
                )
                for i in range(4)
            ]
        )
        elapsed = time.monotonic() - started_at
        assert {result.content[0].text.split("|", 1)[0] for result in results} == {
            "v0",
            "v1",
            "v2",
            "v3",
        }
        assert {tool["name"] for tool in definitions[0]["tools"]} == {
            "echo",
            "hang",
            "terminate_process",
        }
        assert len(_events(lifecycle_file, "start")) == 1
        assert _max_active_calls(lifecycle_file) == 4
        assert elapsed < 0.7
    finally:
        await manager.aclose()
        await manager.aclose()

    await _wait_for_event_count(lifecycle_file, "exit", 1)


def test_schema_cache_key_hashes_runtime_values_but_excludes_task_context(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(manager_mod, "USE_SESSION_POOL", True)

    def cache_key(
        *, plan_file: str, feature_flag: str, token: str, cwd: Path
    ) -> str:
        params = StdioServerParameters(
            command=sys.executable,
            args=[str(FAKE_SERVER)],
            cwd=cwd,
            env={
                "PLAN_FILE_PATH": plan_file,
                "FEATURE_FLAG": feature_flag,
                "SERVICE_TOKEN": token,
            },
        )
        manager = ToolManager(
            server_configs=[{"name": "fake", "params": params}]
        )
        key = manager._schema_cache_key(manager.server_configs[0])
        assert key is not None
        return key

    base = cache_key(
        plan_file="task-a-plan.json",
        feature_flag="enabled",
        token="credential-a",
        cwd=tmp_path,
    )
    task_only_change = cache_key(
        plan_file="task-b-plan.json",
        feature_flag="enabled",
        token="credential-a",
        cwd=tmp_path,
    )
    feature_change = cache_key(
        plan_file="task-a-plan.json",
        feature_flag="disabled",
        token="credential-a",
        cwd=tmp_path,
    )
    credential_change = cache_key(
        plan_file="task-a-plan.json",
        feature_flag="enabled",
        token="credential-b",
        cwd=tmp_path,
    )
    cwd_change = cache_key(
        plan_file="task-a-plan.json",
        feature_flag="enabled",
        token="credential-a",
        cwd=tmp_path / "other-cwd",
    )

    assert task_only_change == base
    assert feature_change != base
    assert credential_change != base
    assert cwd_change != base
    assert "credential-a" not in base
    assert "enabled" not in base


def test_schema_cache_key_hashes_sdk_inherited_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(manager_mod, "USE_SESSION_POOL", True)
    inherited_environment = {"PATH": "runtime-a"}
    monkeypatch.setattr(
        manager_mod,
        "get_default_environment",
        lambda: dict(inherited_environment),
    )
    params = StdioServerParameters(command=sys.executable, args=[str(FAKE_SERVER)])

    manager_a = ToolManager(server_configs=[{"name": "fake", "params": params}])
    key_a = manager_a._schema_cache_key(manager_a.server_configs[0])
    inherited_environment["PATH"] = "runtime-b"
    manager_b = ToolManager(server_configs=[{"name": "fake", "params": params}])
    key_b = manager_b._schema_cache_key(manager_b.server_configs[0])

    assert key_a is not None
    assert key_b is not None
    assert key_b != key_a
    assert "runtime-a" not in key_a
    assert "runtime-b" not in key_b


@pytest.mark.asyncio
async def test_schema_cache_reuses_static_schema_without_sharing_task_session(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    plan_a = tmp_path / "task-a-plan.json"
    plan_b = tmp_path / "task-b-plan.json"
    params_a = _stdio_params(lifecycle_file, plan_a)
    params_b = _stdio_params(lifecycle_file, plan_b)
    monkeypatch.setattr(manager_mod, "USE_SESSION_POOL", True)

    manager_a = ToolManager(server_configs=[{"name": "fake", "params": params_a}])
    definitions_a = await manager_a.get_all_tool_definitions()
    result_a = await manager_a._invoke_tool(
        "fake", params_a, "echo", {"value": "task-a"}
    )
    await manager_a.aclose()
    await _wait_for_event_count(lifecycle_file, "exit", 1)

    manager_b = ToolManager(server_configs=[{"name": "fake", "params": params_b}])
    try:
        definitions_b = await manager_b.get_all_tool_definitions()
        assert len(_events(lifecycle_file, "start")) == 1

        result_b = await manager_b._invoke_tool(
            "fake", params_b, "echo", {"value": "task-b"}
        )
        assert result_a.content[0].text == f"task-a|{plan_a}"
        assert result_b.content[0].text == f"task-b|{plan_b}"
        assert definitions_b == definitions_a
        assert len(_events(lifecycle_file, "start")) == 2
    finally:
        await manager_b.aclose()

    await _wait_for_event_count(lifecycle_file, "exit", 2)


@pytest.mark.asyncio
async def test_timed_out_real_stdio_session_exits_before_restarting(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    params = _stdio_params(lifecycle_file, tmp_path / "plan.json")
    monkeypatch.setattr(session_pool_mod, "CALL_TIMEOUT_S", 0.05)
    pool = MCPSessionPool()

    with pytest.raises(asyncio.TimeoutError):
        await pool.call_tool("fake", params, "hang", {"delay_s": 60.0})
    await _wait_for_all_processes_to_exit(lifecycle_file)

    result = await pool.call_tool("fake", params, "echo", {"value": "restarted"})
    assert result.content[0].text.startswith("restarted|")
    assert len(_events(lifecycle_file, "start")) == 2
    await pool.close()
    await _wait_for_all_processes_to_exit(lifecycle_file)


@pytest.mark.asyncio
async def test_failed_real_stdio_call_closes_sibling_and_restarts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    params = _stdio_params(lifecycle_file, tmp_path / "plan.json")
    monkeypatch.setattr(session_pool_mod, "CALL_TIMEOUT_S", 2.0)
    pool = MCPSessionPool()

    sibling_call = asyncio.create_task(
        pool.call_tool("fake", params, "hang", {"delay_s": 60.0})
    )
    await _wait_for_event_count(lifecycle_file, "hang", 1)
    failed_call = asyncio.create_task(
        pool.call_tool("fake", params, "terminate_process", {"delay_s": 0.05})
    )
    failed, sibling = await asyncio.wait_for(
        asyncio.gather(failed_call, sibling_call, return_exceptions=True),
        timeout=3.0,
    )

    assert isinstance(failed, BaseException)
    assert isinstance(sibling, BaseException)
    assert not isinstance(failed, asyncio.CancelledError)
    assert not isinstance(sibling, asyncio.CancelledError)
    await _wait_for_all_processes_to_exit(lifecycle_file)

    result = await pool.call_tool("fake", params, "echo", {"value": "restarted"})
    assert result.content[0].text.startswith("restarted|")
    assert len(_events(lifecycle_file, "start")) == 2
    await pool.close()
    await _wait_for_all_processes_to_exit(lifecycle_file)


@pytest.mark.asyncio
async def test_cancelled_real_stdio_session_exits_before_pool_close(
    tmp_path: Path,
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    params = _stdio_params(lifecycle_file, tmp_path / "plan.json")
    pool = MCPSessionPool()
    call = asyncio.create_task(
        pool.call_tool("fake", params, "hang", {"delay_s": 60.0})
    )
    await _wait_for_event_count(lifecycle_file, "start", 1)

    call.cancel()
    with pytest.raises(asyncio.CancelledError):
        await call
    await _wait_for_all_processes_to_exit(lifecycle_file)
    await pool.close()


@pytest.mark.asyncio
async def test_legacy_mode_keeps_one_process_per_operation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lifecycle_file = tmp_path / "lifecycle.log"
    params = _stdio_params(lifecycle_file, tmp_path / "legacy-plan.json")
    monkeypatch.setattr(manager_mod, "USE_SESSION_POOL", False)
    manager = ToolManager(server_configs=[{"name": "fake", "params": params}])

    try:
        await manager.get_all_tool_definitions()
        for value in ("one", "two"):
            result = await manager._invoke_tool(
                "fake", params, "echo", {"value": value}
            )
            assert result.content[0].text.startswith(f"{value}|")
    finally:
        await manager.aclose()

    await _wait_for_event_count(lifecycle_file, "exit", 3)
    assert len(_events(lifecycle_file, "start")) == 3
