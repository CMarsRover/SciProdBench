# SPDX-FileCopyrightText: 2026 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Scheme B isolation: per-task registry dirs + log-first cleanup (no API keys)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from miroflow.utils.sandbox_cleanup import _collect_sandbox_ids, cleanup_task_sandboxes


def test_concurrent_cleanup_does_not_touch_other_task_registry_strays(
    tmp_path: Path, monkeypatch
) -> None:
    """Task A cleanup must not destroy sandboxes only present in global registry."""
    from miroflow.utils import sandbox_cleanup

    task_a_dir = tmp_path / "model" / "sandboxes" / "q_task_a"
    task_b_dir = tmp_path / "model" / "sandboxes" / "q_task_b"
    task_a_dir.mkdir(parents=True)
    task_b_dir.mkdir(parents=True)

    # Task B's registry still lists sbx_b (simulates stale global leak).
    (task_b_dir / "registry.json").write_text(
        json.dumps({"sbx_bbbbbbbbbbbb": {"container_name": "sbx_bbbbbbbbbbbb"}}),
        encoding="utf-8",
    )
    # Task A uses its own registry file (scheme B layout).
    (task_a_dir / "registry.json").write_text(
        json.dumps(
            {
                "sbx_stray000001": {"container_name": "sbx_stray000001"},
                "sbx_aaaaaaaaaaaa": {"container_name": "sbx_aaaaaaaaaaaa"},
            }
        ),
        encoding="utf-8",
    )

    console_a = tmp_path / "console_q_task_a.log"
    console_a.write_text(
        "Sandbox created with sandbox_id: sbx_aaaaaaaaaaaa\n", encoding="utf-8"
    )

    destroyed: list[str] = []
    monkeypatch.setattr(sandbox_cleanup, "_container_alive", lambda c: True)
    monkeypatch.setattr(
        sandbox_cleanup,
        "_destroy_container",
        lambda c: destroyed.append(c) or True,
    )
    monkeypatch.setattr(
        "miroflow.utils.batch_task_artifacts.collect_container_into_workspace",
        lambda *a, **k: [],
    )

    summary = cleanup_task_sandboxes(
        plan_file=tmp_path / "plan_a.json",
        output_dir=tmp_path / "out_a",
        report_path=None,
        registry_path=task_a_dir / "registry.json",
        pre_run_ids=set(),
        sid_source_files=[console_a],
    )

    assert summary["sandbox_ids"] == ["sbx_aaaaaaaaaaaa"]
    assert destroyed == ["sbx_aaaaaaaaaaaa"]
    assert "sbx_stray000001" not in destroyed
    assert "sbx_bbbbbbbbbbbb" not in destroyed


def test_per_task_registry_dirs_are_independent(tmp_path: Path) -> None:
    """Two tasks writing registries under sandboxes/<task_id>/ do not overlap."""
    for task_id, sid in (("q_alpha", "sbx_alpha000001"), ("q_beta", "sbx_beta0000002")):
        reg_dir = tmp_path / "sandboxes" / task_id
        reg_dir.mkdir(parents=True)
        (reg_dir / "registry.json").write_text(
            json.dumps({sid: {"container_name": sid}}), encoding="utf-8"
        )

    alpha = json.loads(
        (tmp_path / "sandboxes" / "q_alpha" / "registry.json").read_text()
    )
    beta = json.loads(
        (tmp_path / "sandboxes" / "q_beta" / "registry.json").read_text()
    )
    assert set(alpha) == {"sbx_alpha000001"}
    assert set(beta) == {"sbx_beta0000002"}


def test_collect_prefers_plan_notes_when_no_console(tmp_path: Path) -> None:
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps({"sbx_registryonly": {"container_name": "sbx_registryonly"}}),
        encoding="utf-8",
    )
    plan = tmp_path / "plan.json"
    plan.write_text(
        '{"items": [{"notes": "sandbox_id=sbx_fromplan01"}]}',
        encoding="utf-8",
    )
    ids = _collect_sandbox_ids(registry, plan, pre_run_ids=set(), sid_source_files=[])
    assert ids == ["sbx_fromplan01"]
    assert "sbx_registryonly" not in ids
