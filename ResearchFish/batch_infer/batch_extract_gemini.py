"""
多线程批量执行 Gemini EU 抽取 (Step 2)。

用法:
  python src/batch_extract_gemini.py \
    --config config/gemini.yaml \
    --sys-prompt prompts/bioinformatics_sys.yaml \
    --output-root output --workers 4 --no-skip

  python batch_infer/batch_extract_gemini.py \
    --config config/gemini.yaml \
    --sys-prompt prompts/bioinformatics_sys.yaml \
    --output-root output --workers 6 --dry-run
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.extract_epistemic_units_gemini import (
    Config,
    load_config,
    load_yaml,
    run_one_file,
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
            print(f"[{self.done}/{self.total}] OK  {name}  ({elapsed:.0f}s)")

    def mark_fail(self, name: str, err: str) -> None:
        with self._lock:
            self.done += 1
            self.failed += 1
            elapsed = time.monotonic() - self._start
            print(f"[{self.done}/{self.total}] FAIL {name}  ({elapsed:.0f}s)")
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
    output_suffix: str = "_epistemic_units.json",
    skip_existing: bool = True,
) -> list[dict[str, Path]]:
    tasks: list[dict[str, Path]] = []
    all_restored = sorted(output_root.rglob("*_restored_sections.json"))

    for restored_path in all_restored:
        if "_v2" in restored_path.name:
            continue

        out_name = restored_path.name.replace(
            "_restored_sections.json", output_suffix)
        output_path = restored_path.parent / out_name

        if skip_existing and output_path.exists() and output_path.stat().st_size > 10:
            continue

        tasks.append({
            "restored_path": restored_path,
            "output_path": output_path,
        })

    return tasks


def _run_one(
    task: dict[str, Path],
    cfg: Config,
    system_prompt: str,
    tracker: ProgressTracker,
) -> None:
    name = task["restored_path"].parent.parent.name
    try:
        run_one_file(
            restored_path=task["restored_path"],
            output_path=task["output_path"],
            cfg=cfg,
            system_prompt=system_prompt,
        )
        tracker.mark_ok(name)
    except Exception as e:
        tracker.mark_fail(name, f"{type(e).__name__}: {e}")
        traceback.print_exc()


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="多线程批量 Gemini EU 抽取 (Step 2)")
    ap.add_argument("--config", required=True, type=Path,
                    help="Gemini config yaml")
    ap.add_argument("--sys-prompt", required=True, type=Path,
                    help="bioinformatics_sys.yaml")
    ap.add_argument("--output-root", type=Path, default=Path("output"),
                    help="output 根目录 (default: output)")
    ap.add_argument("--output-suffix", default="_epistemic_units.json",
                    help="输出后缀 (default: _epistemic_units.json)")
    ap.add_argument("--workers", type=int, default=3,
                    help="并发线程数 (default: 3)")
    ap.add_argument("--no-skip", action="store_true",
                    help="不跳过已存在的结果，强制重新抽取")
    ap.add_argument("--dry-run", action="store_true",
                    help="只列出任务，不实际执行")
    ap.add_argument("--limit", type=int, default=0,
                    help="限制处理数量 (0=不限)")
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    sys_yaml = load_yaml(args.sys_prompt)
    system_prompt = str(sys_yaml.get("content", "")).strip()
    if not system_prompt:
        raise ValueError("system prompt 为空")

    cfg = load_config(args.config)

    tasks = discover_tasks(
        output_root=args.output_root,
        output_suffix=args.output_suffix,
        skip_existing=not args.no_skip,
    )

    if args.limit > 0:
        tasks = tasks[: args.limit]

    print(f"[INFO] discovered {len(tasks)} tasks (workers={args.workers})")

    if args.dry_run:
        for i, t in enumerate(tasks, 1):
            print(f"  {i:3d}. {t['restored_path']}")
        print(f"\n[DRY-RUN] would process {len(tasks)} files "
              f"with {args.workers} workers")
        return

    if not tasks:
        print("[INFO] nothing to do")
        return

    tracker = ProgressTracker(len(tasks))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(_run_one, task, cfg, system_prompt, tracker): task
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
