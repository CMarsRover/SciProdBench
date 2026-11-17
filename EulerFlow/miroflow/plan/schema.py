# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Single source of truth for plan data: load, save, format, and mutate.

All components that touch plan.json (agent runner, plan MCP server,
output processors) must go through these functions rather than reading
or writing the file directly.
"""

from __future__ import annotations

import json
import os
from contextlib import contextmanager

try:
    from filelock import FileLock
    _FILELOCK_AVAILABLE = True
except ImportError:
    _FILELOCK_AVAILABLE = False

STATUS_MARKS: dict[str, str] = {
    "done": "✓",
    "cancelled": "✗",
    "in_progress": "→",
    "pending": "○",
}

EMPTY_PLAN: dict = {"items": []}


def plan_file_path(configured: str = "") -> str:
    """The plan file of the current run.

    yaml declares it as ``${oc.env:PLAN_FILE_PATH,./plan.json}``, but load_config
    resolves interpolations when the config is loaded — before the runner creates
    the run directory and exports PLAN_FILE_PATH. The configured value is then a
    stale ``./plan.json`` while the plan MCP server (a subprocess that reads the
    environment when it starts) writes the real file. Read the environment at use
    time so every in-process reader sees the file the server writes.
    """
    return os.environ.get("PLAN_FILE_PATH") or str(configured or "")


# ── I/O ───────────────────────────────────────────────────────────────────────

@contextmanager
def _plan_lock(plan_file: str):
    """Acquire a file-level lock for the duration of a read-modify-write cycle.

    Required when multiple processes (e.g. parallel workers) may write to the
    same plan.json concurrently. Falls back to a no-op if filelock is unavailable.
    """
    if _FILELOCK_AVAILABLE and plan_file:
        lock_path = plan_file + ".lock"
        with FileLock(lock_path, timeout=30):
            yield
    else:
        yield


def load_plan(plan_file: str) -> dict:
    """Load plan from file. Returns empty plan dict if file missing or unreadable."""
    if not plan_file or not os.path.exists(plan_file):
        return dict(EMPTY_PLAN)
    try:
        with open(plan_file, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return dict(EMPTY_PLAN)


def save_plan(plan_file: str, data: dict) -> None:
    """Persist plan data to file. Use within _plan_lock() for concurrent writes."""
    with open(plan_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── Rendering ─────────────────────────────────────────────────────────────────

def format_plan(data: dict) -> str:
    """Render plan data as formatted text for system prompt injection."""
    items = data.get("items", [])
    if not items:
        return "(empty plan)"

    lines: list[str] = []
    top_items = [i for i in items if not i.get("parent_id")]
    for item in top_items:
        mark = STATUS_MARKS.get(item["status"], "?")
        line = f"[{mark}] {item['id']}. {item['description']}"
        if item.get("notes"):
            line += f"  — {item['notes']}"
        lines.append(line)
        for sub in items:
            if sub.get("parent_id") == item["id"]:
                sub_mark = STATUS_MARKS.get(sub["status"], "?")
                sub_line = f"  [{sub_mark}] {sub['id']}. {sub['description']}"
                if sub.get("notes"):
                    sub_line += f"  — {sub['notes']}"
                lines.append(sub_line)
    return "\n".join(lines)


def read_plan_snapshot(plan_file: str) -> str:
    """Load and format plan in one call. Returns '' on any error or empty plan."""
    if not plan_file:
        return ""
    try:
        data = load_plan(plan_file)
        if not data.get("items"):
            return ""
        return format_plan(data)
    except Exception:
        return ""


# ── Mutations ─────────────────────────────────────────────────────────────────

def cancel_child_items(data: dict) -> tuple[dict, bool]:
    """
    Cancel all pending/in_progress items that have a parent_id (worker sub-items).
    Top-level items (no parent_id) are intentionally left unchanged.

    Top-level items belong to the orchestrator: it will mark them done in
    Response 3 Part B after reading the worker's findings report. Cancelling
    them here would break that handoff.

    Returns (updated_data, changed) where changed=True if any item was modified.
    """
    changed = False
    for item in data.get("items", []):
        if item.get("status") in ("pending", "in_progress") and item.get("parent_id"):
            item["status"] = "cancelled"
            changed = True
    return data, changed


def cancel_child_items_in_file(plan_file: str) -> None:
    """Load plan file, cancel child items, save back. No-op on any error."""
    if not plan_file or not os.path.exists(plan_file):
        return
    try:
        with _plan_lock(plan_file):
            data = load_plan(plan_file)
            data, changed = cancel_child_items(data)
            if changed:
                save_plan(plan_file, data)
    except Exception:
        pass
