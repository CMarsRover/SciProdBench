# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import json
import os

from fastmcp import FastMCP

mcp = FastMCP("plan-manager-mcp-server")
PLAN_FILE = os.environ.get("PLAN_FILE_PATH", "./plan.json")


def _load() -> dict:
    if os.path.exists(PLAN_FILE):
        with open(PLAN_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"items": []}


def _save(data: dict) -> None:
    with open(PLAN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _format(data: dict) -> str:
    if not data["items"]:
        return "(empty plan)"
    marks = {"done": "✓", "cancelled": "✗", "in_progress": "→", "pending": "○"}
    lines = []
    top_items = [item for item in data["items"] if not item.get("parent_id")]
    for item in top_items:
        line = f"[{marks.get(item['status'], '?')}] {item['id']}. {item['description']}"
        if item.get("notes"):
            line += f"  — {item['notes']}"
        lines.append(line)
        sub_items = [i for i in data["items"] if i.get("parent_id") == item["id"]]
        for sub in sub_items:
            sub_line = f"  [{marks.get(sub['status'], '?')}] {sub['id']}. {sub['description']}"
            if sub.get("notes"):
                sub_line += f"  — {sub['notes']}"
            lines.append(sub_line)
    return "\n".join(lines)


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
    data = {
        "items": [
            {"id": str(i), "description": desc, "status": "pending", "notes": ""}
            for i, desc in enumerate(items)
        ]
    }
    _save(data)
    return f"Plan initialized ({len(items)} items)."


@mcp.tool()
async def get_plan() -> str:
    """Return the current plan as formatted text.

    The plan is also always visible in the [Current Research Plan] section of your system
    prompt, so you rarely need to call this explicitly.

    Returns:
        Formatted plan showing all items and their statuses.
    """
    return _format(_load())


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
    data = _load()
    for item in data["items"]:
        if item["id"] == item_id:
            item["status"] = status
            if notes:
                item["notes"] = notes
            _save(data)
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
    data = _load()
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
    _save(data)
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
    data = _load()
    applied = []

    for op_dict in operations:
        op = op_dict.get("op", "")

        if op == "init":
            items_list = op_dict.get("items", [])
            data = {
                "items": [
                    {"id": str(i), "description": desc, "status": "pending", "notes": ""}
                    for i, desc in enumerate(items_list)
                ]
            }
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

    _save(data)
    return f"Plan updated: {', '.join(applied)}." if applied else "No operations applied."


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
