"""
多线程批量构建 EpistemicUnit 层级关系 DAG。

读取 *_epistemic_units_corrected.json → 输出 *_hierarchy.json

用法:
  python batch_build_hierarchy.py --config config/gpt.yaml
  python batch_build_hierarchy.py --config config/gpt.yaml --workers 4 --dry-run
  python batch_build_hierarchy.py --config config/gpt.yaml --workers 3 --no-skip
  python batch_build_hierarchy.py --config config/gpt.yaml --workers 3 --start 10 --limit 20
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

from src.build_epistemic_hierarchy import (
    load_config,
    load_system_prompt,
    process_single_paper,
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

    def mark_ok(self, name: str, edges: int) -> None:
        with self._lock:
            self.done += 1
            self.ok += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] OK  {name}  ({edges} edges, {elapsed:.0f}s elapsed)")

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
            f"\n{'=' * 60}\n"
            f"  Total:   {self.total}\n"
            f"  OK:      {self.ok}\n"
            f"  Failed:  {self.failed}\n"
            f"  Skipped: {self.skipped}\n"
            f"  Elapsed: {elapsed:.1f}s\n"
            f"{'=' * 60}"
        )


def discover_tasks(
    output_root: Path,
    input_suffix: str = "_epistemic_units_corrected.json",
    output_suffix: str = "_hierarchy.json",
    skip_existing: bool = True,
) -> list[dict[str, Path]]:
    tasks: list[dict[str, Path]] = []
    all_inputs = sorted(output_root.rglob(f"*{input_suffix}"))

    for input_path in all_inputs:
        output_name = input_path.name.replace(input_suffix, output_suffix)
        output_path = input_path.parent / output_name

        if skip_existing and output_path.exists():
            continue

        tasks.append({
            "input_path": input_path,
            "output_path": output_path,
        })

    return tasks


def _run_one(
    task: dict[str, Path],
    cfg: Any,
    system_prompt: str,
    config_path: str,
    tracker: ProgressTracker,
) -> None:
    name = task["input_path"].name
    try:
        result = process_single_paper(
            input_path=task["input_path"],
            output_path=task["output_path"],
            cfg=cfg,
            system_prompt=system_prompt,
            config_path=config_path,
        )
        tracker.mark_ok(name, result["statistics"]["total_edges"])
    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="多线程批量构建 EpistemicUnit 层级关系 DAG",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--config", required=True, type=Path,
        help="模型 config yaml (gpt.yaml / gemini.yaml / Claude.yaml)",
    )
    ap.add_argument(
        "--sys-prompt", type=Path, default=None,
        help="System prompt YAML（默认使用 prompts/hierarchy_system.yaml）",
    )
    ap.add_argument(
        "--output-root", type=Path, default=Path("output"),
        help="output 根目录 (default: output)",
    )
    ap.add_argument(
        "--workers", type=int, default=3,
        help="并发线程数 (default: 3)",
    )
    ap.add_argument(
        "--input-suffix", default="_epistemic_units_corrected.json",
        help="输入文件后缀 (default: _epistemic_units_corrected.json)",
    )
    ap.add_argument(
        "--output-suffix", default="_hierarchy.json",
        help="输出文件后缀 (default: _hierarchy.json)",
    )
    ap.add_argument(
        "--no-skip", action="store_true",
        help="不跳过已存在的输出文件，强制重新生成",
    )
    ap.add_argument(
        "--dry-run", action="store_true",
        help="只列出任务，不实际执行",
    )
    ap.add_argument(
        "--start", type=int, default=1,
        help="从第几个任务开始（1-based，default: 1）",
    )
    ap.add_argument(
        "--limit", type=int, default=0,
        help="限制处理数量（0=不限，default: 0）",
    )
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    if args.start < 1:
        raise ValueError("--start 必须 >= 1")

    cfg = load_config(args.config)
    system_prompt = load_system_prompt(args.sys_prompt)
    config_path = str(args.config)

    tasks = discover_tasks(
        output_root=args.output_root,
        input_suffix=args.input_suffix,
        output_suffix=args.output_suffix,
        skip_existing=not args.no_skip,
    )

    tasks = tasks[args.start - 1:]

    if args.limit > 0:
        tasks = tasks[: args.limit]

    print(f"[INFO] discovered {len(tasks)} tasks (workers={args.workers})")

    if args.dry_run:
        for i, t in enumerate(tasks, args.start):
            print(f"  {i:3d}. {t['input_path']}")
        print(f"\n[DRY-RUN] would process {len(tasks)} files with {args.workers} workers")
        return

    if not tasks:
        print("[INFO] nothing to do")
        return

    tracker = ProgressTracker(len(tasks))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(_run_one, task, cfg, system_prompt, config_path, tracker): task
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
