# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import os

from fastmcp import FastMCP

from miroflow.plan.schema import load_plan, save_plan, format_plan, _plan_lock

mcp = FastMCP("plan-manager-mcp-server")
PLAN_FILE = os.environ.get("PLAN_FILE_PATH", "./plan.json")
# "worker": may only add/update/delete sub-items; top-level items and init
# belong to the orchestrator. Anything else = orchestrator (no restriction).
PLAN_ROLE = os.environ.get("PLAN_ROLE", "orchestrator").strip().lower()
_OPS = ("init", "add", "update", "delete")


def _is_worker() -> bool:
    return PLAN_ROLE == "worker"


def _top_level(item_id: str) -> bool:
    return bool(item_id) and "." not in item_id


def _validate_operations(operations: list) -> list[str]:
    """Return one message per invalid operation; empty when all are valid."""
    errors = []
    for n, op_dict in enumerate(operations):
        if not isinstance(op_dict, dict):
            errors.append(f"operation {n}: must be an object, got {type(op_dict).__name__}")
            continue
        op = op_dict.get("op", "")
        if op not in _OPS:
            hint = (
                ' — "parent_id"/"reason" must be in the same object as "op", e.g. '
                '{"op": "add", "descriptions": [...], "parent_id": "1"}'
                if "op" not in op_dict and ("parent_id" in op_dict or "reason" in op_dict)
                else ""
            )
            errors.append(f"operation {n}: missing or unknown \"op\" (got {op!r}){hint}")
            continue
        if not _is_worker():
            continue
        if op == "init":
            errors.append(f"operation {n}: workers cannot reset the plan (init)")
        elif op == "add" and not op_dict.get("parent_id"):
            errors.append(
                f"operation {n}: workers may only add sub-items — include "
                '"parent_id": "<your assigned item id>" in the same object'
            )
        elif op in ("update", "delete") and _top_level(str(op_dict.get("id", ""))):
            errors.append(
                f"operation {n}: workers cannot {op} top-level item "
                f"{op_dict.get('id')!r}; only the orchestrator closes it"
            )
    return errors


def _rejected(errors: list[str]) -> str:
    return "[ERROR] No changes applied. " + "; ".join(errors)


@mcp.tool()
async def init_plan(items: list[str]) -> str:
    """Create or reset the research plan.

    For a single focused question: ["Research X comprehensively"].
    For multi-angle research: ["Angle A", "Angle B", "Synthesize findings"].
    Each string becomes one plan item with status pending.

    Args:
        items: List of research task descriptions (one per item).

    Returns:
        Terse confirmation.
    """
    if _is_worker():
        return _rejected(["workers cannot reset the plan (init_plan)"])
    data = {
        "items": [
            {"id": str(i), "description": desc, "status": "pending", "notes": ""}
            for i, desc in enumerate(items)
        ]
    }
    with _plan_lock(PLAN_FILE):
        save_plan(PLAN_FILE, data)
    return f"Plan initialized ({len(items)} items)."


@mcp.tool()
async def get_plan() -> str:
    """Return the current plan as formatted text.

    The plan is also always visible in the [Current Research Plan] section of your system
    prompt, so you rarely need to call this explicitly.

    Returns:
        Formatted plan showing all items and their statuses.
    """
    return format_plan(load_plan(PLAN_FILE))


@mcp.tool()
async def update_item(item_id: str, status: str, notes: str = "") -> str:
    """Update a plan item's status. Works for both top-level items and sub-items.

    Call with status='in_progress' before starting work on the item.
    Call with status='done' after completing the item.

    Args:
        item_id: The item id (e.g. "0", "1" for top-level; "0.0", "0.1" for sub-items).
        status: One of 'pending', 'in_progress', 'done', 'cancelled'.
        notes: Optional short note (e.g. key finding summary, reason for cancellation).

    Returns:
        Terse confirmation.
    """
    if _is_worker() and _top_level(item_id):
        return _rejected([f"workers cannot update top-level item {item_id!r}; only the orchestrator closes it"])
    with _plan_lock(PLAN_FILE):
        data = load_plan(PLAN_FILE)
        for item in data["items"]:
            if item["id"] == item_id:
                item["status"] = status
                if notes:
                    item["notes"] = notes
                save_plan(PLAN_FILE, data)
                return "Plan updated."
    return f"[ERROR] Item '{item_id}' not found in plan."


