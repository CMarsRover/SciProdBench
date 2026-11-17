# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
PhaseMachineMiddleware — the orchestration protocol as an explicit state machine.

    PLAN → DISPATCH → REVIEW → REVISE → SYNTHESIZE
              ▲          │        │
              └──────────┴────────┘   (more open items / budget remains)

Previously the coordinator prompt spelled this protocol out in prose
("Response 1 / 2 / 3 Part A / Part B") and guards nudged the model back when it
drifted. Here the framework owns it:

  - the current phase, and which tools may be called in it (after_model gate);
  - the worker budget (regular + reserved revision calls);
  - top-level plan item status: dispatched → in_progress, VERDICT PASS → done,
    unresolved deficiency → cancelled (the model no longer has to close items);
  - phase transitions, decided from executed calls, review verdicts, the plan
    and the remaining budget — never from the model's own narration;
  - exit gates: required workers before synthesis, required calls before exit.

The model keeps the judgment calls: how to decompose, which worker to use, what
the verdict is, what the report says. Each LLM call sees only the current
phase's instructions (before_llm_call), so benchmark-specific guidance lives in
yaml under ``phases.<name>.guidance`` rather than in framework code.

Machine-readable contracts the model must follow (both enforced by the gate):
  - every worker call names its item:      the ``plan_item_id`` argument (typed
                                           subtask contract) or a line
                                           ``Plan item ID: <id>`` in the text
  - every review ends with one line/item:  ``VERDICT[<id>]: PASS`` or
                                           ``VERDICT[<id>]: REVISE - <deficiency>``

With the typed subtask contract (agents/subtask_contract.py) the machine also
reads each worker result's outcome: a call rejected before dispatch spends no
budget; a submission whose deliverables are still missing (or whose worker died)
goes to REVISE without a review turn; and where an independent review ran
(agents/subtask_review.py) its verdict is final — the coordinator can neither
pass what the reviewer failed nor is it asked to re-judge what the reviewer passed.

Every gate is bounded by ``max_gate_retries`` consecutive rejections. After
that a stalled phase is advanced, and a rejected tool batch is let through
(fail-open, logged) so a run can never spin without consuming turns.

Chain placement: last among the after_model middlewares (after Rollback and
DuplicateDetection), since the runner stops the chain at the first retry.

Configuration example:
  middleware:
    - type: PhaseMachineMiddleware
      plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
      workers: [agent-worker, compute-worker]
      max_worker_calls: 4
      revision_calls: 1            # reserved for REVISE, outside max_worker_calls
      review: true                 # false: accept submissions, skip REVIEW/REVISE
      revision: true               # false: record deficiencies, never REVISE
      required_workers: [compute-worker]   # must run once before SYNTHESIZE
      phases:
        review:
          tools: ["tool-code-sandbox::review_bundle"]
          guidance: "..."
        synthesize:
          tools: ["tool-code-sandbox::write_report"]
          require_calls: ["tool-code-sandbox::write_report"]
