# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""plan_manager: worker role limits, atomic validation, locked read-modify-write."""

from __future__ import annotations

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

import miroflow.tool.mcp_servers.plan_manager_mcp_server as pm

BASE = {
    "items": [
        {"id": "0", "description": "search", "status": "done", "notes": ""},
        {"id": "1", "description": "compute", "status": "in_progress", "notes": ""},
    ]
}


@pytest.fixture
def plan(tmp_path, monkeypatch):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(BASE))
    monkeypatch.setattr(pm, "PLAN_FILE", str(path))
    return path


def _items(path):
    return {i["id"]: i for i in json.loads(path.read_text())["items"]}


def _run(coro):
    return asyncio.run(coro)


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setattr(pm, "PLAN_ROLE", "worker")


def test_r0_split_object_call_is_rejected_with_hint(plan, worker):
    # Real compute-worker call: parent_id landed in a separate object.
    ops = [
        {"op": "add", "descriptions": ["audit", "gitt", "eis", "join"]},
        {"parent_id": "1", "reason": "pipeline"},
    ]
    out = _run(pm.edit_plan(ops))
    assert out.startswith("[ERROR] No changes applied.")
    assert "same object" in out
    assert set(_items(plan)) == {"0", "1"}


def test_worker_can_add_and_update_sub_items(plan, worker):
    out = _run(pm.edit_plan([{"op": "add", "descriptions": ["a", "b"], "parent_id": "1"}]))
    assert "add(2 under 1)" in out
    out = _run(pm.edit_plan([{"op": "update", "id": "1.0", "status": "done"}]))
    assert "update(1.0→done)" in out
    assert _items(plan)["1.0"]["status"] == "done"


@pytest.mark.parametrize(
    "op",
    [
        {"op": "init", "items": ["x"]},
        {"op": "update", "id": "1", "status": "done"},
        {"op": "delete", "id": "0"},
    ],
)
def test_worker_cannot_touch_top_level(plan, worker, op):
    assert _run(pm.edit_plan([op])).startswith("[ERROR]")
    assert _items(plan)["1"]["status"] == "in_progress" and "0" in _items(plan)


def test_batch_is_atomic(plan, worker):
    ops = [
        {"op": "add", "descriptions": ["ok"], "parent_id": "1"},
        {"op": "update", "id": "1", "status": "done"},
    ]
    assert _run(pm.edit_plan(ops)).startswith("[ERROR]")
    assert set(_items(plan)) == {"0", "1"}


def test_worker_legacy_tools_limited(plan, worker):
    assert _run(pm.init_plan(["x"])).startswith("[ERROR]")
    assert _run(pm.update_item("1", "done")).startswith("[ERROR]")
    assert _run(pm.add_items(["x"])).startswith("[ERROR]")
    assert _run(pm.add_items(["x"], parent_id="1")) == "Plan updated."


def test_orchestrator_unrestricted_but_op_still_required(plan):
    assert "update(1→done)" in _run(pm.edit_plan([{"op": "update", "id": "1", "status": "done"}]))
    assert "add(1 top-level)" in _run(pm.edit_plan([{"op": "add", "descriptions": ["x"]}]))
    assert _run(pm.edit_plan([{"parent_id": "1"}])).startswith("[ERROR]")


def test_concurrent_edits_are_not_lost(plan, worker):
    def add(n):
        return _run(pm.edit_plan([{"op": "add", "descriptions": [f"s{n}"], "parent_id": "1"}]))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(add, range(16)))
    subs = [i for i in _items(plan) if i.startswith("1.")]
    assert len(subs) == 16
