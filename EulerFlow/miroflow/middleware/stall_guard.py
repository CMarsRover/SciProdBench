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

Optional sandbox idle guard (``sandbox_idle_turns`` > 0): after
``create_sandbox`` on the code-sandbox server, if ``run_command`` has not been
executed for N completed turns, inject a nudge so the agent does not wander back
to search-only or exit with an empty sandbox.

Chain placement: must run AFTER RollbackMiddleware and DuplicateDetectionMiddleware.
The runner breaks the after_model chain on the first should_retry, so truncated /
malformed / refused responses are claimed by Rollback first; only clean prose
monologues that Rollback considers "normal completion" reach this guard.
"""

from __future__ import annotations

import os
import re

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

_DEFAULT_SANDBOX_NUDGE = (
    "You already created a code sandbox but have not run any commands in it. "
    "The task requires reproducible computation in the sandbox. Use "
    "tool-code-sandbox::write_file (scripts under /app/coding/) then "
    "run_command (python3 /app/coding/...) instead of only searching "
    "or ending the session."
)

_DEFAULT_SANDBOX_REQUIRED_NUDGE = (
    "read_file / search do not execute code in the Harbor container. "
    "Pasting a Python script in chat does not write /app/coding or "
    "/app/results. Call write_file to save /app/coding/<name>.py, then "
    "run_command with python3 /app/coding/<name>.py. Do not end the "
    "session until those tools have actually run."
)

_DEFAULT_SCRIPT_DUMP_NUDGE = (
    "The previous message was a Python/shell script in chat. That is not "
    "sandbox execution and is not /app/report.md. Call write_file for "
    "/app/coding/<name>.py, then run_command `python3 /app/coding/<name>.py`. "
    "When the CSVs exist, call write_report to save /app/report.md. Do not "
    "paste scripts as the final answer."
)

_DEFAULT_WRITE_REPORT_NUDGE = (
    "Sandbox work is not the scored report. Harbor scores only "
    "/app/report.md. Call write_report with the markdown argument to write the full "
    "argumentative report. A short chat confirmation is allowed only after "
    "that tool succeeds."
)

_DEFAULT_MLS_TRAIN_NUDGE = (
    "This MLS task is scored on "
    "/workspace/torchvision/references/seti_mls/custom_training.py, not "
    "/app/report.md. After create_sandbox, write_file that exact path, then "
    "run_command: SETI_INPUT=/workspace/torchvision/references/seti_mls/data/"
    "visible_dev.npz ENV=visible SEED=42 python /workspace/torchvision/"
    "references/seti_mls/custom_training.py. Do not finish until that "
    "command has actually run. After the first metrics, reserve one "
    "compute-worker call to rewrite the scored file if it only barely "
    "beats the baseline — do not spend the last call on figures."
)

_SANDBOX_RUN_TOOLS = frozenset(
    {
        "run_command",
        "run_python_code",
        "write_file",
        "upload_file_from_local_to_sandbox",
    }
)

_SCRIPT_FENCE_RE = re.compile(r"^```(python|py|bash|sh|shell)\s*$", re.I)
_SCRIPT_START_RE = re.compile(
    r"^(import\s+\w+|from\s+\w+\s+import\s+|def\s+\w+\(|with\s+open\()"
)


_DEFAULT_OUTPUT_PATH_REGEX = r"/app/(?:results|coding)/[A-Za-z0-9_.\-/]+\.[A-Za-z0-9]+"
_DEFAULT_MISSING_OUTPUT_NUDGE = (
    "Your last reply has no tool call, so your run would end now, but these "
    "output files named in your subtask do not exist yet: {missing}. If the "
    "computation is not finished, issue the next tool call now (e.g. write_file "
    "then run_command) instead of describing what you will do. If a file truly "
    "cannot be produced, say so explicitly and why in your final answer."
)


def _missing_in_container(paths: list[str]) -> list[str]:
    """Paths absent from the Harbor container; [] when it cannot be checked."""
    container_name = os.environ.get("HARBOR_SANDBOX_CONTAINER", "").strip()
    if not container_name or not paths:
        return []
    try:
        import docker

        container = docker.from_env().containers.get(container_name)
        script = 'for p in "$@"; do [ -e "$p" ] || echo "$p"; done'
        result = container.exec_run(["sh", "-c", script, "sh", *paths])
        if result.exit_code != 0:
            return []
        return [line for line in result.output.decode("utf-8", "replace").splitlines() if line]
    except Exception:  # noqa: BLE001 — never block exit on infra errors
        return []


def looks_like_script_dump(text: str) -> bool:
    """True if a no-tool-call turn is a pasted script, not a DP report."""
    first = next(
        (line.strip() for line in (text or "").splitlines() if line.strip()),
        "",
    )
    if not first:
        return False
    if _SCRIPT_FENCE_RE.match(first):
        return True
    return bool(_SCRIPT_START_RE.match(first))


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
        self.sandbox_server: str = str(cfg.get("sandbox_server", "tool-code-sandbox"))
        self.sandbox_idle_turns: int = int(cfg.get("sandbox_idle_turns", 0))
        self.max_sandbox_stall_retries: int = int(
            cfg.get("max_sandbox_stall_retries", 2)
        )
        self.sandbox_nudge_message: str = str(
            cfg.get("sandbox_nudge_message", _DEFAULT_SANDBOX_NUDGE)
        )
        # Harbor SciProdBench: read_file/search must not count as "done".
        # Off by default so original Euler search+code behavior is unchanged.
        self.require_sandbox_before_exit: bool = bool(
            cfg.get("require_sandbox_before_exit", False)
        )
        self.reject_script_dump_exit: bool = bool(
            cfg.get("reject_script_dump_exit", False)
        )
        self.require_write_report_before_exit: bool = bool(
            cfg.get("require_write_report_before_exit", False)
        )
        self.sandbox_required_nudge_message: str = str(
            cfg.get(
                "sandbox_required_nudge_message",
                _DEFAULT_SANDBOX_REQUIRED_NUDGE,
            )
        )
        self.script_dump_nudge_message: str = str(
            cfg.get("script_dump_nudge_message", _DEFAULT_SCRIPT_DUMP_NUDGE)
        )
        self.write_report_nudge_message: str = str(
            cfg.get("write_report_nudge_message", _DEFAULT_WRITE_REPORT_NUDGE)
        )
        self.mls_task: bool = os.environ.get("HARBOR_MLS_TASK", "").strip() == "1"
        self.mls_train_nudge_message: str = str(
            cfg.get("mls_train_nudge_message", _DEFAULT_MLS_TRAIN_NUDGE)
        )
        # Worker mid-run stall: a progressed run that ends on a no-tool-call
        # reply while output files named in its subtask are still missing from
        # the Harbor container is nudged to continue. Off by default.
        self.require_task_outputs_before_exit: bool = bool(
            cfg.get("require_task_outputs_before_exit", False)
        )
        self._output_path_re = re.compile(
            str(cfg.get("output_path_regex", _DEFAULT_OUTPUT_PATH_REGEX))
        )
        self.max_missing_output_retries: int = int(
            cfg.get("max_missing_output_retries", 2)
        )
        self.missing_output_nudge_message: str = str(
            cfg.get("missing_output_nudge_message", _DEFAULT_MISSING_OUTPUT_NUDGE)
        )
        self.require_compute_worker: bool = bool(
            cfg.get("require_compute_worker", False)
        )
        self.compute_worker_server: str = str(
            cfg.get("compute_worker_server", "compute-worker")
        )
        self.max_compute_missing_retries: int = int(
            cfg.get("max_compute_missing_retries", 2)
        )
        self.compute_missing_nudge_message: str = str(
            cfg.get(
                "compute_missing_nudge_message",
                "Literature progress is valuable, but this computation-heavy "
                "task still needs its compute evidence layer. Dispatch "
                "compute-worker (create_sandbox if needed; require outputs "
                "under /home/user/workspace/results/) to independently "
                "verify quantitative claims. Continue search for uncovered "
                "gaps — but treat compute as a co-equal deliverable.",
            )
        )

    def _init_state(self) -> dict:
        return {
            "progressed": False,
            "stall_retries": 0,
            "sandbox_created": False,
            "sandbox_run_command": False,
            "write_report_called": False,
            "mls_train_ran": False,
            "idle_turns_since_create": 0,
            "sandbox_stall_retries": 0,
            "compute_worker_dispatched": False,
            "compute_missing_retries": 0,
            "task_output_paths": None,
            "missing_output_retries": 0,
        }

    def _is_progress_call(self, call: dict) -> bool:
        """A call counts as research progress unless it targets a non-progress server."""
        return call.get("server_name") not in self.non_progress_servers

    def _is_sandbox_run_call(self, call: dict) -> bool:
        return (
            call.get("server_name") == self.sandbox_server
            and call.get("tool_name") in _SANDBOX_RUN_TOOLS
        )

    def _is_sandbox_create_call(self, call: dict) -> bool:
        return (
            call.get("server_name") == self.sandbox_server
            and call.get("tool_name") == "create_sandbox"
        )

    def _is_write_report_call(self, call: dict) -> bool:
        return (
            call.get("server_name") == self.sandbox_server
            and call.get("tool_name") == "write_report"
        )

    def _is_mls_train_call(self, call: dict) -> bool:
        if call.get("server_name") != self.sandbox_server:
            return False
        if call.get("tool_name") != "run_command":
            return False
        cmd = str((call.get("arguments") or {}).get("command") or "")
        return "custom_training.py" in cmd

    def _harbor_exit_nudge(
        self, state: dict, tool_calls: list, response_text: str
    ) -> AfterModelResult | None:
        """Block a no-tool-call exit that never ran the sandbox / pasted a script."""
        if tool_calls:
            return None
        script_dump = self.reject_script_dump_exit and looks_like_script_dump(
            response_text
        )
        sandbox_missing = (
            self.require_sandbox_before_exit and not state["sandbox_run_command"]
        )
        report_missing = (
            self.require_write_report_before_exit
            and not self.mls_task
            and not state["write_report_called"]
        )
        mls_train_missing = self.mls_task and not state["mls_train_ran"]
        if (
            not script_dump
            and not sandbox_missing
            and not report_missing
            and not mls_train_missing
        ):
            return None
        if state["sandbox_stall_retries"] >= self.max_sandbox_stall_retries:
            return None
        state["sandbox_stall_retries"] += 1
        if script_dump:
            return AfterModelResult(
                should_retry=True,
                retry_reason="stall_script_dump_exit",
                inject_message=self.script_dump_nudge_message,
            )
        if sandbox_missing:
            return AfterModelResult(
                should_retry=True,
                retry_reason="stall_sandbox_never_used",
                inject_message=self.sandbox_required_nudge_message,
            )
        if mls_train_missing:
            return AfterModelResult(
                should_retry=True,
                retry_reason="stall_mls_train_missing",
                inject_message=self.mls_train_nudge_message,
            )
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_write_report_missing",
            inject_message=self.write_report_nudge_message,
        )

    def _is_compute_worker_call(self, call: dict) -> bool:
        return call.get("server_name") == self.compute_worker_server

    def _compute_missing_nudge(
        self, state: dict, tool_calls: list
    ) -> AfterModelResult | None:
        if not self.require_compute_worker:
            return None
        if state["compute_worker_dispatched"]:
            return None
        if not state["progressed"]:
            return None
        about_to_exit = not tool_calls
        dispatching_compute_now = any(
            self._is_compute_worker_call(c) for c in tool_calls
        )
        if not about_to_exit and not dispatching_compute_now:
            return None
        if dispatching_compute_now:
            return None
        if state["compute_missing_retries"] >= self.max_compute_missing_retries:
            return None
        state["compute_missing_retries"] += 1
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_compute_missing",
            inject_message=self.compute_missing_nudge_message,
            pop_assistant=bool(tool_calls),
        )

    async def before_llm_call(self, system_prompt, message_history, session):
        state = self._state(session)
        if self.require_task_outputs_before_exit and state["task_output_paths"] is None:
            state["task_output_paths"] = self._paths_in_first_user_message(message_history)
        return system_prompt

    def _paths_in_first_user_message(self, message_history: list) -> list[str]:
        for msg in message_history or []:
            if msg.get("role") != "user":
                continue
            content = msg.get("content")
            if isinstance(content, list):
                content = " ".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            paths = dict.fromkeys(self._output_path_re.findall(str(content or "")))
            return list(paths)
        return []

    def _missing_output_nudge(self, state: dict) -> AfterModelResult | None:
        if not self.require_task_outputs_before_exit or not state["task_output_paths"]:
            return None
        if state["missing_output_retries"] >= self.max_missing_output_retries:
            return None
        missing = _missing_in_container(state["task_output_paths"])
        if not missing:
            return None
        state["missing_output_retries"] += 1
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_missing_outputs",
            inject_message=self.missing_output_nudge_message.format(
                missing=", ".join(missing[:12])
            ),
        )

    def _sandbox_idle_nudge(
        self, state: dict, tool_calls: list
    ) -> AfterModelResult | None:
        if self.sandbox_idle_turns <= 0:
            return None
        if not state["sandbox_created"] or state["sandbox_run_command"]:
            return None
        if any(self._is_sandbox_run_call(c) for c in tool_calls):
            return None
        # The coordinator cannot run code itself: dispatching compute-worker is how
        # it uses the sandbox (and exactly what the nudge asks for).
        if any(c.get("server_name") == self.compute_worker_server for c in tool_calls):
            state["sandbox_run_command"] = True
            state["idle_turns_since_create"] = 0
            return None
        idle = state["idle_turns_since_create"]
        about_to_exit = not tool_calls
        over_idle_budget = idle >= self.sandbox_idle_turns
        if not about_to_exit and not over_idle_budget:
            return None
        if state["sandbox_stall_retries"] >= self.max_sandbox_stall_retries:
            return None
        state["sandbox_stall_retries"] += 1
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_sandbox_idle",
            inject_message=self.sandbox_nudge_message,
            pop_assistant=bool(tool_calls),
        )

    async def after_tool_calls_batch(
        self,
        tool_calls: list,
        results: list,
        session: dict,
    ) -> None:
        state = self._state(session)
        if any(self._is_sandbox_create_call(c) for c in tool_calls):
            state["sandbox_created"] = True
            state["idle_turns_since_create"] = 0
        if any(self._is_sandbox_run_call(c) for c in tool_calls):
            state["sandbox_run_command"] = True
            state["idle_turns_since_create"] = 0
        if any(self._is_write_report_call(c) for c in tool_calls):
            state["write_report_called"] = True
        if any(self._is_mls_train_call(c) for c in tool_calls):
            state["mls_train_ran"] = True

    async def after_turn(
        self,
        turn_count: int,
        message_history: list,
        session: dict,
    ) -> None:
        state = self._state(session)
        if (
            self.sandbox_idle_turns > 0
            and state["sandbox_created"]
            and not state["sandbox_run_command"]
        ):
            state["idle_turns_since_create"] += 1

    async def after_model(
        self,
        llm_output,
        tool_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterModelResult:
        state = self._state(session)

        harbor_result = self._harbor_exit_nudge(state, tool_calls, response_text)
        if harbor_result is not None:
            return harbor_result

        sandbox_result = self._sandbox_idle_nudge(state, tool_calls)
        if sandbox_result is not None:
            return sandbox_result

        compute_missing_result = self._compute_missing_nudge(state, tool_calls)
        if compute_missing_result is not None:
            return compute_missing_result

        # Turn has calls: record whether any constitutes progress, never stall here.
        if tool_calls:
            if any(self._is_compute_worker_call(c) for c in tool_calls):
                state["compute_worker_dispatched"] = True
            if any(self._is_progress_call(c) for c in tool_calls):
                state["progressed"] = True
            return AfterModelResult()

        # Turn has no calls (loop is about to break). Only intervene when the run
        # has never made research progress — that is the unambiguous stall region.
        if state["progressed"]:
            missing = self._missing_output_nudge(state)
            if missing is not None:
                return missing
            return AfterModelResult()  # legitimate completion, let it break

        if state["stall_retries"] >= self.max_stall_retries:
            return AfterModelResult()  # bounded: gave it its chances, let it break

        state["stall_retries"] += 1
        return AfterModelResult(
            should_retry=True,
            retry_reason="stall_no_progress",
            inject_message=self.nudge_message,
        )
