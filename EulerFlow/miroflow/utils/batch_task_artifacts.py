# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Per-task artifact workspace layout for eval batches.

Mirrors the ``execeval/result/<task_id>/workspace/`` tree:

    artifacts/<task_id>/workspace/
        coding/     ← sandbox ``/home/user/*.py`` scripts
        data/       ← Agent ``download_file_from_sandbox_to_local`` + internet downloads
        results/    ← sandbox ``/home/user/workspace/results/`` and ``task_*`` dirs
        task.json   ← task metadata stub (filled by harness)
        source_manifest.json  ← optional manifest (updated after collection)
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class TaskArtifactLayout:
    """Host-side paths for one eval-batch task."""

    task_id: str
    root: Path  # artifacts/<task_id>/
    workspace: Path  # artifacts/<task_id>/workspace/
    coding: Path
    data: Path
    results: Path

    @classmethod
    def for_task(cls, model_dir: Path, task_id: str) -> TaskArtifactLayout:
        root = model_dir / "artifacts" / task_id
        workspace = root / "workspace"
        return cls(
            task_id=task_id,
            root=root,
            workspace=workspace,
            coding=workspace / "coding",
            data=workspace / "data",
            results=workspace / "results",
        )

    def ensure(self, *, task_question: str = "") -> Path:
        """Create the workspace tree at task start. Returns ``workspace``."""
        for d in (self.root, self.workspace, self.coding, self.data, self.results):
            d.mkdir(parents=True, exist_ok=True)
        task_json = self.workspace / "task.json"
        if not task_json.exists():
            task_json.write_text(
                json.dumps(
                    {
                        "task_id": self.task_id,
                        "task_question": task_question,
                        "created_at": datetime.now(timezone.utc).isoformat(),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        return self.workspace

    def tmpfiles_dir(self) -> str:
        """Directory for ``SANDBOX_TMPFILES_DIR`` (Agent downloads land here)."""
        return str(self.data)

    def write_collection_manifest(
        self,
        *,
        sandbox_ids: list[str],
        copied: list[str],
        source: str = "live_container",
    ) -> None:
        manifest_path = self.workspace / "source_manifest.json"
        payload: dict[str, Any] = {}
        if manifest_path.exists():
            try:
                payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                payload = {}
        payload.setdefault("sandbox_ids", [])
        for sid in sandbox_ids:
            if sid not in payload["sandbox_ids"]:
                payload["sandbox_ids"].append(sid)
        payload["last_collection"] = {
            "at": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "copied": copied,
        }
        payload.setdefault("collected_paths", [])
        for entry in copied:
            if entry not in payload["collected_paths"]:
                payload["collected_paths"].append(entry)
        manifest_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def reset_batch_sandbox_archives(model_dir: Path) -> Path:
    """Remove stale infra archives from prior batches before a new run."""
    archive_dir = model_dir / "sandbox_archives"
    if archive_dir.exists():
        shutil.rmtree(archive_dir)
    archive_dir.mkdir(parents=True, exist_ok=True)
    return archive_dir


def purge_unowned_sandbox_archives(
    sandbox_archive_dir: Path,
    owned_sandbox_ids: set[str],
) -> list[str]:
    """Delete ``sandbox_archives/<sid>/`` dirs not owned by this batch's tasks."""
    if not sandbox_archive_dir.is_dir():
        return []
    removed: list[str] = []
    for child in sandbox_archive_dir.iterdir():
        if not child.is_dir():
            continue
        if child.name in owned_sandbox_ids:
            continue
        shutil.rmtree(child, ignore_errors=True)
        removed.append(child.name)
    return removed


def _docker_cp(container: str, remote: str, local: Path) -> bool:
    local.mkdir(parents=True, exist_ok=True)
    src = f"{container}:{remote}"
    try:
        subprocess.run(
            ["docker", "cp", src, str(local)],
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return True
    except (subprocess.CalledProcessError, subprocess.SubprocessError, OSError):
        return False


def _list_home_user_entries(container: str) -> list[str]:
    try:
        result = subprocess.run(
            [
                "docker",
                "exec",
                container,
                "sh",
                "-c",
                "ls -1 /home/user/ 2>/dev/null | grep -v '^\\.' || true",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.SubprocessError, OSError):
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def collect_container_into_workspace(
    container: str,
    layout: TaskArtifactLayout,
) -> list[str]:
    """Copy live sandbox contents into ``layout`` (execeval-style paths).

    Returns a list of human-readable ``copied`` markers for logging/manifests.
    """
    copied: list[str] = []
    entries = _list_home_user_entries(container)

    for entry in entries:
        if entry.startswith("task_"):
            dest = layout.results / entry
            if _docker_cp(container, f"/home/user/{entry}/.", dest):
                copied.append(f"{container}:{entry}→results/{entry}")
            continue
        if entry == "workspace":
            remote_results = f"/home/user/workspace/results"
            if _docker_cp(container, f"{remote_results}/.", layout.results):
                copied.append(f"{container}:workspace/results→results/")
            continue
        if entry.endswith(".py"):
            dest = layout.coding / entry
            if _docker_cp(container, f"/home/user/{entry}", dest):
                copied.append(f"{container}:{entry}→coding/{entry}")

    return copied


def merge_infra_archive_into_workspace(
    archive_sid_dir: Path,
    layout: TaskArtifactLayout,
) -> list[str]:
    """Move Layer-3 infra archive into the task workspace (fallback only)."""
    if not archive_sid_dir.is_dir():
        return []
    moved: list[str] = []
    entries = sorted(archive_sid_dir.iterdir(), key=lambda p: p.name)
    for item in entries:
        if not item.exists():
            continue
        name = item.name
        if name == "workspace" and item.is_dir():
            remote_results = item / "results"
            if remote_results.is_dir():
                dest = layout.results
                dest.mkdir(parents=True, exist_ok=True)
                for sub in sorted(remote_results.iterdir(), key=lambda p: p.name):
                    target = dest / sub.name
                    _move_or_copy_tree(sub, target)
                    moved.append(f"archive:{name}/results/{sub.name}")
            continue
        if name.startswith("task_") and item.is_dir():
            target = layout.results / name
            _move_or_copy_tree(item, target)
            moved.append(f"archive:{name}→results/{name}")
            continue
        if name.endswith(".py") and item.is_file():
            target = layout.coding / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            item.unlink(missing_ok=True)
            moved.append(f"archive:{name}→coding/{name}")
    return moved


def _move_or_copy_tree(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if src.is_dir():
            shutil.copytree(src, dest, dirs_exist_ok=True)
            shutil.rmtree(src, ignore_errors=True)
        else:
            shutil.copy2(src, dest)
            src.unlink(missing_ok=True)
    else:
        shutil.move(str(src), str(dest))
