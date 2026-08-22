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
from miroflow.utils.parsing_utils import looks_like_mcp_tool_call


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
                if len(last_text) >= 500 and not looks_like_mcp_tool_call(last_text):
                    return AgentContext(summary_prompt=prompt, summary=last_text)
                break

        try:
            summary_timeout = int(
                os.environ.get(
                    "SUMMARY_REQUEST_TIMEOUT",
                    os.environ.get("LLM_CALL_TIMEOUT", "180"),
                )
            )
            summary_text = await _summarize_with_leak_guard(
                self.llm_client, message_history, prompt, timeout=summary_timeout
            )
        except ContextLimitError:
            return AgentContext(
                summary_prompt=prompt,
                summary="Task interrupted due to context limit.",
            )
        except (asyncio.TimeoutError, TimeoutError):
            fallback = _last_clean_assistant_text(message_history)
            if fallback:
                return AgentContext(summary_prompt=prompt, summary=fallback)
            return AgentContext(
                summary_prompt=prompt,
                summary="Task interrupted due to summary timeout.",
            )

        # Return both summary_prompt and summary in agent state
        return AgentContext(summary_prompt=prompt, summary=summary_text)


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


def _last_clean_assistant_text(message_history: list) -> str:
    """Most recent non-empty assistant prose that is not a leaked tool call."""
    for message in reversed(message_history):
        if message.get("role") != "assistant":
            continue
        text = _extract_text_from_message(message).strip()
        if text and not looks_like_mcp_tool_call(text):
            return text
    return ""


_LEAK_RETRY_NUDGE = (
    "Your previous response used tool-call syntax (<use_mcp_tool> or similar "
    "XML tags) instead of plain prose. Do not call any tool here — write your "
    "summary as plain text only, with no XML/tool-call tags of any kind."
)


async def _summarize_with_leak_guard(
    llm_client,
    message_history: list,
    prompt: str,
    *,
    timeout: float | None = None,
    guard_enabled: bool = True,
    retry_on_leak: bool = True,
) -> str:
    """Ask the LLM for a forced summary; retry once if it leaks tool-call syntax
    instead of prose, then fall back to the last clean assistant message.

    This call sits outside the normal middleware pipeline (no RollbackMiddleware,
    no self-healing tool-call parser), so this guard is the only thing preventing
    a malformed tool-call attempt from becoming the final report verbatim.
    """

    async def _call(history: list):
        coro = llm_client.create_message(message_history=history)
        return await (asyncio.wait_for(coro, timeout=timeout) if timeout else coro)

    request = message_history + [
        {"role": "user", "content": [{"type": "text", "text": prompt}]}
    ]
    response = await _call(request)
    if not guard_enabled or not looks_like_mcp_tool_call(response.response_text):
        return response.response_text

    if not retry_on_leak:
        fallback = _last_clean_assistant_text(message_history)
        return fallback or (
            "[framework] Model repeatedly emitted tool-call syntax instead of a "
            "plain-text summary; see trace for the raw research findings."
        )

    retry_request = request + [
        {"role": "assistant", "content": [{"type": "text", "text": response.response_text}]},
        {"role": "user", "content": [{"type": "text", "text": _LEAK_RETRY_NUDGE}]},
    ]
    retry_response = await _call(retry_request)
    if not looks_like_mcp_tool_call(retry_response.response_text):
        return retry_response.response_text

    fallback = _last_clean_assistant_text(message_history)
    return fallback or (
        "[framework] Model repeatedly emitted tool-call syntax instead of a "
        "plain-text summary; see trace for the raw research findings."
    )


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
        reached_limit = ctx.get("reached_limit", False)
        leak_guard_enabled = bool(self.cfg.get("leak_guard_enabled", True))

        if not reached_limit:
            last_text = ""
            for message in reversed(message_history):
                if message.get("role") == "assistant":
                    last_text = _extract_text_from_message(message).strip()
                    break
            if not leak_guard_enabled or (
                last_text and not looks_like_mcp_tool_call(last_text)
            ):
                return AgentContext(summary=last_text)
            # Last turn was a disguised/malformed tool call, not real prose (or
            # there was no assistant message at all) — fall through and force a
            # clean summary instead of returning raw XML to the orchestrator.

        # reached_limit (or a leaked "normal" completion, see above): clean up
        # plan, then generate a forced summary
        cancel_child_items_in_file(ctx.get("plan_file", ""))

        prompt = self.prompt_manager.render_prompt(
            "summarize_prompt",
            context=dict(
                task_description=ctx.get("task_description"),
                task_failed=reached_limit,
            ),
        )
        try:
            summary_text = await _summarize_with_leak_guard(
                self.llm_client,
                message_history,
                prompt,
                guard_enabled=leak_guard_enabled,
                retry_on_leak=reached_limit,
            )
        except ContextLimitError:
            return AgentContext(summary="Task interrupted due to context limit.")

        return AgentContext(summary=summary_text)
