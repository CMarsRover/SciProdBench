from __future__ import annotations

from types import SimpleNamespace

import pytest

from eulerflow.reliability import ErrorKind, RetryPolicy, StepExecutionError
from eulerflow.tool.manager import ToolManager


def _manager(*, enabled: bool) -> ToolManager:
    return ToolManager(
        server_configs=[{"name": "search", "params": object()}],
        reliability_enabled=enabled,
        reliability_policy=RetryPolicy(
            max_attempts=3,
            base_delay_s=0,
            max_delay_s=0,
        ),
    )


def _tools_response() -> SimpleNamespace:
    tool = SimpleNamespace(
        name="google_search",
        description="Search the web",
        inputSchema={"type": "object"},
    )
    return SimpleNamespace(tools=[tool])


@pytest.mark.asyncio
async def test_legacy_discovery_keeps_existing_empty_definition_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=False)

    async def fail_discovery(*_args):
        raise TimeoutError()

    monkeypatch.setattr(manager, "_list_tools_for_server", fail_discovery)

    definitions = await manager.get_all_tool_definitions()

    assert definitions == [{"name": "search", "tools": []}]


@pytest.mark.asyncio
async def test_reliable_discovery_retries_transient_failure_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=True)
    calls = 0

    async def discover(*_args):
        nonlocal calls
        calls += 1
        if calls < 3:
            raise TimeoutError()
        return _tools_response()

    monkeypatch.setattr(manager, "_list_tools_for_server", discover)

    definitions = await manager.get_all_tool_definitions()

    assert calls == 3
    assert definitions[0]["tools"][0]["name"] == "google_search"


@pytest.mark.asyncio
async def test_reliable_discovery_exhaustion_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=True)

    async def fail_discovery(*_args):
        raise TimeoutError()

    monkeypatch.setattr(manager, "_list_tools_for_server", fail_discovery)

    with pytest.raises(StepExecutionError) as captured:
        await manager.get_all_tool_definitions()

    assert captured.value.attempts == 3
    assert captured.value.classification.kind is ErrorKind.TRANSIENT


@pytest.mark.asyncio
async def test_legacy_tool_batch_keeps_error_result_compatibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=False)

    async def tool_error(*_args, **_kwargs):
        return {
            "server_name": "search",
            "tool_name": "google_search",
            "error": "timeout",
        }

    monkeypatch.setattr(manager, "execute_tool_call", tool_error)
    calls = (
        {
            "id": "c1",
            "server_name": "search",
            "tool_name": "google_search",
            "arguments": {},
        },
    )

    results, exceeded = await manager.execute_tool_calls_batch(calls)

    assert exceeded is False
    assert results[0][1]["error"] == "timeout"


@pytest.mark.asyncio
async def test_reliable_tool_call_retries_error_result_then_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=True)
    attempts = 0

    async def flaky_tool(*_args, **_kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return {
                "server_name": "search",
                "tool_name": "google_search",
                "error": "TimeoutError: MCP request timed out",
            }
        return {
            "server_name": "search",
            "tool_name": "google_search",
            "result": "ok",
        }

    monkeypatch.setattr(manager, "execute_tool_call", flaky_tool)
    calls = (
        {
            "id": "c1",
            "server_name": "search",
            "tool_name": "google_search",
            "arguments": {},
        },
    )

    results, _ = await manager.execute_tool_calls_batch(calls)

    assert attempts == 3
    assert results[0][1]["result"] == "ok"


@pytest.mark.asyncio
async def test_reliable_required_batch_fails_on_permanent_tool_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = _manager(enabled=True)
    attempts = 0

    async def quota_error(*_args, **_kwargs):
        nonlocal attempts
        attempts += 1
        return {
            "server_name": "search",
            "tool_name": "google_search",
            "error": "insufficient balance",
        }

    monkeypatch.setattr(manager, "execute_tool_call", quota_error)
    calls = (
        {
            "id": "c1",
            "server_name": "search",
            "tool_name": "google_search",
            "arguments": {},
        },
    )

    with pytest.raises(StepExecutionError) as captured:
        await manager.execute_tool_calls_batch(calls)

    assert attempts == 1
    assert captured.value.classification.kind is ErrorKind.QUOTA_EXHAUSTED
