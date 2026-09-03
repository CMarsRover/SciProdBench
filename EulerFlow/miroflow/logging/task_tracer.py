# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
import contextvars
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union
from dataclasses import dataclass
from pydantic import BaseModel, Field
from .span import Span

# -------------------------------------------------------------------------
# Utilities
# -------------------------------------------------------------------------


def utc_iso(ts: Optional[float] = None) -> str:
    if ts is None:
        ts = time.time()
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def event_sourced_mode() -> bool:
    """Whether the tracer stores ONLY the canonical event stream on disk.

    Default **ON** (latest): only ``events`` is written; the legacy
    ``agent_states`` / ``worker_runs`` projections are derived on read via
    ``project_events``. Set ``TRACE_EVENT_SOURCED`` to a falsey value
    (``0``/``false``/``no``/``off``) to restore the dual-write safety net
    (events + legacy projections side by side). Read per call so it can be
    flipped at runtime (e.g. in tests).
    """
    val = os.getenv("TRACE_EVENT_SOURCED")
    if val is None or val.strip() == "":
        return True  # default ON
    return val.strip().lower() not in ("0", "false", "no", "off")


def _ensure_jsonable(x: Any) -> Any:
    """Best-effort JSON conversion. Never raise."""
    try:
        json.dumps(x, ensure_ascii=False)
        return x
    except Exception:
        try:
            return str(x)
        except Exception:
            return "<unserializable>"


# -------------------------------------------------------------------------
# Context Management
# -------------------------------------------------------------------------


@dataclass(frozen=True)
class TaskContextVar:
    task_id: str
    attempt_id: int
    retry_id: int

    def __repr__(self) -> str:
        return f"task_{self.task_id}_attempt_{self.attempt_id}_retry_{self.retry_id}"


# Use default object instead of None to avoid many None checks later
ROOT_CONTEXT = TaskContextVar(task_id="root", attempt_id=0, retry_id=0)

CURRENT_TASK_CONTEXT_VAR: contextvars.ContextVar[TaskContextVar] = (
    contextvars.ContextVar("CURRENT_TASK_CONTEXT_VAR", default=ROOT_CONTEXT)
)


def set_current_task_context_var(task_context_var: TaskContextVar):
    return CURRENT_TASK_CONTEXT_VAR.set(task_context_var)


def reset_current_task_context_var(token):
    CURRENT_TASK_CONTEXT_VAR.reset(token)


def get_current_task_context_var() -> TaskContextVar:
    return CURRENT_TASK_CONTEXT_VAR.get()


# -------------------------------------------------------------------------
# Data Models (Pydantic)
# -------------------------------------------------------------------------


class TaskMeta(BaseModel):
    task_id: str = Field(default_factory=lambda: f"task_{uuid.uuid4().hex[:12]}")
    attempt_id: int = 1
    retry_id: int = 0
    task_description: str = ""
    task_file_name: Optional[Union[str, List[str]]] = None

    status: Literal["pending", "running", "completed", "interrupted", "failed"] = (
        "pending"
    )
    start_time: Optional[str] = None
    end_time: Optional[str] = None

    final_boxed_answer: str = ""
    judge_result: str = ""
    verifier_name: str = ""
    error: Optional[str] = None
    ground_truth: Optional[str] = None

    is_valid_box: Optional[bool] = None
    exceed_max_turn_summary: Optional[str] = None
    used_exceed_max_turn_summaries: bool = False
    previous_retry_ids: List[int] = Field(default_factory=list)
    resumed_from_trace: str = ""
    resumed_message_count: int = 0

    updated_at: str = Field(default_factory=utc_iso)


class AgentStateEntry(BaseModel):
    updated_at: str = Field(default_factory=utc_iso)
    state: Dict[str, Any] = Field(default_factory=dict)


class WorkerRunEntry(BaseModel):
    """A snapshot of one sub-agent invocation (preserved for trajectory export)."""

    run_index: int = 0
    started_at: str = Field(default_factory=utc_iso)
    completed_at: str = Field(default_factory=utc_iso)
    state: Dict[str, Any] = Field(default_factory=dict)


class Event(BaseModel):
    """A single entry in the canonical append-only event stream.

    Structure is encoded by ``parent_span_id`` (call tree, incl. parallel
    worker siblings), timeline by ``seq``, and all content by ``payload``.
    ``agent_states`` / ``worker_runs`` are derived projections of these events
    (see ``project_events``). Event kinds:

    - ``agent_run`` (phase=start/end): one agent invocation boundary.
      start payload ``{subtask}``; end payload ``{status, summary}``.
    - ``message`` (phase=append/pop): one mutation of an agent run's
      ``message_history``. append payload ``{role, content}``; pop payload ``{}``.
      Tool I/O is carried natively: ``tool_use`` blocks live in the assistant
      message, ``tool_result`` blocks in the following user message.
    - ``plan``: a plan snapshot ``{items}``.
    """

    seq: int = 0
    ts: str = Field(default_factory=utc_iso)
    span_id: Optional[str] = None
    parent_span_id: Optional[str] = None
    agent: Optional[str] = None
    run_index: Optional[int] = None
    kind: str = "message"  # agent_run | message | plan
    phase: Optional[str] = None  # start | end | append | pop
    payload: Dict[str, Any] = Field(default_factory=dict)


