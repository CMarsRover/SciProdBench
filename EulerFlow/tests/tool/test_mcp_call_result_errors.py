from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from eulerflow.tool import manager as manager_module
from eulerflow.tool.manager import ToolManager


SERVER_NAME = "test-mcp-server"
TOOL_NAME = "test-tool"


def _manager() -> ToolManager:
    return ToolManager(
        server_configs=[{"name": SERVER_NAME, "params": object()}],
        parallel_execution=False,
    )


def _result(*, is_error: bool, text: str | None = None):
    content = [] if text is None else [SimpleNamespace(text=text)]
    return SimpleNamespace(isError=is_error, content=content)


def _logged_messages(logger: MagicMock) -> list[str]:
    calls = logger.info.call_args_list + logger.error.call_args_list
    return [str(call.args[0]) for call in calls if call.args]


@pytest.mark.asyncio
async def test_mcp_is_error_returns_error_without_success_log(
    monkeypatch,
) -> None:
    manager = _manager()
    logger = MagicMock()

    async def fake_invoke(*_args, **_kwargs):
        return _result(is_error=True, text="backend rejected the request")

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)
    monkeypatch.setattr(manager_module, "logger", logger)

    response = await manager.execute_tool_call(
        SERVER_NAME,
        TOOL_NAME,
        {"query": "synthetic query"},
    )

    assert "error" in response
    assert "result" not in response
    assert "backend rejected the request" in response["error"]
    messages = _logged_messages(logger)
    assert all("called successfully" not in message for message in messages)


@pytest.mark.asyncio
async def test_mcp_non_error_preserves_success_result_and_log(monkeypatch) -> None:
    manager = _manager()
    logger = MagicMock()

    async def fake_invoke(*_args, **_kwargs):
        return _result(is_error=False, text="successful payload")

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)
    monkeypatch.setattr(manager_module, "logger", logger)

    response = await manager.execute_tool_call(SERVER_NAME, TOOL_NAME, {})

    assert response == {
        "server_name": SERVER_NAME,
        "tool_name": TOOL_NAME,
        "result": "successful payload",
    }
    assert any("called successfully" in message for message in _logged_messages(logger))


@pytest.mark.asyncio
async def test_mcp_error_without_content_returns_generic_error(monkeypatch) -> None:
    manager = _manager()

    async def fake_invoke(*_args, **_kwargs):
        return _result(is_error=True)

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)

    response = await manager.execute_tool_call(SERVER_NAME, TOOL_NAME, {})

    assert response == {
        "server_name": SERVER_NAME,
        "tool_name": TOOL_NAME,
        "error": "MCP tool reported an error without details",
    }


@pytest.mark.asyncio
async def test_mcp_empty_non_error_remains_a_success(monkeypatch) -> None:
    manager = _manager()

    async def fake_invoke(*_args, **_kwargs):
        return _result(is_error=False)

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)

    response = await manager.execute_tool_call(SERVER_NAME, TOOL_NAME, {})

    assert "result" in response
    assert "error" not in response
    assert "returned no content" in response["result"]


@pytest.mark.asyncio
async def test_mcp_timeout_remains_an_error(monkeypatch) -> None:
    manager = _manager()

    async def fake_invoke(*_args, **_kwargs):
        raise asyncio.TimeoutError

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)

    response = await manager.execute_tool_call(SERVER_NAME, TOOL_NAME, {})

    assert "error" in response
    assert "timed out" in response["error"]
    assert "result" not in response


@pytest.mark.asyncio
async def test_mcp_exception_remains_an_error(monkeypatch) -> None:
    manager = _manager()

    async def fake_invoke(*_args, **_kwargs):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(manager, "_invoke_tool", fake_invoke)

    response = await manager.execute_tool_call(SERVER_NAME, TOOL_NAME, {})

    assert "error" in response
    assert "synthetic failure" in response["error"]
    assert "result" not in response
