"""
多线程批量执行 Claude reviewer 审查。

用法:
  python batch_review_claude.py --config config/Claude.yaml --workers 4
  python batch_review_claude.py --config config/Claude.yaml --workers 6 --sys-prompt prompts/bioinformatics_sys.yaml
  python batch_review_claude.py --config config/Claude.yaml --workers 4 --dry-run
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).parent.parent))
from src.extract_epistemic_units_gemini import load_yaml
from src.validate_epistemic_units_claude import (
    load_config,
    load_skill_prompt,
    validate_one,
)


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
    restored_suffix: str = "_restored_sections.json",
    report_suffix: str = "_review_claude.json",
    skip_existing: bool = True,
) -> list[dict[str, Path]]:
    tasks: list[dict[str, Path]] = []
    all_units = sorted(output_root.rglob("*_epistemic_units.json"))

    for units_path in all_units:
        restored_name = units_path.name.replace("_epistemic_units.json", restored_suffix)
        restored_path = units_path.parent / restored_name
        if not restored_path.exists():
            print(f"[WARN] no restored: {units_path.name}")
            continue

        report_name = units_path.name.replace("_epistemic_units.json", report_suffix)
        report_path = units_path.parent / report_name
        if skip_existing and report_path.exists():
            continue

        tasks.append({
            "units_path": units_path,
            "restored_path": restored_path,
            "report_path": report_path,
        })

    return tasks


def _run_one(
    task: dict[str, Path],
    cfg: Any,
    skill_prompt: str,
    sys_prompt: str,
    tracker: ProgressTracker,
) -> None:
    name = task["units_path"].name
    try:
        validate_one(
            units_path=task["units_path"],
            restored_path=task["restored_path"],
            report_path=task["report_path"],
            cfg=cfg,
            skill_prompt=skill_prompt,
            sys_prompt=sys_prompt,
        )
        tracker.mark_ok(name)
    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="多线程批量 Claude review")
    ap.add_argument("--config", required=True, type=Path, help="Claude config yaml")
    ap.add_argument("--skill-prompt", type=Path, default=None, help="Skill prompt .md")
    ap.add_argument("--sys-prompt", type=Path, default=None, help="bioinformatics_sys.yaml")
    ap.add_argument("--output-root", type=Path, default=Path("output"), help="output 根目录 (default: output)")
    ap.add_argument("--workers", type=int, default=3, help="并发线程数 (default: 3)")
    ap.add_argument("--restored-suffix", default="_restored_sections.json")
    ap.add_argument("--report-suffix", default="_review_claude.json")
    ap.add_argument("--no-skip", action="store_true", help="不跳过已存在的 report，强制重新审查")
    ap.add_argument("--dry-run", action="store_true", help="只列出任务，不实际执行")
    ap.add_argument("--limit", type=int, default=0, help="限制处理数量 (0=不限)")
    return ap.parse_args()


def main() -> None:
    args = parse_args()
    cfg = load_config(args.config)
    skill_prompt = load_skill_prompt(args.skill_prompt)

    sys_prompt = ""
    if args.sys_prompt:
        sys_yaml = load_yaml(args.sys_prompt)
        sys_prompt = str(sys_yaml.get("content", "")).strip()

    tasks = discover_tasks(
        output_root=args.output_root,
        restored_suffix=args.restored_suffix,
        report_suffix=args.report_suffix,
        skip_existing=not args.no_skip,
    )

    if args.limit > 0:
        tasks = tasks[: args.limit]

    print(f"[INFO] discovered {len(tasks)} tasks (workers={args.workers})")

    if args.dry_run:
        for i, t in enumerate(tasks, 1):
            print(f"  {i:3d}. {t['units_path']}")
        print(f"\n[DRY-RUN] would process {len(tasks)} files with {args.workers} workers")
        return

    if not tasks:
        print("[INFO] nothing to do")
        return

    tracker = ProgressTracker(len(tasks))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(_run_one, task, cfg, skill_prompt, sys_prompt, tracker): task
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
