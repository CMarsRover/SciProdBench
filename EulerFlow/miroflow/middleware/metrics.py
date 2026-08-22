# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
MetricsMiddleware — parse, tool-result, lifecycle, and turn metrics hooks.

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
from typing import Any

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import AfterParseResult, BaseMiddleware

logger = logging.getLogger(__name__)

# Session key the agent runner must populate before on_run_start
LLM_CLIENT_SESSION_KEY = "__llm_client__"
TOOL_CALL_STATS_SINK_SESSION_KEY = "__tool_call_stats_sink__"
EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY = "__is_external_tool_call__"

TOOL_CALL_STAT_STAGES = (
    "attempted",
    "arguments_valid",
    "dispatched",
    "succeeded",
)


@register_middleware("MetricsMiddleware")
class MetricsMiddleware(BaseMiddleware):
    """Track latency, tool calls, and billing; emit at run_end."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.billing_log_path: str = str(cfg.get("billing_log_path", ""))

    def _init_state(self) -> dict:
        return {
            "start_time": None,
            # Legacy compatibility: attempts were historically exposed as
            # ``agent._tool_calls`` and remain available under that meaning.
            "tool_calls": defaultdict(int),
            "tool_call_stats": {
                stage: defaultdict(int) for stage in TOOL_CALL_STAT_STAGES
            },
            # Per-turn distribution of tool-call counts. Used to detect whether
            # the model fans out (multiple tool_calls in one response) once the
            # prompt restrictions are relaxed.
            "tool_calls_per_turn": [],
            "turn_count": 0,
        }

    async def on_run_start(self, ctx, session: dict) -> None:
        self._state(session)["start_time"] = time.monotonic()

    @staticmethod
    def _tool_key(call: dict) -> str:
        server_name = call.get("server_name") or "<unknown>"
        tool_name = call.get("tool_name") or "<unknown>"
        return f"{server_name}::{tool_name}"

    @staticmethod
    def _is_external(call: dict, session: dict) -> bool:
        predicate = session.get(EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY)
        return bool(predicate(call)) if callable(predicate) else True

    def _record(self, stage: str, call: dict, session: dict) -> None:
        key = self._tool_key(call)
        state = self._state(session)
        state["tool_call_stats"][stage][key] += 1
        if stage == "attempted":
            state["tool_calls"][key] += 1

        sink = session.get(TOOL_CALL_STATS_SINK_SESSION_KEY)
        if callable(sink):
            sink(stage, key, 1)

    async def after_parse(
        self,
        llm_output: Any,
        valid_calls: list,
        bad_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterParseResult:
        del llm_output, response_text
        for call in [*valid_calls, *bad_calls]:
            if self._is_external(call, session):
                self._record("attempted", call, session)
        for call in valid_calls:
            if self._is_external(call, session):
                self._record("arguments_valid", call, session)

        return AfterParseResult()

    async def after_tool_dispatch_batch(
        self, tool_calls: list, results: list, session: dict
    ) -> None:
        state = self._state(session)
        dispatched = 0
        for call, (_, result) in zip(tool_calls, results):
            if not self._is_external(call, session):
                continue
            self._record("dispatched", call, session)
            dispatched += 1
            if isinstance(result, dict) and "error" not in result:
                self._record("succeeded", call, session)
        # Record fan-out width for this turn (0 turns are skipped — handled in after_turn).
        if dispatched:
            state["tool_calls_per_turn"].append(dispatched)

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

        # Legacy output retains attempted calls while the layered structure
        # preserves every distinct execution stage.
        tool_calls_dict = dict(state["tool_calls"])
        tool_call_stats = {
            stage: dict(counts) for stage, counts in state["tool_call_stats"].items()
        }
        summary = format_billing_summary(
            llm_client,
            tool_calls_dict,
            tool_call_stats=tool_call_stats,
        )
        if not summary:
            return

        print(summary)

        if self.billing_log_path:
            path = Path(self.billing_log_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(summary, encoding="utf-8")
            logger.info(f"Billing log written to {path}")
