#!/usr/bin/env python3
"""Monitor all active eulerbench sandbox eval batches."""
from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs/eval_batch/eulerbench_sandbox/MONITOR_20260714.log"

BATCHES = [
    ("chem-67e36d97", ROOT / "logs/eval_batch/eulerbench_sandbox/chemistry/batch_20260715_185603/glm52", 1),
]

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


def snapshot() -> str:
    lines = [f"========== {datetime.now():%Y-%m-%d %H:%M:%S} =========="]
    lines.append(f"[workers] {count_workers()}")
    all_errors: list[Path] = []
    for name, base, total in BATCHES:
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
            lines.append(f"  - {p.relative_to(ROOT)}")
    else:
        lines.append("[API] OK")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    while True:
        LOG.write_text(LOG.read_text(errors="ignore") + snapshot() if LOG.exists() else snapshot(), encoding="utf-8")
        time.sleep(180)


if __name__ == "__main__":
    main()
