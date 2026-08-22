# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Equivalence tests for the canonical event stream (P0).

Because ``save_agent_states`` dual-writes both the legacy ``agent_states`` /
``worker_runs`` and the new ``events`` stream into the same ``TaskLogFile``, the
tracer is its own oracle: ``project_events(log.events)`` must reproduce the same
``message_history`` (and worker-run grouping) that the legacy path recorded.

Covers single worker, 4 sequential worker calls, parallel same-named workers,
a truncated worker, rollback (pop), and the ``load_task_log`` round-trip used by
the P2 disk-dedup path.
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
)
from miroflow.logging.decorators import CURRENT_SPAN_ID


# --------------------------------------------------------------------------
# Helpers — simulate the four ``save_agent_states`` call sites of the agent loop
# (iterative_agent_with_rollback.py:83 / 175 / 296 / 333).
# --------------------------------------------------------------------------


def _asst(text: str, tool: str | None = None) -> dict:
    content: list = [{"type": "text", "text": text}]
    if tool:
        content.append({"type": "tool_use", "name": tool, "input": {"q": text}})
    return {"role": "assistant", "content": content}


def _tool_result(text: str) -> dict:
    return {"role": "user", "content": [{"type": "tool_result", "content": text}]}


def _save(tracer: TaskTracer, node: str, span_id: str, states: dict) -> None:
    """One save_agent_states call under a given run span."""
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
) -> list[dict]:
    """Drive one agent run's message_history mutations, returning final history."""
    ctx = {"task_description": subtask}
    mh: list[dict] = []
    _save(tracer, node, span_id, {"input_ctx": ctx})  # line 83 (run start)
    for asst, tool_res in turns:
        mh.append(asst)
        _save(
            tracer, node, span_id, {"input_ctx": ctx, "message_history": list(mh)}
        )  # 175
        if tool_res is not None:
            mh.append(tool_res)
            _save(
                tracer, node, span_id, {"input_ctx": ctx, "message_history": list(mh)}
            )  # 296
    final = {"message_history": list(mh)}
    if summary is not None:
        final["summary"] = summary
        final["summary_prompt"] = "SP"
    _save(tracer, node, span_id, final)  # line 333 (final)
    return mh


@pytest.fixture
def tracer(tmp_path, request, monkeypatch):
    # These are equivalence tests: the tracer is its own oracle by dual-writing
    # the legacy agent_states/worker_runs alongside events. Since event-sourced
    # is now the global default (legacy projections skipped), force dual-write
    # here so the oracle exists. The one test that wants event-sourced mode sets
    # TRACE_EVENT_SOURCED=1 in its own body, overriding this.
    monkeypatch.setenv("TRACE_EVENT_SOURCED", "0")
    set_current_task_context_var(
        TaskContextVar(
            task_id=request.node.name.replace("[", "_").replace("]", ""),
            attempt_id=1,
            retry_id=0,
        )
    )
    return TaskTracer(tmp_path)


def _mh(state_entry) -> list:
    """message_history out of a project/legacy agent_states entry (dict or model)."""
    st = state_entry["state"] if isinstance(state_entry, dict) else state_entry.state
    return st.get("message_history", [])


def _legacy(tracer: TaskTracer) -> tuple[dict, dict, list]:
    key = tracer._get_context_key()
    lf = tracer._active_tasks[key]
    dumped = lf.model_dump()
    return dumped["agent_states"], dumped["worker_runs"], dumped["events"]


# --------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------


def test_single_worker_equivalence(tracer):
    _simulate_run(
        tracer,
        "main_agent",
        "sp_main",
        [(_asst("plan", tool="execute_subtask"), _tool_result("worker summary"))],
        summary="final answer",
    )
    _simulate_run(
        tracer,
        "agent-worker",
        "sp_w0",
        [(_asst("search", tool="search"), _tool_result("hit"))],
        summary="worker findings",
    )

    legacy_as, legacy_wr, events = _legacy(tracer)
    proj = project_events(events)

    # main_agent + worker present in both
    assert set(proj["agent_states"]) == set(legacy_as)
    for node in legacy_as:
        assert _mh(proj["agent_states"][node]) == _mh(legacy_as[node])
    # worker_runs equivalence
    assert set(proj["worker_runs"]) == set(legacy_wr)
    assert len(proj["worker_runs"]["agent-worker"]) == 1
    assert _mh(proj["worker_runs"]["agent-worker"][0]) == _mh(
        legacy_wr["agent-worker"][0]
    )


