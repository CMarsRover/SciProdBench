# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Fail-closed validation policy for parsed tool-call arguments."""

from __future__ import annotations

from typing import Any

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import AfterParseResult, BaseMiddleware, ParseAction

MALFORMED_ARGUMENTS_CORRECTION = (
    "Tool call was not executed: <arguments> must contain a valid JSON object "
    'matching the tool schema. Escape embedded double quotes as \\". '
    "Re-emit the complete corrected tool-call batch, including valid sibling calls."
)
UNSUPPORTED_PROTOCOL_CORRECTION = (
    "Tool-call batch was not executed: <invoke> is unsupported. Re-emit the "
    "complete batch using supported native tool calls or <use_mcp_tool>, including "
    "valid sibling calls."
)


@register_middleware("ToolCallValidationMiddleware")
class ToolCallValidationMiddleware(BaseMiddleware):
    """Atomically reject malformed tool-call batches with a bounded retry."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.max_retries = max(0, int(cfg.get("max_retries", 2)))
        self.atomic_batch = bool(cfg.get("atomic_batch", True))
        if not self.atomic_batch:
            raise ValueError(
                "ToolCallValidationMiddleware currently requires atomic_batch=true"
            )

    def _init_state(self) -> dict:
        return {"consecutive_malformed_batches": 0}

    async def after_parse(
        self,
        llm_output: Any,
        valid_calls: list,
        bad_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterParseResult:
        del llm_output, response_text
        state = self._state(session)
        if not bad_calls:
            state["consecutive_malformed_batches"] = 0
            return AfterParseResult()

        metadata = {
            "bad_count": len(bad_calls),
            "suppressed_valid_count": len(valid_calls),
            "retry": state["consecutive_malformed_batches"],
            "max_retries": self.max_retries,
        }
        has_unsupported_protocol = any(
            isinstance(call, dict)
            and call.get("error_code") == "UNSUPPORTED_TOOL_PROTOCOL"
            for call in bad_calls
        )
        retry_reason = (
            "unsupported_tool_protocol_retry"
            if has_unsupported_protocol
            else "malformed_tool_arguments_retry"
        )
        failure_reason = (
            "unsupported_tool_protocol_exhausted"
            if has_unsupported_protocol
            else "malformed_tool_arguments_exhausted"
        )
        correction = (
            UNSUPPORTED_PROTOCOL_CORRECTION
            if has_unsupported_protocol
            else MALFORMED_ARGUMENTS_CORRECTION
        )
        if state["consecutive_malformed_batches"] < self.max_retries:
            state["consecutive_malformed_batches"] += 1
            metadata["retry"] = state["consecutive_malformed_batches"]
            return AfterParseResult(
                action=ParseAction.RETRY,
                retry_reason=retry_reason,
                inject_message=correction,
                metadata=metadata,
            )

        return AfterParseResult(
            action=ParseAction.ABORT,
            failure_reason=failure_reason,
            metadata=metadata,
        )
