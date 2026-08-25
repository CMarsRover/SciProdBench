#!/usr/bin/env python3
"""
Batch eval: run single-agent deep research on a list of queries.
Supports multiple configs × multiple models (Cartesian product); generates
per-combo folders with individual reports, a summary index, and trace logs.

Usage:
    # Single model (uses .env default)
    uv run python scripts/run_eval_batch.py --queries queries.jsonl

    # Override model
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --model config/llm/base_kimi.yaml

    # Multiple models (each model sequential, queries concurrent)
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --model config/llm/base_kimi.yaml config/llm/base_custom.yaml \\
        --max-concurrent 3

    # Multiple configs × models (e.g. the 2x2 tool-ablation baselines)
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --config config/agent_baseline_none.yaml config/agent_baseline_search.yaml \\
        --model config/llm/base_custom.yaml

    # Keep the single_task Path B / RunLayout tree (no category-major reshape)
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --config config/agent_baseline_search.yaml --run-layout

Output structure (category-major, DEFAULT):
    logs/eval_batch/batch_{timestamp}/
    ├── <combo>/                       # combo = <config缩写>_<model>，见 CONFIG_ABBR
    │   ├── summary.md                 ← metadata table + query index
    │   ├── reports/<task_id>_report.md
    │   ├── console/<task_id>.log      ← captured stdout/stderr per task
    │   ├── traces/<task_id>_attempt_1_retry_0.json   (or Path B traces/<key>/)
    │   └── plans/<task_id>.json
    └── ...

Output structure (--run-layout, Path B tree per task, same as single_task):
    logs/eval_batch/batch_{timestamp}/<combo>/<task_id>/<run_id>/   # combo = <config缩写>_<model>
    ├── metadata.json
    ├── traces/{trajectory.jsonl, steps.jsonl, meta.json}
    ├── workspace/{plan/plan.json, report/, artifacts/ (sandbox only)}
    └── logs/{console.log, ...}

Input JSONL (each line):
    {"query": "What is quantum entanglement?"}
    {"query": "...", "task_id": "custom_id", "ground_truth": "optional"}
"""

from __future__ import annotations

import argparse
import asyncio
import ctypes
import gc
import json
import os
import random
import re
import shutil
import signal
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

import dotenv

CST = timezone(timedelta(hours=8))


@dataclass
class Task:
    """Lightweight task shape for batch filtering and worker serialization."""

    task_id: str
    task_question: str
    file_path: Optional[Any] = None
    ground_truth: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_question": self.task_question,
            "file_path": self.file_path,
            "ground_truth": self.ground_truth,
            "metadata": self.metadata.copy() if self.metadata else {},
        }


# ── Worker (module-level for pickling) ────────────────────────────────────────

def _is_batch_stopping_error(error_message: str) -> bool:
    """Return whether a task failure makes queued batch work unsafe to start."""
    return bool(error_message) and error_message.startswith(
        ("QUOTA_EXHAUSTED", "RESOURCE_UNAVAILABLE")
    )


def _set_pdeathsig():
    """Set worker death signal on Linux; no-op elsewhere."""
    if sys.platform == "linux":
        try:
            libc = ctypes.CDLL("libc.so.6", use_errno=True)
            PR_SET_PDEATHSIG = 1
            libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM, 0, 0, 0)
        except Exception:
            pass


def _worker_signal_handler(signum, frame):
    sys.exit(128 + signum)


def _worker_initializer(shared_circuit_event=None):
    if shared_circuit_event is not None:
        from miroflow.reliability import install_shared_circuit

        install_shared_circuit(shared_circuit_event)
    _set_pdeathsig()
    signal.signal(signal.SIGTERM, _worker_signal_handler)
    signal.signal(signal.SIGINT, _worker_signal_handler)

