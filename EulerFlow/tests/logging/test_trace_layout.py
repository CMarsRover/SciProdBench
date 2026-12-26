# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Round-trip tests for the append-only trace directory.

The §4.2 load-bearing invariant: the ``events`` list read back from the on-disk
``traces/`` three-file layout must be byte-for-byte identical to the in-memory
tracer's event stream. These tests synthesise events, flush them to the three
files (``trajectory.jsonl`` / ``steps.jsonl`` / ``meta.json``), reload via
``load_task_log``, and compare against the in-memory ``TaskLogFile``.
"""

from __future__ import annotations

import json

import pytest

from miroflow.logging.task_tracer import (
    TaskContextVar,
    TaskTracer,
    load_task_log,
    project_events,
    set_current_task_context_var,
    update_meta,
)
from miroflow.logging.decorators import CURRENT_SPAN_ID


# --------------------------------------------------------------------------
# Helpers (mirror tests/logging/test_trace_events.py call-site simulation)
# --------------------------------------------------------------------------

def _asst(text: str, tool: str | None = None) -> dict:
    content: list = [{"type": "text", "text": text}]
    if tool:
        content.append({"type": "tool_use", "name": tool, "input": {"q": text}})
    return {"role": "assistant", "content": content}


def _tool_result(text: str) -> dict:
    return {"role": "user", "content": [{"type": "tool_result", "content": text}]}


def _save(tracer: TaskTracer, node: str, span_id: str, states: dict) -> None:
    token = CURRENT_SPAN_ID.set(span_id)
    try:
        tracer.save_agent_states(node, states)
    finally:
        CURRENT_SPAN_ID.reset(token)


def _simulate_run(
    tracer: TaskTracer,
    node: str,
    span_id: str,
    turns: list[tuple[dict, dict | None]],
    summary: str | None,
    subtask: str = "do research",
) -> None:
    ctx = {"task_description": subtask}
    mh: list[dict] = []
    _save(tracer, node, span_id, {"input_ctx": ctx})
    for asst, tool_res in turns:
        mh.append(asst)
        _save(tracer, node, span_id, {"input_ctx": ctx, "message_history": list(mh)})
        if tool_res is not None:
            mh.append(tool_res)
            _save(tracer, node, span_id, {"input_ctx": ctx, "message_history": list(mh)})
    final = {"message_history": list(mh)}
    if summary is not None:
        final["summary"] = summary
        final["summary_prompt"] = "SP"
    _save(tracer, node, span_id, final)


@pytest.fixture
def tracer(tmp_path, request):
    set_current_task_context_var(
        TaskContextVar(
            task_id=request.node.name.replace("[", "_").replace("]", ""),
            attempt_id=1,
            retry_id=0,
        )
    )
    return TaskTracer(tmp_path / "log_root")


def _mh(state_entry) -> list:
    st = state_entry["state"] if isinstance(state_entry, dict) else state_entry.state
    return st.get("message_history", [])


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------

def test_three_files_written_and_byte_identical_events(tracer, tmp_path):
    """Bind a run dir → three append-only files appear; reloaded events are
    byte-identical to the in-memory stream (the §4.2 invariant)."""
    traces_dir = tmp_path / "runs" / "t1" / "run1" / "traces"
    tracer.bind_run_dir(traces_dir)
    tracer.start()

    tracer.append_step_event({"type": "span_start", "span_id": "sp_main", "parent_span_id": None})
    _simulate_run(tracer, "main_agent", "sp_main",
                  [(_asst("plan", tool="execute_subtask"), _tool_result("ws"))], summary="ans")
    tracer.append_step_event({"type": "span_start", "span_id": "sp_w0", "parent_span_id": "sp_main"})
    _simulate_run(tracer, "agent-worker", "sp_w0",
                  [(_asst("q", tool="search"), _tool_result("r"))], summary="wf")

    key = tracer._get_context_key()
    mem = tracer._active_tasks[key]
    mem_events = [e.model_dump(mode="json") for e in mem.events]
    mem_steps = [json.loads(json.dumps(s, default=str)) for s in mem.step_logs]

    tracer.finish("completed")

    # Three files exist
    assert (traces_dir / "trajectory.jsonl").exists()
    assert (traces_dir / "steps.jsonl").exists()
    assert (traces_dir / "meta.json").exists()
    # Directory-based traces never write legacy projections to disk.
    assert not (traces_dir / "agent_states.json").exists()

    # Byte-identical events on raw jsonl read
    raw_events = [
        json.loads(l) for l in (traces_dir / "trajectory.jsonl").read_text("utf-8").splitlines() if l.strip()
    ]
    assert raw_events == mem_events
    raw_steps = [
        json.loads(l) for l in (traces_dir / "steps.jsonl").read_text("utf-8").splitlines() if l.strip()
    ]
    assert raw_steps == mem_steps

    # load_task_log reassembles equivalently + derives legacy projections
    loaded = load_task_log(traces_dir)
    assert loaded["events"] == mem_events
    assert loaded["step_logs"] == mem_steps
    assert loaded["task_meta"]["status"] == "completed"

    proj = project_events(mem.events)
    assert set(loaded["agent_states"]) == set(proj["agent_states"])
    assert _mh(loaded["agent_states"]["agent-worker"]) == _mh(proj["agent_states"]["agent-worker"])
    assert len(loaded["worker_runs"]["agent-worker"]) == 1


def test_load_task_log_accepts_run_dir_not_just_traces(tracer, tmp_path):
    """A run dir containing traces/ resolves the same as the traces dir."""
    run_dir = tmp_path / "runs" / "t2" / "run1"
    tracer.bind_run_dir(run_dir / "traces")
    tracer.start()
    _simulate_run(tracer, "main_agent", "sp_m",
                  [(_asst("x", tool="search"), _tool_result("s"))], summary="ans")
    key = tracer._get_context_key()
    mem_events = [e.model_dump(mode="json") for e in tracer._active_tasks[key].events]
    tracer.finish("completed")

    from_run = load_task_log(run_dir)
    from_traces = load_task_log(run_dir / "traces")
    assert from_run["events"] == mem_events
    assert from_run["events"] == from_traces["events"]


def test_incremental_append_no_duplication_across_flushes(tracer, tmp_path):
    """Multiple flushes must append only new lines (O(1)), never rewrite/dup."""
    traces_dir = tmp_path / "tr"
    tracer.bind_run_dir(traces_dir)
    tracer.start()

    _save(tracer, "main_agent", "sp_m", {"input_ctx": {"task_description": "t"}})
    tracer.flush()
    after_first = (traces_dir / "trajectory.jsonl").read_text("utf-8").count("\n")

    _save(tracer, "main_agent", "sp_m",
          {"input_ctx": {"task_description": "t"}, "message_history": [_asst("hello")]})
    tracer.flush()
    after_second = (traces_dir / "trajectory.jsonl").read_text("utf-8").count("\n")

    key = tracer._get_context_key()
    mem_n = len(tracer._active_tasks[key].events)
    assert after_second == mem_n
    assert after_second > after_first
    # Re-flush with no new events must not add lines
    tracer.flush()
    assert (traces_dir / "trajectory.jsonl").read_text("utf-8").count("\n") == after_second


def test_meta_json_serializes_current_span(tracer, tmp_path):
    """Regression: current_span is a dataclass (not a BaseModel) — meta.json must
    serialize it via pydantic's own dump, not a manual .model_dump() on the Span."""
    from miroflow.logging.span import Span

    traces_dir = tmp_path / "tr"
    tracer.bind_run_dir(traces_dir)
    tracer.start()
    tracer.set_current_span(Span(span_id="sp_1", name="main", parent_span_id=None,
                                 task_id="t", attempt_id=1, retry_id=0))
    _simulate_run(tracer, "main_agent", "sp_1",
                  [(_asst("x", tool="search"), _tool_result("s"))], summary="ans")
    tracer.finish("completed")

    meta = json.loads((traces_dir / "meta.json").read_text("utf-8"))
    assert meta["current_span"]["span_id"] == "sp_1"
    assert meta["current_span"]["name"] == "main"
    loaded = load_task_log(traces_dir)
    assert loaded["current_span"]["span_id"] == "sp_1"
    assert loaded["task_meta"]["status"] == "completed"


