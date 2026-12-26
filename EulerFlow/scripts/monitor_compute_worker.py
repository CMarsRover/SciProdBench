#!/usr/bin/env python3
"""Monitor compute-worker activity for an active eval batch."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

INTERVAL = 90

COMPUTE_PAT = re.compile(
    r"compute-worker|create_sandbox|run_python_code|run_command|"
    r"StallGuard|sandbox_id|workspace/results|Calling LLM|"
    r"execute_subtask|tool-code-sandbox",
    re.I,
)
STALL_PAT = re.compile(r"Calling LLM|create_message.*start(?!.*end)", re.I)
API_PAT = re.compile(r"Error code: (402|429)|insufficient_balance|rate_limit|timed out", re.I)


def ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def worker_alive() -> bool:
    try:
        out = subprocess.check_output(["ps", "aux"], text=True)
        return any("run_eval_batch" in ln and "grep" not in ln for ln in out.splitlines())
    except Exception:
        return False


def plan_snapshot(batch: Path, task: str) -> str:
    plan_path = batch / "plans" / f"{task}.json"
    if not plan_path.exists():
        return "plan: (none yet)"
    data = json.loads(plan_path.read_text())
    lines = ["plan:"]
    for item in data.get("items", []):
        if item.get("parent_id"):
            continue
        desc = item["description"][:60].replace("\n", " ")
        notes = (item.get("notes") or "")[:80]
        lines.append(f"  [{item['id']}] {item['status']} | {desc}...")
        if notes:
            lines.append(f"         notes: {notes}")
    sandbox = re.search(r"sandbox_id[=:\s]+(\S+)", plan_path.read_text())
    if sandbox:
        lines.append(f"  sandbox_id: {sandbox.group(1)}")
    return "\n".join(lines)


def report_status(batch: Path, task: str) -> str:
    rep = batch / "reports" / f"{task}_report.md"
    if not rep.exists():
        return "report: (none)"
    n = len(rep.read_text(errors="ignore").splitlines())
    return f"report: YES ({n} lines, {rep.stat().st_size} bytes)"


def scan_console(batch: Path, task: str) -> list[str]:
    con = batch / "console"
    if not con.is_dir():
        return ["console: (none yet)"]
    logs = sorted(con.glob(f"{task}*.log"), key=lambda p: p.stat().st_mtime)
    if not logs:
        return ["console: (none yet)"]
    active = logs[-1]
    text = active.read_text(errors="ignore")
    turns = re.findall(r"\[Turn (\d+)\]", text)
    agents = re.findall(r"(main_agent|compute-worker|agent-worker)[^\n]*", text, re.I)
    compute_turns = len(re.findall(r"compute-worker", text, re.I))
    last_lines = [ln.strip() for ln in text.splitlines() if ln.strip()][-5:]
    out = [
        f"console: {active.name} turns={turns[-1] if turns else '?'} compute_mentions={compute_turns}",
    ]
    out.extend(f"  tail: {ln[:120]}" for ln in last_lines)
    return out


def scan_trace(batch: Path, task: str) -> list[str]:
    traces = sorted((batch / "traces").glob(f"task_{task}*.json"), key=lambda p: p.stat().st_mtime)
    if not traces:
        return ["trace: (none)"]
    raw = traces[-1].read_text(errors="ignore")
    compute_calls = len(re.findall(r"compute-worker|execute_subtask", raw, re.I))
    sandbox_create = len(re.findall(r"create_sandbox", raw, re.I))
    run_py = len(re.findall(r"run_python_code|run_command", raw, re.I))
    stall = "Calling LLM" in raw[-8000:]
    return [
        f"trace: {traces[-1].name} compute_calls={compute_calls} "
        f"create_sandbox={sandbox_create} run_code={run_py} recent_llm={'YES' if stall else 'no'}",
    ]


def scan_artifacts(batch: Path) -> list[str]:
    results = list(batch.rglob("results/*"))
    archives = list((batch / "sandbox_archives").rglob("*")) if (batch / "sandbox_archives").is_dir() else []
    return [
        f"artifacts: results_files={len(results)} sandbox_archive_entries={len(archives)}",
        *[f"  - {p.relative_to(batch)}" for p in sorted(results)[:8]],
    ]


def scan_alerts(batch: Path, run_log: Path | None) -> list[str]:
    alerts: list[str] = []
    logs = list(batch.rglob("*.log"))
    if run_log and run_log not in logs:
        logs.append(run_log)
    for p in logs:
        if not p.exists():
            continue
        try:
            text = p.read_text(errors="ignore")[-12000:]
        except OSError:
            continue
        if API_PAT.search(text):
            alerts.append(f"API/timeout alert in {p}")
        if "StallGuard" in text or "compute-worker" in text.lower() and "nudge" in text.lower():
            alerts.append(f"StallGuard/nudge in {p}")
    return alerts or ["alerts: none"]


def snapshot(batch: Path, task: str, run_log: Path | None = None) -> str:
    lines = [f"========== {ts()} ==========", f"[process] {'RUNNING' if worker_alive() else 'STOPPED'}"]
    lines.append(plan_snapshot(batch, task))
    lines.append(report_status(batch, task))
    lines.extend(scan_console(batch, task))
    lines.extend(scan_trace(batch, task))
    lines.extend(scan_artifacts(batch))
    lines.extend(scan_alerts(batch, run_log))
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, required=True, help="Model output directory for the active batch")
    parser.add_argument("--task", required=True, help="Task identifier to monitor")
    parser.add_argument("--run-log", type=Path, help="Optional additional worker log")
    parser.add_argument("--log", type=Path, help="Monitor output file")
    args = parser.parse_args()
    batch, task = args.batch, args.task
    if not batch.is_dir() or not re.fullmatch(r"[\w.-]+", task):
        parser.error("Expected an existing batch directory and a task identifier")
    log = args.log or batch.parent / f"monitor_{batch.name}_{task}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    seen = log.read_text(errors="ignore") if log.exists() else ""
    while worker_alive() or not (batch / "reports" / f"{task}_report.md").exists():
        block = snapshot(batch, task, args.run_log)
        if block not in seen:
            with log.open("a", encoding="utf-8") as f:
                f.write(block)
            seen += block
            print(block, flush=True)
        if not worker_alive() and (batch / "reports" / f"{task}_report.md").exists():
            break
        time.sleep(INTERVAL)
    final = snapshot(batch, task, args.run_log) + "=== MONITOR DONE ===\n"
    with log.open("a", encoding="utf-8") as f:
        f.write(final)
    print(final, flush=True)


if __name__ == "__main__":
    main()
