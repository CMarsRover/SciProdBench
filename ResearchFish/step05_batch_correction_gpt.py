"""
多线程批量执行 GPT 修正（读取 Claude review + 原始 epistemic units → 输出 corrected JSON）。

用法:
  python batch_correction_gpt.py --config config/gpt.yaml --workers 4
  python batch_correction_gpt.py --config config/gpt.yaml --workers 6 --dry-run
  python batch_correction_gpt.py --config config/gpt.yaml --workers 3 --no-skip
  python batch_correction_gpt.py --config config/gpt.yaml --workers 3 --start 82
"""
from __future__ import annotations

import argparse
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from step05_decoupled_epistemic_review import fix_one, load_skill_prompt
from step03_extract_epistemic_units_gemini import load_config


class ProgressTracker:
    def __init__(self, total: int):
        self._lock = threading.Lock()
        self.total = total
        self.done = 0
        self.ok = 0
        self.failed = 0
        self.skipped = 0
        self._start = time.monotonic()

    def mark_ok(self, name: str) -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] OK  {name}  ({elapsed:.0f}s elapsed)")

    def mark_fail(self, name: str, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] FAIL {name}  ({elapsed:.0f}s elapsed)")
            print(f"  error: {err[:200]}")

    def mark_skip(self, name: str) -> None:
        with self._lock:
            self.skipped += 1

    def summary(self) -> str:
        elapsed = time.monotonic() - self._start
        return (
            f"\n{'='*60}\n"
            f"  Total:   {self.total}\n"
            f"  OK:      {self.ok}\n"
            f"  Failed:  {self.failed}\n"
            f"  Skipped: {self.skipped}\n"
            f"  Elapsed: {elapsed:.1f}s\n"
            f"{'='*60}"
        )


def discover_tasks(
    output_root: Path,
    review_suffix: str = "_review_claude.json",
    corrected_suffix: str = "_epistemic_units_corrected.json",
    skip_existing: bool = True,
) -> list[dict[str, Path]]:
    tasks: list[dict[str, Path]] = []
    all_units = sorted(output_root.rglob("*_epistemic_units.json"))

    for units_path in all_units:
        if units_path.name.endswith("_corrected.json"):
            continue

        review_name = units_path.name.replace("_epistemic_units.json", review_suffix)
        review_path = units_path.parent / review_name
        if not review_path.exists():
            print(f"[WARN] no review yet: {units_path.name}")
            continue

        out_name = units_path.name.replace("_epistemic_units.json", corrected_suffix)
        output_path = units_path.parent / out_name
        if skip_existing and output_path.exists():
            continue

        tasks.append({
            "units_path": units_path,
            "review_path": review_path,
            "output_path": output_path,
        })

    return tasks


def _run_one(
    task: dict[str, Path],
    cfg: Any,
    skill_prompt: str,
    tracker: ProgressTracker,
) -> None:
    name = task["units_path"].name
    try:
        fix_one(
            units_path=task["units_path"],
            review_path=task["review_path"],
            output_path=task["output_path"],
            cfg=cfg,
            skill_prompt=skill_prompt,
        )
        tracker.mark_ok(name)
    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="多线程批量 GPT/Gemini 修正")
    ap.add_argument("--config", required=True, type=Path, help="模型 config yaml (gpt.yaml / gemini.yaml)")
    ap.add_argument("--skill-prompt", type=Path, default=None, help="Skill prompt .md (default: prompts/Skill_gemini_fix.md)")
    ap.add_argument("--output-root", type=Path, default=Path("output"), help="output 根目录 (default: output)")
    ap.add_argument("--workers", type=int, default=3, help="并发线程数 (default: 3)")
    ap.add_argument("--review-suffix", default="_review_claude.json")
    ap.add_argument("--corrected-suffix", default="_epistemic_units_corrected.json")
    ap.add_argument("--no-skip", action="store_true", help="不跳过已存在的 corrected，强制重新修正")
    ap.add_argument("--dry-run", action="store_true", help="只列出任务，不实际执行")
    ap.add_argument("--start", type=int, default=1, help="从第几个任务开始（1-based，按当前排序切片）")
    ap.add_argument("--limit", type=int, default=0, help="限制处理数量 (0=不限)")
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    skill_prompt = load_skill_prompt(args.skill_prompt)

    if args.start < 1:
        raise ValueError("--start 必须 >= 1")

    tasks = discover_tasks(
        output_root=args.output_root,
        review_suffix=args.review_suffix,
        corrected_suffix=args.corrected_suffix,
        skip_existing=not args.no_skip,
    )

    start_index = args.start - 1
    tasks = tasks[start_index:]

    if args.limit > 0:
        tasks = tasks[: args.limit]

    print(f"[INFO] discovered {len(tasks)} tasks (workers={args.workers})")

    if args.dry_run:
        for i, t in enumerate(tasks, args.start):
            print(f"  {i:3d}. {t['units_path']}")
        print(f"\n[DRY-RUN] would process {len(tasks)} files with {args.workers} workers")
        return

    if not tasks:
        print("[INFO] nothing to do")
        return

    tracker = ProgressTracker(len(tasks))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(_run_one, task, cfg, skill_prompt, tracker): task
            for task in tasks
        }
        try:
            for fut in as_completed(futures):
                fut.result()
        except KeyboardInterrupt:
            print("\n[INTERRUPTED] waiting for running tasks to finish...")
            pool.shutdown(wait=True, cancel_futures=True)

    print(tracker.summary())


if __name__ == "__main__":
    main()
