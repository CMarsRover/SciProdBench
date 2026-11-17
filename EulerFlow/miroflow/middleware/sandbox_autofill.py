# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
SandboxAutofillMiddleware — before_tool_calls / after_tool_call hooks.

Models SFT'd on Claude-Code-style transcripts (see the qwen36-sft <invoke>
prompt variant) learned tool calling in an environment where the shell
session is implicit — there is exactly one Bash session per conversation, so
no call ever needs to name it. This repo's sandbox MCP server has no such
implicit session: `run_command` / `run_python_code` / the upload/download
tools all require an explicit `sandbox_id` argument, because a single agent
run can in principle touch more than one sandbox.

A model with the implicit-session habit omits `sandbox_id` on these calls.
FastMCP's pydantic-generated schema then rejects the call before the tool
body ever runs ("Field required: sandbox_id"), and — unlike a wrong value,
which is the model's mistake to fix — a *missing* value is exactly the kind
of infra detail the model was never trained to track. This middleware papers
over that gap the same way a real single-session shell would: remember the
`sandbox_id` returned by the run's `create_sandbox` call, and inject it into
any later sandbox-tool call that omits it. An explicit (even if wrong)
`sandbox_id` is never touched — only a fully absent one is filled in.
"""

from __future__ import annotations

import re

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware

# Matches the id format minted in code_sandbox_docker.py's create_sandbox:
# f"sbx_{uuid.uuid4().hex[:12]}"
# and the stable per-container id of code_sandbox_harbor.py ("sbx_harbor_<hex>").
_SANDBOX_ID_RE = re.compile(r"\bsbx_[0-9A-Za-z_]+\b")

_AUTOFILL_TOOLS = frozenset(
    {
        "run_command",
        "run_python_code",
        "write_file",
        "write_report",
        "upload_file_from_local_to_sandbox",
        "download_file_from_internet_to_sandbox",
        "download_file_from_sandbox_to_local",
    }
)


@register_middleware("SandboxAutofillMiddleware")
class SandboxAutofillMiddleware(BaseMiddleware):
    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.sandbox_server: str = str(cfg.get("sandbox_server", "tool-code-sandbox"))
        raw_tools = cfg.get("autofill_tools", None)
        self.autofill_tools: frozenset[str] = (
            frozenset(raw_tools) if raw_tools else _AUTOFILL_TOOLS
        )
        # Sub-agents that work in the sandbox: their execute_subtask call gets the
        # sandbox_id as an argument, so the delegating model never copies it by hand.
        self.worker_servers: frozenset[str] = frozenset(
            cfg.get("worker_servers", None) or []
        )

    def _init_state(self) -> dict:
        return {"sandbox_id": None}

    def _is_create_call(self, call: dict) -> bool:
        return (
            call.get("server_name") == self.sandbox_server
            and call.get("tool_name") == "create_sandbox"
        )

    def _is_autofill_call(self, call: dict) -> bool:
        if call.get("server_name") in self.worker_servers:
            return call.get("tool_name") == "execute_subtask"
        return (
            call.get("server_name") == self.sandbox_server
            and call.get("tool_name") in self.autofill_tools
        )

    async def after_tool_call(self, call: dict, result: dict, session: dict) -> dict:
        if not self._is_create_call(call):
            return result
        state = self._state(session)
        text = result.get("result")
        if isinstance(text, str):
            match = _SANDBOX_ID_RE.search(text)
            if match:
                state["sandbox_id"] = match.group(0)
        return result

    async def before_tool_calls(self, tool_calls: list, session: dict) -> list:
        state = self._state(session)
        sandbox_id = state.get("sandbox_id")
        if not sandbox_id:
            for call in tool_calls:  # no sandbox yet: a worker call cannot carry one
                if call.get("server_name") in self.worker_servers and isinstance(call.get("arguments"), dict):
                    call["arguments"].pop("sandbox_id", None)
            return tool_calls
        for call in tool_calls:
            if not self._is_autofill_call(call):
                continue
            arguments = call.get("arguments")
            if not isinstance(arguments, dict):
                continue
            if call.get("server_name") in self.worker_servers:
                # The delegating model does not own this value: always the run's own.
                arguments["sandbox_id"] = sandbox_id
                continue
            if arguments.get("sandbox_id"):
                continue  # explicit value present (even if wrong) — not ours to fix
            arguments["sandbox_id"] = sandbox_id
        return tool_calls
