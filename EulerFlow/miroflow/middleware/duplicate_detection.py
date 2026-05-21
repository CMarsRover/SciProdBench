# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
DuplicateDetectionMiddleware — after_model (check) + after_tool_calls_batch (record).

Detects when the agent tries the exact same tool call it already executed,
and signals the runner to retry. Recording only happens after successful
dispatch so failed calls can be legitimately retried.

Previously hardcoded in the agent runner's main loop.
"""

from __future__ import annotations

import json
from collections import defaultdict

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware, AfterModelResult


def _query_key(call: dict) -> str:
    """Stable dedup key: server_name:tool_name:sorted_args_json."""
    return (
        f"{call['server_name']}:{call['tool_name']}:"
        f"{json.dumps(call.get('arguments', {}), sort_keys=True)}"
    )


@register_middleware("DuplicateDetectionMiddleware")
class DuplicateDetectionMiddleware(BaseMiddleware):
    """Block repeated identical tool calls and prompt the agent to try something new."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.max_duplicate_rollbacks: int = int(cfg.get("max_duplicate_rollbacks", 3))

    def _init_state(self) -> dict:
        return {
            "used_queries": defaultdict(int),
            "dup_rollbacks": 0,
        }

    async def after_model(
        self,
        llm_output,
        tool_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterModelResult:
        """Check for duplicate tool calls; signal retry if found."""
        if not tool_calls:
            return AfterModelResult()

        state = self._state(session)

        for call in tool_calls:
            key = _query_key(call)
            if state["used_queries"][key] > 0:
                if state["dup_rollbacks"] < self.max_duplicate_rollbacks:
                    state["dup_rollbacks"] += 1
                    dup_info = (
                        f"{call['tool_name']}"
                        f"({json.dumps(call.get('arguments', {}), ensure_ascii=False)[:80]})"
                    )
                    return AfterModelResult(
                        should_retry=True,
                        retry_reason=f"duplicate_query:{dup_info}",
                    )
                # exhausted retries — allow through, reset counter
                state["dup_rollbacks"] = 0

        return AfterModelResult()

    async def after_tool_calls_batch(
        self,
        tool_calls: list,
        results: list,
        session: dict,
    ) -> None:
        """Record dispatched tool calls so future duplicates are detected."""
        state = self._state(session)
        for call in tool_calls:
            state["used_queries"][_query_key(call)] += 1
