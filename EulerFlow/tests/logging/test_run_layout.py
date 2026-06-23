# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for the RunLayout / BatchTraceLayout path resolvers (§7.2)."""

from __future__ import annotations

from pathlib import Path

from miroflow.logging.run_layout import BatchTraceLayout, RunLayout
from miroflow.logging.task_tracer import (
    TaskContextVar,
    TaskTracer,
    load_task_log,
    set_current_task_context_var,
)


def test_task_major_paths(tmp_path):
    lo = RunLayout.create(tmp_path / "runs", "task_42", "attempt_1_retry_0")
    run = tmp_path / "runs" / "task_42" / "attempt_1_retry_0"
    assert lo.run_dir == run
    assert lo.metadata_json == run / "metadata.json"
    # traces subtree
    assert lo.traces_dir == run / "traces"
    assert lo.trajectory_jsonl == run / "traces" / "trajectory.jsonl"
    assert lo.steps_jsonl == run / "traces" / "steps.jsonl"
    assert lo.meta_json == run / "traces" / "meta.json"
    assert lo.sandbox_exec_jsonl == run / "traces" / "sandbox_exec.jsonl"
    assert lo.file_manifest_initial == run / "traces" / "file_manifest_initial.json"
    assert lo.file_manifest_final == run / "traces" / "file_manifest_final.json"
    # workspace subtree (no {domain} layer — D3)
    assert lo.plan_json == run / "workspace" / "plan" / "plan.json"
    assert lo.report_md == run / "workspace" / "report" / "final_report.md"
    assert lo.artifacts_dir == run / "workspace" / "artifacts"
    assert lo.input_dir == run / "workspace" / "input"
    assert lo.scratch_dir == run / "workspace" / "scratch"
    assert lo.console_log == run / "workspace" / "console" / "console.md"
    # system logs
    assert lo.orchestrator_log == run / "logs" / "orchestrator.log"
    assert lo.errors_log == run / "logs" / "errors.log"


def test_ensure_creates_core_skeleton_not_sandbox_by_default(tmp_path):
    lo = RunLayout.create(tmp_path, "t", "r").ensure()
    assert lo.traces_dir.is_dir()
    assert lo.logs_dir.is_dir()
    assert lo.plan_dir.is_dir()
    assert lo.report_dir.is_dir()
    # console/ is a sandbox-exec projection → on demand, not pre-created (§3.2)
    assert not lo.console_dir.exists()
    # sandbox subtree only on demand (graceful degradation §3.2)
    assert not lo.artifacts_dir.exists()
    assert not lo.input_dir.exists()


def test_ensure_sandbox_adds_workspace_io(tmp_path):
    lo = RunLayout.create(tmp_path, "t", "r").ensure(sandbox=True)
    assert lo.artifacts_dir.is_dir()
    assert lo.input_dir.is_dir()
    assert lo.scratch_dir.is_dir()


def test_immutable(tmp_path):
    lo = RunLayout.create(tmp_path, "t", "r")
    try:
        lo.task_id = "other"  # type: ignore[misc]
    except Exception:
        return
    raise AssertionError("RunLayout should be frozen")


def test_batch_trace_layout_paths(tmp_path):
    model_dir = tmp_path / "batch_20260101" / "kimi"
    bl = BatchTraceLayout.create(model_dir, "eval_0007_attempt_1_retry_0")
    assert bl.traces_root == model_dir / "traces"
    assert bl.traces_dir == model_dir / "traces" / "eval_0007_attempt_1_retry_0"
    assert bl.trajectory_jsonl == bl.traces_dir / "trajectory.jsonl"
    assert bl.meta_json == bl.traces_dir / "meta.json"
    bl.ensure()
    assert bl.traces_dir.is_dir()


def test_runlayout_traces_dir_binds_tracer_end_to_end(tmp_path):
    """RunLayout.traces_dir is exactly what bind_run_dir wants — a run driven
    through the resolver round-trips via load_task_log on the resolved run dir."""
    lo = RunLayout.create(tmp_path / "runs", "tE", "attempt_1_retry_0").ensure()
    set_current_task_context_var(TaskContextVar(task_id="tE", attempt_id=1, retry_id=0))
    tr = TaskTracer(tmp_path / "logroot")
    tr.bind_run_dir(lo.traces_dir)
    tr.start()
    tr.save_agent_states("main_agent", {"input_ctx": {"task_description": "q"}})
    tr.save_agent_states("main_agent", {"message_history": [
        {"role": "assistant", "content": [{"type": "text", "text": "a"}]},
    ], "summary": "done"})
    tr.finish("completed")

    assert lo.trajectory_jsonl.exists()
    assert lo.meta_json.exists()
    loaded = load_task_log(lo.run_dir)
    assert loaded["task_meta"]["status"] == "completed"
    assert "main_agent" in loaded["agent_states"]
