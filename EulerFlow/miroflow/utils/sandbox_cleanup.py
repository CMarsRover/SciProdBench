# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Post-task sandbox cleanup.

Order is critical:
1. Collect sandbox_ids from ``logs/sandboxes/registry.json`` (the Docker side of
   truth — every live sandbox the MCP server created is listed there). Also
   merge in any ``sandbox_id=...`` strings found in ``plan.json`` notes as a
   belt-and-suspenders fallback for older runs.
2. ``docker cp`` ``/home/user/task_*`` from each sandbox to ``<output_dir>/artifacts/``.
3. Rewrite ``[artifact:/home/user/task_X/file]`` references in the report markdown
   to ``artifacts/task_X/file`` (images get ``![]()`` syntax, others get ``[]()``).
4. ``docker rm -f`` the sandbox containers.
5. Drop the corresponding entries from ``logs/sandboxes/registry.json``.

The registry is shared across runs in single-task mode, so any orphans from
prior crashed runs get reaped too — which is the intent.

If any step raises, the rest of the pipeline still runs — best-effort cleanup.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp"}
_SANDBOX_ID_RE = re.compile(r"sandbox_id=(\S+)")
_SBX_ID_LITERAL_RE = re.compile(r"\bsbx_[a-f0-9]{12}\b")
_ARTIFACT_BACKTICK_RE = re.compile(r"`\[artifact:([^\]]+)\]`")
_ARTIFACT_BARE_RE = re.compile(r"\[artifact:([^\]]+)\]")


def _extract_from_registry(registry_path: Path) -> list[str]:
    if not registry_path.exists():
        return []
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read registry %s: %s", registry_path, exc)
        return []
    if not isinstance(data, dict):
        return []
    return list(data.keys())


def _read_registry_handles(registry_path: Path) -> dict[str, dict]:
    """Return the full ``{sandbox_id: handle_dict}`` registry mapping.

    Handle dicts carry ``host_port`` / ``container_name`` used to print
    keep-alive inspection hints. Returns ``{}`` on any read error.
    """
    if not registry_path.exists():
        return {}
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read registry %s: %s", registry_path, exc)
        return {}
    return data if isinstance(data, dict) else {}


def _extract_from_plan(plan_file: Path) -> list[str]:
    if not plan_file.exists():
        return []
    try:
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read plan.json for cleanup: %s", exc)
        return []
    ids: list[str] = []
    for item in plan.get("items", []):
        notes = item.get("notes") or ""
        for match in _SANDBOX_ID_RE.finditer(notes):
            sid = match.group(1).strip(".,;")
            if sid:
                ids.append(sid)
    return ids


def _extract_sandbox_ids_from_files(*paths: Path) -> list[str]:
    """Scan trace/console logs for every ``sbx_*`` id mentioned during the task."""
    ordered: list[str] = []
    seen: set[str] = set()
    for path in paths:
        if path is None or not path.exists():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            logger.warning("Could not read %s for sandbox id scan: %s", path, exc)
            continue
        for sid in _SBX_ID_LITERAL_RE.findall(text):
            if sid not in seen:
                seen.add(sid)
                ordered.append(sid)
    return ordered


def _collect_sandbox_ids(
    registry_path: Path,
    plan_file: Path,
    pre_run_ids: set[str] | None = None,
    sid_source_files: list[Path] | None = None,
) -> list[str]:
    """Collect every sandbox belonging to this task.

    Merge and deduplicate sandbox IDs from these sources in priority order.

    1. All ``sbx_*`` literals in trace / console logs (primary; task-scoped).
    2. ``sandbox_id=...`` strings in ``plan.json`` notes.
    3. Registry entries created after *pre_run_ids* snapshot — **only when
       (1) and (2) found nothing** (legacy / log-less fallback).

    Step 3 is intentionally last so concurrent workers do not destroy sandboxes
    merely because they appear in a shared global registry delta.
    """
    from_logs = _extract_sandbox_ids_from_files(*(sid_source_files or []))
    from_plan = _extract_from_plan(plan_file)

    registry_ids: list[str] = []
    if not from_logs and not from_plan:
        registry_ids = _extract_from_registry(registry_path)
        if pre_run_ids is not None:
            registry_ids = [sid for sid in registry_ids if sid not in pre_run_ids]

    seen: set[str] = set()
    ordered: list[str] = []
    for sid in from_logs + from_plan + registry_ids:
        if sid not in seen:
            seen.add(sid)
            ordered.append(sid)
    return ordered


