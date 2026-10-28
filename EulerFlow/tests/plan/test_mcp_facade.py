from __future__ import annotations

from pathlib import Path

import pytest

from eulerflow.tool.mcp_servers import plan_manager_mcp_server as facade


@pytest.mark.asyncio
async def test_legacy_mcp_tools_keep_return_shape_and_share_atomic_store(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "legacy-plan.json"
    monkeypatch.setattr(facade, "PLAN_FILE", str(plan_file))

    assert await facade.init_plan(["scope"]) == "Plan initialized (1 items)."
    assert await facade.update_item("0", "in_progress", "working") == "Plan updated."
    assert await facade.add_items(["angle"], "coverage", "0") == "Plan updated."
    assert (
        await facade.edit_plan(
            [
                {"op": "update", "id": "0.0", "status": "done", "notes": "found"},
                {"op": "delete", "id": "missing"},
            ]
        )
        == "Plan updated: update(0.0→done), delete(missing: 0 removed)."
    )

    rendered = await facade.get_plan()
    assert "[→] 0. scope  — working" in rendered
    assert "[✓] 0.0. angle  — found" in rendered


@pytest.mark.asyncio
async def test_legacy_missing_item_error_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(facade, "PLAN_FILE", str(tmp_path / "missing.json"))

    assert await facade.update_item("404", "done") == (
        "[ERROR] Item '404' not found in plan."
    )


@pytest.mark.asyncio
async def test_mcp_treats_committed_materialization_failure_as_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "mcp-recovery.json"
    monkeypatch.setattr(facade, "PLAN_FILE", str(plan_file))
    original = facade.TaskScopedFilePlanStore._replace_file
    failed = False

    def fail_once(source: Path, destination: Path) -> None:
        nonlocal failed
        if destination == plan_file and not failed:
            failed = True
            raise PermissionError("forced MCP materialization failure")
        original(source, destination)

    monkeypatch.setattr(
        facade.TaskScopedFilePlanStore, "_replace_file", staticmethod(fail_once)
    )

    assert (
        await facade.edit_plan([{"op": "add", "descriptions": ["one"]}])
        == "Plan updated: add(1 top-level)."
    )
    assert (await facade.get_plan()).count("one") == 1


@pytest.mark.asyncio
async def test_mcp_recovery_returns_the_materialized_retry_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan_file = tmp_path / "mcp-recovered-outcome.json"
    store = facade.TaskScopedFilePlanStore.for_legacy_path(plan_file)
    original = store._replace_file
    failed = False

    def fail_once(source: Path, destination: Path) -> None:
        nonlocal failed
        if destination == plan_file and not failed:
            failed = True
            raise PermissionError("forced MCP materialization failure")
        original(source, destination)

    monkeypatch.setattr(store, "_replace_file", fail_once)
    result = await facade._apply_with_recovery(
        store, [facade.PlanOperation.add(["one"])]
    )

    assert result.committed is True
    assert result.duplicate is True
    assert result.materialized is True
    assert result.applied == ("add(1 top-level)",)
    assert [item["description"] for item in result.items] == ["one"]
