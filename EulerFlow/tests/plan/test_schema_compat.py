from __future__ import annotations

from pathlib import Path

from eulerflow.plan.schema import (
    _plan_lock,
    cancel_child_items_in_file,
    load_plan,
    read_plan_snapshot,
    save_plan,
)


def test_legacy_load_save_and_nested_lock_use_durable_store(tmp_path: Path) -> None:
    plan_file = tmp_path / "legacy.json"
    plan = {
        "items": [
            {
                "id": "0",
                "description": "parent",
                "status": "in_progress",
                "notes": "",
            },
            {
                "id": "0.0",
                "parent_id": "0",
                "description": "child",
                "status": "pending",
                "notes": "",
            },
        ]
    }

    assert load_plan(str(plan_file)) == {"items": []}
    with _plan_lock(str(plan_file)):
        save_plan(str(plan_file), plan)

    assert load_plan(str(plan_file)) == plan
    assert read_plan_snapshot(str(plan_file)) == ("[→] 0. parent\n  [○] 0.0. child")

    cancel_child_items_in_file(str(plan_file))

    updated = load_plan(str(plan_file))
    assert updated["items"][0]["status"] == "in_progress"
    assert updated["items"][1]["status"] == "cancelled"


def test_empty_legacy_path_helpers_keep_empty_appearance() -> None:
    assert load_plan("") == {"items": []}
    assert read_plan_snapshot("") == ""
