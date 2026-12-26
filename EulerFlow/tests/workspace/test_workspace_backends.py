# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Deterministic tests for the WorkspaceBackend layer.

No real Docker: fs_backend auto is driven by injected probes, manifests by
synthetic dirs, byte guards by synthetic streams, and the Docker backend's
teardown delegate is monkeypatched.
"""

from __future__ import annotations

import json

import pytest

from miroflow.workspace.backend import (
    DockerBackend,
    NoSandboxBackend,
    make_backend,
)
from miroflow.workspace.fs_backend import resolve_fs_backend
from miroflow.workspace.manifest import diff_manifests, snapshot_tree
from miroflow.workspace.stream_guard import ByteBudget, bound_outputs


# -------------------------------------------------------------------------
# Filesystem backend selection with simulated Docker and platform information
# -------------------------------------------------------------------------

def test_fs_backend_explicit_overrides():
    assert resolve_fs_backend("bind") == "bind"
    assert resolve_fs_backend("copy") == "copy"


def test_fs_backend_auto_docker_desktop_is_copy():
    r = resolve_fs_backend("auto", server_os_probe=lambda: "Docker Desktop", system="Windows")
    assert r == "copy"
    r = resolve_fs_backend("auto", server_os_probe=lambda: "Docker Desktop", system="Darwin")
    assert r == "copy"


def test_fs_backend_auto_native_linux_is_bind():
    r = resolve_fs_backend(
        "auto", server_os_probe=lambda: "Ubuntu 22.04.3 LTS", system="Linux"
    )
    assert r == "bind"


def test_fs_backend_auto_fallback_copy_on_nonlinux_unknown():
    # Use the copy backend when neither Docker Desktop nor native Linux is detected.
    assert resolve_fs_backend("auto", server_os_probe=lambda: None, system="Windows") == "copy"
    assert resolve_fs_backend("auto", server_os_probe=lambda: None, system="Darwin") == "copy"


def test_fs_backend_auto_linux_probe_failed_still_bind():
    # On Linux the native-dockerd assumption holds even if the probe failed.
    assert resolve_fs_backend("auto", server_os_probe=lambda: None, system="Linux") == "bind"


def test_fs_backend_unknown_falls_back_to_auto():
    r = resolve_fs_backend("garbage", server_os_probe=lambda: "Docker Desktop", system="Windows")
    assert r == "copy"


# -------------------------------------------------------------------------
# File manifest snapshots and differences
# -------------------------------------------------------------------------

def test_snapshot_and_diff_created_modified_unchanged(tmp_path):
    root = tmp_path / "ws"
    (root / "sub").mkdir(parents=True)
    (root / "keep.txt").write_text("same", encoding="utf-8")
    (root / "sub" / "edit.txt").write_text("v1", encoding="utf-8")
    initial = snapshot_tree(root)

    # modify one, create one, leave one unchanged
    (root / "sub" / "edit.txt").write_text("v2-longer", encoding="utf-8")
    (root / "new.bin").write_bytes(b"\x00\x01\x02")
    final = snapshot_tree(root)

    diff = diff_manifests(initial, final)
    assert "new.bin" in diff["created"]
    assert "sub/edit.txt" in diff["modified"]
    assert "keep.txt" in diff["unchanged"]


def test_snapshot_missing_root_is_empty(tmp_path):
    assert snapshot_tree(tmp_path / "nope") == {}


def test_snapshot_hash_skipped_for_large_files(tmp_path):
    big = tmp_path / "big.bin"
    big.write_bytes(b"x" * 1024)
    snap = snapshot_tree(tmp_path, hash_max_bytes=10)
    assert snap["big.bin"].get("hash_skipped") is True
    assert "sha256" not in snap["big.bin"]


# -------------------------------------------------------------------------
# ByteBudget
# -------------------------------------------------------------------------

def test_byte_budget_truncates_at_limit():
    b = ByteBudget(10)
    assert b.take("12345") == "12345"
    out = b.take("67890XXXX")
    assert b.truncated is True
    assert b.used <= 10
    assert b.take("more") == ""  # already over budget → dropped


def test_byte_budget_unicode_boundary_safe():
    b = ByteBudget(3)  # 3 bytes; a 3-byte char "好" fits exactly
    assert b.take("好") == "好"
    assert b.take("坏") == ""  # no budget left, no broken bytes
    assert b.truncated is True


# -------------------------------------------------------------------------
# bound_outputs
# -------------------------------------------------------------------------

def test_bound_outputs_elides_large_image():
    big_b64 = "A" * 200_000
    outs = [{"type": "display_data", "data": {"image/png": big_b64, "text/plain": "fig"}}]
    bounded = bound_outputs(outs, image_inline_max=1024)
    data = bounded[0]["data"]
    assert "image/png" not in data
    assert data["image/png__ref"]["elided"] is True
    assert data["image/png__ref"]["bytes"] == 200_000
    assert data["text/plain"] == "fig"  # other payloads preserved


def test_bound_outputs_truncates_total():
    outs = [{"type": "stream", "name": "stdout", "text": "x" * 100_000} for _ in range(10)]
    bounded = bound_outputs(outs, record_budget=150_000)
    assert bounded[-1]["type"] == "truncated"
    assert len(bounded) < len(outs) + 1


def test_bound_outputs_small_image_kept():
    outs = [{"type": "display_data", "data": {"image/png": "abc"}}]
    bounded = bound_outputs(outs, image_inline_max=1024)
    assert bounded[0]["data"]["image/png"] == "abc"


# -------------------------------------------------------------------------
# WorkspaceBackend implementations
# -------------------------------------------------------------------------

def test_nosandbox_all_noop(tmp_path):
    be = make_backend("none", artifacts_dir=tmp_path / "art", traces_dir=tmp_path / "tr")
    assert isinstance(be, NoSandboxBackend)
    assert be.snapshot_initial() == {}
    summary = be.finalize()
    assert summary["sandbox_ids"] == []
    # No manifest files written for the pure-research path
    assert not (tmp_path / "tr" / "file_manifest_initial.json").exists()


def test_docker_backend_delegates_and_writes_manifests(tmp_path, monkeypatch):
    artifacts = tmp_path / "out" / "artifacts"
    traces = tmp_path / "out" / "traces"
    artifacts.mkdir(parents=True)
    traces.mkdir(parents=True)
    plan = tmp_path / "plan.json"
    plan.write_text("{}", encoding="utf-8")

    be = DockerBackend(
        artifacts_dir=artifacts, traces_dir=traces, plan_file=plan, fs_backend="copy"
    )
    be.snapshot_initial()  # empty pre-run

    captured = {}

    def fake_cleanup(**kwargs):
        # simulate the proven pipeline copying a file out + destroying a container
        (artifacts / "task_0").mkdir(exist_ok=True)
        (artifacts / "task_0" / "result.csv").write_text("a,b\n1,2\n", encoding="utf-8")
        captured.update(kwargs)
        return {"sandbox_ids": ["sbx1"], "copied": ["sbx1:task_0"], "destroyed": ["sbx1"]}

    monkeypatch.setattr(
        "miroflow.utils.sandbox_cleanup.cleanup_task_sandboxes", fake_cleanup
    )

    summary = be.finalize(report_path=None, keep_alive=False, debug=False)

    # delegated to the proven cleanup with the right output_dir (= artifacts.parent)
    assert captured["output_dir"] == artifacts.parent
    assert summary["destroyed"] == ["sbx1"]
    # manifests written; the copied file shows up as "created"
    init = json.loads((traces / "file_manifest_initial.json").read_text("utf-8"))
    final = json.loads((traces / "file_manifest_final.json").read_text("utf-8"))
    assert init == {}
    assert "task_0/result.csv" in final["diff"]["created"]
    assert summary["manifest_diff"]["created"] == 1
