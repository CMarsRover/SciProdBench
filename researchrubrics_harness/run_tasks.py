#!/usr/bin/env python3
"""Batch runner for the research-rubrics agent flow."""


from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCRIPT_DIR   = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from researchrubrics_harness.harnessruntime.llm_runtime import run_real_agent_flow


try:
    sys.path.insert(0, str(PROJECT_ROOT / "ResearchFish"))
    from llm_pricing import format_usage_summary as _format_usage_summary
except Exception:  # noqa: BLE001 — 计费是可选附加项，缺失绝不能挡住跑批
    def _format_usage_summary() -> str:  # type: ignore[no-redef]
        return "\n=== LLM 用量/花费汇总 ===\n  (llm_pricing 不可用，未统计)"


HARNESS_ROOT  = SCRIPT_DIR
TRACES_DIR    = Path(os.environ.get("RUBRIC_TRACES_DIR", "outputs/rubrics")).resolve()
CONFIG_PATH        = Path(os.environ.get("RUBRIC_CONFIG", "config/model.yaml"))
ACTIVE_CONFIG_PATH = CONFIG_PATH
DEFAULT_TASK_ROOT = "taskbundle"



QUERY_DIR     = HARNESS_ROOT / DEFAULT_TASK_ROOT / "query_rubrics"
CITATION_DIR  = HARNESS_ROOT / DEFAULT_TASK_ROOT / "citation"
SYSTEM_PROMPT = HARNESS_ROOT / "prompts"  / "system_prompt.md"
RECIPE_PATH   = HARNESS_ROOT / "agentmake" / "agent_recipe.yaml"
TOOL_CALL     = HARNESS_ROOT / "tools"    / "tool_call.json"


def _resolve_task_root(task_root: str) -> Path:
    """Resolve a --task-root value to an absolute taskbundle directory.

    Relative paths are resolved against HARNESS_ROOT first (so 'taskbundle_bio51'
    works from any cwd), then against the current working directory as a fallback.
    """
    candidate = Path(task_root)
    if candidate.is_absolute():
        return candidate
    harness_relative = HARNESS_ROOT / candidate
    if harness_relative.exists():
        return harness_relative
    return candidate.resolve()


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


    seen, unique = set(), []
    for p in matched:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def _task_num(task_file: Path) -> str:
    """Extract the leading numeric prefix from a task filename (e.g. '025')."""
    stem = task_file.stem
    num = ""
    for ch in stem:
        if ch.isdigit():
            num += ch
        else:
            break
    return num or stem[:6]


def _make_run_id(prefix: str, task_file: Path, question_id: str, suffix: str = "") -> str:
    """Build a deterministic, human-readable run ID using the record's question_id.

    Format:  {prefix}_{task_num}_{question_id}[_{suffix}]

    Examples
    --------
    prefix="real", task_file="025_...", question_id="q_cecb7e8f", suffix="full_chain_quality_gate"
      → "real_025_q_cecb7e8f_full_chain_quality_gate"
    """
    num = _task_num(task_file)
    parts = [p for p in [prefix, num, question_id, suffix] if p]
    return "_".join(parts)