class TaskLogFile(BaseModel):
    """Represents the structure of the JSON log file."""

    task_meta: TaskMeta = Field(default_factory=TaskMeta)
    current_span: Optional[Span] = None
    # Canonical append-only event stream (authoritative source of truth).
    events: List[Event] = Field(default_factory=list)
    # Legacy projections. Kept written during P0/P1 for backward compatibility;
    # under event-sourced mode (P2) they are derived from ``events`` on read.
    agent_states: Dict[str, AgentStateEntry] = Field(default_factory=dict)
    worker_runs: Dict[str, List[WorkerRunEntry]] = Field(default_factory=dict)
    step_logs: list[Dict[str, Any]] = Field(default_factory=list)


# -------------------------------------------------------------------------
# Tracer Implementation
# -------------------------------------------------------------------------


class TaskTracer:
    """
    Thread-safe, singleton-friendly tracer that manages logs per TaskContext.
    """

    DEFAULT_FLUSH_BATCH_RECORDS = 32

    def __init__(
        self,
        log_path: str | Path = "./logs",
        *,
        flush_batch_records: int = DEFAULT_FLUSH_BATCH_RECORDS,
    ):
        self.log_path = Path(log_path)
        if not self.log_path.exists():
            self.log_path.mkdir(parents=True, exist_ok=True)
        if flush_batch_records < 1:
            raise ValueError("flush_batch_records must be at least 1")
        self._flush_batch_records = int(flush_batch_records)

        self._active_tasks: Dict[str, TaskLogFile] = {}

        # Sequence number tracking: Key -> int (shared by step_logs and events
        # so the two interleave in a single global order).
        self._seq_map: Dict[str, int] = {}

        # Event-sourcing bookkeeping (per context key):
        #   _run_tracker[key][run_span_id] = {
        #       "run_index", "fps": [msg fingerprints], "history_obj"
        #   }
        #   _run_counters[key][agent_name]  = next run_index for that agent
        #   _span_parent[key][span_id]      = parent_span_id (for event tree edges)
        self._run_tracker: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._run_counters: Dict[str, Dict[str, int]] = {}
        self._span_parent: Dict[str, Dict[str, Optional[str]]] = {}

        # Path B (append-only run-dir layout) bookkeeping (per context key):
        #   _trace_dirs[key]      = traces/ directory this key writes the three
        #                           append-only files into. Absent => legacy
        #                           single-file ``{key}.json`` monolith (default).
        #   _events_flushed[key]  = count of events already appended to disk.
        #   _steps_flushed[key]   = count of step_logs already appended to disk.
        self._trace_dirs: Dict[str, Path] = {}
        self._events_flushed: Dict[str, int] = {}
        self._steps_flushed: Dict[str, int] = {}

        # Lock: protects concurrent modification of _active_tasks and _seq_map
        self._data_lock = threading.Lock()

        # Lock: protects file writing to prevent multi-thread file corruption
        # (Although files are isolated by key here, keeping an IO lock is good practice
        # to prevent atomic rename conflicts, or use per-file locks)
        # For simplicity and efficiency, assume different tasks write different files, IO not mutually exclusive.
        pass

    def set_log_path(self, log_path: Path | str) -> None:
        self.log_path = Path(log_path)
        if not self.log_path.exists():
            self.log_path.mkdir(parents=True, exist_ok=True)

    def bind_run_dir(self, traces_dir: Path | str) -> None:
        """Switch the *current* context to the Path B append-only layout.

        Once bound, ``flush``/``finish`` write three files under ``traces_dir``
        (``trajectory.jsonl`` + ``steps.jsonl`` append-only, ``meta.json``
        rewritten) instead of the legacy ``{key}.json`` monolith. Unbound keys
        keep the monolith layout (D4 coexistence). Idempotent per key.

        The runner (RunLayout) resolves the per-run ``traces/`` directory and
        calls this before ``start()``.
        """
        key = self._get_context_key()
        traces_dir = Path(traces_dir)
        traces_dir.mkdir(parents=True, exist_ok=True)
        with self._data_lock:
            self._trace_dirs[key] = traces_dir
            self._events_flushed.setdefault(key, 0)
            self._steps_flushed.setdefault(key, 0)

    def prime_agent_message_history(
        self, node_name: str, message_history: list
    ) -> None:
        """Seed delta tracking when a Path B trace was prefilled from a prior run.

        This does not write events. It tells the in-memory event projector that
        ``message_history`` is already present on disk, so the next
        ``save_agent_states`` appends only new messages. It also continues event
        sequence numbers from the existing trajectory file when possible.
        """
        key = self._get_context_key()
        try:
            from .decorators import CURRENT_SPAN_ID

            run_span_id = CURRENT_SPAN_ID.get()
        except Exception:
            run_span_id = None

        run_key = run_span_id or node_name
        run_index = 0
        max_seq = 0
        # Every agent name's highest run_index already on disk, not just
        # node_name's — a fresh dispatch of any OTHER agent (e.g. a sub-agent
        # the resumed node_name re-invokes) is a brand-new process with its own
        # zeroed _run_counters, so without this it would reuse an old run_index
        # and get silently merged with an unrelated prior run when read back
        # (project_events/load_agent_runs key purely on (agent, run_index)).
        max_run_index_by_agent: Dict[str, int] = {}
        traces_dir = self._trace_dirs.get(key)
        if traces_dir is not None:
            traj = Path(traces_dir) / "trajectory.jsonl"
            if traj.exists():
                try:
                    with open(traj, encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            ev = json.loads(line)
                            max_seq = max(max_seq, int(ev.get("seq") or 0))
                            agent = ev.get("agent")
                            ri = ev.get("run_index")
                            if agent and isinstance(ri, int):
                                max_run_index_by_agent[agent] = max(
                                    max_run_index_by_agent.get(agent, -1), ri
                                )
                            if agent == node_name:
                                run_index = max(run_index, int(ri or 0))
                except Exception:
                    pass

        with self._data_lock:
            self._get_or_create_log(key)
            self._seq_map[key] = max(self._seq_map.get(key, 0), max_seq)
            tracker = self._run_tracker.setdefault(key, {})
            counters = self._run_counters.setdefault(key, {})
            tracker[run_key] = {
                "run_index": run_index,
                "fps": [self._msg_fingerprint(m) for m in (message_history or [])],
                "history_obj": message_history,
            }
            for agent_name, max_ri in max_run_index_by_agent.items():
                counters[agent_name] = max(counters.get(agent_name, 0), max_ri + 1)
            counters[node_name] = max(counters.get(node_name, 0), run_index + 1)

    # ---------- Internal Helpers ----------

    def _get_context_key(self) -> str:
        """Get unique identifier string for current task from ContextVars"""
        ctx = get_current_task_context_var()
        return str(ctx)

    def _get_or_create_log(self, key: str) -> TaskLogFile:
        """Caller must hold self._data_lock"""
        if key not in self._active_tasks:
            self._active_tasks[key] = TaskLogFile()
            self._seq_map[key] = 0
            # Optionally sync ID info in meta
            # self._active_tasks[key].task_meta.task_id = ...
        return self._active_tasks[key]

    def _flush_to_disk(self, key: str, log_obj: TaskLogFile):
        """Serialize object and write to disk. Performs atomic write (Write-Replace)."""
        if not key:
            return

        try:
            payload = log_obj.model_dump_json(indent=2)
        except Exception as e:
            print(f"Error serializing log for {key}: {e}")
            return

        file_path = self.log_path / f"{key}.json"
        temp_path = self.log_path / f"{key}.tmp"

        # Write to temp file then rename for atomicity
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(temp_path, file_path)
        except Exception as e:
            print(f"Error writing log file {file_path}: {e}")

    def _flush_path_b(self, key: str, log_obj: TaskLogFile) -> None:
        """Append-only three-file flush for the Path B run-dir layout.

        - ``trajectory.jsonl`` / ``steps.jsonl``: append only the slices added
          since the last flush (O(1) amortised, no O(n^2) monolith rewrite).
        - ``meta.json``: rewrite the small ``task_meta`` + ``current_span`` doc.

        Cursor bookkeeping and the (tiny) appends run under ``_data_lock`` so
        concurrent flushes for the same key never skip or duplicate a line.
        ``agent_states`` / ``worker_runs`` are never written — they are derived
        from ``events`` on read (Path B is inherently event-sourced on disk).
        """
        traces_dir = self._trace_dirs[key]
        try:
            ev_done = self._events_flushed.get(key, 0)
            st_done = self._steps_flushed.get(key, 0)
            new_events = log_obj.events[ev_done:]
            new_steps = log_obj.step_logs[st_done:]

            if new_events:
                with open(traces_dir / "trajectory.jsonl", "a", encoding="utf-8") as f:
                    for ev in new_events:
                        f.write(ev.model_dump_json() + "\n")
                self._events_flushed[key] = ev_done + len(new_events)

            if new_steps:
                with open(traces_dir / "steps.jsonl", "a", encoding="utf-8") as f:
                    for st in new_steps:
                        f.write(json.dumps(st, ensure_ascii=False, default=str) + "\n")
                self._steps_flushed[key] = st_done + len(new_steps)

            # meta.json: small, mutable (status running->completed, end_time) —
            # rewritten atomically every flush. Serialize task_meta + current_span
            # via pydantic's own dump (TaskLogFile knows how to encode Span, which
            # is not itself a BaseModel — a manual .model_dump() on it would fail).
            meta_json = log_obj.model_dump_json(
                indent=2, include={"task_meta", "current_span"}
            )
            meta_path = traces_dir / "meta.json"
            tmp_path = traces_dir / "meta.json.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.write(meta_json)
            os.replace(tmp_path, meta_path)
        except Exception as e:
            print(f"Error writing Path B trace files for {key}: {e}")

    def _do_flush(self, key: str, log_obj: TaskLogFile) -> None:
        """Dispatch to the bound layout: Path B run-dir vs legacy monolith."""
        if key in self._trace_dirs:
            self._flush_path_b(key, log_obj)
        else:
            self._flush_to_disk(key, log_obj)

    def flush(self):
        """
        Manually flush current task's log to disk.
        """
        key = self._get_context_key()

        with self._data_lock:
            if key not in self._active_tasks:
                return
            log_obj = self._active_tasks[key]
            # Path B appends are tiny — do them under the lock so the per-key
            # write cursor stays consistent. The legacy monolith dump is large,
            # so for that path we only grab the reference and serialize outside.
            if key in self._trace_dirs:
                self._flush_path_b(key, log_obj)
                return

        # Legacy monolith: perform (large) IO outside the lock.
        self._flush_to_disk(key, log_obj)

    def _pending_trace_records_unlocked(self, key: str) -> int:
        """Return Path B event/step records not yet appended to disk."""
        log_obj = self._active_tasks.get(key)
        if log_obj is None or key not in self._trace_dirs:
            return 0
        return max(0, len(log_obj.events) - self._events_flushed.get(key, 0)) + max(
            0, len(log_obj.step_logs) - self._steps_flushed.get(key, 0)
        )

    def pending_trace_records(self) -> int:
        """Number of current-context Path B records intentionally buffered.

        With the default batch size, at most 31 records remain after a public
        recording call returns. A hard termination inside the call that adds
        record 32 can lose that full 32-record batch. Explicit ``flush`` and
        ``finish`` always persist the full tail.
        """
        key = self._get_context_key()
        with self._data_lock:
            return self._pending_trace_records_unlocked(key)

    def _flush_path_b_if_needed_unlocked(self, key: str) -> None:
        """Flush a full Path B batch while the caller holds ``_data_lock``."""
        if (
            key in self._trace_dirs
            and self._pending_trace_records_unlocked(key)
            >= self._flush_batch_records
        ):
            self._flush_path_b(key, self._active_tasks[key])

    def flush_if_needed(self) -> None:
        """Flush Path B only when its bounded record batch is full.

        The legacy monolith keeps its historical immediate-flush behaviour.
        This method deliberately uses a record bound rather than a timer: no
        background thread is required, and the crash-loss window is explicit.
        """
        key = self._get_context_key()
        with self._data_lock:
            if key not in self._active_tasks:
                return
            if key in self._trace_dirs:
                self._flush_path_b_if_needed_unlocked(key)
                return
            log_obj = self._active_tasks[key]

        self._flush_to_disk(key, log_obj)

    # ---------- Lifecycle ----------

    def start(self) -> None:
        key = self._get_context_key()
        with self._data_lock:
            log_file = self._get_or_create_log(key)
            log_file.task_meta.status = "running"
            log_file.task_meta.start_time = utc_iso()
            log_file.task_meta.updated_at = utc_iso()

        # Lifecycle start must create meta.json immediately for discovery and
        # crash recovery even though no JSONL records exist yet.
        self.flush()

    # TODO: is 'interrupted' status being used?
    def finish(
        self,
        status: Literal["completed", "interrupted", "failed"] = "completed",
        *,
        error: Optional[str] = None,
    ) -> None:
        key = self._get_context_key()

        # 1. Update final status
        with self._data_lock:
            if key not in self._active_tasks:
                return  # Never even started

            log_file = self._active_tasks[key]
            log_file.task_meta.status = status
            log_file.task_meta.end_time = utc_iso()
            log_file.task_meta.updated_at = utc_iso()
            if error is not None:
                log_file.task_meta.error = error

        # 2. Final forced flush
        if key in self._active_tasks:
            self._do_flush(key, self._active_tasks[key])

        # 3. [Key fix] Clean up memory to prevent memory leak
        with self._data_lock:
            if key in self._active_tasks:
                del self._active_tasks[key]
            if key in self._seq_map:
                del self._seq_map[key]
            self._run_tracker.pop(key, None)
            self._run_counters.pop(key, None)
            self._span_parent.pop(key, None)
            self._trace_dirs.pop(key, None)
            self._events_flushed.pop(key, None)
            self._steps_flushed.pop(key, None)

    # ---------- Meta & State ----------

    def update_task_meta(self, patch: Dict[str, Any]) -> None:
        key = self._get_context_key()
        with self._data_lock:
            log_file = self._get_or_create_log(key)
            for k, v in patch.items():
                if hasattr(log_file.task_meta, k):
                    setattr(log_file.task_meta, k, _ensure_jsonable(v))
            log_file.task_meta.updated_at = utc_iso()
        self.flush()

    def save_agent_states(self, node_name: str, states: Dict[str, Any]) -> None:
        key = self._get_context_key()
        now = utc_iso()
        with self._data_lock:
            log_file = self._get_or_create_log(key)

            # Legacy projections (agent_states / worker_runs). Skipped under
            # event-sourced mode (P2) — they are derived from `events` on read,
            # so storing them too would duplicate the message content on disk.
            if not event_sourced_mode():
                # Archive completed worker runs (when state contains "summary")
                if (
                    node_name != "main_agent"
                    and "summary" in states
                    and states["summary"]
                ):
                    if node_name not in log_file.worker_runs:
                        log_file.worker_runs[node_name] = []
                    run_index = len(log_file.worker_runs[node_name])
                    prev_entry = log_file.agent_states.get(node_name)
                    started_at = prev_entry.updated_at if prev_entry else now
                    log_file.worker_runs[node_name].append(
                        WorkerRunEntry(
                            run_index=run_index,
                            started_at=started_at,
                            completed_at=now,
                            state=_ensure_jsonable(states),
                        )
                    )

                log_file.agent_states[node_name] = AgentStateEntry(
                    updated_at=now,
                    state=_ensure_jsonable(states),
                )

            # Canonical event stream: emit agent_run / message-delta events from
            # this same chokepoint so `events` stays the single source of truth
            # in BOTH modes.
            self._emit_state_events(log_file, key, node_name, states)
            path_b_bound = key in self._trace_dirs
        if not path_b_bound:
            self.flush_if_needed()

    # ---------- Event stream (canonical source of truth) ----------

    @staticmethod
    def _msg_fingerprint(msg: Any) -> str:
        """Stable hash of one message, for append/pop delta detection."""
        try:
            blob = json.dumps(msg, sort_keys=True, ensure_ascii=False, default=str)
        except Exception:
            blob = str(msg)
        return hashlib.md5(blob.encode("utf-8", "replace")).hexdigest()

    def _append_event(self, log_file: TaskLogFile, key: str, **fields: Any) -> None:
        """Append one Event with the next shared sequence number.

        Caller must hold ``self._data_lock``.
        """
        self._seq_map[key] = self._seq_map.get(key, 0) + 1
        payload = fields.pop("payload", None) or {}
        log_file.events.append(
            Event(seq=self._seq_map[key], payload=_ensure_jsonable(payload), **fields)
        )
        self._flush_path_b_if_needed_unlocked(key)

    def _emit_state_events(
        self, log_file: TaskLogFile, key: str, node_name: str, states: Dict[str, Any]
    ) -> None:
        """Translate one ``save_agent_states`` snapshot into stream events.

        Emits ``agent_run`` boundaries and ``message`` append/pop deltas.
        Caller must hold ``self._data_lock``.
        """
        try:
            from .decorators import CURRENT_SPAN_ID

            run_span_id = CURRENT_SPAN_ID.get()
        except Exception:
            run_span_id = None

        # Run identity: the agent's run span disambiguates parallel same-named
        # workers (each concurrent run owns a distinct span). Fall back to node
        # name when no span context is active.
        run_key = run_span_id or node_name
        parent_span_id = self._span_parent.get(key, {}).get(run_span_id)

        tracker = self._run_tracker.setdefault(key, {})
        counters = self._run_counters.setdefault(key, {})

        rt = tracker.get(run_key)
        if rt is None:
            run_index = counters.get(node_name, 0)
            counters[node_name] = run_index + 1
            rt = {"run_index": run_index, "fps": [], "history_obj": None}
            tracker[run_key] = rt
            subtask = ""
            ic = states.get("input_ctx")
            if isinstance(ic, dict):
                subtask = ic.get("task_description", "") or ""
            self._append_event(
                log_file,
                key,
                kind="agent_run",
                phase="start",
                span_id=run_span_id,
                parent_span_id=parent_span_id,
                agent=node_name,
                run_index=run_index,
                payload={"subtask": subtask},
            )
        run_index = rt["run_index"]

        if "message_history" in states:
            mh = states.get("message_history") or []
            old_fps = rt["fps"]
            old_len = len(old_fps)
            if rt.get("history_obj") is mh and len(mh) > len(old_fps):
                # The production agent mutates one list in place. A strict
                # length increase is its ordinary append-only path, so only
                # serialize/hash the new suffix. Rollback, replacement,
                # length-preserving in-place edits, and copied histories take
                # the full reconciliation path below.
                prefix = len(old_fps)
                suffix_fps = [
                    self._msg_fingerprint(message) for message in mh[prefix:]
                ]
                old_fps.extend(suffix_fps)
                new_fps = old_fps
            else:
                new_fps = [self._msg_fingerprint(message) for message in mh]
                prefix = 0
                while (
                    prefix < len(old_fps)
                    and prefix < len(new_fps)
                    and old_fps[prefix] == new_fps[prefix]
                ):
                    prefix += 1
            # Pops: messages present last time but gone now (e.g. rollback).
            for _ in range(old_len - prefix):
                self._append_event(
                    log_file,
                    key,
                    kind="message",
                    phase="pop",
                    span_id=run_span_id,
                    parent_span_id=parent_span_id,
                    agent=node_name,
                    run_index=run_index,
                )
            # Appends: new messages since last snapshot.
            for m in mh[prefix:]:
                payload = dict(m) if isinstance(m, dict) else {"content": m}
                self._append_event(
                    log_file,
                    key,
                    kind="message",
                    phase="append",
                    span_id=run_span_id,
                    parent_span_id=parent_span_id,
                    agent=node_name,
                    run_index=run_index,
                    payload=payload,
                )
            rt["fps"] = new_fps
            rt["history_obj"] = mh

        if states.get("summary"):
            self._append_event(
                log_file,
                key,
                kind="agent_run",
                phase="end",
                span_id=run_span_id,
                parent_span_id=parent_span_id,
                agent=node_name,
                run_index=run_index,
                payload={
                    "status": "done",
                    "summary": states.get("summary"),
                    "summary_prompt": states.get("summary_prompt"),
                },
            )

    def emit_plan(self, items: Any) -> None:
        """Record a plan snapshot as a stream event (optional, used for the
        plan timeline). Safe no-op if called outside a task context."""
        key = self._get_context_key()
        with self._data_lock:
            log_file = self._get_or_create_log(key)
            self._append_event(
                log_file, key, kind="plan", phase=None, payload={"items": items}
            )

    def set_current_span(self, current_span: Span) -> None:
        key = self._get_context_key()
        with self._data_lock:
            log_file = self._get_or_create_log(key)
            log_file.current_span = (
                current_span  # Assumes Span is Pydantic model or jsonable
            )
        # Disabled for performance - data will be written in finish()
        # self.flush()

    # ---------- Logging ----------

    def append_step_event(self, event: Dict[str, Any]) -> None:
        key = self._get_context_key()
        ev = dict(event)
        ev.setdefault("ts", utc_iso())

        with self._data_lock:
            log_file = self._get_or_create_log(key)

            # Generate incrementing sequence number
            self._seq_map[key] += 1
            ev["seq"] = self._seq_map[key]

            log_file.step_logs.append(_ensure_jsonable(ev))

            # Record span tree edges so emitted content events can carry a
            # parent_span_id (links message/agent_run events to the call tree).
            if ev.get("type") == "span_start" and ev.get("span_id"):
                self._span_parent.setdefault(key, {})[ev["span_id"]] = ev.get(
                    "parent_span_id"
                )
            self._flush_path_b_if_needed_unlocked(key)

        # Flushing on every log is poor performance in high-frequency scenarios
        # For extreme performance, set threshold or only flush on finish
        # Disabled for performance - data will be written in finish()
        # self.flush()

    def log(
        self,
        msg: str,
        *args: Any,
        level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO",
        span_id: Optional[str] = None,
        node_id: Optional[str] = None,
        step_id: Optional[int] = None,
        data: Optional[Dict[str, Any]] = None,
        where: Optional[Dict[str, Any]] = None,
        exc_info: Any = None,
        **extra: Any,
    ) -> None:
        if args:
            try:
                msg = msg % args
            except Exception:
                msg = " ".join([msg, *(str(arg) for arg in args)])

        payload = {"type": f"log_{level.lower()}", "msg": msg}
        # Only add non-empty fields to keep logs clean
        if span_id:
            payload["span_id"] = span_id
        if node_id:
            payload["node_id"] = node_id
        if step_id:
            payload["step_id"] = step_id
        if data:
            payload["data"] = data
        if where:
            payload["where"] = where
        if exc_info:
            if exc_info is True:
                exc_info = sys.exc_info()
            if isinstance(exc_info, tuple):
                payload["traceback"] = "".join(traceback.format_exception(*exc_info))
            else:
                payload["traceback"] = str(exc_info)
        if extra:
            payload["extra"] = _ensure_jsonable(extra)

        self.append_step_event(payload)

    def debug(self, msg: str, *args: Any, **kwargs) -> None:
        self.log(msg, *args, level="DEBUG", **kwargs)

    def info(self, msg: str, *args: Any, **kwargs) -> None:
        self.log(msg, *args, level="INFO", **kwargs)

    def warning(self, msg: str, *args: Any, **kwargs) -> None:
        self.log(msg, *args, level="WARNING", **kwargs)

    def error(self, msg: str, *args: Any, **kwargs) -> None:
        self.log(msg, *args, level="ERROR", **kwargs)


# -------------------------------------------------------------------------
# Projections — derive legacy shapes from the canonical event stream
# -------------------------------------------------------------------------


def _ev_get(ev: Any, field: str, default: Any = None) -> Any:
    """Read a field from an Event model or a plain dict (disk JSON)."""
    if isinstance(ev, dict):
        return ev.get(field, default)
    return getattr(ev, field, default)


def project_events(
    events: List[Any], step_logs: Optional[List[Any]] = None
) -> Dict[str, Any]:
    """Rebuild ``{agent_states, worker_runs, step_logs}`` by replaying the
    canonical event stream. Pure function; ``events`` may be ``Event`` models
    or plain dicts. Mirrors the legacy ``save_agent_states`` semantics:
    ``agent_states`` is each agent's latest run; ``worker_runs`` archives every
    completed (summary-bearing) non-main run.
    """
    runs: Dict[tuple, Dict[str, Any]] = {}
    order: List[tuple] = []

    def _run(agent: Any, ri: Any, ts: Any) -> Dict[str, Any]:
        rk = (agent, ri)
        if rk not in runs:
            runs[rk] = {
                "mh": [],
                "summary": None,
                "summary_prompt": None,
                "started_at": ts,
                "completed_at": None,
            }
            order.append(rk)
        return runs[rk]

    for ev in events or []:
        kind = _ev_get(ev, "kind")
        agent = _ev_get(ev, "agent")
        ri = _ev_get(ev, "run_index")
        phase = _ev_get(ev, "phase")
        ts = _ev_get(ev, "ts")
        payload = _ev_get(ev, "payload") or {}
        if kind == "agent_run" and phase == "start":
            _run(agent, ri, ts)
        elif kind == "message":
            r = _run(agent, ri, ts)
            if phase == "append":
                r["mh"].append(
                    {"role": payload.get("role"), "content": payload.get("content")}
                )
            elif phase == "pop" and r["mh"]:
                r["mh"].pop()
        elif kind == "agent_run" and phase == "end":
            r = _run(agent, ri, ts)
            r["summary"] = payload.get("summary")
            r["summary_prompt"] = payload.get("summary_prompt")
            r["completed_at"] = ts

    agent_states: Dict[str, Any] = {}
    worker_runs: Dict[str, List[Any]] = {}
    last_ri: Dict[str, int] = {}

    for agent, ri in order:
        r = runs[(agent, ri)]
        state: Dict[str, Any] = {"message_history": r["mh"]}
        if r["summary"]:
            state["summary"] = r["summary"]
        if r["summary_prompt"]:
            state["summary_prompt"] = r["summary_prompt"]
        updated_at = r["completed_at"] or r["started_at"] or utc_iso()
        ri_val = ri if isinstance(ri, int) else 0
        if agent is not None and (agent not in last_ri or ri_val >= last_ri[agent]):
            last_ri[agent] = ri_val
            agent_states[agent] = {"updated_at": updated_at, "state": state}
        if agent and agent != "main_agent" and r["summary"]:
            worker_runs.setdefault(agent, []).append(
                {
                    "run_index": ri_val,
                    "started_at": r["started_at"] or updated_at,
                    "completed_at": r["completed_at"] or updated_at,
                    "state": state,
                }
            )

    return {
        "agent_states": agent_states,
        "worker_runs": worker_runs,
        "step_logs": list(step_logs or []),
    }


def load_agent_runs(trace_dir: "Path | str", agent_name: str) -> List[Dict[str, Any]]:
    """Every recorded run of one agent name in a trace, oldest first.

    Unlike ``project_events`` (which keeps only the *latest* run_index per
    agent name — fine for ``main_agent``, which has exactly one run per task,
    but wrong for parallel sub-agent calls where several ``agent-worker``
    runs share the same name), this returns each run separately as
    ``{run_index, task_description, message_history}``. Used to recover a
    sub-agent's own partial progress when resuming a dangling tool_use (the
    parent called it but the process was killed before it returned).
    """
    data = load_task_log(Path(trace_dir))
    events = data.get("events") or []

    runs: Dict[int, Dict[str, Any]] = {}
    for ev in events:
        if _ev_get(ev, "agent") != agent_name:
            continue
        ri = _ev_get(ev, "run_index")
        ri = ri if isinstance(ri, int) else 0
        r = runs.setdefault(
            ri, {"run_index": ri, "task_description": "", "message_history": []}
        )
        kind = _ev_get(ev, "kind")
        phase = _ev_get(ev, "phase")
        payload = _ev_get(ev, "payload") or {}
        if kind == "agent_run" and phase == "start":
            r["task_description"] = payload.get("subtask", "")
        elif kind == "message":
            if phase == "append":
                r["message_history"].append(
                    {"role": payload.get("role"), "content": payload.get("content")}
                )
            elif phase == "pop" and r["message_history"]:
                r["message_history"].pop()

    return [runs[k] for k in sorted(runs)]


def ensure_legacy_shape(data: Dict[str, Any]) -> Dict[str, Any]:
    """Fill ``agent_states``/``worker_runs`` from ``events`` when they are absent
    (event-sourced / P2 logs). Mutates and returns ``data``. No-op for legacy
    logs that already carry ``agent_states``. Works on a dict from disk JSON or
    an in-memory ``TaskLogFile.model_dump()``.
    """
    events = data.get("events") or []
    if events and not data.get("agent_states"):
        derived = project_events(events, data.get("step_logs"))
        data["agent_states"] = derived["agent_states"]
        data["worker_runs"] = derived["worker_runs"]
    return data


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    """Read a JSON-lines file into a list of dicts. Missing file => []. Blank
    and malformed lines are skipped (a half-written trailing line during a live
    run must not abort the whole load)."""
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
    return out


def _is_traces_dir(p: Path) -> bool:
    """A Path B ``traces/`` dir is identified by ``meta.json`` (written on every
    flush, including ``start()``). ``trajectory.jsonl`` / ``steps.jsonl`` may be
    empty or absent (e.g. a run with only step logs and no events yet)."""
    return (
        (p / "meta.json").exists()
        or (p / "trajectory.jsonl").exists()
        or (p / "steps.jsonl").exists()
    )


def _resolve_traces_dir(p: Path) -> Optional[Path]:
    """Resolve the Path B ``traces/`` directory from a path that may be the
    traces dir itself or a run dir containing it. ``None`` if neither is one."""
    if _is_traces_dir(p):
        return p
    if (p / "traces").is_dir() and _is_traces_dir(p / "traces"):
        return p / "traces"
    return None


def _load_from_traces_dir(traces_dir: Path) -> Dict[str, Any]:
    """Reassemble the legacy ``TaskLogFile`` shape from the Path B three files.

    The reconstructed ``events`` list is byte-for-byte the in-memory stream the
    tracer appended (each line is one ``Event.model_dump_json()``); this is the
    load-side half of the §4.2 round-trip invariant.
    """
    meta: Dict[str, Any] = {}
    meta_path = traces_dir / "meta.json"
    if meta_path.exists():
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            meta = {}
    data: Dict[str, Any] = {
        "task_meta": meta.get("task_meta", {}),
        "current_span": meta.get("current_span"),
        "events": _read_jsonl(traces_dir / "trajectory.jsonl"),
        "step_logs": _read_jsonl(traces_dir / "steps.jsonl"),
    }
    return ensure_legacy_shape(data)


def load_task_log(path: "Path | str") -> Dict[str, Any]:
    """Load a task log into the legacy shape regardless of how it was written.

    Accepts (discovery layer collapsed in — §4.3):
      - a Path B ``traces/`` dir or a run dir containing it → reassembled from
        ``trajectory.jsonl`` + ``steps.jsonl`` + ``meta.json``;
      - a run/log dir holding a single ``task_*.json`` monolith → that file;
      - an explicit ``{key}.json`` monolith file → as-is.

    Event-sourced inputs (events present, ``agent_states`` absent/empty) get
    ``agent_states``/``worker_runs`` filled via ``project_events``; truly legacy
    inputs (no events) are returned unchanged.
    """
    p = Path(path)
    if p.is_dir():
        traces_dir = _resolve_traces_dir(p)
        if traces_dir is not None:
            return _load_from_traces_dir(traces_dir)
        # Old layout: a run/log dir with a flat monolith. Pick the single
        # task_*.json (consumers that need to enumerate attempts glob upstream).
        candidates = sorted(p.glob("task_*.json"))
        if not candidates:
            raise FileNotFoundError(
                f"No Path B traces/ nor task_*.json found under directory: {p}"
            )
        p = candidates[0]

    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    return ensure_legacy_shape(data)


def update_meta(run_dir: "Path | str", patch: Dict[str, Any]) -> Dict[str, Any]:
    """Read-modify-write the Path B ``meta.json`` ``task_meta`` (writer helper).

    ``load_task_log`` is read-only, so consumers that mutate ``task_meta`` (e.g.
    ``eval_utils.update_log_with_evaluation`` writing judge results) go through
    this instead. Resolves ``meta.json`` from a traces dir or its parent run dir
    (creating ``traces/meta.json`` if absent). Returns the new meta document.
    """
    rd = Path(run_dir)
    if (rd / "meta.json").exists():
        meta_path = rd / "meta.json"
    elif (rd / "traces" / "meta.json").exists():
        meta_path = rd / "traces" / "meta.json"
    elif rd.name == "traces" or (rd / "trajectory.jsonl").exists():
        meta_path = rd / "meta.json"
    else:
        meta_path = rd / "traces" / "meta.json"

    meta_path.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {}
    if meta_path.exists():
        try:
            with open(meta_path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    task_meta = data.get("task_meta")
    if not isinstance(task_meta, dict):
        task_meta = {}
    for k, v in patch.items():
        task_meta[k] = _ensure_jsonable(v)
    task_meta["updated_at"] = utc_iso()
    data["task_meta"] = task_meta

    tmp_path = meta_path.with_name(meta_path.name + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    os.replace(tmp_path, meta_path)
    return data


# -------------------------------------------------------------------------
# Singleton Management
# -------------------------------------------------------------------------

_SINGLETON_LOCK = threading.Lock()
_SINGLETON: Optional[TaskTracer] = None


def set_tracer(log_path: Path):
    global _SINGLETON
    with _SINGLETON_LOCK:
        if _SINGLETON is None:
            _SINGLETON = TaskTracer(log_path)
        else:
            _SINGLETON.set_log_path(log_path)


def get_tracer() -> TaskTracer:
    global _SINGLETON
    if _SINGLETON is None:
        with _SINGLETON_LOCK:
            # Double-check locking
            if _SINGLETON is None:
                _SINGLETON = TaskTracer()
    return _SINGLETON