def _eval_worker(task_dict, cfg_dict, pass_at_k, max_retry, console_log_path,
                 plan_log_path, run_layout=False, run_layout_root="", run_id="",
                 sandbox_archive_dir="", sandbox_tmpfiles_dir=""):
    """ProcessPoolExecutor worker: runs one task, skips judge entirely.

    Two output modes:

    - **category-major** (default): trace monolith → ``cfg.output_dir`` (the
      model's ``traces/``), plan → ``plan_log_path``, stdout/stderr →
      ``console_log_path``. The parent process writes the per-task report into
      ``reports/``.
    - **run_layout** (``--run-layout``): build a single_task-style Path B tree
      under ``run_layout_root/<task_id>/<run_id>/`` (RunLayout). The worker sets
      the same four env vars single_task does, points the tracer at the run dir,
      and writes plan / traces / report / console *inside* that tree. A
      best-effort sandbox teardown runs in ``finally`` so code-sandbox configs
      (C/D) don't leak containers; per-task ``plan_file`` scoping keeps
      concurrent tasks isolated. (This is not the full WorkspaceBackend pipeline
      single_task uses — artifact/manifest collection is best-effort.)
    """
    import asyncio as _asyncio
    import gc as _gc
    from pathlib import Path as _Path
    from omegaconf import OmegaConf as _OC
    from miroflow.agents import build_agent_from_config as _build
    from miroflow.logging.task_tracer import set_tracer, get_tracer
    from miroflow.benchmark.eval_utils import Task as _Task
    from miroflow.benchmark.task_runner import run_single_task as _run
    from miroflow.llm.preflight import check_llm_endpoint

    _set_pdeathsig()
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    cfg = _OC.create(cfg_dict)
    task = _Task.from_dict(task_dict)

    layout = None
    report_path = None
    plan_file = _Path(plan_log_path) if plan_log_path else None
    resume_trace_dir = ""
    resume_in_place = False
    if run_layout:
        from miroflow.logging.run_layout import RunLayout

        layout = RunLayout.create(run_layout_root, task.task_id, run_id).ensure(sandbox=False)
        console_log_path = str(layout.logs_dir / "console.log")
        plan_file = layout.plan_json

        resume_trace_dir = str((task.metadata or {}).get("_resume_trace_dir", "") or "")
        resume_run_id = str((task.metadata or {}).get("_resume_run_id", "") or "")
        resume_in_place = bool(resume_trace_dir and resume_run_id and resume_run_id == run_id)

    # Redirect this worker's stdout/stderr to a per-task file (line-buffered).
    # Resumed-in-place tasks append so the prior attempt's console output
    # survives instead of being truncated by this attempt.
    _Path(console_log_path).parent.mkdir(parents=True, exist_ok=True)
    _console_fp = open(
        console_log_path, "a" if resume_in_place else "w", encoding="utf-8", buffering=1
    )
    sys.stdout = _console_fp
    sys.stderr = _console_fp

    if run_layout and resume_trace_dir:
        if resume_in_place:
            # Same run_id => layout.traces_dir/plan_file ARE the old trace's
            # files already. No copy needed — just tell the agent runner the
            # trace already has content so it continues seq numbers / message
            # deltas instead of re-recording (and duplicating) everything.
            task.metadata = dict(task.metadata or {})
            task.metadata["_resume_trace_seeded"] = True
            print(f"[run-layout] resuming in place, run_id={run_id} (plan.json/trajectory.jsonl unchanged)")
        else:
            # Defensive fallback: run_id didn't match (shouldn't normally
            # happen once the scheduler pipes _resume_run_id through) — fall
            # back to seeding a fresh run_id dir from the old trace files.
            src_dir = _Path(resume_trace_dir)
            seeded = False
            for name in ("trajectory.jsonl", "steps.jsonl"):
                src = src_dir / name
                dst = layout.traces_dir / name
                if src.exists() and not dst.exists():
                    shutil.copy2(src, dst)
                    seeded = True
            if seeded:
                task.metadata = dict(task.metadata or {})
                task.metadata["_resume_trace_seeded"] = True
                print(f"[run-layout] seeded trace from {src_dir}")

    if run_layout:
        # Mirror run_single_task.py's RunLayout wiring (env consumed by the
        # tracer + plan-manager + docker sandbox MCP subprocess).
        os.environ["PLAN_FILE_PATH"] = str(layout.plan_json)
        os.environ["EULER_TRACES_DIR"] = str(layout.traces_dir)
        os.environ["EULER_SANDBOX_EXEC_JSONL"] = str(layout.sandbox_exec_jsonl)
        os.environ["EULER_CONSOLE_MD"] = str(layout.console_log)
        set_tracer(run_layout_root)
        get_tracer().set_log_path(str(layout.run_dir))
    else:
        set_tracer(cfg.output_dir)
        _Path(plan_log_path).parent.mkdir(parents=True, exist_ok=True)
        os.environ["PLAN_FILE_PATH"] = plan_log_path

    # MCP subprocess inherits these envs; archives & downloads land inside the
    # batch tree instead of global dirs (§3.2.1).
    if sandbox_archive_dir:
        os.environ["SANDBOX_ARCHIVE_DIR"] = sandbox_archive_dir
    if sandbox_tmpfiles_dir:
        os.environ["SANDBOX_TMPFILES_DIR"] = sandbox_tmpfiles_dir

    agent = _build(cfg)

    loop = _asyncio.new_event_loop()
    _asyncio.set_event_loop(loop)
    loop.set_exception_handler(lambda _l, _c: None)

    try:
        llm_client = getattr(agent, "llm_client", None)
        if llm_client is not None:
            endpoint = check_llm_endpoint(llm_client)
            if endpoint is not None:
                print(
                    "[LLM preflight] reachable "
                    f"{endpoint.host}:{endpoint.port} ({endpoint.base_url})"
                )
        result = loop.run_until_complete(
            _run(
                cfg=cfg,
                agent=agent,
                task=task,
                pass_at_k=pass_at_k,
                max_retry=max_retry,
                evaluator=None,  # no judge
            )
        )
        if run_layout:
            # In Path B mode the worker owns report writing (parent skips it),
            # so the report lands in workspace/report/ of this task's tree.
            try:
                summary = ""
                if isinstance(result.model_response, dict):
                    summary = result.model_response.get("summary", "") or ""
                full_answer = result.model_boxed_answer or summary or "N/A"
                from miroflow.utils.report_utils import save_task_report
                report_path = save_task_report(
                    output_dir=layout.report_dir,
                    task_id=task.task_id,
                    status=result.status,
                    full_answer=full_answer,
                    model_info=llm_client.model_name if llm_client else "unknown",
                    ground_truth=task.ground_truth or None,
                    judge_result=result.judge_result or None,
                    error_message=result.error_message or None,
                )
            except Exception as _e:  # noqa: BLE001
                print(f"[run-layout] report write failed (non-fatal): {_e}")

        # ── Billing: persist per-task token cost (parity with run_single_task) ──
        # Without this the accumulated llm_client.total_tokens dies with the
        # worker process and the batch has zero accounting. Lands next to the
        # console log: run-layout → <task>/<run>/logs/, category → console/.
        # write_summary() later rglob's these billing_*.json to total each model.
        try:
            if llm_client is not None and getattr(llm_client, "billing_enabled", False):
                import json as _json
                from miroflow.billing.tracker import (
                    billing_numbers as _bn,
                    format_billing_summary as _fbs,
                )
                _tc = getattr(agent, "_tool_calls", {})
                _tc_stats = getattr(agent, "_tool_call_stats", None)
                _bdir = _Path(console_log_path).parent
                _bdir.mkdir(parents=True, exist_ok=True)
                _text = _fbs(llm_client, _tc, tool_call_stats=_tc_stats)
                if _text:
                    (_bdir / f"billing_{task.task_id}.txt").write_text(
                        _text, encoding="utf-8"
                    )
                _nums = _bn(llm_client, _tc, tool_call_stats=_tc_stats)
                _nums["task_id"] = task.task_id
                _nums["status"] = result.status
                (_bdir / f"billing_{task.task_id}.json").write_text(
                    _json.dumps(_nums, ensure_ascii=False, indent=2), encoding="utf-8"
                )
        except Exception as _e:  # noqa: BLE001
            print(f"[billing] write failed (non-fatal): {_e}")
        return result.to_dict()
    finally:
        try:
            close = getattr(agent, "aclose", None)
            if close is not None:
                loop.run_until_complete(close())
        except Exception:
            pass
        # Best-effort sandbox teardown (run-layout only). cleanup_task_sandboxes
        # destroys only sandboxes referenced in THIS task's plan_file, so
        # concurrent tasks' containers are untouched even at max_concurrent > 1.
        if run_layout and plan_file is not None:
            try:
                def _truthy(name: str) -> bool:
                    return os.environ.get(name, "").lower() in {"1", "true", "yes"}

                from miroflow.utils.sandbox_cleanup import cleanup_task_sandboxes

                registry_path = (
                    _Path(os.environ.get("SANDBOX_REGISTRY_DIR", "./logs/sandboxes"))
                    / "registry.json"
                )
                cleanup_task_sandboxes(
                    plan_file=plan_file,
                    output_dir=layout.run_dir,
                    report_path=report_path,
                    registry_path=registry_path,
                    pre_run_ids=None,
                    keep_alive=_truthy("SANDBOX_DEBUG") or _truthy("SANDBOX_KEEP_ALIVE"),
                    debug=_truthy("SANDBOX_DEBUG"),
                )
            except Exception as _e:  # noqa: BLE001
                print(f"[run-layout] sandbox cleanup failed (non-fatal): {_e}")
        loop.close()
        _gc.collect()
        try:
            _console_fp.flush()
            _console_fp.close()
        except Exception:
            pass


