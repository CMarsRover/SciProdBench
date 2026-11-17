# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
TurnClockMiddleware — tells an agent how many turns it has left, and makes it
conclude before they run out.

``max_turns`` is a hard stop the model cannot see. An agent that spends its last
turn on a tool call ends with no conclusion at all: everything it found is lost
and the caller gets nothing (an independent review recorded as an error, a
worker report cut short). This middleware puts the clock in the conversation:

  announce    (optional) after the first turn the agent is told its whole budget
              and how turns are counted, so it can plan the work instead of
              finding out when the turns are nearly gone.
  reminders   when ``remind_at`` turns are left, a notice is added to the tool
              results the model reads next: how many turns remain and what must
              be delivered before they are gone. It is added to the history, not
              to the system prompt, so the prompt cache is kept.
  conclusion  in the last ``conclude_turns`` turn(s) a reply that still calls a
              tool is not executed: it is discarded and the model is told to
              write its conclusion now (at most ``max_conclude_retries`` times,
              then the reply is let through).

Configuration (in the agent's middleware list):
  - type: TurnClockMiddleware
    max_turns: 40                 # the agent's own max_turns
    remind_at: [10, 4]            # turns left at which to remind
    conclude_turns: 1             # final turns in which tool calls are refused
    deliverable: "your review in the required <review> format"
    max_conclude_retries: 2
    announce: "..."               # optional; sent once after the first turn
    enabled: true                 # false: the middleware does nothing

``announce``, ``reminder`` and ``conclude`` are templates with ``{left}``,
``{max_turns}`` and ``{deliverable}``.
"""

from __future__ import annotations

from omegaconf import DictConfig

from miroflow.logging.progress import progress
from miroflow.middleware import register_middleware
from miroflow.middleware.base import AfterModelResult, BaseMiddleware

_REMINDER = (
    "[Turn clock — from the framework] {left} of your {max_turns} turns are left. "
    "The run stops when they are used up, and a turn spent on a tool call in the "
    "last turn leaves no conclusion at all. Finish only the checks that matter "
    "most, then deliver {deliverable} in a reply without tool calls."
)
_CONCLUDE = (
    "[Turn clock — from the framework] This is your last turn, so the tool call "
    "you just made was not executed. Reply now, without any tool call, with "
    "{deliverable}, based on what you have already established. Say explicitly "
    "what you could not check."
)


@register_middleware("TurnClockMiddleware")
class TurnClockMiddleware(BaseMiddleware):
    """Remind the agent of its remaining turns and make it conclude in time."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        # `enabled` may arrive as a string when it is read from the environment.
        enabled = str(cfg.get("enabled", True)).strip().lower() not in ("false", "0", "no", "off")
        self.max_turns = int(cfg.get("max_turns", -1)) if enabled else -1
        self.remind_at = sorted({int(n) for n in (cfg.get("remind_at", None) or [])}, reverse=True)
        self.conclude_turns = int(cfg.get("conclude_turns", 1))
        self.max_conclude_retries = int(cfg.get("max_conclude_retries", 2))
        self.deliverable = str(cfg.get("deliverable", "your final answer"))
        self.announce = str(cfg.get("announce", None) or "").strip()
        self.reminder = str(cfg.get("reminder", _REMINDER))
        self.conclude = str(cfg.get("conclude", _CONCLUDE))

    def _init_state(self) -> dict:
        return {"turns_done": 0, "reminded": set(), "conclude_retries": 0, "announced": False}

    def _text(self, template: str, left: int) -> str:
        return template.format(left=left, max_turns=self.max_turns, deliverable=self.deliverable)

    async def after_turn(self, turn_count: int, message_history: list, session: dict) -> None:
        state = self._state(session)
        state["turns_done"] = turn_count
        if self.max_turns <= 0:
            return
        left = self.max_turns - turn_count
        if self.announce and not state["announced"] and left > 0:
            state["announced"] = True
            _append_notice(message_history, self._text(self.announce, left))
            progress(f"turn clock: budget of {self.max_turns} turns announced")
            return
        # The largest threshold reached and not yet announced: one notice per turn.
        due = [n for n in self.remind_at if left <= n and n not in state["reminded"]]
        if left <= 0 or not due:
            return
        state["reminded"].update(due)
        _append_notice(message_history, self._text(self.reminder, left))
        progress(f"turn clock: {left}/{self.max_turns} turns left — reminder sent")

    async def after_model(
        self, llm_output, tool_calls: list, response_text: str, session: dict
    ) -> AfterModelResult:
        state = self._state(session)
        if self.max_turns <= 0 or not tool_calls:
            return AfterModelResult()
        left_before = self.max_turns - state["turns_done"]  # turns left, this one included
        if left_before > self.conclude_turns or state["conclude_retries"] >= self.max_conclude_retries:
            return AfterModelResult()
        state["conclude_retries"] += 1
        progress(
            f"turn clock: tool call in the last turn refused, conclusion requested "
            f"({state['conclude_retries']}/{self.max_conclude_retries})"
        )
        return AfterModelResult(
            should_retry=True,
            retry_reason="turn clock: last turn, conclusion required",
            inject_message=self._text(self.conclude, left_before),
            pop_assistant=True,
        )


def _append_notice(message_history: list, notice: str) -> None:
    """Attach the notice to what the model reads next (the latest tool results)."""
    last = message_history[-1] if message_history else None
    if isinstance(last, dict) and last.get("role") == "user":
        content = last.get("content")
        if isinstance(content, str):
            last["content"] = f"{content}\n\n{notice}"
            return
        if isinstance(content, list):
            content.append({"type": "text", "text": notice})
            return
    message_history.append({"role": "user", "content": notice})
