#!/usr/bin/env python3
"""
Batch runner for the research-rubrics agent flow.

# ── 单任务 ───────────────────────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py 025
python researchrubrics_harness/run_tasks.py 025 --record-index 1

# ── 多任务（空格分隔前缀）────────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py 000 025 110

# ── 全量跑 ───────────────────────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py --all

# ── 任务级并发（谨慎：每任务内部已有 2 个维度 worker 并发）──────────────
python researchrubrics_harness/run_tasks.py --all --parallel 2

# ── 自定义 run-id 前缀 / 摘要输出 ────────────────────────────────────────
python researchrubrics_harness/run_tasks.py --all \\
    --run-id-prefix exp_v2 \\
    --summary-file results/batch_summary.json
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── resolve project root (DRA/) regardless of cwd ────────────────────────────
SCRIPT_DIR   = Path(__file__).resolve().parent          # …/researchrubrics_harness
PROJECT_ROOT = SCRIPT_DIR.parent                        # …/DRA
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from researchrubrics_harness.harnessruntime.llm_runtime import run_real_agent_flow

# ── fixed paths ───────────────────────────────────────────────────────────────
HARNESS_ROOT  = SCRIPT_DIR
CONFIG_PATH   = PROJECT_ROOT / "ResearchFish" / "config" / "Claude.yaml"
QUERY_DIR     = HARNESS_ROOT / "taskbundle" / "query_rubrics"
CITATION_DIR  = HARNESS_ROOT / "taskbundle" / "citation"
SYSTEM_PROMPT = HARNESS_ROOT / "prompts"  / "system_prompt.md"
RECIPE_PATH   = HARNESS_ROOT / "agentmake" / "agent_recipe.yaml"
TOOL_CALL     = HARNESS_ROOT / "tools"    / "tool_call.json"


# ─────────────────────────────────────────────────────────────────────────────
# helpers
# ─────────────────────────────────────────────────────────────────────────────

def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _find_tasks(prefixes: Optional[List[str]], all_tasks: bool) -> List[Path]:
    """Return sorted list of query-rubric JSON paths matching the request."""
    all_files = sorted(QUERY_DIR.glob("*.json"))

    if all_tasks:
        return all_files

    if not prefixes:
        raise ValueError("Provide at least one task prefix (e.g. 025) or --all")

    matched: List[Path] = []
    for prefix in prefixes:
        hits = [f for f in all_files if f.name.startswith(prefix)]
        if not hits:
            print(f"[WARN] No task file found matching prefix '{prefix}' — skipping", flush=True)
        matched.extend(hits)

    # de-dup while preserving order
    seen, unique = set(), []
    for p in matched:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def _make_run_id(prefix: str, task_file: Path, record_index: int) -> str:
    task_slug = task_file.stem[:40].replace(" ", "_")
    return f"{prefix}__{task_slug}__r{record_index}__{_utc_now()}"


# ─────────────────────────────────────────────────────────────────────────────
# per-task runner (called inside ThreadPoolExecutor workers for batch mode)
# ─────────────────────────────────────────────────────────────────────────────

def _run_one(
    task_file: Path,
    record_index: int,
    run_id: str,
) -> Dict[str, Any]:
    """Run a single task; returns a summary dict (never raises)."""
    citation_file = CITATION_DIR / task_file.name
    summary: Dict[str, Any] = {
        "task_file": task_file.name,
        "record_index": record_index,
        "run_id": run_id,
        "status": "pending",
    }

    if not citation_file.exists():
        summary["status"] = "error"
        summary["error"] = f"Citation file not found: {citation_file}"
        return summary

    try:
        result = run_real_agent_flow(
            config_path=str(CONFIG_PATH),
            query_path=task_file,
            citation_path=citation_file,
            system_prompt_path=SYSTEM_PROMPT,
            recipe_path=RECIPE_PATH,
            tool_call_path=TOOL_CALL,
            run_id=run_id,
            record_index=record_index,
            harness_root=HARNESS_ROOT,
        )
        er = result["eval_report"]
        summary.update(
            status="done",
            passed=er["passed"],
            degraded=er.get("degraded", False),
            error_count=er["metrics"].get("error_count", 0),
            warning_count=er["metrics"].get("warning_count", 0),
            final_rubrics=len(result.get("final_rubrics", {}).get("rubrics", [])),
            repair_skipped=result.get("repair_skipped_due_to_error", False),
            run_dir=result.get("run_dir"),
            full_result=result,
        )
    except Exception as exc:
        summary["status"] = "error"
        summary["error"] = str(exc)
        summary["traceback"] = traceback.format_exc()

    return summary


# ─────────────────────────────────────────────────────────────────────────────
# pretty printers
# ─────────────────────────────────────────────────────────────────────────────

def _print_task_banner(index: int, total: int, task_file: Path, run_id: str) -> None:
    print(flush=True)
    print(f"{'─'*64}", flush=True)
    print(f"[{index}/{total}] {task_file.name}", flush=True)
    print(f"  run_id : {run_id}", flush=True)
    print(f"{'─'*64}", flush=True)


def _print_summary(summary: Dict[str, Any]) -> None:
    status  = summary["status"]
    icon    = "✓" if status == "done" and summary.get("passed") else "✗"
    degraded = "⚠ DEGRADED" if summary.get("degraded") else ""
    print(f"  STATUS       = {status}  {icon} {degraded}", flush=True)
    if status == "done":
        print(f"  PASSED       = {summary['passed']}", flush=True)
        print(f"  ERRORS       = {summary['error_count']}", flush=True)
        print(f"  WARNINGS     = {summary['warning_count']}", flush=True)
        print(f"  RUBRICS      = {summary['final_rubrics']}", flush=True)
        print(f"  REPAIR_SKIP  = {summary['repair_skipped']}", flush=True)
        print(f"  RUN_DIR      = {summary.get('run_dir')}", flush=True)
    else:
        print(f"  ERROR        = {summary.get('error', '')}", flush=True)


def _print_batch_table(summaries: List[Dict[str, Any]]) -> None:
    print(flush=True)
    print("=" * 78, flush=True)
    print("BATCH SUMMARY", flush=True)
    print("=" * 78, flush=True)
    header = f"{'#':>3}  {'FILE':<46} {'STATUS':<8} {'P':<5} {'E':<4} {'W':<4} {'DEG'}"
    print(header, flush=True)
    print("-" * 78, flush=True)
    for i, s in enumerate(summaries, 1):
        name  = s["task_file"][:45]
        st    = s["status"]
        passed = str(s.get("passed", ""))
        errs   = str(s.get("error_count", ""))
        warns  = str(s.get("warning_count", ""))
        deg    = "YES" if s.get("degraded") else ""
        print(f"{i:>3}  {name:<46} {st:<8} {passed:<5} {errs:<4} {warns:<4} {deg}", flush=True)
    print("=" * 78, flush=True)
    done  = sum(1 for s in summaries if s["status"] == "done")
    passed = sum(1 for s in summaries if s.get("passed"))
    errors = sum(1 for s in summaries if s["status"] == "error")
    print(f"Total: {len(summaries)}  Done: {done}  Passed: {passed}  "
          f"Error: {errors}  Degraded: {sum(1 for s in summaries if s.get('degraded'))}", flush=True)


# ─────────────────────────────────────────────────────────────────────────────
# main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch runner for research-rubrics agent flow",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "prefixes", nargs="*",
        help="Task file prefix(es), e.g. 025  or  000 025 110",
    )
    parser.add_argument(
        "--all", dest="all_tasks", action="store_true",
        help="Run every task in taskbundle/query_rubrics/",
    )
    parser.add_argument(
        "--parallel", type=int, default=1, metavar="N",
        help="Number of tasks to run concurrently (default: 1). "
             "Note: each task already runs up to 2 dimension workers in parallel internally.",
    )
    parser.add_argument(
        "--record-index", type=int, default=0, metavar="N",
        help="Record index inside each task-bundle JSON (default: 0)",
    )
    parser.add_argument(
        "--run-id-prefix", default="run",
        help="Prefix for auto-generated run IDs (default: 'run')",
    )
    parser.add_argument(
        "--summary-file", type=Path, default=None,
        help="Write batch summary JSON to this file (optional)",
    )
    args = parser.parse_args()

    # ── discover tasks ────────────────────────────────────────────────────
    task_files = _find_tasks(
        prefixes=args.prefixes or None,
        all_tasks=args.all_tasks,
    )
    if not task_files:
        print("[ERROR] No matching task files found.", flush=True)
        sys.exit(1)

    total = len(task_files)
    print(f"[run_tasks] Tasks found : {total}", flush=True)
    print(f"[run_tasks] Parallel    : {args.parallel}  "
          f"(dimension workers inside each task: max 2)", flush=True)
    print(f"[run_tasks] record_index: {args.record_index}", flush=True)

    # ── assign run IDs up front ───────────────────────────────────────────
    task_run_pairs = [
        (tf, _make_run_id(args.run_id_prefix, tf, args.record_index))
        for tf in task_files
    ]

    # ── sequential (parallel=1) or concurrent ─────────────────────────────
    summaries: List[Dict[str, Any]] = [{}] * total

    if args.parallel == 1:
        for i, (tf, run_id) in enumerate(task_run_pairs, 1):
            _print_task_banner(i, total, tf, run_id)
            summary = _run_one(tf, args.record_index, run_id)
            summaries[i - 1] = summary
            _print_summary(summary)
    else:
        # concurrent: submit all, collect in completion order, store in slot order
        with ThreadPoolExecutor(max_workers=args.parallel) as executor:
            future_to_slot = {
                executor.submit(_run_one, tf, args.record_index, run_id): slot
                for slot, (tf, run_id) in enumerate(task_run_pairs)
            }
            completed = 0
            for future in as_completed(future_to_slot):
                slot = future_to_slot[future]
                tf, run_id = task_run_pairs[slot]
                completed += 1
                summary = future.result()   # _run_one never raises
                summaries[slot] = summary
                _print_task_banner(completed, total, tf, run_id)
                _print_summary(summary)

    # ── batch table ───────────────────────────────────────────────────────
    if total > 1:
        _print_batch_table(summaries)

    # ── write summary JSON ────────────────────────────────────────────────
    if args.summary_file:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)
        # strip full_result (too large) from the saved summary
        slim = [{k: v for k, v in s.items() if k != "full_result"} for s in summaries]
        args.summary_file.write_text(
            json.dumps(slim, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        print(f"\n[run_tasks] Summary written to {args.summary_file}", flush=True)

    # ── exit code ─────────────────────────────────────────────────────────
    any_fail = any(s.get("status") == "error" or not s.get("passed") for s in summaries)
    sys.exit(1 if any_fail else 0)


if __name__ == "__main__":
    main()
