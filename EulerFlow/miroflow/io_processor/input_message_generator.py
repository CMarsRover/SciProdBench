# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Input message generator - generates initial user messages and system prompts
"""

import os
import datetime
from typing import Any

from miroflow.io_processor.base import BaseIOProcessor
from miroflow.agents.context import AgentContext
from miroflow.llm.tool_protocol import ToolProtocol, load_tool_protocol, render_tool_instructions
from miroflow.registry import register, ComponentType
from miroflow.utils.io_utils import get_file_type


def _normalize_file_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


# Review-protocol switches for the coordinator prompt (ablation of review/revision).
# Rendered as flat ``review_*`` template variables; all default to on.
_REVIEW_FLAGS = ("enabled", "coverage", "validity", "consistency", "revision")


def _review_context(cfg: Any) -> dict[str, Any]:
    review_cfg = cfg.get("review", None) or {}
    ctx: dict[str, Any] = {
        f"review_{flag}": bool(review_cfg.get(flag, True)) for flag in _REVIEW_FLAGS
    }
    # Worker calls reserved for revising failed submissions, on top of max_worker_calls.
    # Only meaningful when review and revision are both on.
    reserve = int(review_cfg.get("revision_calls", 0) or 0)
    ctx["review_revision_calls"] = reserve if ctx["review_enabled"] and ctx["review_revision"] else 0
    return ctx


@register(ComponentType.IO_PROCESSOR, "InputMessageGenerator")
class InputMessageGenerator(BaseIOProcessor):
    """Input message generator"""

    USE_PROPAGATE_MODULE_CONFIGS = ("prompt",)

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        task_file_name = ctx.get("task_file_name")
        task_file_names = _normalize_file_paths(task_file_name)
        if len(task_file_names) == 1:
            task_file_type = get_file_type(task_file_names[0])
            file_input = dict(
                file_type=task_file_type,
                file_name=task_file_names[0],
                absolute_file_path=os.path.abspath(task_file_names[0]),
            )
        elif len(task_file_names) > 1:
            file_types = sorted({get_file_type(path) for path in task_file_names})
            file_input = dict(
                file_type=f"{len(task_file_names)} input files"
                + (f" ({', '.join(file_types)})" if file_types else ""),
                file_name=", ".join(os.path.basename(path) for path in task_file_names),
                absolute_file_path="\n".join(
                    f"- {os.path.abspath(path)}" for path in task_file_names
                ),
            )
        else:
            file_input = None

        initial_user_message = self.prompt_manager.render_prompt(
            prompt_name="initial_user_text",
            context=dict(
                task_description=ctx.get("task_description"),
                file_input=file_input,
                task_hint=ctx.get("task_hint", None),
                worker_continuation=bool(ctx.get("worker_continuation", False)),
                max_worker_calls=self.cfg.get("max_worker_calls", 4),
                **_review_context(self.cfg),
            ),
        )

        native_tool_calls = bool(ctx.get("native_tool_calls", False))
        template = ctx.get("tool_use_instructions_template")
        protocol = (
            ToolProtocol("llm", native_tool_calls, template)
            if template is not None
            else load_tool_protocol("native" if native_tool_calls else "text")
        )
        system_prompt = self.prompt_manager.render_prompt(
            prompt_name="system_prompt",
            context=dict(
                formatted_date=datetime.datetime.now().strftime("%Y-%m-%d"),
                mcp_server_definitions=ctx.get("mcp_server_definitions", None),
                native_tool_calls=native_tool_calls,
                # How to call tools, as the LLM's tool protocol words it (config/tool_protocol/).
                tool_use_instructions=render_tool_instructions(
                    protocol, ctx.get("mcp_server_definitions", None)
                ),
                worker_continuation=bool(ctx.get("worker_continuation", False)),
                max_worker_calls=self.cfg.get("max_worker_calls", 4),
                **_review_context(self.cfg),
            ),
        )

        # Only the prompt's own wording counts: a tool's description may well mention
        # the text format (write_file explains how to pass a file body in it).
        own_text = system_prompt.replace(str(ctx.get("mcp_server_definitions", None)), "")
        if native_tool_calls and "<use_mcp_tool>" in own_text:
            raise ValueError(
                "The system prompt teaches the <use_mcp_tool> text format but the LLM's tool protocol is "
                "`native`. Replace the prompt's hard-coded tool section with {{ tool_use_instructions }}."
            )

        return {
            "system_prompt": system_prompt,
            "initial_user_message": initial_user_message,
        }
