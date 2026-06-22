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
import ctypes
import gc
import json
import os
import random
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


def _worker_initializer():
    _set_pdeathsig()
    signal.signal(signal.SIGTERM, _worker_signal_handler)
    signal.signal(signal.SIGINT, _worker_signal_handler)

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
    pass_at_k: int,
    max_retry: int,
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
    from omegaconf import OmegaConf
    from miroflow.benchmark.eval_utils import Task, TaskResult, STATUS_FAILED

    reports_dir.mkdir(parents=True, exist_ok=True)
    console_dir.mkdir(parents=True, exist_ok=True)
    plans_dir.mkdir(parents=True, exist_ok=True)
    cfg_dict = OmegaConf.to_container(cfg, resolve=True)
    shuffled = tasks.copy()
    random.shuffle(shuffled)
    worker_args = [
        (t.to_dict(), cfg_dict, pass_at_k, max_retry,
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
            "一个或多个旧 batch/model/reports 目录；任一目录中已 completed 且有正文的 "
            "report 会跳过，缺失、failed、无输出或太短的任务会重跑"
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

        model_tasks = tasks
        if args.skip_completed_from:
            previous_reports_dirs = [
                _resolve_previous_reports_dir(path, folder_name)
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

        dry_pass_at_k = _coerce_positive_int(args.pass_at_k, 1)
        dry_max_retry = (
            _coerce_positive_int(args.task_max_retry, 2)
            if args.task_max_retry is not None
            else _env_positive_int(["TASK_MAX_RETRIES", "EVAL_MAX_RETRIES"], 1)
        )
        if not model_tasks:
            print(f"  model_name : {folder_name}")
            print(f"  workers    : {args.max_concurrent}")
            print(f"  pass@k     : {dry_pass_at_k}")
            print(f"  task_retry : {dry_max_retry}")
            print(f"  output     : {model_dir}")
            print("  Nothing to run: all JSONL tasks already have usable completed reports.")
            continue
        if args.dry_run:
            print(f"  model_name : {folder_name}")
            print(f"  workers    : {args.max_concurrent}")
            print(f"  pass@k     : {dry_pass_at_k}")
            print(f"  task_retry : {dry_max_retry}")
            print(f"  output     : {model_dir}")
            print("  Dry run: not starting workers.")
            continue

        from config import load_config

        # JSON traces inherit output_dir → go to traces/; plan files go to plans/ (set per-task).
        overrides = [f"output_dir={traces_dir}"]
        if model_path:
            overrides.append(f"main_agent.llm._base_={model_path}")
        overrides.extend(_normalize_extra_overrides(args.override))
        cfg = load_config(args.config, *overrides)

        model_name = cfg.main_agent.llm.get("model_name", folder_name)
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
        print(f"  output     : {model_dir}")
        print(f"  reports    : {reports_dir}")
        print(f"  traces     : {traces_dir}")
        print(f"  console    : {console_dir}")
        print(f"  plans      : {plans_dir}")

        start = time.time()
        results = run_eval_tasks(
            cfg, model_tasks, args.max_concurrent, pass_at_k, max_retry,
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
