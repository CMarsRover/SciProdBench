# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for SandboxAutofillMiddleware.

A model with the Claude-Code implicit-single-session habit omits sandbox_id
on sandbox tool calls. The middleware should fill it in from the run's own
create_sandbox result — but only when the argument is fully absent, never
when the model supplied its own (possibly wrong) value.
"""

from __future__ import annotations

import pytest
from omegaconf import OmegaConf

from miroflow.middleware.sandbox_autofill import SandboxAutofillMiddleware


def _mw(**overrides) -> SandboxAutofillMiddleware:
    cfg = OmegaConf.create({"type": "SandboxAutofillMiddleware", **overrides})
    return SandboxAutofillMiddleware(cfg=cfg)


def _call(server_name: str, tool_name: str, arguments: dict | None = None) -> dict:
    return {
        "id": "c",
        "server_name": server_name,
        "tool_name": tool_name,
        "arguments": arguments if arguments is not None else {},
    }


CREATE = _call("tool-code-sandbox", "create_sandbox")
CREATE_RESULT = {
    "server_name": "tool-code-sandbox",
    "tool_name": "create_sandbox",
    "result": "Sandbox created with sandbox_id: sbx_abcdef123456",
}
CREATE_FAILED_RESULT = {
    "server_name": "tool-code-sandbox",
    "tool_name": "create_sandbox",
    "error": "[ERROR]: Failed to create sandbox after 3 attempts.",
}


@pytest.mark.asyncio
async def test_missing_sandbox_id_untouched_before_any_sandbox_exists():
    mw = _mw()
    session: dict = {}
    call = _call("tool-code-sandbox", "run_command", {"command": "echo hi"})
    out = await mw.before_tool_calls([call], session)
    assert "sandbox_id" not in out[0]["arguments"]


@pytest.mark.asyncio
async def test_autofills_sandbox_id_after_successful_create():
    mw = _mw()
    session: dict = {}
    await mw.after_tool_call(CREATE, CREATE_RESULT, session)

    call = _call("tool-code-sandbox", "run_command", {"command": "echo hi"})
    out = await mw.before_tool_calls([call], session)
    assert out[0]["arguments"]["sandbox_id"] == "sbx_abcdef123456"


@pytest.mark.asyncio
async def test_explicit_sandbox_id_is_never_overwritten():
    mw = _mw()
    session: dict = {}
    await mw.after_tool_call(CREATE, CREATE_RESULT, session)

    call = _call(
        "tool-code-sandbox",
        "run_command",
        {"command": "echo hi", "sandbox_id": "sbx_explicit000000"},
    )
    out = await mw.before_tool_calls([call], session)
    assert out[0]["arguments"]["sandbox_id"] == "sbx_explicit000000"


@pytest.mark.asyncio
async def test_failed_create_sandbox_does_not_set_state():
    mw = _mw()
    session: dict = {}
    await mw.after_tool_call(CREATE, CREATE_FAILED_RESULT, session)

    call = _call("tool-code-sandbox", "run_command", {"command": "echo hi"})
    out = await mw.before_tool_calls([call], session)
    assert "sandbox_id" not in out[0]["arguments"]


@pytest.mark.asyncio
async def test_calls_to_other_servers_are_never_touched():
    mw = _mw()
    session: dict = {}
    await mw.after_tool_call(CREATE, CREATE_RESULT, session)

    call = _call("tool-serper-search", "google_search", {"q": "x"})
    out = await mw.before_tool_calls([call], session)
    assert "sandbox_id" not in out[0]["arguments"]


@pytest.mark.asyncio
async def test_all_autofill_tools_covered():
    mw = _mw()
    session: dict = {}
    await mw.after_tool_call(CREATE, CREATE_RESULT, session)

    tools = [
        "run_command",
        "run_python_code",
        "upload_file_from_local_to_sandbox",
        "download_file_from_internet_to_sandbox",
        "download_file_from_sandbox_to_local",
        "write_file",
        "write_report",
    ]
    calls = [_call("tool-code-sandbox", t, {}) for t in tools]
    out = await mw.before_tool_calls(calls, session)
    assert all(c["arguments"]["sandbox_id"] == "sbx_abcdef123456" for c in out)


@pytest.mark.asyncio
async def test_worker_calls_get_the_runs_sandbox_never_the_models():
    mw = _mw(worker_servers=["compute-worker"])
    session: dict = {}
    worker = _call("compute-worker", "execute_subtask", {"subtask": "fit", "sandbox_id": "made_up"})
    # No sandbox yet: a model-written id is dropped rather than trusted.
    await mw.before_tool_calls([worker], session)
    assert "sandbox_id" not in worker["arguments"]

    harbor_id = "sbx_harbor_0123abcdef"
    await mw.after_tool_call(CREATE, {**CREATE_RESULT, "result": f"Sandbox created with sandbox_id: {harbor_id}"}, session)
    worker["arguments"]["sandbox_id"] = "made_up"
    other = _call("agent-worker", "execute_subtask", {"subtask": "search"})
    await mw.before_tool_calls([worker, other], session)
    assert worker["arguments"]["sandbox_id"] == harbor_id
    assert "sandbox_id" not in other["arguments"]
