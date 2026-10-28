# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Fail-closed validation policy for parsed tool-call arguments."""

from __future__ import annotations

from typing import Any

from omegaconf import DictConfig

from eulerflow.middleware import register_middleware
from eulerflow.middleware.base import AfterParseResult, BaseMiddleware, ParseAction
from eulerflow.tool_protocol import TOOL_PROTOCOL_CODEC_SESSION_KEY
from eulerflow.tool_protocol.legacy_mcp_xml import LegacyMcpXmlCodec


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
        codec = session.get(TOOL_PROTOCOL_CODEC_SESSION_KEY)
        if codec is None:
            codec = LegacyMcpXmlCodec()
        if codec.name != "legacy_mcp_xml":
            metadata["tool_protocol"] = codec.name
            metadata["error_codes"] = sorted(
                {
                    str(call.get("error_code"))
                    for call in bad_calls
                    if isinstance(call, dict) and call.get("error_code")
                }
            )
        policy = codec.validation_policy(
            bad_calls,
            retry_index=state["consecutive_malformed_batches"] + 1,
        )
        if state["consecutive_malformed_batches"] < self.max_retries:
            state["consecutive_malformed_batches"] += 1
            metadata["retry"] = state["consecutive_malformed_batches"]
            return AfterParseResult(
                action=ParseAction.RETRY,
                retry_reason=policy.retry_reason,
                inject_message=policy.correction,
                metadata=metadata,
            )

        return AfterParseResult(
            action=ParseAction.ABORT,
            failure_reason=policy.failure_reason,
            metadata=metadata,
        )
