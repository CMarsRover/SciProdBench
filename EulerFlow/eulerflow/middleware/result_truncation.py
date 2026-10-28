# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""
ResultTruncationMiddleware — after_tool_call hook.

Caps oversized tool results before they enter message_history.
Prevents context bloat from large scrape/search responses without
requiring changes to individual tool implementations.

Set `max_chars <= 0` (e.g. -1) to disable truncation entirely, matching
the keep_tool_result=-1 "no processing" convention.
"""

from __future__ import annotations

from omegaconf import DictConfig

from eulerflow.middleware import register_middleware
from eulerflow.middleware.base import BaseMiddleware

_DEFAULT_MAX_CHARS = 20_000
_DEFAULT_NOTE = "\n...[result truncated by ResultTruncationMiddleware]"


@register_middleware("ResultTruncationMiddleware")
class ResultTruncationMiddleware(BaseMiddleware):
    """Truncate tool results that exceed max_chars."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.max_chars: int = int(cfg.get("max_chars", _DEFAULT_MAX_CHARS))
        self.truncation_note: str = str(cfg.get("truncation_note", _DEFAULT_NOTE))

    async def after_tool_call(
        self,
        call: dict,
        result: dict,
        session: dict,
    ) -> dict:
        text = result.get("result")

        if (
            not isinstance(text, str)
            or self.max_chars <= 0
            or len(text) <= self.max_chars
        ):
            return result
        return {
            **result,
            "result": text[: self.max_chars] + self.truncation_note,
        }
