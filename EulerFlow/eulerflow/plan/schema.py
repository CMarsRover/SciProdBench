# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Legacy synchronous plan helpers backed by the task-scoped file store."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from eulerflow.plan.store import (
    PlanOperation,
    PlanVersionConflict,
    TaskScopedFilePlanStore,
    plan_file_lock,
)

STATUS_MARKS: dict[str, str] = {
    "done": "✓",
    "cancelled": "✗",
    "in_progress": "→",
    "pending": "○",
}
EMPTY_PLAN: dict = {"items": []}


def _store(plan_file: str | os.PathLike[str]) -> TaskScopedFilePlanStore:
    return TaskScopedFilePlanStore.for_legacy_path(Path(plan_file))


@contextmanager
def _plan_lock(plan_file: str):
    """Compatibility lock; never degrades to an unlocked no-op."""

    if not plan_file:
        raise ValueError("plan_file must not be empty")
    with plan_file_lock(plan_file):
        yield


def load_plan(plan_file: str) -> dict:
    """Return a snapshot, preserving the legacy empty-on-error contract."""

    if not plan_file:
        return dict(EMPTY_PLAN)
    try:
        return _store(plan_file)._snapshot_sync().as_dict()
    except Exception:
        return dict(EMPTY_PLAN)


def save_plan(plan_file: str, data: dict) -> None:
    """Durably replace a legacy plan using journal + atomic snapshot replace."""

    if not plan_file:
        raise ValueError("plan_file must not be empty")
    _store(plan_file)._replace_sync(data)


def format_plan(data: dict) -> str:
    """Render plan data as formatted text for system prompt injection."""

    items = data.get("items", [])
    if not items:
        return "(empty plan)"

    lines: list[str] = []
    top_items = [item for item in items if not item.get("parent_id")]
    for item in top_items:
        mark = STATUS_MARKS.get(item["status"], "?")
        line = f"[{mark}] {item['id']}. {item['description']}"
        if item.get("notes"):
            line += f"  — {item['notes']}"
        lines.append(line)
        for sub_item in items:
            if sub_item.get("parent_id") == item["id"]:
                sub_mark = STATUS_MARKS.get(sub_item["status"], "?")
                sub_line = (
                    f"  [{sub_mark}] {sub_item['id']}. " f"{sub_item['description']}"
                )
                if sub_item.get("notes"):
                    sub_line += f"  — {sub_item['notes']}"
                lines.append(sub_line)
    return "\n".join(lines)


def read_plan_snapshot(plan_file: str) -> str:
    """Format one snapshot, preserving the legacy ``''`` error fallback."""

    if not plan_file:
        return ""
    try:
        data = _store(plan_file)._snapshot_sync().as_dict()
        if not data.get("items"):
            return ""
        return format_plan(data)
    except Exception:
        return ""


def cancel_child_items(data: dict) -> tuple[dict, bool]:
    """Cancel open worker sub-items without changing orchestrator items."""

    changed = False
    for item in data.get("items", []):
        if item.get("status") in ("pending", "in_progress") and item.get("parent_id"):
            item["status"] = "cancelled"
            changed = True
    return data, changed


def cancel_child_items_in_file(plan_file: str) -> None:
    """CAS-loop cancellation so concurrent edits are retained."""

    if not plan_file:
        return
    store = _store(plan_file)
    if not any(
        path.exists()
        for path in (store.plan_file, store.metadata_file, store.journal_file)
    ):
        return
    try:
        for _ in range(16):
            snapshot = store._snapshot_sync()
            operations = [
                PlanOperation.update(str(item.get("id", "")), status="cancelled")
                for item in snapshot.items
                if item.get("status") in ("pending", "in_progress")
                and item.get("parent_id")
            ]
            if not operations:
                return
            try:
                store._apply_sync(operations, expected_version=snapshot.version)
                return
            except PlanVersionConflict:
                continue
    except Exception:
        return


__all__ = [
    "EMPTY_PLAN",
    "STATUS_MARKS",
    "_plan_lock",
    "cancel_child_items",
    "cancel_child_items_in_file",
    "format_plan",
    "load_plan",
    "read_plan_snapshot",
    "save_plan",
]