# ── Artifact collection (infrastructure fallback) ─────────────────────────────

def _collect_sandbox_artifacts(
    task_id: str,
    model_dir: Path,
    plans_dir: Path,
    run_layout: bool = False,
    run_layout_root: str = "",
    sandbox_archive_dir: str = "",
) -> int:
    """Move infra-archived artifacts into the task's output tree.

    When ``_archive_sandbox_artifacts`` in ``code_sandbox_docker.py`` fires
    (reaper TTL, or any ``_destroy_sandbox`` call), it saves files to
    ``<sandbox_archive_dir>/{sandbox_id}/`` (inside the batch output tree).
    This function reads the plan JSON to discover which sandbox_id(s) belong
    to *task_id*, then moves those archives into the proper per-task artifacts
    directory so they sit alongside the report and traces.

    Returns the number of items moved.
    """
    if sandbox_archive_dir:
        infra_artifacts = Path(sandbox_archive_dir)
    else:
        infra_artifacts = model_dir / "sandbox_archives"
    if not infra_artifacts.is_dir():
        return 0

    # Discover sandbox_ids from plan JSON
    sandbox_ids: list[str] = []
    _SID_RE = re.compile(r"sandbox_id=(\S+)")

    plan_candidates = [
        plans_dir / f"{task_id}.json",
    ]
    if run_layout and run_layout_root:
        plan_candidates.extend(
            sorted(Path(run_layout_root).glob(f"{task_id}/*/workspace/plan/plan.json"))
        )

    for plan_path in plan_candidates:
        if not plan_path.exists():
            continue
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for item in plan.get("items", []):
            notes = item.get("notes") or ""
            for m in _SID_RE.finditer(notes):
                sid = m.group(1).strip(".,;")
                if sid and sid not in sandbox_ids:
                    sandbox_ids.append(sid)

    if not sandbox_ids:
        return 0

    # Determine destination
    if run_layout and run_layout_root:
        # RunLayout: workspace/artifacts/ inside the task tree
        task_trees = sorted(Path(run_layout_root).glob(f"{task_id}/*/workspace/artifacts"))
        dest = task_trees[0] if task_trees else model_dir / task_id / "artifacts"
    else:
        dest = model_dir / "artifacts" / task_id

    moved = 0
    for sid in sandbox_ids:
        src = infra_artifacts / sid
        if not src.is_dir():
            continue
        dest.mkdir(parents=True, exist_ok=True)
        for item in src.iterdir():
            target = dest / item.name
            try:
                if item.is_dir():
                    if target.exists():
                        shutil.copytree(item, target, dirs_exist_ok=True)
                    else:
                        shutil.move(str(item), str(target))
                else:
                    shutil.move(str(item), str(target))
                moved += 1
            except Exception as exc:  # noqa: BLE001
                print(f"  [WARN] move artifact {item} → {target} failed: {exc}")
        # Clean up empty source dir
        try:
            shutil.rmtree(src, ignore_errors=True)
        except Exception:
            pass

    if moved:
        print(f"  [artifacts] {task_id}: moved {moved} item(s) from infra archive → {dest}")
    return moved


# ── Execution ─────────────────────────────────────────────────────────────────

def run_eval_tasks(
    cfg,
    tasks: List[Task],
    max_concurrent: int,
    pass_at_k: int,
    max_retry: int,
    console_dir: Path,
    plans_dir: Path,
    reports_dir: Path,
    model_name: str,
    run_layout: bool = False,
    run_layout_root: str = "",
    run_id: str = "",
) -> tuple[List[TaskResult], bool]:
    """Run tasks concurrently with ProcessPoolExecutor, no judge.

    Returns ``(results, quota_stop)``. ``quota_stop`` is True when a task reported
    a permanent shared-resource failure and dispatch of the remaining tasks was
    cancelled — the caller should stop the whole batch.

    category-major (default): each worker's stdout/stderr → ``console_dir/{id}.log``,
    plan → ``plans_dir/{id}.json``, and the parent streams the report into
    ``reports_dir/{id}_report.md`` as each task finishes.

    run_layout (``--run-layout``): each worker builds its own Path B tree under
    ``run_layout_root/<task_id>/<run_id>/`` and writes plan / traces / report /
    console there itself, so the category dirs are unused and the parent skips
    the report write.
    """
    from omegaconf import OmegaConf
    from miroflow.benchmark.eval_utils import Task, TaskResult, STATUS_FAILED
    from miroflow.reliability import (
        is_reliability_enabled,
        iter_bounded_futures,
        reliability_max_in_flight,
    )

    if not run_layout:
        reports_dir.mkdir(parents=True, exist_ok=True)
        console_dir.mkdir(parents=True, exist_ok=True)
        plans_dir.mkdir(parents=True, exist_ok=True)
    cfg_dict = OmegaConf.to_container(cfg, resolve=True)
    shuffled = tasks.copy()
    random.shuffle(shuffled)
    _model_dir = reports_dir.parent
    _sandbox_archive_dir = str(_model_dir / "sandbox_archives")
    _sandbox_tmpfiles_dir = str(_model_dir / "tmpfiles")
    worker_args = [
        (t.to_dict(), cfg_dict, pass_at_k, max_retry,
         "" if run_layout else str(console_dir / f"{t.task_id}.log"),
         "" if run_layout else str(plans_dir / f"{t.task_id}.json"),
         run_layout, run_layout_root,
         # Resumed tasks reuse their own trace's run_id so plan.json /
         # trajectory.jsonl are the SAME files, not a fresh empty pair;
         # everything else gets the batch's shared run_id as before.
         (t.metadata or {}).get("_resume_run_id") or run_id,
         _sandbox_archive_dir, _sandbox_tmpfiles_dir)
        for t in shuffled
    ]
    task_id_to_idx = {t.task_id: i for i, t in enumerate(tasks)}
    results_dict: dict = {}
    quota_stop = False  # set True when a task reports an exhausted quota/balance

    reliability_enabled = is_reliability_enabled()
    mp_context = None
    if sys.platform == "linux":
        from multiprocessing import get_context
        mp_context = get_context("forkserver")
    elif reliability_enabled:
        from multiprocessing import get_context

        mp_context = get_context()

    shared_circuit_event = mp_context.Event() if reliability_enabled else None

    executor = ProcessPoolExecutor(
        max_workers=max_concurrent,
        mp_context=mp_context,
        initializer=_worker_initializer,
        initargs=(shared_circuit_event,),
    )
    try:
        if reliability_enabled:
            max_in_flight = reliability_max_in_flight(max_concurrent)
            print(
                f"  Reliability admission window: {max_in_flight} "
                f"(requested workers: {max_concurrent})"
            )
            completed_futures = iter_bounded_futures(
                worker_args,
                lambda args: executor.submit(_eval_worker, *args),
                max_in_flight=max_in_flight,
            )
        else:
            futures = {
                executor.submit(_eval_worker, *args): args
                for args in worker_args
            }
            completed_futures = (
                (future, futures[future]) for future in as_completed(futures)
            )

        for future, worker_arg in completed_futures:
            task_id = worker_arg[0]["task_id"]
            try:
                result = TaskResult.from_dict(future.result())
                results_dict[task_id] = result
                print(f"  [{len(results_dict)}/{len(shuffled)}] {task_id} done")
            except Exception as e:
                print(f"  [ERROR] {task_id}: {e}")
                td = next(a[0] for a in worker_args if a[0]["task_id"] == task_id)
                r = TaskResult(task=Task.from_dict(td))
                r.status = STATUS_FAILED
                r.error_message = str(e)
                results_dict[task_id] = r
            # Stream report to disk the instant this task finishes, so partial
            # results are inspectable mid-batch instead of only at the end.
            # In run_layout mode the worker already wrote the report into its
            # own workspace/report/, so the parent skips this.
            if not run_layout:
                try:
                    write_individual_report(results_dict[task_id], reports_dir, model_name)
                except Exception as e:
                    print(f"  [WARN] failed to write report for {task_id}: {e}")
            # Collect any infra-archived artifacts that _archive_sandbox_artifacts
            # saved before container removal (safety-net for reaper/crash paths).
            try:
                _collect_sandbox_artifacts(
                    task_id=task_id,
                    model_dir=reports_dir.parent,
                    plans_dir=plans_dir,
                    run_layout=run_layout,
                    run_layout_root=run_layout_root,
                    sandbox_archive_dir=_sandbox_archive_dir,
                )
            except Exception as e:  # noqa: BLE001
                print(f"  [WARN] artifact collection for {task_id}: {e}")
            # A permanent shared-resource failure → stop dispatching the rest.
            # Already-running workers (up to max_concurrent) finish; queued ones
            # are cancelled. Completed reports are on disk for --skip-completed-from.
            err_msg = results_dict[task_id].error_message or ""
            if _is_batch_stopping_error(err_msg):
                quota_stop = True
                if shared_circuit_event is not None:
                    shared_circuit_event.set()
                print(f"\n  {'!'*56}")
                print(f"  SHARED RESOURCE FAILURE on {task_id}: {err_msg[:120]}")
                print("  Stopping batch dispatch (cancelling queued tasks)...")
                print(f"  {'!'*56}")
                executor.shutdown(wait=False, cancel_futures=True)
                break
    except KeyboardInterrupt:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        executor.shutdown(wait=True)

    results = [results_dict[t.task_id] for t in tasks if t.task_id in results_dict]
    results.sort(key=lambda r: task_id_to_idx.get(r.task.task_id, len(tasks)))
    return results, quota_stop