def sweep_orphan_registrations(
    registry_path: Path | None = None,
) -> list[str]:
    """Remove registry entries whose containers are confirmed dead.

    Safe to call concurrently: it only removes entries for containers that
    ``docker inspect`` reports as NOT running, so live sandboxes from any
    parallel run are never touched.

    Returns the list of swept sandbox_ids.
    """
    if registry_path is None:
        registry_path = Path("logs/sandboxes/registry.json")
    if not registry_path.exists():
        return []
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("sweep_orphan_registrations: cannot read registry: %s", exc)
        return []
    if not isinstance(data, dict):
        return []

    dead: list[str] = []
    for sid in list(data.keys()):
        if not _container_alive(sid):
            dead.append(sid)

    if dead:
        for sid in dead:
            data.pop(sid, None)
        try:
            registry_path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        except OSError as exc:
            logger.warning("sweep_orphan_registrations: write failed: %s", exc)
            return []
        logger.info("Swept %d orphan sandbox(es) from registry: %s", len(dead), dead)

    return dead


def _container_alive(container: str) -> bool:
    try:
        result = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Running}}", container],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        logger.warning("docker inspect failed for %s: %s", container, exc)
        return False
    return result.returncode == 0 and result.stdout.strip() == "true"


def _list_task_dirs(container: str) -> list[str]:
    """Return sandbox-side task dir names like ``task_0``, ``task_1``."""
    try:
        result = subprocess.run(
            ["docker", "exec", container, "sh", "-c",
             "ls -1 /home/user/ 2>/dev/null | grep '^task_' || true"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        logger.warning("docker exec ls failed for %s: %s", container, exc)
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _copy_artifacts(container: str, task_dirs: list[str], dest_root: Path) -> None:
    dest_root.mkdir(parents=True, exist_ok=True)
    for tdir in task_dirs:
        target = dest_root / tdir
        target.mkdir(parents=True, exist_ok=True)
        # Trailing /. copies dir contents (not the dir itself).
        src = f"{container}:/home/user/{tdir}/."
        try:
            subprocess.run(
                ["docker", "cp", src, str(target)],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
        except subprocess.CalledProcessError as exc:
            logger.warning(
                "docker cp %s -> %s failed: %s", src, target, exc.stderr.strip()
            )
        except subprocess.SubprocessError as exc:
            logger.warning("docker cp %s -> %s errored: %s", src, target, exc)


def _rewrite_artifact_path(sandbox_path: str) -> str | None:
    """Map ``/home/user/task_X/file`` to ``artifacts/task_X/file``.

    Returns None when the input doesn't match the expected layout.
    """
    p = PurePosixPath(sandbox_path.strip())
    try:
        parts = p.parts
        idx = parts.index("task_0") if "task_0" in parts else -1
        if idx == -1:
            for i, part in enumerate(parts):
                if part.startswith("task_") and part[5:].isdigit():
                    idx = i
                    break
        if idx == -1 or idx == len(parts) - 1:
            return None
        rel = "/".join(parts[idx:])
        return f"artifacts/{rel}"
    except (ValueError, IndexError):
        return None


def _make_replacement(sandbox_path: str) -> str:
    rel = _rewrite_artifact_path(sandbox_path)
    if rel is None:
        return f"`[artifact:{sandbox_path}]`"
    name = PurePosixPath(sandbox_path).name
    ext = PurePosixPath(name).suffix.lower()
    if ext in _IMAGE_EXTS:
        return f"![{name}]({rel})"
    return f"[{name}]({rel})"


def _rewrite_report(report_path: Path) -> int:
    if not report_path.exists():
        return 0
    text = report_path.read_text(encoding="utf-8")
    original = text

    def _sub(match: re.Match[str]) -> str:
        return _make_replacement(match.group(1))

    # Backtick-wrapped form first to avoid leaving stray ``backticks``.
    text = _ARTIFACT_BACKTICK_RE.sub(_sub, text)
    text = _ARTIFACT_BARE_RE.sub(_sub, text)

    if text == original:
        return 0
    report_path.write_text(text, encoding="utf-8")
    return text.count("artifacts/")


def _destroy_container(container: str) -> bool:
    try:
        subprocess.run(
            ["docker", "rm", "-f", container],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
        return True
    except subprocess.CalledProcessError as exc:
        logger.warning("docker rm -f %s failed: %s", container, exc.stderr.strip())
    except subprocess.SubprocessError as exc:
        logger.warning("docker rm -f %s errored: %s", container, exc)
    return False


def _prune_registry(registry_path: Path, sandbox_ids: list[str]) -> None:
    if not registry_path.exists():
        return
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Could not read %s: %s", registry_path, exc)
        return
    changed = False
    for sid in sandbox_ids:
        if sid in data:
            del data[sid]
            changed = True
    if changed:
        registry_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )


def _delete_ops_files(ops_dir: Path, sandbox_ids: list[str]) -> None:
    """Remove consumed ``<sid>.jsonl`` debug op files (best-effort).

    Called only on the destroy path; the replay notebooks have already been
    built by this point, so keeping the raw jsonl would only grow unbounded.
    """
    if not ops_dir.exists():
        return
    for sid in sandbox_ids:
        f = ops_dir / f"{sid}.jsonl"
        try:
            f.unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Could not delete ops file %s: %s", f, exc)


def cleanup_task_sandboxes(
    *,
    plan_file: Path,
    output_dir: Path,
    report_path: Path | None,
    registry_path: Path | None = None,
    pre_run_ids: set[str] | None = None,
    keep_alive: bool = False,
    debug: bool = False,
    artifact_workspace: Path | None = None,
    sid_source_files: list[Path] | None = None,
    sandbox_archive_dir: Path | str | None = None,
) -> dict[str, object]:
    """Run the post-task cleanup pipeline.

    *pre_run_ids* — snapshot of registry sandbox IDs taken **before** this
    task started.  When provided, registry-sourced IDs that already existed
    are skipped so concurrent runs don't clobber each other's sandboxes.
    If omitted (legacy / single-run mode), all registry IDs are cleaned.

    *debug* — when True, build a replayable ``.ipynb`` per sandbox from the
    recorded ops jsonl (``<registry_dir>/ops/<sid>.jsonl``) into
    ``<output_dir>/artifacts/``.

    *keep_alive* — when True, the artifact copy + report rewrite still run, but
    containers are **not** removed and the registry is **not** pruned, leaving
    the live ``/home/user`` + kernel for manual inspection. The kept sandboxes'
    ``host_port`` is returned under ``kept_alive`` so the caller can print
    inspection hints. Ops files are preserved.

    Returns a small summary dict so callers can log it.
    """
    if registry_path is None:
        registry_path = Path("logs/sandboxes/registry.json")
    ops_dir = registry_path.parent / "ops"

    sandbox_ids = _collect_sandbox_ids(
        registry_path,
        plan_file,
        pre_run_ids,
        sid_source_files=sid_source_files,
    )
    summary: dict[str, object] = {
        "sandbox_ids": sandbox_ids,
        "copied": [],
        "rewritten_refs": 0,
        "destroyed": [],
        "replays": [],
        "kept_alive": [],
    }
    if not sandbox_ids:
        return summary

    artifacts_root = output_dir / "artifacts"

    archive_root = Path(sandbox_archive_dir) if sandbox_archive_dir else None

    for sid in sandbox_ids:
        if not _container_alive(sid):
            logger.info("Sandbox %s no longer alive — trying infra archive.", sid)
            if artifact_workspace is not None and archive_root is not None:
                archive_sid_dir = archive_root / sid
                if archive_sid_dir.is_dir():
                    from miroflow.utils.batch_task_artifacts import (
                        TaskArtifactLayout,
                        merge_infra_archive_into_workspace,
                    )

                    layout = TaskArtifactLayout(
                        task_id="",
                        root=artifact_workspace.parent,
                        workspace=artifact_workspace,
                        coding=artifact_workspace / "coding",
                        data=artifact_workspace / "data",
                        results=artifact_workspace / "results",
                    )
                    merged = merge_infra_archive_into_workspace(
                        archive_sid_dir, layout
                    )
                    summary["copied"].extend(merged)
                    if merged:
                        layout.write_collection_manifest(
                            sandbox_ids=[sid],
                            copied=merged,
                            source="infra_archive",
                        )
            continue
        if artifact_workspace is not None:
            from miroflow.utils.batch_task_artifacts import (
                TaskArtifactLayout,
                collect_container_into_workspace,
            )

            layout = TaskArtifactLayout(
                task_id="",
                root=artifact_workspace.parent,
                workspace=artifact_workspace,
                coding=artifact_workspace / "coding",
                data=artifact_workspace / "data",
                results=artifact_workspace / "results",
            )
            ws_copied = collect_container_into_workspace(sid, layout)
            summary["copied"].extend(ws_copied)
            if ws_copied:
                layout.write_collection_manifest(
                    sandbox_ids=[sid],
                    copied=ws_copied,
                    source="live_container",
                )
        task_dirs = _list_task_dirs(sid)
        if task_dirs:
            _copy_artifacts(sid, task_dirs, artifacts_root)
            summary["copied"].extend(f"{sid}:{d}" for d in task_dirs)

    if report_path is not None:
        try:
            summary["rewritten_refs"] = _rewrite_report(report_path)
        except OSError as exc:
            logger.warning("Report rewrite failed: %s", exc)

    if debug:
        try:
            from miroflow.utils.sandbox_replay import build_replay_notebooks

            replays = build_replay_notebooks(ops_dir, sandbox_ids, artifacts_root)
            summary["replays"] = [str(p) for p in replays]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Replay notebook build failed: %s", exc)

    if keep_alive:
        # Leave containers + registry untouched for manual inspection. Surface
        # the live host ports so the caller can print connect hints.
        handles = _read_registry_handles(registry_path)
        for sid in sandbox_ids:
            h = handles.get(sid) or {}
            summary["kept_alive"].append(
                {
                    "sandbox_id": sid,
                    "host_port": h.get("host_port"),
                    "container_name": h.get("container_name", sid),
                }
            )
        return summary

    for sid in sandbox_ids:
        if _destroy_container(sid):
            summary["destroyed"].append(sid)

    _prune_registry(registry_path, sandbox_ids)
    _delete_ops_files(ops_dir, sandbox_ids)

    return summary