def test_meta_json_rewritten_status_transition(tracer, tmp_path):
    """meta.json reflects the running->completed transition (small rewrite)."""
    traces_dir = tmp_path / "tr"
    tracer.bind_run_dir(traces_dir)
    tracer.start()
    meta_running = json.loads((traces_dir / "meta.json").read_text("utf-8"))
    assert meta_running["task_meta"]["status"] == "running"

    _simulate_run(tracer, "main_agent", "sp_m",
                  [(_asst("x", tool="search"), _tool_result("s"))], summary="ans")
    tracer.finish("completed")
    meta_done = json.loads((traces_dir / "meta.json").read_text("utf-8"))
    assert meta_done["task_meta"]["status"] == "completed"
    assert meta_done["task_meta"]["end_time"]


def test_update_meta_writer_helper(tracer, tmp_path):
    """update_meta patches task_meta in place without touching the jsonl files."""
    traces_dir = tmp_path / "runs" / "t3" / "run1" / "traces"
    tracer.bind_run_dir(traces_dir)
    tracer.start()
    _simulate_run(tracer, "main_agent", "sp_m",
                  [(_asst("x", tool="search"), _tool_result("s"))], summary="ans")
    tracer.finish("completed")

    traj_before = (traces_dir / "trajectory.jsonl").read_text("utf-8")
    run_dir = traces_dir.parent
    update_meta(run_dir, {"judge_result": "CORRECT", "verifier_name": "llm_judge"})

    meta = json.loads((traces_dir / "meta.json").read_text("utf-8"))
    assert meta["task_meta"]["judge_result"] == "CORRECT"
    assert meta["task_meta"]["verifier_name"] == "llm_judge"
    assert meta["task_meta"]["status"] == "completed"  # preserved
    # jsonl untouched
    assert (traces_dir / "trajectory.jsonl").read_text("utf-8") == traj_before
    # visible through load_task_log
    assert load_task_log(run_dir)["task_meta"]["judge_result"] == "CORRECT"


def test_unbound_key_keeps_legacy_monolith(tracer):
    """Without bind_run_dir the tracer keeps writing {key}.json."""
    tracer.start()
    _simulate_run(tracer, "main_agent", "sp_m",
                  [(_asst("x", tool="search"), _tool_result("s"))], summary="ans")
    key = tracer._get_context_key()
    tracer.finish("completed")
    monolith = tracer.log_path / f"{key}.json"
    assert monolith.exists()
    loaded = load_task_log(monolith)
    assert loaded["task_meta"]["status"] == "completed"