"""

from __future__ import annotations

import re
from enum import Enum
from fnmatch import fnmatchcase

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware, AfterModelResult
from miroflow.plan.schema import _plan_lock, load_plan, plan_file_path, save_plan


class Phase(str, Enum):
    PLAN = "plan"
    DISPATCH = "dispatch"
    REVIEW = "review"
    REVISE = "revise"
    SYNTHESIZE = "synthesize"


_OPEN_STATUSES = ("pending", "in_progress")

_ITEM_ID_RE = re.compile(r"Plan item ID\s*[:：]\s*`?([0-9A-Za-z_\-]+)", re.I)
_VERDICT_RE = re.compile(
    r"VERDICT\s*\[\s*([^\]\s]+)\s*\]\s*[:：]\s*\**\s*(PASS|REVISE)\b[ \t\-—:：*]*([^\n]*)",
    re.I,
)

_DEFAULT_INSTRUCTIONS: dict[Phase, str] = {
    Phase.PLAN: (
        "Decompose the task into top-level plan items with the plan tool. Do "
        "not dispatch workers yet. This phase ends as soon as the plan has at "
        "least one open item."
    ),
    Phase.DISPATCH: (
        "Dispatch workers for the open plan items. Every worker call must name "
        "the open top-level item it serves (the `plan_item_id` argument, or a "
        "line `Plan item ID: <id>` when the tool has no such argument); the "
        "framework marks dispatched items in_progress. You may "
        "add or cancel top-level items first. If no further work is needed, "
        "reply without a tool call to move on to synthesis."
    ),
    Phase.REVIEW: (
        "Review the submissions of the items listed under 'Under review'. "
        "Inspect the evidence with the read-only tools, then give exactly one "
        "line per item: `VERDICT[<id>]: PASS` or `VERDICT[<id>]: REVISE - "
        "<exact deficiency>`. The framework closes items and schedules "
        "revisions from these lines. Workers cannot be called in this phase."
    ),
    Phase.REVISE: (
        "Send each item listed under 'To revise' back to a worker, quoting its "
        "deficiency verbatim and stating how the fix will be checked. Name the "
        "item in the call (`plan_item_id`, or a line `Plan item ID: <id>`). Do "
        "not start new scope."
    ),
    Phase.SYNTHESIZE: (
        "All worker activity is finished and workers can no longer be called. "
        "Produce the final deliverable from the collected reports, disclosing "
        "unresolved deficiencies and unfinished plan items."
    ),
}


def _call_key(call: dict) -> str:
    return f"{call.get('server_name', '')}::{call.get('tool_name', '')}"


def _call_text(call: dict) -> str:
    arguments = call.get("arguments")
    if isinstance(arguments, dict):
        return "\n".join(str(v) for v in arguments.values())
    return str(arguments or "")


@register_middleware("PhaseMachineMiddleware")
class PhaseMachineMiddleware(BaseMiddleware):
    """Own the plan → dispatch → review → revise → synthesize protocol in code."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.plan_file = plan_file_path(cfg.get("plan_file", ""))
        self.plan_server = str(cfg.get("plan_server", "plan-manager-mcp-server"))
        self.workers: frozenset[str] = frozenset(cfg.get("workers", None) or [])
        if not self.workers:
            raise ValueError("PhaseMachineMiddleware requires a non-empty `workers` list")
        self.max_worker_calls = int(cfg.get("max_worker_calls", 4))
        self.revision_calls = int(cfg.get("revision_calls", 0) or 0)
        self.review_enabled = bool(cfg.get("review", True))
        self.revision_enabled = bool(cfg.get("revision", True))
        self.required_workers: list[str] = list(cfg.get("required_workers", None) or [])
        self.max_gate_retries = int(cfg.get("max_gate_retries", 3))

        phases_cfg = cfg.get("phases", None) or {}
        defaults: dict[Phase, list[str]] = {
            Phase.PLAN: [],
            Phase.DISPATCH: [f"{w}::execute_subtask" for w in sorted(self.workers)],
            Phase.REVIEW: [],
            Phase.REVISE: [f"{w}::*" for w in sorted(self.workers)],
            Phase.SYNTHESIZE: [],
        }
        self.allowed: dict[Phase, list[str]] = {}
        self.guidance: dict[Phase, str] = {}
        self.require_calls: dict[Phase, list[str]] = {}
        for phase in Phase:
            phase_cfg = phases_cfg.get(phase.value, None) or {}
            self.allowed[phase] = (
                [f"{self.plan_server}::*"]
                + defaults[phase]
                + list(phase_cfg.get("tools", None) or [])
            )
            self.guidance[phase] = str(phase_cfg.get("guidance", "") or "").strip()
            self.require_calls[phase] = list(phase_cfg.get("require_calls", None) or [])

    def _init_state(self) -> dict:
        return {
            "phase": Phase.PLAN,
            "worker_calls_used": 0,
            "revision_calls_used": 0,
            "workers_called": set(),
            "under_review": set(),
            "verdicts": {},  # item id -> ("PASS" | "REVISE", deficiency text)
            "revising": {},  # item id -> deficiency text
            "mechanical": {},  # item id -> (verdict, text) settled by the framework itself
            "outcomes": {},  # worker call id -> result["contract"] of the executed call
            "calls_done": set(),  # "server::tool" keys executed without error
            "gate_retries": 0,
            "fail_open": 0,
            "pending": None,  # (calls, item ids) approved this turn, committed in after_turn
            "transitions": [Phase.PLAN.value],
        }

    # ── Plan access (the framework owns top-level item status) ────────────────

    def _top_items(self) -> list[dict]:
        return [i for i in load_plan(self.plan_file).get("items", []) if not i.get("parent_id")]

    def _open_ids(self) -> list[str]:
        return [str(i["id"]) for i in self._top_items() if i.get("status") in _OPEN_STATUSES]

    def _set_item(self, item_id: str, status: str = "", note: str = "") -> None:
        if not self.plan_file:
            return
        try:
            with _plan_lock(self.plan_file):
                data = load_plan(self.plan_file)
                for item in data.get("items", []):
                    if str(item.get("id")) != item_id:
                        continue
                    if status:
                        item["status"] = status
                    if note:
                        item["notes"] = " | ".join(p for p in (item.get("notes"), note) if p)
                    save_plan(self.plan_file, data)
                    return
        except Exception:  # noqa: BLE001 — plan bookkeeping must never break a run
            pass

    # ── Budget ────────────────────────────────────────────────────────────────

    def _regular_left(self, state: dict) -> int:
        return max(self.max_worker_calls - state["worker_calls_used"], 0)

    def _revision_left(self, state: dict) -> int:
        return max(self.revision_calls - state["revision_calls_used"], 0)

    def _capacity(self, state: dict) -> int:
        if state["phase"] is Phase.REVISE:
            return self._revision_left(state) + self._regular_left(state)
        return self._regular_left(state)

    def _missing_required_workers(self, state: dict) -> list[str]:
        return [w for w in self.required_workers if w not in state["workers_called"]]

    # ── Transitions ───────────────────────────────────────────────────────────

    def _goto(self, state: dict, phase: Phase) -> None:
        state["gate_retries"] = 0
        if phase is state["phase"]:
            return
        self._log(
            f"phase {state['phase'].value} → {phase.value} "
            f"(worker calls {state['worker_calls_used']}/{self.max_worker_calls}, "
            f"revision {state['revision_calls_used']}/{self.revision_calls})"
        )
        state["phase"] = phase
        state["transitions"].append(phase.value)

    def _next_work_phase(self, state: dict) -> Phase:
        """After a round closes: more dispatching, or synthesis."""
        if self._regular_left(state) > 0 and (
            self._open_ids() or self._missing_required_workers(state)
        ):
            return Phase.DISPATCH
        return Phase.SYNTHESIZE

    def _finish_review(self, state: dict) -> None:
        """Close reviewed items from their verdicts and pick the next phase."""
        failed: dict[str, str] = {}
        for item_id in sorted(state["under_review"]):
            verdict, text = state["verdicts"].get(item_id, ("PASS", "review verdict missing"))
            if verdict == "PASS":
                self._set_item(item_id, status="done", note=text and f"REVIEW: {text}")
            else:
                failed[item_id] = text or "unspecified deficiency"
                self._set_item(item_id, note=f"DEFICIENCY: {failed[item_id]}")
        state["under_review"] = set()
        state["verdicts"] = {}
        state["mechanical"] = {}

        can_revise = self.revision_enabled and (
            self._revision_left(state) + self._regular_left(state) > 0
        )
        if failed and can_revise:
            state["revising"] = failed
            self._goto(state, Phase.REVISE)
            return
        self._abandon(state, failed)

    def _abandon(self, state: dict, failed: dict[str, str]) -> None:
        """Close items whose deficiency will not be fixed; move on."""
        for item_id in failed:
            self._set_item(item_id, status="cancelled", note="unresolved")
        state["revising"] = {}
        self._goto(state, self._next_work_phase(state))

    @staticmethod
    def _framework_verdict(outcome: dict | None) -> tuple[str, str] | None:
        """A verdict the framework already holds for a submission, so the
        coordinator is not asked for one: the file check, or the independent review."""
        if not outcome:
            return None
        if outcome.get("status") in ("aborted", "failed"):
            return "REVISE", f"MECH: worker {outcome['status']} without a usable submission"
        if outcome.get("missing"):
            return "REVISE", "MECH: deliverables missing or empty: " + ", ".join(outcome["missing"])
        review = outcome.get("review") or {}
        if review.get("status") == "revise":
            return "REVISE", "REVIEW: " + "; ".join(
                f"[{f.get('id', '?')}] {f.get('problem', '')}" for f in review.get("blocking", [])
            )
        if review.get("status") == "pass":
            return "PASS", "independent review passed"
        return None

    # ── Gate: what may be called in the current phase ─────────────────────────

    def _is_allowed(self, phase: Phase, call: dict) -> bool:
        key = _call_key(call)
        return any(fnmatchcase(key, pattern) for pattern in self.allowed[phase])

    def _resolve_item(self, state: dict, call: dict) -> tuple[str | None, str | None]:
        """Return (plan item id, problem) for one worker call."""
        arguments = call.get("arguments")
        item_id = str(arguments.get("plan_item_id") or "").strip() if isinstance(arguments, dict) else ""
        if not item_id:
            match = _ITEM_ID_RE.search(_call_text(call))
            item_id = match.group(1) if match else None
        if state["phase"] is Phase.REVISE:
            targets = sorted(state["revising"])
            if item_id in state["revising"]:
                return item_id, None
            if item_id is None and len(targets) == 1:
                return targets[0], None
            return None, (
                f"{_call_key(call)} must name the item it revises (`plan_item_id`, or a "
                f"line `Plan item ID: <id>`). Items to revise: {', '.join(targets)}."
            )
        open_ids = self._open_ids()
        if item_id in open_ids:
            return item_id, None
        return None, (
            f"{_call_key(call)} must name an open top-level plan item (`plan_item_id`, or a "
            f"line `Plan item ID: <id>`). Open items: {', '.join(open_ids) or 'none'}. "
            "Add the item with the plan tool first if it does not exist."
        )

    def _check_calls(self, state: dict, tool_calls: list) -> tuple[list, str | None]:
        """Return (item ids of the worker calls, first problem or None)."""
        phase = state["phase"]
        for call in tool_calls:
            if not self._is_allowed(phase, call):
                return [], (
                    f"{_call_key(call)} is not available in the {phase.value} phase. "
                    f"Available now: {', '.join(self.allowed[phase])}."
                )
        worker_calls = [c for c in tool_calls if c.get("server_name") in self.workers]
        if len(worker_calls) > self._capacity(state):
            return [], (
                f"This turn issues {len(worker_calls)} worker call(s) but only "
                f"{self._capacity(state)} remain in the budget. Issue at most that many."
            )
        item_ids = []
        for call in worker_calls:
            item_id, problem = self._resolve_item(state, call)
            if problem:
                return [], problem
            item_ids.append(item_id)
        return item_ids, None

    # ── Retry helpers ─────────────────────────────────────────────────────────

    def _exhausted(self, state: dict) -> bool:
        """Count one rejection; True when the gate has used up its retries."""
        if state["gate_retries"] >= self.max_gate_retries:
            state["gate_retries"] = 0
            return True
        state["gate_retries"] += 1
        return False

    def _advanced(self, state: dict) -> AfterModelResult:
        """Retry the turn in the phase just entered (the prose reply is kept)."""
        return AfterModelResult(
            should_retry=True,
            retry_reason=f"phase_advance:{state['phase'].value}",
            inject_message=self._status(state),
        )

    def _nudge(self, state: dict, reason: str, message: str) -> AfterModelResult:
        self._log(f"{state['phase'].value} stalled ({reason}): {message[:160]}")
        return AfterModelResult(
            should_retry=True,
            retry_reason=f"phase_stall:{reason}",
            inject_message=f"[{state['phase'].value} phase] {message}",
        )

    def _on_no_calls(self, state: dict) -> AfterModelResult:
        """A reply without tool calls: finished phase, stall, or the end of the run."""
        phase = state["phase"]

        if phase is Phase.PLAN:
            if not self._open_ids() and not self._exhausted(state):
                return self._nudge(
                    state, "no_plan",
                    "The plan is still empty. Create the top-level plan items now "
                    "with the plan tool instead of describing them.",
                )
            self._goto(state, self._next_work_phase(state))
            return self._advanced(state)

        if phase is Phase.DISPATCH:
            missing = self._missing_required_workers(state)
            nothing_done = not state["workers_called"]
            if (missing or nothing_done) and self._capacity(state) > 0 and not self._exhausted(state):
                what = (
                    f"required worker(s) not used yet: {', '.join(missing)}"
                    if missing
                    else "no worker has been dispatched yet"
                )
                return self._nudge(
                    state, "no_dispatch",
                    f"The run cannot move to synthesis: {what}. Issue the worker call now.",
                )
            self._goto(state, Phase.SYNTHESIZE)
            return self._advanced(state)

        if phase is Phase.REVIEW:
            missing = sorted(state["under_review"] - set(state["verdicts"]))
            if missing and not self._exhausted(state):
                return self._nudge(
                    state, "no_verdict",
                    "The review is not finished. Give one line per item — "
                    "`VERDICT[<id>]: PASS` or `VERDICT[<id>]: REVISE - <deficiency>` — "
                    f"for: {', '.join(missing)}.",
                )
            self._finish_review(state)
            return self._advanced(state)

        if phase is Phase.REVISE:
            if not self._exhausted(state):
                return self._nudge(
                    state, "no_revision",
                    f"Send the item(s) {', '.join(sorted(state['revising']))} back to a "
                    "worker now; describing the revision does not perform it.",
                )
            self._abandon(state, state["revising"])
            return self._advanced(state)

        missing_calls = [k for k in self.require_calls[phase] if k not in state["calls_done"]]
        if missing_calls and not self._exhausted(state):
            return self._nudge(
                state, "missing_required_call",
                f"The run cannot end before these calls succeed: {', '.join(missing_calls)}.",
            )
        return AfterModelResult()  # legitimate end of the run

    # ── Hooks ─────────────────────────────────────────────────────────────────

    async def before_llm_call(self, system_prompt: str, message_history: list, session: dict) -> str:
        return system_prompt + "\n\n" + self._status(self._state(session))

    async def after_model(self, llm_output, tool_calls: list, response_text: str, session: dict) -> AfterModelResult:
        state = self._state(session)
        state["pending"] = None

        if state["phase"] is Phase.REVIEW:
            for item_id, verdict, text in _VERDICT_RE.findall(response_text or ""):
                if item_id in state["under_review"] and item_id not in state["mechanical"]:
                    state["verdicts"][item_id] = (verdict.upper(), text.strip(" *"))

        if not tool_calls:
            return self._on_no_calls(state)

        item_ids, problem = self._check_calls(state, tool_calls)
        if problem:
            if not self._exhausted(state):
                self._log(f"{state['phase'].value} gate rejected the turn: {problem[:200]}")
                return AfterModelResult(
                    should_retry=True,
                    retry_reason=f"phase_gate:{state['phase'].value}",
                    inject_message=f"[{state['phase'].value} phase] {problem}",
                    pop_assistant=True,
                )
            state["fail_open"] += 1
            self._log(f"phase gate fail-open in {state['phase'].value}: {problem}", level="WARNING")
        else:
            state["gate_retries"] = 0
        state["pending"] = (list(tool_calls), item_ids)
        return AfterModelResult()

    async def after_tool_calls_batch(self, tool_calls: list, results: list, session: dict) -> None:
        state = self._state(session)
        by_id = {c.get("id"): c for c in tool_calls}
        for call_id, result in results:
            call = by_id.get(call_id)
            text = result.get("result") if isinstance(result, dict) else None
            failed = not isinstance(result, dict) or "error" in result or (
                isinstance(text, str) and text.lstrip().startswith("[ERROR]")
            )
            if call is not None and not failed:
                state["calls_done"].add(_call_key(call))
            if isinstance(result, dict) and isinstance(result.get("contract"), dict):
                state["outcomes"][call_id] = result["contract"]

    async def after_turn(self, turn_count: int, message_history: list, session: dict) -> None:
        """Commit the executed turn: spend budget, update the plan, move phase."""
        state = self._state(session)
        pending, state["pending"] = state["pending"], None
        if not pending:
            return
        calls, item_ids = pending
        phase = state["phase"]
        worker_calls = [c for c in calls if c.get("server_name") in self.workers]
        outcomes, state["outcomes"] = state["outcomes"], {}
        if len(item_ids) != len(worker_calls):  # fail-open turn: calls are untracked
            item_ids = [None] * len(worker_calls)
        # A call the contract rejected before dispatch never ran: no budget, no review.
        ran = [
            (call, item_id)
            for call, item_id in zip(worker_calls, item_ids)
            if outcomes.get(call.get("id"), {}).get("status") != "rejected"
        ]
        worker_calls = [call for call, _ in ran]
        item_ids = [item_id for _, item_id in ran if item_id]
        mechanical = {}
        for call, item_id in ran:
            verdict = self._framework_verdict(outcomes.get(call.get("id")))
            if item_id and verdict:
                mechanical[item_id] = verdict

        if worker_calls:
            state["mechanical"] = mechanical
            n = len(worker_calls)
            if phase is Phase.REVISE:
                from_reserve = min(n, self._revision_left(state))
                state["revision_calls_used"] += from_reserve
                n -= from_reserve
                state["revising"] = {}
            state["worker_calls_used"] += n
            state["workers_called"].update(c["server_name"] for c in worker_calls)
            for item_id in item_ids:
                self._set_item(item_id, status="in_progress")
            if self.review_enabled and item_ids:
                state["under_review"] = set(item_ids)
                state["verdicts"] = dict(state["mechanical"])
                if state["under_review"] <= set(state["verdicts"]):
                    self._finish_review(state)  # nothing left for the coordinator to judge
                else:
                    self._goto(state, Phase.REVIEW)
            else:
                for item_id in item_ids:
                    self._set_item(item_id, status="done", note="accepted without review")
                self._goto(state, self._next_work_phase(state))
        elif phase is Phase.PLAN and self._open_ids():
            self._goto(state, self._next_work_phase(state))
        elif phase is Phase.REVIEW and state["under_review"] <= set(state["verdicts"]):
            self._finish_review(state)

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _status(self, state: dict) -> str:
        """The current phase as the model sees it (system prompt suffix / retry message)."""
        phase = state["phase"]
        lines = [
            f"## Current Phase: {phase.value.upper()}",
            "The framework controls the phase; you cannot skip or reorder phases.",
            "",
            _DEFAULT_INSTRUCTIONS[phase],
        ]
        if self.guidance[phase]:
            lines += ["", self.guidance[phase]]
        lines += ["", f"Tools available in this phase: {', '.join(self.allowed[phase])}"]
        budget = (
            f"Worker budget: {state['worker_calls_used']}/{self.max_worker_calls} regular calls used"
        )
        if self.revision_calls:
            budget += f", {state['revision_calls_used']}/{self.revision_calls} reserved revision calls used"
        lines.append(budget + ".")
        if phase is Phase.DISPATCH:
            lines.append(f"Open items: {', '.join(self._open_ids()) or 'none'}.")
            missing = self._missing_required_workers(state)
            if missing:
                lines.append(f"Required before synthesis, not used yet: {', '.join(missing)}.")
        elif phase is Phase.REVIEW:
            to_judge = sorted(state["under_review"] - set(state["mechanical"]))
            lines.append(f"Under review: {', '.join(to_judge)}.")
            if state["mechanical"]:
                lines.append(
                    "Already settled by the file check or the independent review (no verdict needed): "
                    + ", ".join(sorted(state["mechanical"]))
                    + "."
                )
        elif phase is Phase.REVISE:
            lines.append("To revise:")
            lines += [f"- item {i}: {text}" for i, text in sorted(state["revising"].items())]
        elif phase is Phase.SYNTHESIZE:
            if self._open_ids():
                lines.append(f"Unfinished plan items to disclose: {', '.join(self._open_ids())}.")
            missing_calls = [k for k in self.require_calls[phase] if k not in state["calls_done"]]
            if missing_calls:
                lines.append(f"Required before the run can end: {', '.join(missing_calls)}.")
        return "\n".join(lines)

    @staticmethod
    def _log(message: str, level: str = "INFO") -> None:
        from miroflow.logging.progress import progress

        progress(f"coordinator: {message}", level=level)
