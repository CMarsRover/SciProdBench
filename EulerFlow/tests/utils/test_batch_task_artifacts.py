# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
from pathlib import Path

from miroflow.utils.batch_task_artifacts import (
    TaskArtifactLayout,
    merge_infra_archive_into_workspace,
    purge_unowned_sandbox_archives,
    reset_batch_sandbox_archives,
)


def test_task_artifact_layout_ensure(tmp_path: Path) -> None:
    layout = TaskArtifactLayout.for_task(tmp_path / "default", "q_test")
    ws = layout.ensure(task_question="hello")
    assert ws.is_dir()
    assert layout.coding.is_dir()
    assert layout.data.is_dir()
    assert layout.results.is_dir()
    task_json = json.loads((layout.workspace / "task.json").read_text(encoding="utf-8"))
    assert task_json["task_id"] == "q_test"
    assert task_json["task_question"] == "hello"


def test_reset_batch_sandbox_archives(tmp_path: Path) -> None:
    model_dir = tmp_path / "default"
    stale = model_dir / "sandbox_archives" / "sbx_old"
    stale.mkdir(parents=True)
    (stale / "model.py").write_text("x = 1\n", encoding="utf-8")
    archive_dir = reset_batch_sandbox_archives(model_dir)
    assert archive_dir.is_dir()
    assert not (archive_dir / "sbx_old").exists()


def test_purge_unowned_sandbox_archives(tmp_path: Path) -> None:
    archive_dir = tmp_path / "sandbox_archives"
    owned = archive_dir / "sbx_owned"
    orphan = archive_dir / "sbx_orphan"
    owned.mkdir(parents=True)
    orphan.mkdir(parents=True)
    removed = purge_unowned_sandbox_archives(archive_dir, {"sbx_owned"})
    assert removed == ["sbx_orphan"]
    assert owned.exists()
    assert not orphan.exists()


def test_collect_sandbox_ids_from_trace_and_registry(tmp_path: Path) -> None:
    from miroflow.utils.sandbox_cleanup import _collect_sandbox_ids

    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "sbx_oldbatch0001": {"container_name": "sbx_oldbatch0001"},
                "sbx_a1b2c3d4e5f6": {"container_name": "sbx_a1b2c3d4e5f6"},
                "sbx_b2c3d4e5f6a1": {"container_name": "sbx_b2c3d4e5f6a1"},
            }
        ),
        encoding="utf-8",
    )
    trace = tmp_path / "trace.json"
    trace.write_text(
        "Sandbox created with sandbox_id: sbx_b2c3d4e5f6a1\n"
        "Sandbox created with sandbox_id: sbx_c3d4e5f6a1b2\n",
        encoding="utf-8",
    )
    plan = tmp_path / "plan.json"
    plan.write_text('{"items": []}', encoding="utf-8")

    ids = _collect_sandbox_ids(
        registry,
        plan,
        pre_run_ids={"sbx_oldbatch0001"},
        sid_source_files=[trace],
    )
    # Scheme B: trace is authoritative; registry-only stray sbx_a1b2... is ignored.
    assert ids == [
        "sbx_b2c3d4e5f6a1",
        "sbx_c3d4e5f6a1b2",
    ]


def test_collect_sandbox_ids_registry_fallback_when_no_logs(tmp_path: Path) -> None:
    """When console/trace has no sbx_* ids, fall back to registry delta."""
    from miroflow.utils.sandbox_cleanup import _collect_sandbox_ids

    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps(
            {
                "sbx_oldbatch0001": {"container_name": "sbx_oldbatch0001"},
                "sbx_newtask00001": {"container_name": "sbx_newtask00001"},
            }
        ),
        encoding="utf-8",
    )
    plan = tmp_path / "plan.json"
    plan.write_text('{"items": []}', encoding="utf-8")

    ids = _collect_sandbox_ids(
        registry,
        plan,
        pre_run_ids={"sbx_oldbatch0001"},
        sid_source_files=[],
    )
    assert ids == ["sbx_newtask00001"]


def test_merge_infra_archive_into_workspace(tmp_path: Path) -> None:
    layout = TaskArtifactLayout.for_task(tmp_path / "default", "q_test")
    layout.ensure()
    archive = tmp_path / "sandbox_archives" / "sbx_abc"
    archive.mkdir(parents=True)
    (archive / "model.py").write_text("print('hi')\n", encoding="utf-8")
    ws_results = archive / "workspace" / "results"
    ws_results.mkdir(parents=True)
    (ws_results / "out.json").write_text("{}", encoding="utf-8")
    moved = merge_infra_archive_into_workspace(archive, layout)
    assert (layout.coding / "model.py").exists()
    assert (layout.results / "out.json").exists()
    assert len(moved) >= 2
