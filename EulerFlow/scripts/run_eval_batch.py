#!/usr/bin/env python3
"""
Batch eval: run single-agent deep research on a list of queries.
Supports multiple models; generates per-model folder with individual reports,
a summary index, and JSON trace logs.

Usage:
    # Single model (uses .env default)
    uv run python scripts/run_eval_batch.py --queries queries.jsonl

    # Override model
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --model config/llm/base_kimi.yaml

    # Multiple models (runs each model sequentially, queries concurrent)
    uv run python scripts/run_eval_batch.py \\
        --queries queries.jsonl \\
        --model config/llm/base_kimi.yaml config/llm/base_custom.yaml \\
        --max-concurrent 3

Output structure:
    logs/eval_batch/batch_{timestamp}/
    ├── kimi/
    │   ├── summary.md                          ← metadata table + query index
    │   ├── reports/
    │   │   ├── eval_0000_report.md             ← full report per query
    │   │   └── eval_0001_report.md
    │   ├── console/
    │   │   ├── eval_0000.log                   ← captured stdout/stderr per task
    │   │   └── eval_0001.log
    │   ├── traces/
    │   │   ├── eval_0000_attempt_1_retry_0.json
    │   │   └── eval_0001_attempt_1_retry_0.json
    │   └── plans/
    │       ├── eval_0000.json                  ← plan file per query
    │       └── eval_0001.json
    └── custom/
        ├── summary.md
        └── ...

Input JSONL (each line):
    {"query": "What is quantum entanglement?"}
    {"query": "...", "task_id": "custom_id", "ground_truth": "optional"}
"""

from __future__ import annotations

import argparse
import asyncio
import gc
import json
import os
import random
import signal
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

import dotenv
from omegaconf import OmegaConf

from config import load_config
from miroflow.agents import build_agent_from_config
from miroflow.benchmark.eval_utils import Task, TaskResult, STATUS_FAILED
from miroflow.benchmark.task_runner import _set_pdeathsig, _worker_initializer

CST = timezone(timedelta(hours=8))


# ── Worker (module-level for pickling) ────────────────────────────────────────

def _eval_worker(task_dict, cfg_dict, pass_at_k, max_retry, console_log_path, plan_log_path):
    """ProcessPoolExecutor worker: runs one task, skips judge entirely.

    Redirects this subprocess's stdout/stderr to ``console_log_path`` so the
    parent terminal does not interleave output from concurrent workers.
    """
    import asyncio as _asyncio
    import gc as _gc
    from pathlib import Path as _Path
    from omegaconf import OmegaConf as _OC
    from miroflow.agents import build_agent_from_config as _build
    from miroflow.logging.task_tracer import set_tracer
    from miroflow.benchmark.eval_utils import Task as _Task
    from miroflow.benchmark.task_runner import run_single_task as _run
    from miroflow.llm.preflight import check_llm_endpoint

    _set_pdeathsig()
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # Redirect this worker's stdout/stderr to a per-task file (line-buffered).
    _Path(console_log_path).parent.mkdir(parents=True, exist_ok=True)
    _console_fp = open(console_log_path, "w", encoding="utf-8", buffering=1)
    sys.stdout = _console_fp
    sys.stderr = _console_fp

    cfg = _OC.create(cfg_dict)
    task = _Task.from_dict(task_dict)

    set_tracer(cfg.output_dir)
    _Path(plan_log_path).parent.mkdir(parents=True, exist_ok=True)
    os.environ["PLAN_FILE_PATH"] = plan_log_path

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
        return result.to_dict()
    finally:
        try:
            close = getattr(agent, "aclose", None)
            if close is not None:
                loop.run_until_complete(close())
        except Exception:
            pass
        loop.close()
        _gc.collect()
        try:
            _console_fp.flush()
            _console_fp.close()
        except Exception:
            pass


# ── Execution ─────────────────────────────────────────────────────────────────

