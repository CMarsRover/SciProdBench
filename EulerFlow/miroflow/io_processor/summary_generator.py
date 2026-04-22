# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Summary generator - generates summaries from conversation history
"""

import json
import os

from miroflow.io_processor.base import BaseIOProcessor
from miroflow.agents.context import AgentContext
from miroflow.registry import register, ComponentType
from miroflow.llm.base import ContextLimitError


def _cancel_unfinished_plan_items(plan_file: str) -> None:
    """Cancel all pending/in_progress items in the plan file."""
    if not plan_file or not os.path.exists(plan_file):
        return
    try:
        with open(plan_file, encoding="utf-8") as f:
            data = json.load(f)
        changed = False
        for item in data.get("items", []):
            if item.get("status") in ("pending", "in_progress") and item.get("parent_id"):
                item["status"] = "cancelled"
                changed = True
        if changed:
            with open(plan_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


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
        try:
            llm_response = await self.llm_client.create_message(
                message_history=message_history
                + [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
            )
        except ContextLimitError:
            return AgentContext(
                summary_prompt=prompt,
                summary="Task interrupted due to context limit.",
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
        _cancel_unfinished_plan_items(ctx.get("plan_file", ""))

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