# ── IO helpers ────────────────────────────────────────────────────────────────

def load_queries(jsonl_path: str) -> List[Task]:
    tasks: List[Task] = []
    with open(jsonl_path, encoding="utf-8") as f:
        for i, raw in enumerate(f):
            raw = raw.strip()
            if not raw:
                continue
            obj = json.loads(raw)
            question_key = "query" if "query" in obj else "question"
            tasks.append(Task(
                task_id=obj.get("task_id") or f"eval_{i:04d}",
                task_question=obj[question_key],
                ground_truth=obj.get("ground_truth", ""),
                file_path=obj.get("file_path"),
                metadata={"source": jsonl_path, "index": i},
            ))
    return tasks


def _extract_summary(result: TaskResult) -> str:
    if isinstance(result.model_response, dict):
        s = result.model_response.get("summary", "")
        if s:
            return s
    return result.model_boxed_answer or ""


def _coerce_positive_int(value: Any, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _env_positive_int(names: List[str], default: int) -> int:
    for name in names:
        value = os.environ.get(name)
        if value:
            return _coerce_positive_int(value, default)
    return default


def _content_to_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_content_to_text(item) for item in value)
    if isinstance(value, dict):
        if isinstance(value.get("text"), str):
            return value["text"]
        if "content" in value:
            return _content_to_text(value["content"])
    return ""


def _result_trace_paths(result: TaskResult, reports_dir: Path) -> List[Path]:
    paths: List[Path] = []
    for raw in [result.log_path] + [
        getattr(attempt, "log_path", None) for attempt in result.attempts
    ]:
        if raw:
            paths.append(Path(raw))

    traces_dir = reports_dir.parent / "traces"
    paths.extend(
        sorted(traces_dir.glob(f"task_{result.task.task_id}_attempt_*_retry_*.json"))
    )
    # Path B (transparent .jsonl, D5): per-task traces/<key>/ dirs carrying
    # meta.json. load_task_log accepts the dir directly.
    paths.extend(
        sorted(p.parent for p in traces_dir.glob(f"*{result.task.task_id}*/meta.json"))
    )

    seen = set()
    deduped: List[Path] = []
    for path in paths:
        key = str(path)
        if key not in seen and path.exists():
            seen.add(key)
            deduped.append(path)
    return deduped


def _last_assistant_reply_from_trace(trace_path: Path, min_chars: int = 500) -> str:
    # Read through the normalising loader so a flat {key}.json monolith and a
    # Path B traces/ dir are both consumed transparently (§4.3 / D5).
    try:
        from miroflow.logging.task_tracer import load_task_log

        data = load_task_log(trace_path)
    except Exception:
        return ""

    candidates: List[str] = []
    for event in data.get("events", []):
        if not isinstance(event, dict):
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("role") != "assistant":
            continue
        text = _content_to_text(payload.get("content")).strip()
        if len(text) < min_chars:
            continue
        if "<use_mcp_tool>" in text:
            continue
        candidates.append(text)

    return candidates[-1] if candidates else ""


def _trace_fallback_summary(result: TaskResult, reports_dir: Path) -> str:
    for trace_path in reversed(_result_trace_paths(result, reports_dir)):
        text = _last_assistant_reply_from_trace(trace_path)
        if text:
            return (
                "_summary/final_boxed_answer 为空；以下内容从 trace 中最后一条较长 "
                f"assistant 回复兜底恢复（source: `{trace_path.name}`）。_\n\n"
                f"{text}"
            )
    return ""


