# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Legacy plan-manager MCP façade over task-scoped PlanStore operations."""

from __future__ import annotations

import os
from dataclasses import replace

from fastmcp import FastMCP

from eulerflow.plan.schema import format_plan
from eulerflow.plan.store import (
    PlanMaterializationError,
    PlanOperation,
    PlanSnapshot,
    TaskScopedFilePlanStore,
)

mcp = FastMCP("plan-manager-mcp-server")
PLAN_FILE = os.environ.get("PLAN_FILE_PATH", "./plan.json")


def _store() -> TaskScopedFilePlanStore:
    return TaskScopedFilePlanStore.for_legacy_path(PLAN_FILE)


async def _apply_with_recovery(
    store: TaskScopedFilePlanStore, operations: list[PlanOperation]
) -> PlanSnapshot:
    """Turn committed-but-unmaterialized mutations into recovered success."""

    try:
        return await store.apply(operations)
    except PlanMaterializationError as error:
        if not error.committed:
            raise
        recovered = await store.apply(operations, mutation_id=error.mutation_id)
        return replace(recovered, applied=error.outcome.applied)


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

    store = _store()
    try:
        await _apply_with_recovery(store, [PlanOperation.init(items)])
    finally:
        await store.aclose()
    return f"Plan initialized ({len(items)} items)."


@mcp.tool()
async def get_plan() -> str:
    """Return the current plan as formatted text.

    The plan is also always visible in the [Current Research Plan] section of your
    system prompt, so you rarely need to call this explicitly.

    Returns:
        Formatted plan showing all items and their statuses.
    """

    store = _store()
    try:
        return format_plan((await store.snapshot()).as_dict())
    finally:
        await store.aclose()


@mcp.tool()
async def update_item(item_id: str, status: str, notes: str = "") -> str:
    """Update a plan item's status. Works for both top-level items and sub-items.

    Call with status='in_progress' before starting work on the item.
    Call with status='done' after completing the item.

    Args:
        item_id: The item id (e.g. "0", "1" for top-level; "0.0", "0.1" for
            sub-items).
        status: One of 'pending', 'in_progress', 'done', 'cancelled'.
        notes: Optional short note (e.g. key finding summary, cancellation reason).

    Returns:
        Terse confirmation.
    """

    store = _store()
    try:
        result = await _apply_with_recovery(
            store, [PlanOperation.update(item_id, status=status, notes=notes)]
        )
    finally:
        await store.aclose()
    if result.applied == (f"update({item_id}: not found)",):
        return f"[ERROR] Item '{item_id}' not found in plan."
    return "Plan updated."


@mcp.tool()
async def add_items(items: list[str], reason: str = "", parent_id: str = "") -> str:
    """Add new items to the plan.

    Without parent_id: adds top-level items (orchestrator use — e.g. new research
    dimensions). With parent_id: adds sub-items under an existing item (worker use
    — e.g. search angles for the assigned task).

    Args:
        items: Task descriptions to add.
        reason: Why these items were added.
        parent_id: If set, creates sub-items under this item id (e.g. "0" creates
            "0.0", "0.1", ...).

    Returns:
        Terse confirmation.
    """

    store = _store()
    try:
        await _apply_with_recovery(
            store, [PlanOperation.add(items, reason=reason, parent_id=parent_id)]
        )
    finally:
        await store.aclose()
    return "Plan updated."


@mcp.tool()
async def edit_plan(operations: list[dict]) -> str:
    """Edit the research plan with one or more operations in a single call.

    Each operation is a dict with an "op" key. Supported operations:

    - {"op": "init", "items": ["desc1", "desc2"]}
      Reset the plan with new top-level items (all pending).

    - {"op": "add", "descriptions": ["desc"], "parent_id": "", "reason": ""}
      Add items. Without parent_id: top-level. With parent_id: sub-items.

    - {"op": "update", "id": "0", "status": "done", "notes": "key finding"}
      Update item status. status: pending | in_progress | done | cancelled.

    - {"op": "delete", "id": "1"}
      Remove an item by id.

    Multiple operations are applied in order within one locked transaction.

    Args:
        operations: List of operation dicts to apply.

    Returns:
        Terse summary of applied operations.
    """

    normalized = [PlanOperation.from_mapping(operation) for operation in operations]
    store = _store()
    try:
        result = await _apply_with_recovery(store, normalized)
    finally:
        await store.aclose()
    if not result.applied:
        return "No operations applied."
    return f"Plan updated: {', '.join(result.applied)}."


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
