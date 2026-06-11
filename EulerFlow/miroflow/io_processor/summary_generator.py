# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Summary generator - generates summaries from conversation history
"""

import asyncio
import os

from miroflow.io_processor.base import BaseIOProcessor
from miroflow.agents.context import AgentContext
from miroflow.registry import register, ComponentType
from miroflow.llm.base import ContextLimitError
from miroflow.plan.schema import cancel_child_items_in_file


@register(ComponentType.IO_PROCESSOR, "SummaryGenerator")
class SummaryGenerator(BaseIOProcessor):
    """Summary generator"""

    USE_PROPAGATE_MODULE_CONFIGS = ("llm", "prompt")

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        prompt = self.prompt_manager.render_prompt(
            "summarize_prompt",
            context=dict(
                task_description=ctx.get("task_description"),
                task_failed=ctx.get("task_failed", False),
            ),
        )

        # Skip blind guessing: when agent hit max turns/context limit and
        # this is NOT the final retry, skip answer generation to avoid wasting
        # the retry on a low-confidence guess. Let ExceedMaxTurnSummaryGenerator
        # produce a failure experience summary for the next retry instead.
        reached_limit = ctx.get("reached_limit", False)
        is_final_retry = ctx.get("is_final_retry", False)
        if reached_limit and not is_final_retry:
            return AgentContext(
                summary_prompt=prompt,
                summary="Task incomplete - skipping answer generation to retry with failure experience.",
            )

        message_history = ctx.get("message_history", [])
        if not reached_limit and not ctx.get("task_failed", False):
            for message in reversed(message_history):
                if message.get("role") != "assistant":
                    continue
                last_text = _extract_text_from_message(message).strip()
                if len(last_text) >= 500 and "<use_mcp_tool>" not in last_text:
                    return AgentContext(summary_prompt=prompt, summary=last_text)
                break

        try:
            summary_timeout = int(
                os.environ.get(
                    "SUMMARY_REQUEST_TIMEOUT",
                    os.environ.get("LLM_CALL_TIMEOUT", "180"),
                )
            )
            llm_response = await asyncio.wait_for(
                self.llm_client.create_message(
                    message_history=message_history
                    + [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
                ),
                timeout=summary_timeout,
            )
        except ContextLimitError:
            return AgentContext(
                summary_prompt=prompt,
                summary="Task interrupted due to context limit.",
            )
        except (asyncio.TimeoutError, TimeoutError):
            for message in reversed(message_history):
                if message.get("role") != "assistant":
                    continue
                last_text = _extract_text_from_message(message).strip()
                if last_text and "<use_mcp_tool>" not in last_text:
                    return AgentContext(summary_prompt=prompt, summary=last_text)
                break
            return AgentContext(
                summary_prompt=prompt,
                summary="Task interrupted due to summary timeout.",
            )

        # Return both summary_prompt and summary in agent state
        return AgentContext(summary_prompt=prompt, summary=llm_response.response_text)


def _extract_text_from_message(message: dict) -> str:
    content = message.get("content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            block.get("text", "")
            for block in content
            if isinstance(block, dict) and block.get("type") == "text"
        )
    return ""


@register(ComponentType.IO_PROCESSOR, "LastMessageExtractor")
class LastMessageExtractor(BaseIOProcessor):
    """Returns the last assistant message directly as summary, without an LLM call."""

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        message_history = ctx.get("message_history", [])
        for message in reversed(message_history):
            if message.get("role") == "assistant":
                return AgentContext(summary=_extract_text_from_message(message))
        return AgentContext(summary="")


@register(ComponentType.IO_PROCESSOR, "WorkerLastMessageExtractor")
class WorkerLastMessageExtractor(BaseIOProcessor):
    """Worker output processor.

    Normal completion: returns last assistant message (the model's natural summary).
    reached_limit: cancels unfinished plan items, then forces an LLM summarize call
    so the orchestrator always receives a structured findings report.
    """

    USE_PROPAGATE_MODULE_CONFIGS = ("llm", "prompt")

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        message_history = ctx.get("message_history", [])

        if not ctx.get("reached_limit", False):
            for message in reversed(message_history):
                if message.get("role") == "assistant":
                    return AgentContext(summary=_extract_text_from_message(message))
            return AgentContext(summary="")

        # reached_limit: clean up plan, then generate a forced summary
        cancel_child_items_in_file(ctx.get("plan_file", ""))

        prompt = self.prompt_manager.render_prompt(
            "summarize_prompt",
            context=dict(
                task_description=ctx.get("task_description"),
                task_failed=True,
            ),
        )
        try:
            llm_response = await self.llm_client.create_message(
                message_history=message_history
                + [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
            )
        except ContextLimitError:
            return AgentContext(summary="Task interrupted due to context limit.")

        return AgentContext(summary=llm_response.response_text)
