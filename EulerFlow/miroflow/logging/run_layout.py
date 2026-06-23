# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Run output path resolver (§7.2 of docs/design/run_output_layout.md).

The single source of truth for *where* a run's artifacts live, so the three run
modes ask one resolver for sub-paths instead of each hard-coding strings:

- ``RunLayout`` — **task-major** tree used by single_task::

      <root>/<task_id>/<run_id>/
        metadata.json
        workspace/{input,scratch,plan,report,artifacts,console}/...
        traces/{trajectory.jsonl,steps.jsonl,meta.json,sandbox_exec.jsonl,
                file_manifest_{initial,final}.json}
        logs/{orchestrator.log,errors.log}

- ``BatchTraceLayout`` — **category-major** emitter used by eval_batch, which
  keeps its ``<batch>/<model>/{reports,console,traces,plans}/`` shape and only
  routes the per-task tracer into a Path B ``traces/<key>/`` subdir (D5: "only
  the traces filenames eat .jsonl, the rest of the layout is untouched").

Both expose ``traces_dir`` — exactly what ``TaskTracer.bind_run_dir`` wants —
and ``ensure()`` to materialise the directory skeleton.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunLayout:
    """Task-major run directory resolver (single_task).

    Immutable: every path is derived from ``(root, task_id, run_id)``. Nothing
    here touches the filesystem except :meth:`ensure`.
    """

    root: Path
    task_id: str
    run_id: str

    @classmethod
    def create(cls, root: "Path | str", task_id: str, run_id: str) -> "RunLayout":
        return cls(root=Path(root), task_id=str(task_id), run_id=str(run_id))

    # ---- run-level ----
    @property
    def run_dir(self) -> Path:
        return self.root / self.task_id / self.run_id

    @property
    def metadata_json(self) -> Path:
        return self.run_dir / "metadata.json"

    # ---- workspace (agent-visible; sandbox may mount subsets) ----
    @property
    def workspace_dir(self) -> Path:
        return self.run_dir / "workspace"

    @property
    def input_dir(self) -> Path:
        return self.workspace_dir / "input"

    @property
    def scratch_dir(self) -> Path:
        return self.workspace_dir / "scratch"

    @property
    def plan_dir(self) -> Path:
        return self.workspace_dir / "plan"

    @property
    def plan_json(self) -> Path:
        """= legacy ``PLAN_FILE_PATH``."""
        return self.plan_dir / "plan.json"

    @property
    def report_dir(self) -> Path:
        return self.workspace_dir / "report"

    @property
    def report_md(self) -> Path:
        return self.report_dir / "final_report.md"

    @property
    def figures_dir(self) -> Path:
        return self.report_dir / "figures"

    @property
    def tables_dir(self) -> Path:
        return self.report_dir / "tables"

    @property
    def artifacts_dir(self) -> Path:
        """Sandbox self-produced files land here (= legacy ``/home/user/task_*``)."""
        return self.workspace_dir / "artifacts"

    @property
    def console_dir(self) -> Path:
        return self.workspace_dir / "console"

    @property
    def console_log(self) -> Path:
        return self.console_dir / "console.md"

    # ---- traces (runtime authoritative source; agent cannot write) ----
    @property
    def traces_dir(self) -> Path:
        return self.run_dir / "traces"

    @property
    def trajectory_jsonl(self) -> Path:
        return self.traces_dir / "trajectory.jsonl"

    @property
    def steps_jsonl(self) -> Path:
        return self.traces_dir / "steps.jsonl"

    @property
    def meta_json(self) -> Path:
        return self.traces_dir / "meta.json"

    @property
    def sandbox_exec_jsonl(self) -> Path:
        return self.traces_dir / "sandbox_exec.jsonl"

    @property
    def file_manifest_initial(self) -> Path:
        return self.traces_dir / "file_manifest_initial.json"

    @property
    def file_manifest_final(self) -> Path:
        return self.traces_dir / "file_manifest_final.json"

    # ---- system logs ----
    @property
    def logs_dir(self) -> Path:
        return self.run_dir / "logs"

    @property
    def orchestrator_log(self) -> Path:
        return self.logs_dir / "orchestrator.log"

    @property
    def errors_log(self) -> Path:
        return self.logs_dir / "errors.log"

    def ensure(self, *, sandbox: bool = False) -> "RunLayout":
        """Create the standard directory skeleton. ``sandbox=True`` also creates
        the workspace input/scratch/artifacts subtree (optional sandbox layer).

        ``console/`` is NOT pre-created: console.md is a sandbox-exec projection,
        so it appears on demand (``append_console_md`` mkdirs its parent) only
        when a sandbox actually runs — a pure-research run leaves it absent
        (§3.2 graceful degradation), same as the sandbox subtree."""
        dirs = [
            self.traces_dir,
            self.logs_dir,
            self.plan_dir,
            self.report_dir,
        ]
        if sandbox:
            dirs += [self.input_dir, self.scratch_dir, self.artifacts_dir]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)
        return self


@dataclass(frozen=True)
class BatchTraceLayout:
    """Category-major per-task trace emitter for eval_batch.

    The batch keeps its ``<model>/{reports,console,traces,plans}/`` shape; this
    only resolves the Path B ``traces/<key>/`` subdir for one task's tracer, so
    ``bind_run_dir`` gets a directory rather than the legacy ``traces/<key>.json``
    single file. The other category dirs are owned by the batch runner.
    """

    model_dir: Path
    key: str

    @classmethod
    def create(cls, model_dir: "Path | str", key: str) -> "BatchTraceLayout":
        return cls(model_dir=Path(model_dir), key=str(key))

    @property
    def traces_root(self) -> Path:
        return self.model_dir / "traces"

    @property
    def traces_dir(self) -> Path:
        """Per-task Path B traces dir (= old ``traces/<key>.json`` slot)."""
        return self.traces_root / self.key

    @property
    def trajectory_jsonl(self) -> Path:
        return self.traces_dir / "trajectory.jsonl"

    @property
    def steps_jsonl(self) -> Path:
        return self.traces_dir / "steps.jsonl"

    @property
    def meta_json(self) -> Path:
        return self.traces_dir / "meta.json"

    def ensure(self) -> "BatchTraceLayout":
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        return self
