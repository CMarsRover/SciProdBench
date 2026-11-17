# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
RollbackMiddleware — after_model hook.

Detects truncated, malformed, or refused LLM responses and signals the
agent runner to retry. Previously this logic was hardcoded in the agent
runner's main loop; as middleware it is independently configurable and
testable.

Detection priority:
  1. Has tool calls → no rollback (normal flow)
  2. finish_reason == "length" → truncated (API-reported, 100% reliable)
  3. MCP tags present but no parsed tool calls → incomplete XML format
  4. Refusal keywords → model refusing to continue
  5. Otherwise → normal completion, no rollback
"""

from __future__ import annotations

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware, AfterModelResult

_DEFAULT_MCP_TAGS = [
    "<use_mcp_tool>",
    "</use_mcp_tool>",
    "<server_name>",
    "</server_name>",
    "<arguments>",
    "</arguments>",
    "<invoke",
    "</invoke>",
    # DeepSeek DSML (ASCII and fullwidth-pipe renderings seen in logs).
    "DSML",
    "<|DSML|",
    "<｜｜DSML｜｜",
    "<｜DSML｜",
    "tool_calls>",
]

_DEFAULT_REFUSAL_KEYWORDS = [
    "time constraint",
    "I'm sorry, but I can't",
    "I'm sorry, I cannot solve",
    "I cannot continue",
    "I'm unable to",
]


@register_middleware("RollbackMiddleware")
class RollbackMiddleware(BaseMiddleware):
    """Detect and retry on truncated / malformed / refused LLM responses."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.max_consecutive: int = int(cfg.get("max_consecutive", 5))
        raw_tags = cfg.get("mcp_tags", None)
        self.mcp_tags: list[str] = list(raw_tags) if raw_tags else _DEFAULT_MCP_TAGS
        raw_keywords = cfg.get("refusal_keywords", None)
        self.refusal_keywords: list[str] = (
            list(raw_keywords) if raw_keywords else _DEFAULT_REFUSAL_KEYWORDS
        )

    def _init_state(self) -> dict:
        return {"consecutive": 0}

    def _detect_reason(
        self, llm_output, tool_calls: list, response_text: str
    ) -> str | None:
        """Return rollback reason string, or None if no rollback needed."""
        if tool_calls:
            return None

        try:
            choices = llm_output.raw_response.choices
            if choices and choices[0].finish_reason == "length":
                return "finish_reason_length"
        except (AttributeError, IndexError):
            pass

        if any(tag in response_text for tag in self.mcp_tags):
            return "mcp_tag_without_tool_calls"

        if any(kw in response_text for kw in self.refusal_keywords):
            return "refusal_detected"

        return None

    async def after_model(
        self,
        llm_output,
        tool_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterModelResult:
        state = self._state(session)
        reason = self._detect_reason(llm_output, tool_calls, response_text)

        if reason is None:
            state["consecutive"] = 0
            return AfterModelResult()

        if state["consecutive"] >= self.max_consecutive:
            state["consecutive"] = 0
            return AfterModelResult()  # exhausted retries, let runner proceed

        state["consecutive"] += 1
        inject = None
        if reason == "mcp_tag_without_tool_calls":
            inject = (
                "Your previous reply looked like a tool call but could not be "
                "parsed. Re-emit tools using either:\n"
                "1) <use_mcp_tool><server_name>...</server_name>"
                "<tool_name>...</tool_name><arguments>{...}</arguments>"
                "</use_mcp_tool>, or\n"
                '2) <invoke name="TOOL"><parameter name="ARG">VALUE'
                "</parameter></invoke>.\n"
                "Do not use opaque DSML wrappers alone; if you use DSML, keep "
                "plain <invoke>/<parameter> tags inside (or the framework "
                "normalized form)."
            )
        return AfterModelResult(
            should_retry=True,
            retry_reason=reason,
            inject_message=inject,
            pop_assistant=bool(inject),
        )