def test_four_sequential_worker_calls(tracer):
    _save(tracer, "main_agent", "sp_main", {"input_ctx": {"task_description": "t"}})
    for i in range(4):
        _simulate_run(
            tracer,
            "agent-worker",
            f"sp_w{i}",
            [(_asst(f"q{i}", tool="search"), _tool_result(f"r{i}"))],
            summary=f"findings {i}",
        )

    legacy_as, legacy_wr, events = _legacy(tracer)
    proj = project_events(events)

    # All four runs archived, in order, with run_index 0..3
    assert (
        len(proj["worker_runs"]["agent-worker"]) == 4 == len(legacy_wr["agent-worker"])
    )
    assert [r["run_index"] for r in proj["worker_runs"]["agent-worker"]] == [0, 1, 2, 3]
    for i in range(4):
        assert _mh(proj["worker_runs"]["agent-worker"][i]) == _mh(
            legacy_wr["agent-worker"][i]
        )
    # agent_states[worker] == last run
    assert _mh(proj["agent_states"]["agent-worker"]) == _mh(legacy_as["agent-worker"])


def test_parallel_same_named_workers(tracer):
    """Two concurrent runs of the same worker (distinct run spans), interleaved."""
    ctx = {"task_description": "t"}
    # interleave the two runs' save calls to mimic asyncio.gather
    _save(tracer, "agent-worker", "sp_A", {"input_ctx": ctx})
    _save(tracer, "agent-worker", "sp_B", {"input_ctx": ctx})
    a = [_asst("A-q", tool="search")]
    b = [_asst("B-q", tool="search")]
    _save(
        tracer, "agent-worker", "sp_A", {"input_ctx": ctx, "message_history": list(a)}
    )
    _save(
        tracer, "agent-worker", "sp_B", {"input_ctx": ctx, "message_history": list(b)}
    )
    a.append(_tool_result("A-hit"))
    b.append(_tool_result("B-hit"))
    _save(
        tracer, "agent-worker", "sp_A", {"input_ctx": ctx, "message_history": list(a)}
    )
    _save(
        tracer, "agent-worker", "sp_B", {"input_ctx": ctx, "message_history": list(b)}
    )
    _save(
        tracer,
        "agent-worker",
        "sp_A",
        {"message_history": list(a), "summary": "A done"},
    )
    _save(
        tracer,
        "agent-worker",
        "sp_B",
        {"message_history": list(b), "summary": "B done"},
    )

    _legacy_as, _legacy_wr, events = _legacy(tracer)
    proj = project_events(events)

    runs = proj["worker_runs"]["agent-worker"]
    assert len(runs) == 2
    histories = [_mh(r) for r in runs]
    # Each run kept its OWN messages — no cross-contamination (the bug worker_runs fixes)
    assert any("A-q" in json.dumps(h) and "B-q" not in json.dumps(h) for h in histories)
    assert any("B-q" in json.dumps(h) and "A-q" not in json.dumps(h) for h in histories)


def test_rollback_pop_is_faithful(tracer):
    """A rolled-back assistant turn must not survive in the projection."""
    ctx = {"task_description": "t"}
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx})
    mh = [_asst("BAD draft", tool="search")]
    _save(
        tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)}
    )  # 175
    # rollback: pop the bad assistant, retry with a good one
    mh.pop()
    mh.append(_asst("GOOD draft", tool="search"))
    _save(
        tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)}
    )  # 175 next turn
    mh.append(_tool_result("hit"))
    _save(
        tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)}
    )  # 296
    _save(
        tracer, "main_agent", "sp_m", {"message_history": list(mh), "summary": "ans"}
    )  # 333

    legacy_as, _wr, events = _legacy(tracer)
    proj = project_events(events)
    proj_mh = _mh(proj["agent_states"]["main_agent"])
    assert proj_mh == _mh(legacy_as["main_agent"])
    dump = json.dumps(proj_mh)
    assert "GOOD draft" in dump and "BAD draft" not in dump


def test_message_events_preserve_native_tool_call_linkage(tracer):
    ctx = {"task_description": "t"}
    _save(tracer, "agent-worker", "sp_w", {"input_ctx": ctx})
    messages = [
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call-1",
                    "type": "function",
                    "function": {
                        "name": "browsecomp-plus-search-search",
                        "arguments": '{"query":"alpha"}',
                    },
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call-1", "content": "[]"},
    ]
    _save(
        tracer,
        "agent-worker",
        "sp_w",
        {"input_ctx": ctx, "message_history": messages},
    )

    _as, _wr, events = _legacy(tracer)
    payloads = [event["payload"] for event in events if event["kind"] == "message"]

    assert payloads[0]["tool_calls"][0]["id"] == "call-1"
    assert payloads[1]["tool_call_id"] == "call-1"


