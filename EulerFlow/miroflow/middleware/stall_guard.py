# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
StallGuardMiddleware — after_model hook.

Guards against a specific false-positive in the agent loop's termination
rule (`if not tool_calls: break`): a response that contains NO tool calls is
treated as "task complete", but a reasoning model sometimes narrates its plan
in prose on an early turn ("I will first search ... next I will ...") without
actually emitting any tool call. The loop then mistakes that monologue for
completion and the output_processor returns it as the final report.

This middleware fires ONLY in the zero-false-positive region:

    no tool calls this turn  AND  the run has never made research progress

A legitimate completion is impossible to misclassify here, because a research
task cannot finish having executed zero research tool calls. Mid-run stalls
(progress already made, then a text-only turn) are deliberately NOT handled:
they are structurally indistinguishable from a legitimate final answer and
must be addressed at the prompt level instead.

"Progress" = any parsed call whose server_name is not in `non_progress_servers`
(default: the plan-manager server). Editing the plan is not research progress —
the observed failure mode literally claimed "registered 4 search angles" while
performing no search. Sub-agent dispatch (e.g. agent-worker) DOES count as
progress, which is why progress is measured here in after_model: this hook
receives the combined tool + sub-agent call list, whereas after_tool_calls_batch
does not see sub-agent calls.

Chain placement: must run AFTER RollbackMiddleware and DuplicateDetectionMiddleware.
The runner breaks the after_model chain on the first should_retry, so truncated /
malformed / refused responses are claimed by Rollback first; only clean prose
monologues that Rollback considers "normal completion" reach this guard.
"""

from __future__ import annotations

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware, AfterModelResult

_DEFAULT_NON_PROGRESS_SERVERS = ["plan-manager-mcp-server"]

_DEFAULT_NUDGE = (
    "You have NOT executed any research tool calls yet — you only described "
    "what you intend to do. Do not narrate your plan. Issue the actual tool "
    "calls now (search / scrape / read, or dispatch a worker) to begin the "
    "research."
)


@register_middleware("StallGuardMiddleware")
class StallGuardMiddleware(BaseMiddleware):
    """No-tool-call response + zero research progress so far => stall, not done."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.max_stall_retries: int = int(cfg.get("max_stall_retries", 2))
        raw = cfg.get("non_progress_servers", None)
        self.non_progress_servers: set[str] = (
            set(raw) if raw else set(_DEFAULT_NON_PROGRESS_SERVERS)
        )
        self.nudge_message: str = str(cfg.get("nudge_message", _DEFAULT_NUDGE))

    def _init_state(self) -> dict:
        return {"progressed": False, "stall_retries": 0}

    def _is_progress_call(self, call: dict) -> bool:
        """A call counts as research progress unless it targets a non-progress server."""
        return call.get("server_name") not in self.non_progress_servers

    async def after_model(
        self,
        llm_output,
        tool_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterModelResult:
        state = self._state(session)

        # Turn has calls: record whether any constitutes progress, never stall here.
        if tool_calls:
            if any(self._is_progress_call(c) for c in tool_calls):
                state["progressed"] = True
            return AfterModelResult()

        # Turn has no calls (loop is about to break). Only intervene when the run
        # has never made research progress — that is the unambiguous stall region.
        if state["progressed"]:
            return AfterModelResult()  # legitimate completion, let it break

        if state["stall_retries"] >= self.max_stall_retries:
            return AfterModelResult()  # bounded: gave it its chances, let it break

        state["stall_retries"] += 1
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_no_progress",
            inject_message=self.nudge_message,
        )