def _resolve_previous_reports_dir(path: str, folder_name: str) -> Path:
    base = Path(path)
    if base.name == "reports":
        return base
    if (base / "reports").is_dir():
        return base / "reports"
    if (base / folder_name / "reports").is_dir():
        return base / folder_name / "reports"
    return base


def _report_body(text: str) -> str:
    marker = "\n---\n"
    if marker in text:
        return text.split(marker, 1)[1].strip()
    return text.strip()


def _is_completed_report(report_path: Path, min_report_chars: int) -> tuple[bool, str]:
    if not report_path.exists():
        return False, "missing_report"
    try:
        text = report_path.read_text(encoding="utf-8")
    except Exception as exc:
        return False, f"read_error:{exc}"

    if "_（无输出）_" in text:
        return False, "empty_output_marker"
    if "**状态**: ✗" in text or "**状态**: failed" in text:
        return False, "failed_status"
    if "completed" not in text:
        return False, "not_completed"

    body_len = len(_report_body(text))
    if body_len < min_report_chars:
        return False, f"too_short:{body_len}"
    return True, "completed"


def _run_layout_report_complete(report_path: Path) -> tuple[bool, str]:
    """run-layout completion check: was a report *generated* with a done status.

    Deliberately does NOT gate on body length — a short but legitimately completed
    report still counts as done (avoids re-running good short answers forever). A
    task only reruns when no report was written (crash / kill / quota abort before
    the worker's report write) or the status is not completed.
    """
    if not report_path.exists() or report_path.stat().st_size == 0:
        return False, "missing_report"
    try:
        text = report_path.read_text(encoding="utf-8")
    except Exception as exc:
        return False, f"read_error:{exc}"
    if "**Status:** failed" in text or "**状态**: ✗" in text or "**状态**: failed" in text:
        return False, "failed_status"
    if "completed" not in text:
        return False, "not_completed"
    return True, "completed"


def _run_layout_best_trace_dir(task_dir: Path) -> Path | None:
    """Choose this task's trace with the longest recoverable main-agent history.

    Scans every historical ``<task_id>/<run_id>/traces`` directly instead of
    deriving candidates from ``workspace/report/*.md`` — a task interrupted
    before it ever wrote a report (quota exhaustion / Ctrl-C / SIGKILL, the
    exact scenario ``--resume-failed-from-trace`` exists for) has no report
    file, so report-derived discovery would silently find nothing to resume.
    """
    best_trace: Path | None = None
    best_len = -1
    try:
        from miroflow.logging.task_tracer import load_task_log
    except Exception:
        load_task_log = None

    for trace_dir in sorted(task_dir.glob("*/traces")):
        if not trace_dir.exists():
            continue
        history_len = 0
        if load_task_log is not None:
            try:
                data = load_task_log(trace_dir)
                agents = data.get("agent_states") or {}
                state = (agents.get("main_agent") or {}).get("state") or {}
                history_len = len(state.get("message_history") or [])
            except Exception:
                history_len = 0
        if history_len > best_len:
            best_trace = trace_dir
            best_len = history_len
    return best_trace


def filter_tasks_for_rerun(
    tasks: List[Task],
    previous_reports_dirs: List[Path],
    min_report_chars: int,
) -> tuple[List[Task], List[Task], dict[str, str]]:
    pending: List[Task] = []
    skipped: List[Task] = []
    reasons: dict[str, str] = {}
    for task in tasks:
        checked_reasons = []
        ok = False
        reason = "missing_report"
        for previous_reports_dir in previous_reports_dirs:
            report_path = previous_reports_dir / f"{task.task_id}_report.md"
            ok, reason = _is_completed_report(report_path, min_report_chars)
            checked_reasons.append(reason)
            if ok:
                break
        if not ok and checked_reasons:
            reason = ",".join(sorted(set(checked_reasons)))
        reasons[task.task_id] = reason
        if ok:
            skipped.append(task)
        else:
            pending.append(task)
    return pending, skipped, reasons


