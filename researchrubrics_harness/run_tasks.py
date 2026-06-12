#!/usr/bin/env python3
"""
Batch runner for the research-rubrics agent flow.

# ── 单任务，单 query ─────────────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py 025
python researchrubrics_harness/run_tasks.py 025 --record-index 1

# ── 单任务，遍历全部 query ───────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py 025 --all-records
# trace 目录：real_025_q0_full_chain / real_025_q1_full_chain / …

# ── 多任务（空格分隔前缀），各跑全部 query ────────────────────────────────
python researchrubrics_harness/run_tasks.py 000 025 110 --all-records

# ── 全量跑 ───────────────────────────────────────────────────────────────
python researchrubrics_harness/run_tasks.py --all --all-records

# ── 指定任务目录（如转换出的 taskbundle_bio51）────────────────────────────
python researchrubrics_harness/run_tasks.py --all --all-records \\
    --task-root taskbundle_bio51

# ── 任务级并发（谨慎：每任务内部已有 2 个维度 worker 并发）──────────────
python researchrubrics_harness/run_tasks.py --all --parallel 2

# ── 自定义 run-id 前缀 / 后缀 / 摘要输出 ─────────────────────────────────
python researchrubrics_harness/run_tasks.py 025 --all-records \\
    --run-id-prefix real \\
    --run-id-suffix full_chain_quality_gate \\
    --summary-file results/batch_summary.json
# → trace: real_025_q0_full_chain_quality_gate / real_025_q1_… / …
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ── resolve project root (DRA/) regardless of cwd ────────────────────────────
SCRIPT_DIR   = Path(__file__).resolve().parent          # …/researchrubrics_harness
PROJECT_ROOT = SCRIPT_DIR.parent                        # …/DRA
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from researchrubrics_harness.harnessruntime.llm_runtime import run_real_agent_flow

# ── fixed paths ───────────────────────────────────────────────────────────────
HARNESS_ROOT  = SCRIPT_DIR
TRACES_DIR    = HARNESS_ROOT / "traces" / "runs"
CONFIG_PATH        = PROJECT_ROOT / "ResearchFish" / "config" / "Claude.yaml"
ACTIVE_CONFIG_PATH = CONFIG_PATH  # overridden at runtime by --config
DEFAULT_TASK_ROOT = "taskbundle"
# 实验:单支线 + 全放宽 cap(默认 OFF=主线行为不变);main() 由 --only-branch/--relax-branch-cap 覆写。
ONLY_BRANCH_DIM: Optional[str] = None
RELAX_BRANCH_CAP: bool = False
# QUERY_DIR / CITATION_DIR default to the bundled taskbundle but can be
# repointed at runtime via --task-root (see _resolve_task_root / main).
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
    """Return True if a prior run already produced an eval_report for this run_id.

    The eval_report.json is always written at the end of run_real_agent_flow,
    so its presence is the canonical completion marker.

    ``also_check`` lets callers pass legacy / alternative run_id variants so
    that old positional-named runs (e.g. 'run_025_q0') are recognised as
    complete even after the naming scheme changed to question_id-based IDs.
    """
    candidates = [run_id] + (also_check or [])
    return any((TRACES_DIR / rid / "eval_report.json").exists() for rid in candidates)


def _DEPRECATED_get_record_count_raw(task_file: Path) -> int:
    """Kept for reference — use _get_record_count instead."""
    try:
        raw = json.loads(task_file.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            count = raw.get("record_count")
            if isinstance(count, int) and count > 0:
                return count
            records = raw.get("records")
            if isinstance(records, list):
                return len(records)
    except Exception:
        pass
    return 1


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
            only_branch_dim=ONLY_BRANCH_DIM,
            relax_branch_cap=RELAX_BRANCH_CAP,
        )
        er = result["eval_report"]
        summary.update(
            # content_filtered is a distinct terminal state: the LLM endpoint blocked
            # the query deterministically, so it is neither a code "error" nor a real
            # quality "done". Label it so batch readers don't mistake it for either.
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
             "--skip-existing (default: 'traces/runs'). Relative paths resolve "
             "against the harness root, e.g. --traces-dir traces/runs_bio51.",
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
        help="Path to LLM config YAML (default: ResearchFish/config/Claude.yaml). "
             "Use to switch provider/model, e.g. --config /path/to/gpt.yaml",
    )
    parser.add_argument(
        "--summary-file", type=Path, default=None,
        help="Write batch summary JSON to this file (optional)",
    )
    parser.add_argument(
        "--only-branch", choices=["CQ", "SI"], default=None, metavar="DIM",
        help="实验:只跑该维 SI/CQ 支线(走真实编排到分流后短路,跳过 merge/régime),"
             "final_rubrics 只含该维支线终条。需配合 SI_CQ_ACTING=1。",
    )
    parser.add_argument(
        "--relax-branch-cap", action="store_true",
        help="实验:支线全放宽 cap(不卡 must/nice 预算、不 [:target] 截断),由 reviewer 收敛定数定级。"
             "配合 --only-branch 使用。",
    )
    args = parser.parse_args()

    # ── repoint task directories from --task-root ─────────────────────────
    global QUERY_DIR, CITATION_DIR, TRACES_DIR, ACTIVE_CONFIG_PATH, ONLY_BRANCH_DIM, RELAX_BRANCH_CAP
    ACTIVE_CONFIG_PATH = Path(args.config) if args.config else CONFIG_PATH
    ONLY_BRANCH_DIM = args.only_branch
    RELAX_BRANCH_CAP = bool(args.relax_branch_cap)
    if ONLY_BRANCH_DIM:
        print(f"[run_tasks] Only-branch : {ONLY_BRANCH_DIM}  (relax_cap={RELAX_BRANCH_CAP}) "
              f"[实验:单支线短路,需 SI_CQ_ACTING=1]", flush=True)
    task_root = _resolve_task_root(args.task_root)
    QUERY_DIR = task_root / "query_rubrics"
    CITATION_DIR = task_root / "citation"
    if not QUERY_DIR.is_dir():
        print(f"[ERROR] query_rubrics/ not found under task root: {QUERY_DIR}", flush=True)
        sys.exit(1)
    print(f"[run_tasks] Task root   : {task_root}", flush=True)

    # ── repoint trace output from --traces-dir ────────────────────────────
    if args.traces_dir:
        traces_path = Path(args.traces_dir)
        if not traces_path.is_absolute():
            traces_path = HARNESS_ROOT / traces_path
        TRACES_DIR = traces_path
        TRACES_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[run_tasks] Traces dir  : {TRACES_DIR}", flush=True)

    # ── discover tasks ────────────────────────────────────────────────────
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

    # ── expand (task_file, record_index, run_id) pairs ───────────────────────
    # When --all-records: each task file contributes one pair per record.
    # Otherwise: each task file contributes exactly one pair at --record-index.
    # run_id uses the actual question_id field from each record (e.g. q_cecb7e8f),
    # falling back to positional q{i} when the field is absent.
    task_run_pairs: List[Tuple[Path, int, str]] = []
    skipped_existing: List[str] = []
    for tf in task_files:
        record_ids = _get_record_ids(tf)           # [(idx, question_id), …]
        if args.all_records:
            print(f"  {tf.name[:50]} → {len(record_ids)} record(s)", flush=True)
            for idx, qid in record_ids:
                run_id = _make_run_id(args.run_id_prefix, tf, qid, args.run_id_suffix)
                # Also check legacy positional format: {prefix}_{num}_q{idx}[_{suffix}]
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

    # ── sequential (parallel=1) or concurrent ─────────────────────────────
    summaries: List[Dict[str, Any]] = [{}] * total

    if args.parallel == 1:
        for i, (tf, rec_idx, run_id) in enumerate(task_run_pairs, 1):
            _print_task_banner(i, total, tf, run_id)
            summary = _run_one(tf, rec_idx, run_id)
            summaries[i - 1] = summary
            _print_summary(summary)
    else:
        # concurrent: submit all, collect in completion order, store in slot order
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
