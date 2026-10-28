# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``web_app.core.trajectory.build_trajectory``.

We drive a real ``TaskTracer`` exactly as the agent loop does (the same way
``tests/logging/test_trace_events.py`` does) so the events fed to the builder
are byte-for-byte what the harness produces, then assert the resulting
``Trajectory`` tree, context windows, and the history≡live round-trip.
"""

from __future__ import annotations

import json

import pytest

from eulerflow.logging.task_tracer import (
    TaskContextVar,
    TaskTracer,
    load_task_log,
    set_current_task_context_var,
)
from eulerflow.logging.decorators import CURRENT_SPAN_ID

from web_app.core.trajectory import build_trajectory, synthesize_events_from_legacy


# --------------------------------------------------------------------------
# Helpers — mirror the four save_agent_states call sites of the agent loop
# --------------------------------------------------------------------------


def _asst(text: str, tool: str | None = None) -> dict:
    content: list = [{"type": "text", "text": text}]
    if tool:
        content.append({"type": "tool_use", "name": tool, "input": {"q": text}})
    return {"role": "assistant", "content": content}


def _tool_result(text: str) -> dict:
    return {"role": "user", "content": [{"type": "tool_result", "content": text}]}


# --- text-protocol helpers (OpenRouter / MiroThinker shape) ----------------
# assistant tool calls live as <use_mcp_tool> XML inside a *string* content;
# tool results are flattened into one user text message.


def _mcp(server: str, tool: str, args: dict) -> str:
    return (
        "<use_mcp_tool>\n"
        f"<server_name>{server}</server_name>\n"
        f"<tool_name>{tool}</tool_name>\n"
        f"<arguments>\n{json.dumps(args, ensure_ascii=False)}\n</arguments>\n"
        "</use_mcp_tool>"
    )


def _asst_text(prose: str, *calls: str) -> dict:
    return {"role": "assistant", "content": "\n".join([prose, *calls]) if calls else prose}


def _result_single(text: str) -> dict:
    return {"role": "user", "content": [{"type": "text", "text": text}]}


def _result_multi(*bodies: str) -> dict:
    parts = [f"I have processed {len(bodies)} valid tool calls in this turn."]
    parts += [f"Valid tool call {i} result:\n{b}" for i, b in enumerate(bodies, 1)]
    return {"role": "user", "content": [{"type": "text", "text": "\n\n".join(parts)}]}


def _save(tracer: TaskTracer, node: str, span_id: str, states: dict) -> None:
    token = CURRENT_SPAN_ID.set(span_id)
    try:
        tracer.save_agent_states(node, states)
    finally:
        CURRENT_SPAN_ID.reset(token)


def _simulate_run(tracer, node, span_id, turns, summary, subtask="do research"):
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
    return mh


@pytest.fixture
def tracer(tmp_path, request):
    set_current_task_context_var(
        TaskContextVar(
            task_id=request.node.name.replace("[", "_").replace("]", ""),
            attempt_id=1,
            retry_id=0,
        )
    )
    return TaskTracer(tmp_path)


def _events(tracer) -> list[dict]:
    key = tracer._get_context_key()
    return tracer._active_tasks[key].model_dump()["events"]


def _all_workers(traj):
    return [w for t in traj.turns for w in t.worker_runs]


def _text_of(blocks) -> str:
    return json.dumps([b.model_dump() for b in blocks], ensure_ascii=False)


# --------------------------------------------------------------------------
# Turns + worker nesting
# --------------------------------------------------------------------------


def test_single_worker_nested_in_turn(tracer):
    _simulate_run(
        tracer, "main_agent", "sp_main",
        [(_asst("plan", tool="execute_subtask"), _tool_result("worker summary"))],
        summary="final answer",
    )
    _simulate_run(
        tracer, "agent-worker", "sp_w0",
        [(_asst("search", tool="search"), _tool_result("hit"))],
        summary="worker findings",
    )

    traj = build_trajectory(_events(tracer), status="completed")

    assert len(traj.turns) == 1
    workers = _all_workers(traj)
    assert len(workers) == 1
    assert workers[0].worker_name == "agent-worker"
    assert workers[0].run_index == 0
    assert workers[0].status == "done"
    assert traj.truncated is False
    # the worker's transcript is preserved (search query + hit)
    assert "search" in _text_of(workers[0].blocks)


def test_parallel_workers_are_siblings(tracer):
    """Two workers spawned by the same main turn are siblings of one turn."""
    ctx = {"task_description": "t"}
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx})
    mh = [_asst("delegate", tool="execute_subtask")]
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    # two parallel worker runs start after the main assistant turn
    _save(tracer, "agent-worker", "sp_A", {"input_ctx": ctx})
    _save(tracer, "agent-worker", "sp_B", {"input_ctx": ctx})
    _save(tracer, "agent-worker", "sp_A", {"message_history": [_asst("A-q", tool="search")], "summary": "A done"})
    _save(tracer, "agent-worker", "sp_B", {"message_history": [_asst("B-q", tool="search")], "summary": "B done"})
    mh.append(_tool_result("both done"))
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    _save(tracer, "main_agent", "sp_m", {"message_history": list(mh), "summary": "ans"})

    traj = build_trajectory(_events(tracer), status="completed")

    # both workers nested under the same (single) main turn
    assert len(traj.turns) == 1
    workers = traj.turns[0].worker_runs
    assert len(workers) == 2
    assert {w.run_index for w in workers} == {0, 1}
    histories = [_text_of(w.blocks) for w in workers]
    assert any("A-q" in h and "B-q" not in h for h in histories)
    assert any("B-q" in h and "A-q" not in h for h in histories)


def test_four_sequential_worker_runs_present(tracer):
    _save(tracer, "main_agent", "sp_main", {"input_ctx": {"task_description": "t"}})
    for i in range(4):
        _simulate_run(
            tracer, "agent-worker", f"sp_w{i}",
            [(_asst(f"q{i}", tool="search"), _tool_result(f"r{i}"))],
            summary=f"findings {i}",
        )

    traj = build_trajectory(_events(tracer), status="completed")
    workers = _all_workers(traj)
    assert len(workers) == 4
    assert sorted(w.run_index for w in workers) == [0, 1, 2, 3]
    assert all(w.status == "done" for w in workers)


def test_truncated_worker_has_status_and_flag(tracer):
    """A worker with messages but no summary on a finished task = truncated."""
    ctx = {"task_description": "t"}
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx})
    mh = [_asst("delegate", tool="execute_subtask")]
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    # worker runs but never produces a summary (cut off)
    _save(tracer, "agent-worker", "sp_w", {"input_ctx": ctx})
    _save(tracer, "agent-worker", "sp_w", {"input_ctx": ctx, "message_history": [_asst("stuck", tool="search")]})

    traj = build_trajectory(_events(tracer), status="completed")
    workers = _all_workers(traj)
    assert len(workers) == 1
    assert workers[0].status == "truncated"
    assert traj.truncated is True


def test_rollback_drops_bad_turn(tracer):
    ctx = {"task_description": "t"}
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx})
    mh = [_asst("BAD draft", tool="search")]
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    mh.pop()
    mh.append(_asst("GOOD draft", tool="search"))
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    mh.append(_tool_result("hit"))
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": list(mh)})
    _save(tracer, "main_agent", "sp_m", {"message_history": list(mh), "summary": "ans"})

    traj = build_trajectory(_events(tracer), status="completed")
    dump = json.dumps([t.model_dump() for t in traj.turns], ensure_ascii=False)
    assert "GOOD draft" in dump and "BAD draft" not in dump
    # context window for main is post-rollback too
    main_ctx = next(c for c in traj.contexts if c.agent == "main_agent")
    cdump = json.dumps(main_ctx.model_dump(), ensure_ascii=False)
    assert "GOOD draft" in cdump and "BAD draft" not in cdump


# --------------------------------------------------------------------------
# Contexts (Context panel)
# --------------------------------------------------------------------------


def test_running_marks_main_and_worker_active_and_sums_tokens(tracer):
    ctx = {"task_description": "t"}
    # main started, no summary yet (still running)
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx})
    _save(tracer, "main_agent", "sp_m", {"input_ctx": ctx, "message_history": [_asst("delegate", tool="execute_subtask")]})
    # worker started, no summary yet (still running)
    _save(tracer, "agent-worker", "sp_w", {"input_ctx": ctx})
    _save(tracer, "agent-worker", "sp_w", {"input_ctx": ctx, "message_history": [_asst("searching", tool="search")]})

    traj = build_trajectory(_events(tracer), status="running")
    active = [c for c in traj.contexts if c.is_active]
    assert {c.agent for c in active} == {"main_agent", "agent-worker"}
    assert all(c.token_estimate > 0 for c in active)
    assert traj.context_tokens == sum(c.token_estimate for c in active)


def test_completed_has_no_active_context(tracer):
    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst("x", tool="execute_subtask"), _tool_result("s"))], summary="ans",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    assert all(c.is_active is False for c in traj.contexts)
    # badge still meaningful: falls back to main's last-run estimate
    assert traj.context_tokens >= 0


# --------------------------------------------------------------------------
# History ≡ live: disk round-trip + legacy fallback
# --------------------------------------------------------------------------


def test_disk_roundtrip_identical(tracer, tmp_path):
    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst("plan", tool="execute_subtask"), _tool_result("ws"))], summary="ans",
    )
    _simulate_run(
        tracer, "agent-worker", "sp_w",
        [(_asst("y", tool="search"), _tool_result("h"))], summary="wf",
    )
    events = _events(tracer)

    live = build_trajectory(events, task_id="t", status="completed")

    p2_file = tmp_path / "task_x.json"
    p2_file.write_text(json.dumps({"task_meta": {"task_id": "t"}, "events": events}), "utf-8")
    disk_events = load_task_log(p2_file).get("events")
    persisted = build_trajectory(disk_events, task_id="t", status="completed")

    assert live.model_dump() == persisted.model_dump()


def test_route_disk_path_matches_inmemory(tracer, tmp_path):
    """The /trajectory disk path (route helpers) reproduces the in-memory tree —
    i.e. a refreshed/completed task renders identically to the live run."""
    from types import SimpleNamespace
    from web_app.api.routes.tasks import _build_task_trajectory, _load_disk_events

    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst("plan", tool="execute_subtask"), _tool_result("ws"))], summary="ans",
    )
    _simulate_run(
        tracer, "agent-worker", "sp_w",
        [(_asst("y", tool="search"), _tool_result("h"))], summary="wf",
    )
    events = _events(tracer)

    # Write the task event log consumed by the route.
    (tmp_path / "task_disk.json").write_text(
        json.dumps({"task_meta": {"task_id": "t"}, "events": events}), "utf-8"
    )
    task = SimpleNamespace(
        id="t", status="completed", log_path=str(tmp_path),
        final_answer="ans", summary="", error_message=None, step_count=0,
    )

    disk_events = _load_disk_events(task)
    routed = _build_task_trajectory(task, disk_events)
    live = build_trajectory(events, task_id="t", status="completed",
                            final_answer="ans", summary="")
    assert routed.contexts == []
    expected = live.model_dump()
    expected['contexts'] = []
    assert routed.model_dump() == expected
    assert len(_all_workers(routed)) == 1


def test_route_path_b_disk_matches_inmemory(tmp_path, request):
    """Path B layout: a run dir with traces/{trajectory,steps}.jsonl + meta.json
    renders identically to the live in-memory run (history ≡ live for the new
    on-disk format the route discovers via _resolve_task_log_target)."""
    from types import SimpleNamespace
    from web_app.api.routes.tasks import _build_task_trajectory, _load_disk_events

    # Drive a real tracer bound to a Path B run dir so the three files are
    # written exactly as the harness would.
    set_current_task_context_var(
        TaskContextVar(task_id=request.node.name, attempt_id=1, retry_id=0)
    )
    run_dir = tmp_path / "runs" / "t" / "run1"
    tr = TaskTracer(tmp_path / "log_root")
    tr.bind_run_dir(run_dir / "traces")
    tr.start()
    _simulate_run(tr, "main_agent", "sp_m",
                  [(_asst("plan", tool="execute_subtask"), _tool_result("ws"))], summary="ans")
    _simulate_run(tr, "agent-worker", "sp_w",
                  [(_asst("y", tool="search"), _tool_result("h"))], summary="wf")
    events = _events(tr)
    tr.finish("completed")

    task = SimpleNamespace(
        id="t", status="completed", log_path=str(run_dir),
        final_answer="ans", summary="", error_message=None, step_count=0,
    )
    disk_events = _load_disk_events(task)
    routed = _build_task_trajectory(task, disk_events)
    live = build_trajectory(events, task_id="t", status="completed",
                            final_answer="ans", summary="")
    assert routed.contexts == []
    expected = live.model_dump()
    expected['contexts'] = []
    assert routed.model_dump() == expected
    assert len(_all_workers(routed)) == 1


def test_route_legacy_disk_synthesizes(tmp_path):
    """A legacy on-disk log (agent_states, no events) still yields a trajectory."""
    from types import SimpleNamespace
    from web_app.api.routes.tasks import _build_task_trajectory, _load_disk_events

    (tmp_path / "task_legacy.json").write_text(
        json.dumps({
            "agent_states": {
                "main_agent": {
                    "updated_at": "t",
                    "state": {"message_history": [
                        {"role": "user", "content": "q"},
                        {"role": "assistant", "content": [{"type": "text", "text": "a"}]},
                    ]},
                }
            }
        }), "utf-8",
    )
    task = SimpleNamespace(
        id="t", status="completed", log_path=str(tmp_path),
        final_answer="a", summary="", error_message=None, step_count=0,
    )
    events = _load_disk_events(task)
    assert events  # synthesized from agent_states
    traj = _build_task_trajectory(task, events)
    assert len(traj.turns) >= 1


def test_legacy_no_events_still_renders(tmp_path):
    agent_states = {
        "main_agent": {
            "updated_at": "t",
            "state": {
                "message_history": [
                    {"role": "user", "content": "what is x?"},
                    {"role": "assistant", "content": [{"type": "text", "text": "answer"}]},
                ]
            },
        }
    }
    events = synthesize_events_from_legacy(agent_states)
    traj = build_trajectory(events, task_id="t", status="completed")
    assert len(traj.turns) >= 1
    assert traj.contexts  # main context present


# --------------------------------------------------------------------------
# Text-protocol normalisation (OpenAI-compatible clients): <use_mcp_tool> +
# flattened "Valid tool call N result" → structured tool_use / tool_result.
# --------------------------------------------------------------------------


def test_text_protocol_single_tool_call_becomes_structured(tracer):
    search_json = json.dumps({"organic": [{"title": "T", "link": "https://x.com", "snippet": "s"}]})
    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst_text("let me search", _mcp("tool-search", "google_search", {"query": "ppo"})),
          _result_single(search_json))],
        summary="ans",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    blocks = traj.turns[0].blocks
    tu = next(b for b in blocks if b.type == "tool_use")
    tr = next(b for b in blocks if b.type == "tool_result")
    assert tu.name == "google_search"
    assert tu.input.get("query") == "ppo"
    assert tr.tool_use_id == tu.id  # paired by synthetic id
    assert "organic" in (tr.content if isinstance(tr.content, str) else json.dumps(tr.content))


def test_text_protocol_multi_tool_calls_pair_in_order(tracer):
    """One assistant turn calling several tools → ordered tool_use/result pairs."""
    _save(tracer, "main_agent", "sp_main", {"input_ctx": {"task_description": "t"}})
    search_json = json.dumps({"organic": [{"title": "S", "link": "https://s.com"}]})
    scrape_json = json.dumps({"success": True, "url": "https://r.com", "extracted_info": "info"})
    asst = _asst_text(
        "doing two things",
        _mcp("tool-search", "google_search", {"query": "q1"}),
        _mcp("tool-reading", "scrape_and_extract_info", {"url": "https://r.com", "info_to_extract": "x"}),
    )
    _simulate_run(
        tracer, "agent-worker", "sp_w",
        [(asst, _result_multi(search_json, scrape_json))], summary="wf",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    w = _all_workers(traj)[0]
    tus = [b for b in w.blocks if b.type == "tool_use"]
    trs = [b for b in w.blocks if b.type == "tool_result"]
    assert [t.name for t in tus] == ["google_search", "scrape_and_extract_info"]
    assert len(trs) == 2
    assert trs[0].tool_use_id == tus[0].id and trs[1].tool_use_id == tus[1].id
    assert "organic" in trs[0].content and "extracted_info" in trs[1].content


def test_text_protocol_failed_result_marked_error(tracer):
    _save(tracer, "main_agent", "sp_main", {"input_ctx": {"task_description": "t"}})
    asst = _asst_text(
        "try two",
        _mcp("s", "google_search", {"query": "ok"}),
        _mcp("s", "bad_tool", {"x": 1}),
    )
    text = (
        "I have processed 1 valid tool calls in this turn.\n\n"
        "Valid tool call 1 result:\n" + json.dumps({"organic": []}) + "\n\n"
        "Failed tool call 1 result:\nTool call to bad_tool on s failed. Error: boom"
    )
    _simulate_run(
        tracer, "agent-worker", "sp_w",
        [(asst, {"role": "user", "content": [{"type": "text", "text": text}]})], summary="wf",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    w = _all_workers(traj)[0]
    errs = [b for b in w.blocks if b.type == "tool_result" and b.is_error]
    assert any("boom" in b.content for b in errs)


def test_plain_text_assistant_stays_text(tracer):
    """An assistant string with no tool calls (final answer) stays Markdown text."""
    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst_text("just reasoning, no tools here"), None)], summary="final",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    blocks = traj.turns[0].blocks
    assert blocks and all(b.type == "text" for b in blocks)
    assert "just reasoning" in blocks[0].text


def test_text_protocol_context_window_stays_raw(tracer):
    """Context panel shows the literal LLM messages, not the normalised blocks."""
    search_json = json.dumps({"organic": [{"title": "T", "link": "https://x.com"}]})
    _simulate_run(
        tracer, "main_agent", "sp_m",
        [(_asst_text("s", _mcp("srv", "google_search", {"query": "q"})), _result_single(search_json))],
        summary="ans",
    )
    traj = build_trajectory(_events(tracer), status="completed")
    main_ctx = next(c for c in traj.contexts if c.agent == "main_agent")
    cdump = json.dumps(main_ctx.model_dump(), ensure_ascii=False)
    # raw assistant string (with the XML) is preserved verbatim in the context
    assert "use_mcp_tool" in cdump


def test_real_log_text_protocol_smoke(tmp_path):
    """End-to-end on a real text-protocol event stream (skipped if absent)."""
    from pathlib import Path

    from eulerflow.logging.task_tracer import load_task_log

    p = (
        Path(__file__).resolve().parents[2]
        / "logs" / "web_runs" / "20260604_232052_f0a44821"
        / "task_task_60965a8d37d8_attempt_1_retry_0.json"
    )
    if not p.exists():
        pytest.skip("real log not present")

    events = load_task_log(p).get("events")
    traj = build_trajectory(events, status="completed")

    all_blocks = []
    for t in traj.turns:
        all_blocks += t.blocks
        for w in t.worker_runs:
            all_blocks += w.blocks
    tus = [b for b in all_blocks if b.type == "tool_use"]
    trs = [b for b in all_blocks if b.type == "tool_result"]
    assert len(tus) >= 10 and len(trs) >= 10
    names = {b.name for b in tus}
    assert "google_search" in names and "scrape_and_extract_info" in names
    assert any(isinstance(b.content, str) and "organic" in b.content for b in trs)
    # the flattened framework markers never survive as narrative text
    text_blocks = " ".join(b.text for b in all_blocks if b.type == "text")
    assert "Valid tool call" not in text_blocks