def filter_tasks_for_rerun_run_layout(
    tasks: List[Task],
    combo_dir: Path,
    delete: bool = True,
    resume_failed_from_trace: bool = False,
) -> tuple[List[Task], List[Task], dict[str, str], List[Path]]:
    """run-layout resume in place: split tasks into completed (skip) vs pending.

    A task counts as *completed* when its per-task tree
    ``<combo_dir>/<task_id>/<run_id>/workspace/report/report_<task_id>.md`` exists
    with a completed status (newest run_id wins) — see
    :func:`_run_layout_report_complete`. Completion is judged by *whether a report
    was generated*, not by its length. For every pending task, any leftover
    ``<combo_dir>/<task_id>/`` subtree is deleted unless ``delete=False``. With
    ``resume_failed_from_trace=True``, failed/incomplete tasks keep their old
    subtree and carry ``metadata["_resume_trace_dir"]`` (newest recoverable
    trace, found by scanning ``<task_id>/*/traces`` directly rather than via
    ``workspace/report/``, since an interrupted task may have no report at
    all) plus ``metadata["_resume_run_id"]`` (that trace's own run_id) so the
    worker can resume writing into the same ``plan.json``/``trajectory.jsonl``
    instead of seeding a fresh run_id directory.

    Returns ``(pending, skipped, reasons, stale_dirs)``; ``stale_dirs`` lists
    trees that were (or, in dry-run, would be) removed.
    """
    import shutil

    pending: List[Task] = []
    skipped: List[Task] = []
    reasons: dict[str, str] = {}
    removed: List[Path] = []
    for task in tasks:
        task_dir = combo_dir / task.task_id
        reports = sorted(
            task_dir.glob(f"*/workspace/report/report_{task.task_id}.md"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        ok, reason = (False, "missing_report")
        if reports:
            ok, reason = _run_layout_report_complete(reports[0])
        reasons[task.task_id] = reason
        if ok:
            skipped.append(task)
        else:
            if resume_failed_from_trace:
                trace_dir = _run_layout_best_trace_dir(task_dir)
                if trace_dir is not None:
                    task.metadata = dict(task.metadata or {})
                    task.metadata["_resume_trace_dir"] = str(trace_dir)
                    task.metadata["_resume_run_id"] = trace_dir.parent.name
                    reasons[task.task_id] = f"{reason}+resume_trace"
            pending.append(task)
            if task_dir.exists():
                removed.append(task_dir)
                if delete:
                    shutil.rmtree(task_dir, ignore_errors=True)
    return pending, skipped, reasons, removed


def write_rerun_jsonl(tasks: List[Task], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for task in tasks:
            obj = {
                "task_id": task.task_id,
                "query": task.task_question,
            }
            if task.ground_truth:
                obj["ground_truth"] = task.ground_truth
            if task.file_path:
                obj["file_path"] = task.file_path
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    return path


# config 文件 stem → 输出目录名的缩写前缀。
# "" 表示不加前缀（保留裸 model 名，兼容主线 8 模型已跑目录）。
# 未登记的 config 会在启动时报错退出，避免误配跑出与 judge 对不上的目录名。
CONFIG_ABBR = {
    "agent_baseline_search": "",          # 主线 baseline → deepseek / gpt55 ...
    "agent_deep_research_plan": "single",  # 旧单 agent → single_deepseek
    "agent_multi_deep_research": "multi",   # 多 agent  → multi_deepseek
    "agent_multi_browsecomp_plus": "browsecomp_plus",
    "agent_multi_browsecomp_plus_stdio": "browsecomp_plus_stdio",
    "agent_multi_browsecomp_plus_qwen35_worker_cap4": "browsecomp_plus_qwen35_cap4",
    "agent_multi_widesearch": "widesearch",
    "agent_multi_deepwidesearch": "deepwidesearch",
}


def _model_folder_name(model_path: Optional[str]) -> str:
    """Derive short folder name from llm config path or env fallback."""
    path = model_path or os.environ.get("ACTIVE_LLM_CONFIG", "")
    if not path:
        return "default"
    stem = Path(path).stem          # e.g. "base_kimi_k25"
    return stem.replace("base_", "", 1)  # "kimi_k25"


def _combo_name(config_path: str, model_folder: str) -> str:
    """输出目录名 = <config缩写>_<model>；缩写为空时退回裸 model 名。

    combo 即 judge 扫描的 <model> 榜单 key 那层目录名，必须单层且稳定。
    未登记的 config 抛 KeyError，由 main() 在启动时统一拦成报错退出。
    """
    stem = Path(config_path).stem
    abbr = CONFIG_ABBR[stem]
    return f"{abbr}_{model_folder}" if abbr else model_folder


def _normalize_extra_overrides(overrides: Optional[List[str]]) -> List[str]:
    """Make common LLM overrides work with Hydra struct mode.

    Agent configs usually contain only ``main_agent.llm._base_`` at compose
    time; fields from that base file are merged later by the LLM factory.
    Therefore Hydra needs ``+`` for ad-hoc fields such as
    ``main_agent.llm.model_name=...``.
    """
    normalized: List[str] = []
    for item in overrides or []:
        key = item.split("=", 1)[0]
        if (
            key.startswith("main_agent.llm.")
            and key != "main_agent.llm._base_"
            and not key.startswith(("+", "~"))
        ):
            normalized.append("+" + item)
        else:
            normalized.append(item)
    return normalized


# ── Report generation ─────────────────────────────────────────────────────────

def write_individual_report(result: TaskResult, reports_dir: Path, model_name: str) -> Path:
    status_icon = "✓" if result.status == "completed" else "✗"
    summary = _extract_summary(result)
    if not summary:
        summary = _trace_fallback_summary(result, reports_dir)
    lines = [
        f"# {result.task.task_id}",
        "",
        f"**问题**: {result.task.task_question}",
        f"**状态**: {status_icon} {result.status}",
        f"**模型**: `{model_name}`",
        "",
        "---",
        "",
        summary if summary else "_（无输出）_",
    ]
    path = reports_dir / f"{result.task.task_id}_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_summary(
    results: List[TaskResult],
    model_dir: Path,
    model_name: str,
    model_config: str,
    agent_config: str,
    max_concurrent: int,
    elapsed: float,
) -> Path:
    completed = sum(1 for r in results if r.status == "completed")
    failed = len(results) - completed
    mins, secs = divmod(int(elapsed), 60)

    # Aggregate per-task billing. Workers drop a billing_<id>.json next to each
    # console log; rglob covers both layouts (run-layout: <task>/<run>/logs/,
    # category: console/). Silently yields zeros if billing was disabled.
    import json as _json
    total_cost = 0.0
    total_prompt = total_completion = total_cached = 0
    n_billed = 0
    for bp in model_dir.rglob("billing_*.json"):
        try:
            d = _json.loads(bp.read_text(encoding="utf-8"))
        except Exception:
            continue
        total_cost += float(d.get("total_cost", 0) or 0)
        total_prompt += int(d.get("prompt_tokens", 0) or 0)
        total_completion += int(d.get("completion_tokens", 0) or 0)
        total_cached += int(d.get("cached_tokens", 0) or 0)
        n_billed += 1

    lines = [
        "# Eval Summary",
        "",
        "| 项目 | 值 |",
        "|------|-----|",
        f"| 模型 | `{model_name}` |",
        f"| 模型配置 | `{model_config}` |",
        f"| Agent 配置 | `{agent_config}` |",
        f"| 并发数 | {max_concurrent} |",
        f"| 总 Query 数 | {len(results)} |",
        f"| 成功 | {completed} |",
        f"| 失败 | {failed} |",
        f"| 耗时 | {mins}m {secs}s |",
    ]
    if n_billed:
        lines += [
            f"| 计费任务数 | {n_billed} |",
            f"| 输入 tokens | {total_prompt:,}（含缓存 {total_cached:,}） |",
            f"| 输出 tokens | {total_completion:,} |",
            f"| **总费用** | **${total_cost:.4f}** |",
        ]
    lines += [
        f"| 生成时间 | {datetime.now(CST).strftime('%Y-%m-%d %H:%M:%S')} |",
        "",
        "---",
        "",
        "## Queries",
        "",
        "| # | Task ID | 问题 | 状态 |",
        "|---|---------|------|------|",
    ]
    for i, r in enumerate(results, 1):
        icon = "✓" if r.status == "completed" else "✗"
        q = r.task.task_question[:60].replace("|", "\\|")
        if len(r.task.task_question) > 60:
            q += "…"
        lines.append(f"| {i} | `{r.task.task_id}` | {q} | {icon} |")

    path = model_dir / "summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Batch deep-research eval: multiple queries × multiple models"
    )
    parser.add_argument(
        "--queries", required=True,
        help='JSONL 文件，每行: {"query": "...", "task_id"?: "...", "ground_truth"?: "..."}',
    )
    parser.add_argument(
        "--model", nargs="*", default=None,
        help="LLM 配置文件（可多个），e.g. config/llm/base_kimi.yaml config/llm/base_custom.yaml",
    )
    parser.add_argument(
        "--max-concurrent", type=int, default=3,
        help="每个模型的并发任务数（默认 3）",
    )
    parser.add_argument(
        "--pass-at-k", type=int, default=None,
        help="每个 task 的外层尝试次数；默认读取 config.benchmark.execution.pass_at_k",
    )
    parser.add_argument(
        "--task-max-retry", "--max-retry",
        dest="task_max_retry",
        type=int,
        nargs="?",
        const=2,
        default=None,
        help=(
            "每个 task 的任务级运行次数，包含第一次运行；只写 flag 时默认 2。"
            "未指定时读取 TASK_MAX_RETRIES/EVAL_MAX_RETRIES 或 config.benchmark.execution.max_retry"
        ),
    )
    parser.add_argument(
        "--skip-completed-from", "--resume-from",
        dest="skip_completed_from",
        nargs="+",
        default=None,
        help=(
            "续跑：已 completed 且有正文的 report 跳过，缺失/failed/无输出/太短的重跑。"
            "category-major：传一个或多个旧 batch/model/reports 目录，新建 batch 写重跑结果。"
            "run-layout：传该学科的 batch_<ts> 目录，原地续跑写回同一棵树（不新建 batch），"
            "未完成的 <task_id>/ 子树删旧建新。"
        ),
    )
    parser.add_argument(
        "--min-report-chars", type=int, default=200,
        help="判定 report 有内容的最小正文字符数（默认 200）",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="只检查哪些 task 需要重跑，不启动 worker、不调用 LLM",
    )
    parser.add_argument(
        "--output-dir", default="logs/eval_batch",
        help="输出根目录（默认 logs/eval_batch）",
    )
    parser.add_argument(
        "--config", nargs="+", default=["config/agent_deep_research_plan.yaml"],
        help=(
            "Agent 配置文件，可多个空格分隔（默认 config/agent_deep_research_plan.yaml）。"
            "与 --model 做笛卡尔积：每个 config × 每个 model 各跑一遍。输出目录名 combo ="
            " <config缩写>_<model>（缩写见 CONFIG_ABBR，未登记的 config 会报错退出）。"
        ),
    )
    parser.add_argument(
        "--run-layout", action="store_true",
        help=(
            "保留 single_task 的 Path B / RunLayout 每任务目录树，不做 category-major 重构："
            "<out>/batch_<ts>/<combo>/<task_id>/<run_id>/{traces,workspace,logs}，combo=<config缩写>_<model>。"
            "默认关（沿用 reports/console/traces/plans 分层）。"
        ),
    )
    parser.add_argument(
        "--resume-failed-from-trace", action="store_true",
        help=(
            "仅用于 --run-layout --skip-completed-from：failed/empty 任务不删旧目录，"
            "而是从最新 failed run 的 traces 投影出 main_agent.message_history 后续跑，"
            "新结果写入同一 task 目录下的新 run_id。"
        ),
    )
    parser.add_argument(
        "--override",
        nargs="+",
        metavar="KEY=VALUE",
        help="Hydra config overrides, e.g. --override main_agent.llm.model_name=gpt-5.4",
    )
    args = parser.parse_args()

    dotenv.load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

    tasks = load_queries(args.queries)
    if not tasks:
        print(f"Error: no queries in {args.queries}")
        return 1
    print(f"Loaded {len(tasks)} queries from {args.queries}")

    run_ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    # run-layout + --skip-completed-from continues *in place* under the batch dir
    # the user points at (same tree — no new batch_<ts>): completed per-task trees
    # are skipped, pending ones are deleted and rebuilt. category-major keeps the
    # original "new batch, skip from old" behavior (results split across two dirs).
    resume_in_place = bool(args.run_layout and args.skip_completed_from)
    if resume_in_place:
        base_output = Path(args.skip_completed_from[0])
        if not base_output.is_dir():
            print(
                "Error: --skip-completed-from dir not found for run-layout resume: "
                f"{base_output}"
            )
            return 1
        print(f"[run-layout resume] continuing in place under {base_output}")
    else:
        base_output = Path(args.output_dir) / f"batch_{run_ts}"
    base_output.mkdir(parents=True, exist_ok=True)

    model_paths: List[Optional[str]] = args.model if args.model else [None]
    config_paths: List[str] = args.config
    unknown_configs = [p for p in config_paths if Path(p).stem not in CONFIG_ABBR]
    if unknown_configs:
        print("Error: 以下 config 未在 CONFIG_ABBR 登记缩写，拒绝运行：")
        for p in unknown_configs:
            print(f"  - {p}  (stem: {Path(p).stem})")
        print("已登记: " + ", ".join(sorted(CONFIG_ABBR)))
        print("请在 scripts/run_eval_batch.py 的 CONFIG_ABBR 补充映射后重跑。")
        return 1
    all_ok = True

    # Cartesian product: every config × every model. combo = <config缩写>_<model>
    # （单层目录名 = judge 榜单 key），缩写映射见 CONFIG_ABBR。
    for config_path in config_paths:
        for model_path in model_paths:
            model_folder = _model_folder_name(model_path)
            combo = _combo_name(config_path, model_folder)
            print(f"\n{'='*60}")
            print(f"Config: {config_path}")
            print(f"Model : {model_folder}  ({model_path or 'env default'})")
            print(f"{'='*60}")

            # --model overrides ACTIVE_LLM_CONFIG so factory picks it up in workers
            if model_path:
                os.environ["ACTIVE_LLM_CONFIG"] = model_path

            model_dir = base_output / combo
            # category-major dirs (unused in --run-layout mode)
            reports_dir = model_dir / "reports"
            traces_dir = model_dir / "traces"
            console_dir = model_dir / "console"
            plans_dir = model_dir / "plans"
            if not args.run_layout:
                for d in (reports_dir, traces_dir, console_dir, plans_dir):
                    d.mkdir(parents=True, exist_ok=True)
            else:
                model_dir.mkdir(parents=True, exist_ok=True)

            model_tasks = tasks
            if args.skip_completed_from and not args.run_layout:
                previous_reports_dirs = [
                    _resolve_previous_reports_dir(path, combo)
                    for path in args.skip_completed_from
                ]
                model_tasks, skipped_tasks, reasons = filter_tasks_for_rerun(
                    tasks,
                    previous_reports_dirs,
                    _coerce_positive_int(args.min_report_chars, 200),
                )
                rerun_path = write_rerun_jsonl(model_tasks, model_dir / "rerun_tasks.jsonl")
                print(
                    "  resume_from: "
                    + ", ".join(str(path) for path in previous_reports_dirs)
                )
                print(f"  skipped    : {len(skipped_tasks)} completed/contentful")
                print(f"  rerun      : {len(model_tasks)} pending/failed/empty")
                print(f"  rerun_jsonl: {rerun_path}")
                if model_tasks:
                    preview = ", ".join(t.task_id for t in model_tasks[:20])
                    suffix = " ..." if len(model_tasks) > 20 else ""
                    print(f"  rerun_ids  : {preview}{suffix}")
                reason_counts: dict[str, int] = {}
                for task in model_tasks:
                    reason = reasons.get(task.task_id, "unknown")
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1
                if reason_counts:
                    print(
                        "  rerun_reason: "
                        + ", ".join(f"{k}={v}" for k, v in sorted(reason_counts.items()))
                    )
            elif args.skip_completed_from and args.run_layout:
                # run-layout resume in place: model_dir IS the existing combo dir
                # under the same batch. Skip tasks whose per-task tree already holds
                # a contentful completed report; delete any stale subtree for the
                # rest so the rerun rebuilds a single clean tree (delete-old-rebuild).
                model_tasks, skipped_tasks, reasons, removed = (
                    filter_tasks_for_rerun_run_layout(
                        tasks,
                        model_dir,
                        delete=(not args.dry_run and not args.resume_failed_from_trace),
                        resume_failed_from_trace=args.resume_failed_from_trace,
                    )
                )
                if args.resume_failed_from_trace:
                    _rm_verb = "preserved for trace resume"
                else:
                    _rm_verb = "would delete" if args.dry_run else "deleted"
                print(f"  resume_in  : {model_dir}")
                if args.resume_failed_from_trace:
                    print("  resume_mode: failed tasks continue from latest trace message_history")
                print(f"  skipped    : {len(skipped_tasks)} completed/contentful")
                print(f"  rerun      : {len(model_tasks)} pending/failed/empty")
                print(f"  stale_dirs : {len(removed)} stale subtree(s) {_rm_verb}")
                if model_tasks:
                    preview = ", ".join(t.task_id for t in model_tasks[:20])
                    suffix = " ..." if len(model_tasks) > 20 else ""
                    print(f"  rerun_ids  : {preview}{suffix}")
                    if args.resume_failed_from_trace:
                        resumable = sum(1 for t in model_tasks if (t.metadata or {}).get("_resume_trace_dir"))
                        print(f"  trace_resume: {resumable} task(s) with recoverable trace")
                reason_counts: dict[str, int] = {}
                for task in model_tasks:
                    reason = reasons.get(task.task_id, "unknown")
                    reason_counts[reason] = reason_counts.get(reason, 0) + 1
                if reason_counts:
                    print(
                        "  rerun_reason: "
                        + ", ".join(f"{k}={v}" for k, v in sorted(reason_counts.items()))
                    )

            dry_pass_at_k = _coerce_positive_int(args.pass_at_k, 1)
            dry_max_retry = (
                _coerce_positive_int(args.task_max_retry, 2)
                if args.task_max_retry is not None
                else _env_positive_int(["TASK_MAX_RETRIES", "EVAL_MAX_RETRIES"], 1)
            )
            if not model_tasks:
                print(f"  output     : {model_dir}")
                print("  Nothing to run: all JSONL tasks already have usable completed reports.")
                continue
            if args.dry_run:
                print(f"  model_name : {model_folder}")
                print(f"  workers    : {args.max_concurrent}")
                print(f"  pass@k     : {dry_pass_at_k}")
                print(f"  task_retry : {dry_max_retry}")
                print(f"  layout     : {'run-layout (Path B tree)' if args.run_layout else 'category-major'}")
                print(f"  output     : {model_dir}")
                print("  Dry run: not starting workers.")
                continue

            from config import load_config

            # flat: JSON traces inherit output_dir → traces/. run-layout: output_dir
            # is the combo root; each worker builds <root>/<task_id>/<run_id>/.
            overrides = [f"output_dir={model_dir if args.run_layout else traces_dir}"]
            if model_path:
                overrides.append(f"main_agent.llm._base_={model_path}")
            overrides.extend(_normalize_extra_overrides(args.override))
            cfg = load_config(config_path, *overrides)

            model_name = cfg.main_agent.llm.get("model_name", model_folder)
            execution_cfg = cfg.get("benchmark", {}).get("execution", {})
            pass_at_k = (
                args.pass_at_k
                if args.pass_at_k is not None
                else _coerce_positive_int(execution_cfg.get("pass_at_k"), 1)
            )
            max_retry_default = _coerce_positive_int(execution_cfg.get("max_retry"), 1)
            max_retry = (
                args.task_max_retry
                if args.task_max_retry is not None
                else _env_positive_int(["TASK_MAX_RETRIES", "EVAL_MAX_RETRIES"], max_retry_default)
            )
            pass_at_k = _coerce_positive_int(pass_at_k, 1)
            max_retry = _coerce_positive_int(max_retry, 1)

            print(f"  model_name : {model_name}")
            print(f"  workers    : {args.max_concurrent}")
            print(f"  pass@k     : {pass_at_k}")
            print(f"  task_retry : {max_retry}")
            print(f"  layout     : {'run-layout (Path B tree)' if args.run_layout else 'category-major'}")
            print(f"  output     : {model_dir}")
            if not args.run_layout:
                print(f"  reports    : {reports_dir}")
                print(f"  traces     : {traces_dir}")
                print(f"  console    : {console_dir}")
                print(f"  plans      : {plans_dir}")

            start = time.time()
            results, quota_stop = run_eval_tasks(
                cfg, model_tasks, args.max_concurrent, pass_at_k, max_retry,
                console_dir, plans_dir, reports_dir, model_name,
                run_layout=args.run_layout,
                run_layout_root=str(model_dir),
                run_id=run_ts,
            )
            elapsed = time.time() - start

            # Reports are already written incrementally (category-major: by the
            # parent inside run_eval_tasks; run-layout: by each worker into its
            # own workspace/report/), so no batch write loop is needed here.

            summary_path = write_summary(
                results=results,
                model_dir=model_dir,
                model_name=model_name,
                model_config=model_path or os.environ.get("ACTIVE_LLM_CONFIG", "env default"),
                agent_config=config_path,
                max_concurrent=args.max_concurrent,
                elapsed=elapsed,
            )

            completed = sum(1 for r in results if r.status == "completed")
            mins, secs = divmod(int(elapsed), 60)
            print(f"  Done: {completed}/{len(results)} succeeded  |  {mins}m {secs}s")
            print(f"  Summary : {summary_path}")

            if completed < len(results):
                all_ok = False

            # Quota/balance exhausted (account-level): stop the WHOLE batch, not
            # just this model. Completed reports are on disk; resume after topping
            # up with --skip-completed-from <batch_dir>.
            if quota_stop:
                print(f"\n{'='*60}")
                print("  永久共享资源错误，已停止整批的新任务准入。")
                print("  恢复资源后用以下参数续跑（会跳过已完成的题）：")
                print(f"    --skip-completed-from {base_output}")
                print(f"{'='*60}")
                print(f"\nAll results in: {base_output}")
                return 1

    print(f"\nAll results in: {base_output}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
