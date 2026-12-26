#!/usr/bin/env python3
"""Monitor one or more active sandbox evaluation batches."""
from __future__ import annotations

import argparse
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

API_PAT = re.compile(r"Error code: (402|429)|insufficient_balance|rate_limit exceeded")
OK_PAT = re.compile(r"\*\*状态\*\*: ✓")
FAIL_PAT = re.compile(r"\*\*状态\*\*: ✗")


def count_workers() -> int:
    try:
        import subprocess

        out = subprocess.check_output(["ps", "aux"], text=True)
        return sum(1 for line in out.splitlines() if "run_eval_batch" in line and "grep" not in line)
    except Exception:
        return -1


def scan_api_errors(base: Path) -> list[Path]:
    hits: list[Path] = []
    for p in base.rglob("*.log"):
        try:
            if API_PAT.search(p.read_text(errors="ignore")):
                hits.append(p)
        except OSError:
            pass
    return hits


def snapshot(batches: list[tuple[str, Path, int]]) -> str:
    lines = [f"========== {datetime.now():%Y-%m-%d %H:%M:%S} =========="]
    lines.append(f"[workers] {count_workers()}")
    all_errors: list[Path] = []
    for name, base, total in batches:
        rep = base / "reports"
        con = base / "console"
        reports = list(rep.glob("*.md")) if rep.is_dir() else []
        ok = sum(1 for r in reports if OK_PAT.search(r.read_text(errors="ignore")))
        fail = sum(1 for r in reports if FAIL_PAT.search(r.read_text(errors="ignore")))
        cur = "-"
        turn = ""
        if con.is_dir():
            logs = [
                p for p in con.glob("q_*.log")
                if not p.name.startswith("billing")
            ]
            if logs:
                active = max(logs, key=lambda p: p.stat().st_mtime)
                cur = active.stem
                turns = re.findall(r"\[Turn (\d+)\]", active.read_text(errors="ignore"))
                if turns:
                    turn = f" T{turns[-1]}"
        lines.append(f"  {name}: {len(reports)}/{total} (ok={ok} fail={fail}) cur={cur}{turn}")
        all_errors.extend(scan_api_errors(base))
    if all_errors:
        lines.append(f"[API ALERT] {len(all_errors)} log(s) with 402/429")
        for p in all_errors[:5]:
            lines.append(f"  - {p}")
    else:
        lines.append("[API] OK")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", action="append", nargs=3, required=True, metavar=("LABEL", "DIR", "TOTAL"),
                        help="Label, model output directory and expected task count. Repeat for each batch.")
    parser.add_argument("--log", type=Path, default=ROOT / "logs" / "eval_batch" / "monitor.log")
    args = parser.parse_args()
    batches = []
    for label, directory, count in args.batch:
        if not Path(directory).is_dir() or not count.isdecimal() or int(count) < 1:
            parser.error("Each batch needs an existing directory and a positive task count")
        batches.append((label, Path(directory), int(count)))
    args.log.parent.mkdir(parents=True, exist_ok=True)
    while True:
        with args.log.open("a", encoding="utf-8") as log:
            log.write(snapshot(batches))
        time.sleep(180)


if __name__ == "__main__":
    main()
