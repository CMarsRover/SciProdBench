# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
MetricsMiddleware — on_run_start/end + after_tool_calls_batch hooks.

Unifies billing, latency tracking, and tool-call counting that were
previously scattered across run_single_task.py, web_app/task_executor.py,
and the agent runner's _tool_calls dict.

Session key "__llm_client__" must be injected by the agent runner before
calling on_run_start so this middleware can access token counts and pricing.

Output:
  - Prints billing summary to stdout at run_end (if billing_enabled on llm_client).
  - Optionally writes it to billing_log_path if configured in yaml.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from pathlib import Path

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware

logger = logging.getLogger(__name__)

# Session key the agent runner must populate before on_run_start
LLM_CLIENT_SESSION_KEY = "__llm_client__"


@register_middleware("MetricsMiddleware")
class MetricsMiddleware(BaseMiddleware):
    """Track latency, tool calls, and billing; emit at run_end."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.billing_log_path: str = str(cfg.get("billing_log_path", ""))

    def _init_state(self) -> dict:
        return {
            "start_time": None,
            "tool_calls": defaultdict(int),  # "server::tool" -> count
            # Per-turn distribution of tool-call counts. Used to detect whether
            # the model fans out (multiple tool_calls in one response) once the
            # prompt restrictions are relaxed.
            "tool_calls_per_turn": [],
            "turn_count": 0,
        }

    async def on_run_start(self, ctx, session: dict) -> None:
        self._state(session)["start_time"] = time.monotonic()

    async def after_tool_calls_batch(
        self, tool_calls: list, results: list, session: dict
    ) -> None:
        state = self._state(session)
        for call in tool_calls:
            key = f"{call['server_name']}::{call['tool_name']}"
            state["tool_calls"][key] += 1
        # Record fan-out width for this turn (0 turns are skipped — handled in after_turn).
        if tool_calls:
            state["tool_calls_per_turn"].append(len(tool_calls))

    async def after_turn(
        self, turn_count: int, message_history: list, session: dict
    ) -> None:
        self._state(session)["turn_count"] = turn_count

    async def on_run_end(
        self, reached_limit: bool, task_failed: bool, session: dict
    ) -> None:
        state = self._state(session)
        start = state["start_time"]
        elapsed = time.monotonic() - start if start else 0.0

        dist = state["tool_calls_per_turn"]
        if dist:
            mean_width = sum(dist) / len(dist)
            max_width = max(dist)
            fanout_turns = sum(1 for n in dist if n > 1)
            logger.info(
                f"tool_calls_per_turn: turns_with_calls={len(dist)} "
                f"mean_width={mean_width:.2f} max_width={max_width} "
                f"fanout_turns={fanout_turns}"
            )

        logger.info(
            f"Run ended in {elapsed:.1f}s | "
            f"reached_limit={reached_limit} task_failed={task_failed} | "
            f"total_turns={state['turn_count']}"
        )

        llm_client = session.get(LLM_CLIENT_SESSION_KEY)
        if llm_client is None or not getattr(llm_client, "billing_enabled", False):
            return

        from miroflow.billing.tracker import format_billing_summary

        # Merge middleware-tracked counts with any pre-existing agent._tool_calls
        # (backward compat: agent runner may still populate its own dict).
        tool_calls_dict = dict(state["tool_calls"])
        summary = format_billing_summary(llm_client, tool_calls_dict)
        if not summary:
            return

        print(summary)

        if self.billing_log_path:
            path = Path(self.billing_log_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(summary, encoding="utf-8")
            logger.info(f"Billing log written to {path}")