def _get_record_ids(task_file: Path) -> List[Tuple[int, str]]:
    """Return list of (record_index, question_id) for every record in a bundle.

    Falls back to positional 'q{i}' if a record has no question_id field.
    """
    try:
        raw = json.loads(task_file.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            records = raw.get("records")
            if isinstance(records, list) and records:
                result = []
                for i, rec in enumerate(records):
                    qid = (rec.get("question_id") if isinstance(rec, dict) else None) or f"q{i}"
                    result.append((i, str(qid)))
                return result
    except Exception:
        pass
    return [(0, "q0")]


def _get_record_count(task_file: Path) -> int:
    """Return the number of records in a task-bundle JSON (default 1)."""
    return len(_get_record_ids(task_file))


def _run_is_complete(run_id: str, also_check: Optional[List[str]] = None) -> bool:
    """Return True if a prior run already produced an eval_report for this run_id."""
    candidates = [run_id] + (also_check or [])
    return any((TRACES_DIR / rid / "eval_report.json").exists() for rid in candidates)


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
            config_path=str(ACTIVE_CONFIG_PATH),
            query_path=task_file,
            citation_path=citation_file,
            system_prompt_path=SYSTEM_PROMPT,
            recipe_path=RECIPE_PATH,
            tool_call_path=TOOL_CALL,
            run_id=run_id,
            record_index=record_index,
            harness_root=HARNESS_ROOT,
            traces_root=TRACES_DIR,
        )
        er = result["eval_report"]
        summary.update(


            status="content_filtered" if result.get("content_filtered") else "done",
            passed=er["passed"],
            degraded=er.get("degraded", False),
            content_filtered=bool(result.get("content_filtered")),
            content_filter_stage=result.get("content_filter_stage"),
            error_count=er["metrics"].get("error_count", 0),
            warning_count=er["metrics"].get("warning_count", 0),
            final_rubrics=len(result.get("final_rubrics", {}).get("rubrics", [])),
            repair_skipped=result.get("repair_skipped_due_to_error", False),
            self_evolve_ran=result.get("self_evolve_ran", False),
            run_dir=result.get("run_dir"),
            full_result=result,
        )
    except Exception as exc:
        summary["status"] = "error"
        summary["error"] = str(exc)
        summary["traceback"] = traceback.format_exc()

    return summary


def _print_task_banner(index: int, total: int, task_file: Path, run_id: str) -> None:
    print(flush=True)
    print(f"{'─'*64}", flush=True)
    print(f"[{index}/{total}] {task_file.name}", flush=True)
    print(f"  run_id : {run_id}", flush=True)
    print(f"{'─'*64}", flush=True)


def _print_summary(summary: Dict[str, Any]) -> None:
    status  = summary["status"]
    icon    = "✓" if status == "done" and summary.get("passed") else ("⊘" if status == "content_filtered" else "✗")
    degraded = "⚠ DEGRADED" if summary.get("degraded") else ""
    print(f"  STATUS       = {status}  {icon} {degraded}", flush=True)
    if status == "content_filtered":
        print(f"  CONTENT_FILTER = endpoint blocked at stage '{summary.get('content_filter_stage')}' (not a code/data bug; rerun won't help)", flush=True)
        print(f"  RUN_DIR      = {summary.get('run_dir')}", flush=True)
    elif status == "done":
        print(f"  PASSED       = {summary['passed']}", flush=True)
        print(f"  ERRORS       = {summary['error_count']}", flush=True)
        print(f"  WARNINGS     = {summary['warning_count']}", flush=True)
        print(f"  RUBRICS      = {summary['final_rubrics']}", flush=True)
        print(f"  REPAIR_SKIP  = {summary['repair_skipped']}", flush=True)
        print(f"  SELF_EVOLVE  = {summary.get('self_evolve_ran', False)}", flush=True)
        print(f"  RUN_DIR      = {summary.get('run_dir')}", flush=True)
    else:
        print(f"  ERROR        = {summary.get('error', '')}", flush=True)


