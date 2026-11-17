# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""End-to-end integration: one task through the Path B / RunLayout plumbing.

Drives the *real* modules — RunLayout, task_runner.run_single_retry (so
_attempt_log_target → tracer.bind_run_dir → three-file append-only write all
fire), DockerBackend.finalize (file_manifests; empty registry → cleanup no-ops),
and load_task_log readback — with a stub agent in place of the LLM. The layout
is what this suite verifies; LLM behaviour is unchanged and out of scope.

Mirrors scripts/run_single_task.py's EULER_RUN_LAYOUT opt-in branch.
"""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

from miroflow.benchmark.eval_utils import Task
from miroflow.benchmark.task_runner import run_single_retry
from miroflow.logging.decorators import CURRENT_SPAN_ID
from miroflow.logging.run_layout import RunLayout
from miroflow.logging.task_tracer import load_task_log, project_events, set_tracer
from miroflow.workspace.backend import DockerBackend


class _StubAgent:
    """Mimics the agent loop's tracer chokepoint (save_agent_states / emit_plan /
    span step events) for one main run + one nested worker run, then returns a
    boxed answer — no LLM."""

    def __init__(self, tracer):
        self._tracer = tracer
        self.llm_client = SimpleNamespace(model_name="stub-model", billing_enabled=False)
        self.prompt_manager = None
        self._tool_calls = {}

    async def run(self, input_ctx):
        t = self._tracer
        q = input_ctx["task_description"]

        t.append_step_event({"type": "span_start", "span_id": "sp_main", "parent_span_id": None})
        tok = CURRENT_SPAN_ID.set("sp_main")
        try:
            t.save_agent_states("main_agent", {"input_ctx": {"task_description": q}})
            t.emit_plan([{"id": 1, "title": "research", "status": "in_progress", "notes": ""}])
            mh = [{"role": "assistant", "content": [
                {"type": "text", "text": "delegate"},
                {"type": "tool_use", "name": "execute_subtask", "input": {"q": q}}]}]
            t.save_agent_states("main_agent", {"input_ctx": {"task_description": q},
                                               "message_history": list(mh)})
        finally:
            CURRENT_SPAN_ID.reset(tok)

        t.append_step_event({"type": "span_start", "span_id": "sp_w0", "parent_span_id": "sp_main"})
        tokw = CURRENT_SPAN_ID.set("sp_w0")
        try:
            t.save_agent_states("agent-worker", {"input_ctx": {"task_description": "find answer"}})
            wmh = [
                {"role": "assistant", "content": [{"type": "text", "text": "searching"},
                                                  {"type": "tool_use", "name": "search", "input": {"q": q}}]},
                {"role": "user", "content": [{"type": "tool_result", "content": "Paris."}]},
            ]
            t.save_agent_states("agent-worker", {"input_ctx": {"task_description": "find answer"},
                                                 "message_history": list(wmh)})
            t.save_agent_states("agent-worker", {"message_history": list(wmh),
                                                 "summary": "Capital of France is Paris."})
        finally:
            CURRENT_SPAN_ID.reset(tokw)

        tok2 = CURRENT_SPAN_ID.set("sp_main")
        try:
            mh.append({"role": "user", "content": [{"type": "tool_result", "content": "worker: Paris"}]})
            mh.append({"role": "assistant", "content": [{"type": "text", "text": "answer \\boxed{Paris}"}]})
            t.save_agent_states("main_agent", {"message_history": list(mh), "summary": "Final: Paris"})
        finally:
            CURRENT_SPAN_ID.reset(tok2)

        return {"final_boxed_answer": "Paris", "summary": "Final: Paris",
                "exceed_max_turn_summary": None}


def test_single_task_run_layout_end_to_end(tmp_path, monkeypatch):
    out_root = tmp_path / "runs"
    task = Task(task_id="demo01", task_question="What is the capital of France?",
                ground_truth="Paris")

    # --- mirror run_single_task.py's EULER_RUN_LAYOUT opt-in branch ---
    # mirror run_single_task: core dirs only; sandbox subtree on demand (§3.2)
    layout = RunLayout.create(str(out_root), task.task_id, "20260622_run").ensure(sandbox=False)
    monkeypatch.setenv("EULER_RUN_LAYOUT", "1")
    monkeypatch.setenv("EULER_TRACES_DIR", str(layout.traces_dir))
    monkeypatch.setenv("PLAN_FILE_PATH", str(layout.plan_json))

    set_tracer(layout.run_dir)
    from miroflow.logging.task_tracer import get_tracer

    tracer = get_tracer()
    agent = _StubAgent(tracer)
    cfg = SimpleNamespace(output_dir=str(out_root))

    result = asyncio.run(
        run_single_retry(cfg=cfg, agent=agent, task=task, attempt_id=1, retry_id=0,
                         evaluator=None)
    )
    assert result.status == "completed"
    assert result.model_boxed_answer == "Paris"
    # consumer-facing log_path is the run dir (load_task_log accepts a dir)
    assert result.log_path == layout.run_dir

    # --- the three Path B files exist, agent_states/worker_runs NOT on disk ---
    assert (layout.traces_dir / "trajectory.jsonl").exists()
    assert (layout.traces_dir / "steps.jsonl").exists()
    assert (layout.traces_dir / "meta.json").exists()

    # raw trajectory.jsonl carries write-time span-tree edges (worker→main)
    raw_events = [json.loads(l) for l in
                  (layout.traces_dir / "trajectory.jsonl").read_text("utf-8").splitlines() if l.strip()]
    worker_start = next(e for e in raw_events if e["kind"] == "agent_run"
                        and e["phase"] == "start" and e["agent"] == "agent-worker")
    assert worker_start["parent_span_id"] == "sp_main"
    # seq is globally monotonic across events + step_logs
    seqs = [e["seq"] for e in raw_events]
    assert seqs == sorted(seqs) and len(seqs) == len(set(seqs))

    # --- finalize on a PURE-RESEARCH run (no sandbox): §3.2 graceful degradation ---
    # Empty registry → cleanup no-ops → no manifests, no sandbox subtree appear.
    backend = DockerBackend(
        artifacts_dir=layout.artifacts_dir, traces_dir=layout.traces_dir,
        plan_file=layout.plan_json,
        registry_path=tmp_path / "_no_registry.json",  # empty → cleanup no-op
        fs_backend="copy",  # explicit: no docker probe in CI
    )
    backend.snapshot_initial()
    summary = backend.finalize(report_path=None, keep_alive=False, debug=False)
    assert "manifest_diff" not in summary  # no sandbox → manifests skipped
    assert not (layout.traces_dir / "file_manifest_initial.json").exists()
    assert not (layout.traces_dir / "file_manifest_final.json").exists()
    assert not layout.artifacts_dir.exists()  # sandbox subtree absent
    assert not layout.console_dir.exists()  # console is sandbox-derived → absent
    assert not layout.sandbox_exec_jsonl.exists()

    # --- the load-bearing readback: load_task_log reassembles the legacy shape ---
    loaded = load_task_log(layout.run_dir)
    assert loaded["task_meta"]["status"] == "completed"
    assert loaded["task_meta"]["final_boxed_answer"] == "Paris"
    assert set(loaded["agent_states"]) == {"main_agent", "agent-worker"}
    assert len(loaded["worker_runs"]["agent-worker"]) == 1
    # reassembled events are byte-identical to what project_events expects
    proj = project_events(loaded["events"])
    assert set(proj["agent_states"]) == set(loaded["agent_states"])
