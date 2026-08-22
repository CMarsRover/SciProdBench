# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Fail closed when a configured non-empty plan is not terminal."""

from __future__ import annotations

from typing import Any

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import AfterParseResult, BaseMiddleware, ParseAction
from miroflow.plan.schema import load_plan

_OPEN_STATUSES = frozenset({"pending", "in_progress"})
_DEFAULT_CORRECTION = (
    "The configured research plan still contains non-terminal items. Continue "
    "execution with the required tool calls, or update every remaining plan item "
    "to done/cancelled before returning a final response."
)


@register_middleware("PlanCompletionGuardMiddleware")
class PlanCompletionGuardMiddleware(BaseMiddleware):
    """Reject tool-free completion while a configured plan has open items."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.plan_file = str(cfg.get("plan_file", ""))
        self.max_retries = max(0, int(cfg.get("max_retries", 2)))
        self.correction_message = str(
            cfg.get("correction_message", _DEFAULT_CORRECTION)
        )

    def _init_state(self) -> dict:
        return {"completion_retries": 0}

    async def after_parse(
        self,
        llm_output: Any,
        valid_calls: list,
        bad_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterParseResult:
        del llm_output, response_text

        # Tool-call validation owns malformed/unsupported batches. A valid call
        # also means this response is not attempting natural completion.
        if valid_calls or bad_calls:
            return AfterParseResult()

        plan = load_plan(self.plan_file)
        items = plan.get("items", [])
        if not items:
            return AfterParseResult()

        open_items = [
            item
            for item in items
            if isinstance(item, dict) and item.get("status") in _OPEN_STATUSES
        ]
        if not open_items:
            return AfterParseResult()

        state = self._state(session)
        retries = state["completion_retries"]
        metadata = {
            "open_item_count": len(open_items),
            "retry": retries,
            "max_retries": self.max_retries,
        }
        if retries < self.max_retries:
            retries += 1
            state["completion_retries"] = retries
            metadata["retry"] = retries
            return AfterParseResult(
                action=ParseAction.RETRY,
                retry_reason="nonterminal_plan_completion_retry",
                inject_message=self.correction_message,
                metadata=metadata,
            )

        return AfterParseResult(
            action=ParseAction.ABORT,
            failure_reason="nonterminal_plan_completion_exhausted",
            metadata=metadata,
        )
