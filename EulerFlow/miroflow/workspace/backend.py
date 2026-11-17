# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""WorkspaceBackend — the unified sandbox artifact-collection interface (§5).

Runner code talks to one interface; "no sandbox" / "E2B" / "Docker" become three
implementations rather than scattered ``if backend == ...`` special-cases.

    WorkspaceBackend (ABC)
      ├─ NoSandboxBackend : every method a no-op (pure-research path; the
      │                     sandbox subtree simply never appears — §3.2)
      ├─ E2BBackend       : artifacts via E2B download, manifest via E2B list
      │                     API. (E2B is a never-exercised interface stub here;
      │                     kept minimal and host-dir based.)
      └─ DockerBackend    : delegates artifact copy + report rewrite + rm +
                            registry prune to the proven ``cleanup_task_sandboxes``
                            pipeline, and adds initial/final file_manifests around
                            it. FS backend (bind|copy) recorded via resolve_fs_backend.

Lifecycle (§5):  snapshot_initial() → [agent runs] → finalize() where
finalize = collect_artifacts() + snapshot_final()+diff + teardown().
"""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional

from .manifest import diff_manifests, snapshot_tree

logger = logging.getLogger(__name__)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    import os

    os.replace(tmp, path)


class WorkspaceBackend(ABC):
    """Artifact collection + manifest snapshots for one run's workspace.

    ``artifacts_dir`` is the host dir sandbox-produced files land in
    (``workspace/artifacts/`` under RunLayout, or ``<output_dir>/artifacts``
    in the legacy flat layout). ``traces_dir`` is where the manifests are
    written (never mounted into the sandbox — §D7)."""

    def __init__(self, *, artifacts_dir: Path, traces_dir: Path) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self.traces_dir = Path(traces_dir)
        self._initial: Dict[str, Dict[str, Any]] = {}

    @abstractmethod
    def snapshot_initial(self) -> Dict[str, Dict[str, Any]]:
        """Snapshot the workspace before the agent's first execution."""

    @abstractmethod
    def collect_artifacts(self, **kwargs: Any) -> Dict[str, object]:
        """Bring sandbox-produced files into ``artifacts_dir`` (impl-specific)."""

    @abstractmethod
    def snapshot_final(self) -> Dict[str, Dict[str, Any]]:
        """Snapshot the workspace at teardown and write the manifests + diff."""

    @abstractmethod
    def teardown(self, **kwargs: Any) -> Dict[str, object]:
        """Destroy sandbox resources (containers, registry entries)."""

    # Convenience orchestration; runners call this one entry point.
    def finalize(self, **kwargs: Any) -> Dict[str, object]:
        summary = self.collect_artifacts(**kwargs)
        try:
            self.snapshot_final()
        except Exception as exc:  # noqa: BLE001
            logger.warning("snapshot_final failed (non-fatal): %s", exc)
        td = self.teardown(**kwargs)
        if isinstance(td, dict):
            summary.update(td)
        return summary

    def _write_manifests_and_diff(
        self, final: Dict[str, Dict[str, Any]]
    ) -> Dict[str, list[str]]:
        _write_json(self.traces_dir / "file_manifest_initial.json", self._initial)
        diff = diff_manifests(self._initial, final)
        _write_json(
            self.traces_dir / "file_manifest_final.json",
            {"files": final, "diff": diff},
        )
        return diff


class NoSandboxBackend(WorkspaceBackend):
    """Pure-research path: no sandbox, so every method is a no-op and the
    sandbox subtree never appears (graceful degradation, §3.2)."""

    def snapshot_initial(self) -> Dict[str, Dict[str, Any]]:
        return {}

    def collect_artifacts(self, **kwargs: Any) -> Dict[str, object]:
        return {"sandbox_ids": [], "copied": [], "destroyed": []}

    def snapshot_final(self) -> Dict[str, Dict[str, Any]]:
        return {}

    def teardown(self, **kwargs: Any) -> Dict[str, object]:
        return {}

    def finalize(self, **kwargs: Any) -> Dict[str, object]:
        return {"sandbox_ids": [], "copied": [], "destroyed": []}


class E2BBackend(WorkspaceBackend):
    """E2B sandbox (interface stub — never exercised in this repo).

    The E2B SDK self-manages teardown and downloads artifacts via its own API;
    here we only snapshot whatever already landed in the host ``artifacts_dir``
    (E2B download target). Manifests still get written so the trace subtree is
    uniform across backends.
    """

    def snapshot_initial(self) -> Dict[str, Dict[str, Any]]:
        self._initial = snapshot_tree(self.artifacts_dir)
        return self._initial

    def collect_artifacts(self, **kwargs: Any) -> Dict[str, object]:
        # E2B download is driven by the E2B tool layer; nothing to do host-side.
        return {"sandbox_ids": [], "copied": [], "destroyed": []}

    def snapshot_final(self) -> Dict[str, Dict[str, Any]]:
        final = snapshot_tree(self.artifacts_dir)
        self._write_manifests_and_diff(final)
        return final

    def teardown(self, **kwargs: Any) -> Dict[str, object]:
        return {}


