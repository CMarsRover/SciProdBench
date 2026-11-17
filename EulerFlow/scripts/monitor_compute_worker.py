#!/usr/bin/env python3
"""Monitor compute-worker activity for an active eval batch."""
from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH = ROOT / "logs/eval_batch/eulerbench_sandbox/chemistry/batch_20260715_204415/glm52"
TASK = "q_67e36d97"
LOG = ROOT / "logs/eval_batch/eulerbench_sandbox/chemistry/MONITOR_compute_worker_67e36d97_v5.log"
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


def plan_snapshot() -> str:
    plan_path = BATCH / "plans" / f"{TASK}.json"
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


def report_status() -> str:
    rep = BATCH / "reports" / f"{TASK}_report.md"
    if not rep.exists():
        return "report: (none)"
    n = len(rep.read_text(errors="ignore").splitlines())
    return f"report: YES ({n} lines, {rep.stat().st_size} bytes)"


def scan_console() -> list[str]:
    con = BATCH / "console"
    if not con.is_dir():
        return ["console: (none yet)"]
    logs = sorted(con.glob(f"{TASK}*.log"), key=lambda p: p.stat().st_mtime)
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


def scan_trace() -> list[str]:
    traces = sorted((BATCH / "traces").glob(f"task_{TASK}*.json"), key=lambda p: p.stat().st_mtime)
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


def scan_artifacts() -> list[str]:
    results = list(BATCH.rglob("results/*"))
    archives = list((BATCH / "sandbox_archives").rglob("*")) if (BATCH / "sandbox_archives").is_dir() else []
    return [
        f"artifacts: results_files={len(results)} sandbox_archive_entries={len(archives)}",
        *[f"  - {p.relative_to(BATCH)}" for p in sorted(results)[:8]],
    ]


def scan_alerts() -> list[str]:
    alerts: list[str] = []
    for p in [ROOT / "logs/eval_batch/eulerbench_sandbox/chemistry/chem_rerun_q_67e36d97_v5.log", *BATCH.rglob("*.log")]:
        if not p.exists():
            continue
        try:
            text = p.read_text(errors="ignore")[-12000:]
        except OSError:
            continue
        if API_PAT.search(text):
            alerts.append(f"API/timeout alert in {p.relative_to(ROOT)}")
        if "StallGuard" in text or "compute-worker" in text.lower() and "nudge" in text.lower():
            alerts.append(f"StallGuard/nudge in {p.relative_to(ROOT)}")
    return alerts or ["alerts: none"]


def snapshot() -> str:
    lines = [f"========== {ts()} ==========", f"[process] {'RUNNING' if worker_alive() else 'STOPPED'}"]
    lines.append(plan_snapshot())
    lines.append(report_status())
    lines.extend(scan_console())
    lines.extend(scan_trace())
    lines.extend(scan_artifacts())
    lines.extend(scan_alerts())
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    seen = LOG.read_text(errors="ignore") if LOG.exists() else ""
    while worker_alive() or not (BATCH / "reports" / f"{TASK}_report.md").exists():
        block = snapshot()
        if block not in seen:
            with LOG.open("a", encoding="utf-8") as f:
                f.write(block)
            seen += block
            print(block, flush=True)
        if not worker_alive() and (BATCH / "reports" / f"{TASK}_report.md").exists():
            break
        time.sleep(INTERVAL)
    final = snapshot() + "=== MONITOR DONE ===\n"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(final)
    print(final, flush=True)


if __name__ == "__main__":
    main()
