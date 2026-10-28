# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""
Input message generator - generates initial user messages and system prompts
"""

import os
import datetime
from typing import Any

from eulerflow.io_processor.base import BaseIOProcessor
from eulerflow.agents.context import AgentContext
from eulerflow.registry import register, ComponentType
from eulerflow.utils.io_utils import get_file_type


def _normalize_file_paths(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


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
                max_worker_calls=self.cfg.get("max_worker_calls", 4),
            ),
        )

        system_prompt = self.prompt_manager.render_prompt(
            prompt_name="system_prompt",
            context=dict(
                formatted_date=datetime.datetime.now().strftime("%Y-%m-%d"),
                mcp_server_definitions=ctx.get("mcp_server_definitions", None),
                max_worker_calls=self.cfg.get("max_worker_calls", 4),
                tool_protocol_instructions=ctx.get("tool_protocol_instructions", None),
            ),
        )

        return {
            "system_prompt": system_prompt,
            "initial_user_message": initial_user_message,
        }