class DockerBackend(WorkspaceBackend):
    """Docker sandbox backend (the real, exercised path).

    Artifact copy / report rewrite / container rm / registry prune all delegate
    to the proven ``miroflow.utils.sandbox_cleanup.cleanup_task_sandboxes`` — no
    behaviour change to the tested pipeline. This backend only *adds* the
    initial/final file_manifests (§8) around it.
    """

    def __init__(
        self,
        *,
        artifacts_dir: Path,
        traces_dir: Path,
        plan_file: Path,
        registry_path: Optional[Path] = None,
        pre_run_ids: Optional[set] = None,
        fs_backend: str = "copy",
    ) -> None:
        super().__init__(artifacts_dir=artifacts_dir, traces_dir=traces_dir)
        self.plan_file = Path(plan_file)
        self.registry_path = Path(registry_path) if registry_path else None
        self.pre_run_ids = pre_run_ids
        self.fs_backend = fs_backend

    def snapshot_initial(self) -> Dict[str, Dict[str, Any]]:
        # bind: artifacts_dir is the live bind mount → captures input baseline.
        # copy: artifacts_dir is empty pre-run → {} (everything will be "created").
        self._initial = snapshot_tree(self.artifacts_dir)
        return self._initial

    def collect_artifacts(self, **kwargs: Any) -> Dict[str, object]:
        # Copy happens inside cleanup_task_sandboxes (teardown); return shell.
        return {}

    def snapshot_final(self) -> Dict[str, Dict[str, Any]]:
        final = snapshot_tree(self.artifacts_dir)
        self._write_manifests_and_diff(final)
        return final

    def teardown(
        self,
        *,
        report_path: Optional[Path] = None,
        keep_alive: bool = False,
        debug: bool = False,
        **_: Any,
    ) -> Dict[str, object]:
        from miroflow.utils.sandbox_cleanup import cleanup_task_sandboxes

        # output_dir is the parent of artifacts_dir: cleanup writes to
        # <output_dir>/artifacts, which is exactly self.artifacts_dir.
        return cleanup_task_sandboxes(
            plan_file=self.plan_file,
            output_dir=self.artifacts_dir.parent,
            report_path=report_path,
            registry_path=self.registry_path,
            pre_run_ids=self.pre_run_ids,
            keep_alive=keep_alive,
            debug=debug,
        )

    def finalize(
        self,
        *,
        report_path: Optional[Path] = None,
        keep_alive: bool = False,
        debug: bool = False,
        **_: Any,
    ) -> Dict[str, object]:
        # teardown (copy + rewrite + rm) first so copy-backend artifacts exist
        # on the host, THEN snapshot_final captures what was produced.
        summary = self.teardown(
            report_path=report_path, keep_alive=keep_alive, debug=debug
        )
        # §3.2 graceful degradation: the sandbox subtree (incl. file_manifests)
        # only appears when a sandbox was actually used. A pure-research run
        # (no sandbox created → empty registry → no ids/copies) writes no
        # manifests, so traces/ stays sandbox-free.
        used_sandbox = bool(summary.get("sandbox_ids") or summary.get("copied"))
        if used_sandbox:
            try:
                diff = self._write_manifests_and_diff(snapshot_tree(self.artifacts_dir))
                summary["manifest_diff"] = {k: len(v) for k, v in diff.items()}
            except Exception as exc:  # noqa: BLE001
                logger.warning("file_manifest write failed (non-fatal): %s", exc)
        return summary


def make_backend(
    kind: str,
    *,
    artifacts_dir: Path,
    traces_dir: Path,
    **kwargs: Any,
) -> WorkspaceBackend:
    """Factory: ``kind`` ∈ {``none``, ``e2b``, ``docker``}."""
    kind = (kind or "none").strip().lower()
    if kind == "docker":
        return DockerBackend(artifacts_dir=artifacts_dir, traces_dir=traces_dir, **kwargs)
    if kind == "e2b":
        return E2BBackend(artifacts_dir=artifacts_dir, traces_dir=traces_dir)
    return NoSandboxBackend(artifacts_dir=artifacts_dir, traces_dir=traces_dir)