def run_eval_tasks(
    cfg,
    tasks: List[Task],
    max_concurrent: int,
    console_dir: Path,
    plans_dir: Path,
    reports_dir: Path,
    model_name: str,
) -> List[TaskResult]:
    """Run tasks concurrently with ProcessPoolExecutor, no judge.

    Each worker's stdout/stderr is captured into ``console_dir/{task_id}.log``
    to keep the parent terminal readable when running many tasks in parallel.
    Each worker's plan file is written to ``plans_dir/{task_id}.json``.
    Each task's report is written to ``reports_dir/{task_id}_report.md`` the
    moment that task completes (streaming), not after the whole batch finishes.
    """
    reports_dir.mkdir(parents=True, exist_ok=True)
    console_dir.mkdir(parents=True, exist_ok=True)
    plans_dir.mkdir(parents=True, exist_ok=True)
    cfg_dict = OmegaConf.to_container(cfg, resolve=True)
    shuffled = tasks.copy()
    random.shuffle(shuffled)
    worker_args = [
        (t.to_dict(), cfg_dict, 1, 1,
         str(console_dir / f"{t.task_id}.log"),
         str(plans_dir / f"{t.task_id}.json"))
        for t in shuffled
    ]
    task_id_to_idx = {t.task_id: i for i, t in enumerate(tasks)}
    results_dict: dict = {}

    mp_context = None
    if sys.platform == "linux":
        from multiprocessing import get_context
        mp_context = get_context("forkserver")

    executor = ProcessPoolExecutor(
        max_workers=max_concurrent,
        mp_context=mp_context,
        initializer=_worker_initializer,
    )
    try:
        futures = {
            executor.submit(_eval_worker, *args): args[0]["task_id"]
            for args in worker_args
        }
        for future in as_completed(futures):
            task_id = futures[future]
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
            try:
                write_individual_report(results_dict[task_id], reports_dir, model_name)
            except Exception as e:
                print(f"  [WARN] failed to write report for {task_id}: {e}")
    except KeyboardInterrupt:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        executor.shutdown(wait=True)

    results = [results_dict[t.task_id] for t in tasks if t.task_id in results_dict]
    results.sort(key=lambda r: task_id_to_idx.get(r.task.task_id, len(tasks)))
    return results


# ── IO helpers ────────────────────────────────────────────────────────────────

def load_queries(jsonl_path: str) -> List[Task]:
    tasks: List[Task] = []
    with open(jsonl_path, encoding="utf-8") as f:
        for i, raw in enumerate(f):
            raw = raw.strip()
            if not raw:
                continue
            obj = json.loads(raw)
            tasks.append(Task(
                task_id=obj.get("task_id") or f"eval_{i:04d}",
                task_question=obj["query"],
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


def _model_folder_name(model_path: Optional[str]) -> str:
    """Derive short folder name from llm config path or env fallback."""
    path = model_path or os.environ.get("ACTIVE_LLM_CONFIG", "")
    if not path:
        return "default"
    stem = Path(path).stem          # e.g. "base_kimi_k25"
    return stem.replace("base_", "", 1)  # "kimi_k25"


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
        "--output-dir", default="logs/eval_batch",
        help="输出根目录（默认 logs/eval_batch）",
    )
    parser.add_argument(
        "--config", default="config/agent_deep_research_plan.yaml",
        help="Agent 配置文件（默认 config/agent_deep_research_plan.yaml，单 agent + plan）",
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
    base_output = Path(args.output_dir) / f"batch_{run_ts}"
    base_output.mkdir(parents=True, exist_ok=True)

    model_paths: List[Optional[str]] = args.model if args.model else [None]
    all_ok = True

    for model_path in model_paths:
        folder_name = _model_folder_name(model_path)
        print(f"\n{'='*60}")
        print(f"Model: {folder_name}  ({model_path or 'env default'})")
        print(f"{'='*60}")

        # --model overrides ACTIVE_LLM_CONFIG so factory picks it up in workers
        if model_path:
            os.environ["ACTIVE_LLM_CONFIG"] = model_path

        model_dir = base_output / folder_name
        reports_dir = model_dir / "reports"
        traces_dir = model_dir / "traces"
        console_dir = model_dir / "console"
        plans_dir = model_dir / "plans"
        for d in (reports_dir, traces_dir, console_dir, plans_dir):
            d.mkdir(parents=True, exist_ok=True)

        # JSON traces inherit output_dir → go to traces/; plan files go to plans/ (set per-task).
        overrides = [f"output_dir={traces_dir}"]
        if model_path:
            overrides.append(f"main_agent.llm._base_={model_path}")
        overrides.extend(_normalize_extra_overrides(args.override))
        cfg = load_config(args.config, *overrides)

        model_name = cfg.main_agent.llm.get("model_name", folder_name)
        print(f"  model_name : {model_name}")
        print(f"  workers    : {args.max_concurrent}")
        print(f"  output     : {model_dir}")
        print(f"  reports    : {reports_dir}")
        print(f"  traces     : {traces_dir}")
        print(f"  console    : {console_dir}")
        print(f"  plans      : {plans_dir}")

        start = time.time()
        results = run_eval_tasks(
            cfg, tasks, args.max_concurrent,
            console_dir, plans_dir, reports_dir, model_name,
        )
        elapsed = time.time() - start

        # Reports are already written incrementally inside run_eval_tasks as each
        # task completes; no batch write loop needed here.

        summary_path = write_summary(
            results=results,
            model_dir=model_dir,
            model_name=model_name,
            model_config=model_path or os.environ.get("ACTIVE_LLM_CONFIG", "env default"),
            agent_config=args.config,
            max_concurrent=args.max_concurrent,
            elapsed=elapsed,
        )

        completed = sum(1 for r in results if r.status == "completed")
        mins, secs = divmod(int(elapsed), 60)
        print(f"  Done: {completed}/{len(results)} succeeded  |  {mins}m {secs}s")
        print(f"  Summary : {summary_path}")

        if completed < len(results):
            all_ok = False

    print(f"\nAll results in: {base_output}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