def test_load_task_log_roundtrip_p2(tracer, tmp_path):
    """P2 shape: drop legacy fields on disk, load_task_log re-derives them."""
    _simulate_run(
        tracer,
        "main_agent",
        "sp_m",
        [(_asst("x", tool="execute_subtask"), _tool_result("s"))],
        summary="ans",
    )
    _simulate_run(
        tracer,
        "agent-worker",
        "sp_w",
        [(_asst("y", tool="search"), _tool_result("h"))],
        summary="wf",
    )
    legacy_as, legacy_wr, events = _legacy(tracer)

    # Simulate a P2 on-disk file: task_meta + events only.
    p2_file = tmp_path / "p2_task.json"
    p2_file.write_text(
        json.dumps({"task_meta": {"task_id": "t"}, "events": events}), "utf-8"
    )
    loaded = load_task_log(p2_file)
    assert _mh(loaded["agent_states"]["main_agent"]) == _mh(legacy_as["main_agent"])
    assert len(loaded["worker_runs"]["agent-worker"]) == len(legacy_wr["agent-worker"])

    # Legacy file (no events) is returned unchanged.
    legacy_file = tmp_path / "legacy_task.json"
    legacy_file.write_text(
        json.dumps(
            {
                "agent_states": {
                    "main_agent": {
                        "updated_at": "t",
                        "state": {
                            "message_history": [{"role": "user", "content": "hi"}]
                        },
                    }
                }
            }
        ),
        "utf-8",
    )
    loaded_legacy = load_task_log(legacy_file)
    assert _mh(loaded_legacy["agent_states"]["main_agent"]) == [
        {"role": "user", "content": "hi"}
    ]


def test_event_sourced_mode_skips_legacy_writes(tracer, monkeypatch):
    """P2: under TRACE_EVENT_SOURCED the legacy projections are NOT stored, but
    `events` is, and ensure_legacy_shape rebuilds them losslessly."""
    monkeypatch.setenv("TRACE_EVENT_SOURCED", "1")
    _simulate_run(
        tracer,
        "main_agent",
        "sp_m",
        [(_asst("x", tool="execute_subtask"), _tool_result("s"))],
        summary="ans",
    )
    _simulate_run(
        tracer,
        "agent-worker",
        "sp_w",
        [(_asst("y", tool="search"), _tool_result("h"))],
        summary="wf",
    )

    legacy_as, legacy_wr, events = _legacy(tracer)
    assert legacy_as == {} and legacy_wr == {}  # not materialised on disk
    assert events  # canonical stream still present

    from miroflow.logging.task_tracer import ensure_legacy_shape

    shaped = ensure_legacy_shape(
        tracer._active_tasks[tracer._get_context_key()].model_dump()
    )
    assert "main_agent" in shaped["agent_states"]
    assert len(shaped["worker_runs"]["agent-worker"]) == 1
    assert _mh(shaped["worker_runs"]["agent-worker"][0])  # message_history rebuilt


def test_event_tree_edges_and_seq(tracer):
    """Events carry run_index, a monotonic seq, and link into the span tree."""
    # main_agent run span is sp_main; worker run span sp_w0 with parent sp_main.
    tracer.append_step_event(
        {"type": "span_start", "span_id": "sp_main", "parent_span_id": None}
    )
    _save(tracer, "main_agent", "sp_main", {"input_ctx": {"task_description": "t"}})
    tracer.append_step_event(
        {"type": "span_start", "span_id": "sp_w0", "parent_span_id": "sp_main"}
    )
    _simulate_run(
        tracer,
        "agent-worker",
        "sp_w0",
        [(_asst("q", tool="search"), _tool_result("r"))],
        summary="wf",
    )

    _as, _wr, events = _legacy(tracer)
    seqs = [e["seq"] for e in events]
    assert seqs == sorted(seqs) and len(seqs) == len(set(seqs))  # monotonic, unique
    worker_start = next(
        e
        for e in events
        if e["kind"] == "agent_run"
        and e["phase"] == "start"
        and e["agent"] == "agent-worker"
    )
    assert worker_start["span_id"] == "sp_w0"
    assert worker_start["parent_span_id"] == "sp_main"  # tree edge recovered
    assert worker_start["run_index"] == 0