def _print_batch_table(summaries: List[Dict[str, Any]]) -> None:
    print(flush=True)
    print("=" * 78, flush=True)
    print("BATCH SUMMARY", flush=True)
    print("=" * 78, flush=True)
    header = f"{'#':>3}  {'RUN_ID':<52} {'STATUS':<8} {'P':<5} {'E':<4} {'W':<4} {'EVL':<5} {'DEG'}"
    print(header, flush=True)
    print("-" * 85, flush=True)
    for i, s in enumerate(summaries, 1):
        run_id = s.get("run_id", s["task_file"])[:51]
        st     = s["status"]
        passed = str(s.get("passed", ""))
        errs   = str(s.get("error_count", ""))
        warns  = str(s.get("warning_count", ""))
        evl    = "Y" if s.get("self_evolve_ran") else ""
        deg    = "YES" if s.get("degraded") else ""
        print(f"{i:>3}  {run_id:<52} {st:<8} {passed:<5} {errs:<4} {warns:<4} {evl:<5} {deg}", flush=True)
    print("=" * 78, flush=True)
    done  = sum(1 for s in summaries if s["status"] == "done")
    passed = sum(1 for s in summaries if s.get("passed"))
    errors = sum(1 for s in summaries if s["status"] == "error")
    filtered = sum(1 for s in summaries if s["status"] == "content_filtered")
    print(f"Total: {len(summaries)}  Done: {done}  Passed: {passed}  "
          f"Error: {errors}  ContentFiltered: {filtered}  "
          f"Degraded: {sum(1 for s in summaries if s.get('degraded'))}", flush=True)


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
        help="Run every task in the task root's query_rubrics/",
    )
    parser.add_argument(
        "--task-root", default=DEFAULT_TASK_ROOT, metavar="DIR",
        help="Taskbundle directory containing query_rubrics/ and citation/ "
             f"(default: '{DEFAULT_TASK_ROOT}'). Relative paths resolve against the "
             "harness root, e.g. --task-root taskbundle_bio51.",
    )
    parser.add_argument(
        "--traces-dir", default=None, metavar="DIR",
        help="Directory to write per-run trace folders into and to check for "
             "--skip-existing (default: outputs/rubrics). Explicit relative paths resolve "
             "against the harness root.",
    )
    parser.add_argument(
        "--parallel", type=int, default=1, metavar="N",
        help="Number of tasks to run concurrently (default: 1). "
             "Note: each task already runs up to 2 dimension workers in parallel internally.",
    )
    parser.add_argument(
        "--record-index", type=int, default=0, metavar="N",
        help="Record (query) index inside each task-bundle JSON (default: 0). "
             "Ignored when --all-records is set.",
    )
    parser.add_argument(
        "--all-records", action="store_true",
        help="Run every query record in each task bundle instead of a single index. "
             "Trace dirs: {prefix}_{task_num}_q0_{suffix}, _q1_, …",
    )
    parser.add_argument(
        "--run-id-prefix", default="run",
        help="Prefix for auto-generated run IDs (default: 'run'). "
             "Format: {prefix}_{task_num}_q{record_index}[_{suffix}]",
    )
    parser.add_argument(
        "--run-id-suffix", default="",
        help="Optional suffix appended to each run ID (e.g. 'full_chain_quality_gate').",
    )
    parser.add_argument(
        "--skip-existing", action="store_true",
        help="Skip any run whose trace directory already contains eval_report.json. "
             "Use this to resume a batch that was interrupted.",
    )
    parser.add_argument(
        "--config", default=None, metavar="YAML",
        help="Path to LLM config YAML (default: RUBRIC_CONFIG or config/model.yaml). "
             "Credentials use RUBRIC_API_KEY.",
    )
    parser.add_argument(
        "--summary-file", type=Path, default=None,
        help="Write batch summary JSON to this file (optional)",
    )
    args = parser.parse_args()


    global QUERY_DIR, CITATION_DIR, TRACES_DIR, ACTIVE_CONFIG_PATH
    ACTIVE_CONFIG_PATH = Path(args.config) if args.config else CONFIG_PATH
    task_root = _resolve_task_root(args.task_root)
    QUERY_DIR = task_root / "query_rubrics"
    CITATION_DIR = task_root / "citation"
    if not QUERY_DIR.is_dir():
        print(f"[ERROR] query_rubrics/ not found under task root: {QUERY_DIR}", flush=True)
        sys.exit(1)
    print(f"[run_tasks] Task root   : {task_root}", flush=True)


    if args.traces_dir:
        traces_path = Path(args.traces_dir)
        if not traces_path.is_absolute():
            traces_path = HARNESS_ROOT / traces_path
        TRACES_DIR = traces_path
        TRACES_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[run_tasks] Traces dir  : {TRACES_DIR}", flush=True)


    task_files = _find_tasks(
        prefixes=args.prefixes or None,
        all_tasks=args.all_tasks,
    )
    if not task_files:
        print("[ERROR] No matching task files found.", flush=True)
        sys.exit(1)

    total_files = len(task_files)
    print(f"[run_tasks] Task files  : {total_files}", flush=True)
    print(f"[run_tasks] All records : {args.all_records}", flush=True)
    print(f"[run_tasks] Parallel    : {args.parallel}  "
          f"(dimension workers inside each task: max 2)", flush=True)
    print(f"[run_tasks] Run-id fmt  : {args.run_id_prefix}_{{task_num}}_{{question_id}}"
          f"{'_' + args.run_id_suffix if args.run_id_suffix else ''}", flush=True)


    task_run_pairs: List[Tuple[Path, int, str]] = []
    skipped_existing: List[str] = []
    for tf in task_files:
        record_ids = _get_record_ids(tf)
        if args.all_records:
            print(f"  {tf.name[:50]} → {len(record_ids)} record(s)", flush=True)
            for idx, qid in record_ids:
                run_id = _make_run_id(args.run_id_prefix, tf, qid, args.run_id_suffix)

                legacy_id = _make_run_id(args.run_id_prefix, tf, f"q{idx}", args.run_id_suffix)
                if args.skip_existing and _run_is_complete(run_id, also_check=[legacy_id]):
                    matched = run_id if (TRACES_DIR / run_id / "eval_report.json").exists() else legacy_id
                    print(f"    [SKIP] {run_id}  (matched: {matched})", flush=True)
                    skipped_existing.append(run_id)
                else:
                    task_run_pairs.append((tf, idx, run_id))
        else:
            rec_idx = args.record_index
            qid = record_ids[rec_idx][1] if rec_idx < len(record_ids) else f"q{rec_idx}"
            run_id = _make_run_id(args.run_id_prefix, tf, qid, args.run_id_suffix)
            legacy_id = _make_run_id(args.run_id_prefix, tf, f"q{rec_idx}", args.run_id_suffix)
            if args.skip_existing and _run_is_complete(run_id, also_check=[legacy_id]):
                matched = run_id if (TRACES_DIR / run_id / "eval_report.json").exists() else legacy_id
                print(f"  [SKIP] {run_id}  (matched: {matched})", flush=True)
                skipped_existing.append(run_id)
            else:
                task_run_pairs.append((tf, rec_idx, run_id))

    if skipped_existing:
        print(f"\n[run_tasks] Skipped {len(skipped_existing)} already-complete run(s).", flush=True)

    total = len(task_run_pairs)
    print(f"[run_tasks] Total runs  : {total}"
          + (f"  ({len(skipped_existing)} skipped)" if skipped_existing else ""),
          flush=True)


    summaries: List[Dict[str, Any]] = [{}] * total

    if args.parallel == 1:
        for i, (tf, rec_idx, run_id) in enumerate(task_run_pairs, 1):
            _print_task_banner(i, total, tf, run_id)
            summary = _run_one(tf, rec_idx, run_id)
            summaries[i - 1] = summary
            _print_summary(summary)
    else:

        with ThreadPoolExecutor(max_workers=args.parallel) as executor:
            future_to_slot = {
                executor.submit(_run_one, tf, rec_idx, run_id): slot
                for slot, (tf, rec_idx, run_id) in enumerate(task_run_pairs)
            }
            completed = 0
            for future in as_completed(future_to_slot):
                slot = future_to_slot[future]
                tf, rec_idx, run_id = task_run_pairs[slot]
                completed += 1
                summary = future.result()
                summaries[slot] = summary
                _print_task_banner(completed, total, tf, run_id)
                _print_summary(summary)


    if total > 1:
        _print_batch_table(summaries)


    if args.summary_file:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)

        slim = [{k: v for k, v in s.items() if k != "full_result"} for s in summaries]
        args.summary_file.write_text(
            json.dumps(slim, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        print(f"\n[run_tasks] Summary written to {args.summary_file}", flush=True)


    cost_text = _format_usage_summary()
    print(cost_text, flush=True)
    try:
        TRACES_DIR.mkdir(parents=True, exist_ok=True)
        cost_log = TRACES_DIR / "_cost_summary.log"
        with cost_log.open("a", encoding="utf-8") as f:
            f.write(f"\n--- {datetime.now().isoformat(timespec='seconds')} ---\n")
            f.write(f"config={ACTIVE_CONFIG_PATH.name}  runs_this_batch={total}"
                    f"  skipped={len(skipped_existing)}\n")
            f.write(cost_text)
            f.write("\n")
        print(f"[run_tasks] Cost summary appended to {cost_log}", flush=True)
    except Exception as exc:  # noqa: BLE001 — 落盘失败不影响跑批结果
        print(f"[run_tasks] (cost summary not written: {exc})", flush=True)


    any_fail = any(s.get("status") == "error" or not s.get("passed") for s in summaries)
    sys.exit(1 if any_fail else 0)


if __name__ == "__main__":
    main()