@mcp.tool()
async def add_items(items: list[str], reason: str = "", parent_id: str = "") -> str:
    """Add new items to the plan.

    Without parent_id: adds top-level items (orchestrator use — e.g. new research dimensions).
    With parent_id: adds sub-items under an existing item (worker use — e.g. search angles for the assigned task).

    Args:
        items: Task descriptions to add.
        reason: Why these items were added.
        parent_id: If set, creates sub-items under this item id (e.g. "0" creates "0.0", "0.1", ...).

    Returns:
        Terse confirmation.
    """
    if _is_worker() and not parent_id:
        return _rejected(["workers may only add sub-items — pass parent_id"])
    with _plan_lock(PLAN_FILE):
        data = load_plan(PLAN_FILE)
        if parent_id:
            existing_sub = [i for i in data["items"] if i.get("parent_id") == parent_id]
            next_sub_idx = len(existing_sub)
            new_items = [
                {
                    "id": f"{parent_id}.{next_sub_idx + i}",
                    "parent_id": parent_id,
                    "description": desc,
                    "status": "pending",
                    "notes": f"Added: {reason}" if reason else "",
                }
                for i, desc in enumerate(items)
            ]
        else:
            top_ids = [int(item["id"]) for item in data["items"] if "." not in item["id"]]
            next_id = max(top_ids, default=-1) + 1
            new_items = [
                {
                    "id": str(next_id + i),
                    "description": desc,
                    "status": "pending",
                    "notes": f"Added: {reason}" if reason else "",
                }
                for i, desc in enumerate(items)
            ]
        data["items"].extend(new_items)
        save_plan(PLAN_FILE, data)
    return "Plan updated."


@mcp.tool()
async def edit_plan(operations: list[dict]) -> str:
    """Edit the research plan with one or more operations in a single call.

    Each operation is a dict with an "op" key. Supported operations:

    - {"op": "init", "items": ["desc1", "desc2"]}
      Reset the plan with new top-level items (all pending).

    - {"op": "add", "descriptions": ["desc"], "parent_id": "", "reason": ""}
      Add items. Without parent_id: top-level (orchestrator). With parent_id: sub-items (worker).

    - {"op": "update", "id": "0", "status": "done", "notes": "key finding"}
      Update item status. status: pending | in_progress | done | cancelled.

    - {"op": "delete", "id": "1"}
      Remove an item by id.

    Multiple operations are applied in order within a single call.

    Args:
        operations: List of operation dicts to apply.

    Returns:
        Terse summary of applied operations.
    """
    errors = _validate_operations(operations)
    if errors:
        return _rejected(errors)

    with _plan_lock(PLAN_FILE):
        data = load_plan(PLAN_FILE)
        applied = []
        _apply_operations(data, operations, applied)
        save_plan(PLAN_FILE, data)

    return f"Plan updated: {', '.join(applied)}." if applied else "No operations applied."


def _apply_operations(data: dict, operations: list, applied: list) -> None:
    """Apply validated operations to ``data`` in place (caller holds the lock)."""
    for op_dict in operations:
        op = op_dict.get("op", "")

        if op == "init":
            items_list = op_dict.get("items", [])
            data.clear()
            data.update({
                "items": [
                    {"id": str(i), "description": desc, "status": "pending", "notes": ""}
                    for i, desc in enumerate(items_list)
                ]
            })
            applied.append(f"init({len(items_list)})")

        elif op == "add":
            descriptions = op_dict.get("descriptions", [])
            parent_id = op_dict.get("parent_id", "")
            reason = op_dict.get("reason", "")
            if parent_id:
                existing_sub = [i for i in data["items"] if i.get("parent_id") == parent_id]
                next_sub_idx = len(existing_sub)
                new_items = [
                    {
                        "id": f"{parent_id}.{next_sub_idx + i}",
                        "parent_id": parent_id,
                        "description": desc,
                        "status": "pending",
                        "notes": f"Added: {reason}" if reason else "",
                    }
                    for i, desc in enumerate(descriptions)
                ]
                applied.append(f"add({len(descriptions)} under {parent_id})")
            else:
                top_ids = [int(item["id"]) for item in data["items"] if "." not in item["id"]]
                next_id = max(top_ids, default=-1) + 1
                new_items = [
                    {
                        "id": str(next_id + i),
                        "description": desc,
                        "status": "pending",
                        "notes": f"Added: {reason}" if reason else "",
                    }
                    for i, desc in enumerate(descriptions)
                ]
                applied.append(f"add({len(descriptions)} top-level)")
            data["items"].extend(new_items)

        elif op == "update":
            item_id = str(op_dict.get("id", ""))
            status = op_dict.get("status", "")
            notes = op_dict.get("notes", "")
            found = False
            for item in data["items"]:
                if item["id"] == item_id:
                    if status:
                        item["status"] = status
                    if notes:
                        item["notes"] = notes
                    applied.append(f"update({item_id}→{status})")
                    found = True
                    break
            if not found:
                applied.append(f"update({item_id}: not found)")

        elif op == "delete":
            item_id = str(op_dict.get("id", ""))
            before = len(data["items"])
            data["items"] = [i for i in data["items"] if i["id"] != item_id]
            deleted = before - len(data["items"])
            applied.append(f"delete({item_id}: {deleted} removed)")


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
