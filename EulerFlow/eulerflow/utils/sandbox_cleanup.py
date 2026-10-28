# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Collect task-owned sandbox artifacts and remove verified containers.

Container membership comes from the task registry. Docker identity and scope
labels must match before any copy or removal; plan notes grant no authority.
"""

from __future__ import annotations

import json
import hashlib
import logging
import re
import subprocess
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp"}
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




def _collect_sandbox_ids(
    registry_path: Path,
    plan_file: Path,
    pre_run_ids: set[str] | None = None,
) -> list[str]:
    """Only registry membership can authorize cleanup; plan text is untrusted."""
    registry_ids = _extract_from_registry(registry_path)
    return [sid for sid in registry_ids
            if isinstance(sid, str) and re.fullmatch(r'sbx_[a-f0-9]{12}', sid)
            and sid not in (pre_run_ids or set())]


def _verified_container(sandbox_id: str, handle: dict, registry_path: Path) -> str | None:
    if not isinstance(handle, dict) or handle.get('container_name') != sandbox_id:
        return None
    short_id = handle.get('container_id')
    if not isinstance(short_id, str) or not re.fullmatch(r'[a-f0-9]{12,64}', short_id):
        return None
    scope = hashlib.sha256(str(registry_path.parent.resolve()).encode('utf-8')).hexdigest()
    try:
        result = subprocess.run(['docker', 'inspect', short_id], capture_output=True, text=True, timeout=10)
        if result.returncode != 0:
            return None
        info = json.loads(result.stdout)
        if not isinstance(info, list) or len(info) != 1 or not isinstance(info[0], dict):
            return None
        container = info[0]
        full_id = container.get('Id', '')
        labels = container.get('Config', {}).get('Labels', {}) or {}
        if (not isinstance(full_id, str) or not re.fullmatch(r'[a-f0-9]{64}', full_id)
                or not full_id.startswith(short_id)
                or container.get('Name', '').lstrip('/') != sandbox_id
                or labels.get('eulerflow.sandbox') != '1'
                or labels.get('eulerflow.sandbox_id') != sandbox_id
                or labels.get('eulerflow.registry_scope') != scope):
            return None
        return full_id
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        return None


def sweep_orphan_registrations(
    registry_path: Path | None = None,
) -> list[str]:
    """Remove registry entries whose containers are confirmed dead.

    Verify task registry ownership and immutable container identity before
    querying state. Only an explicit stopped state removes an entry; missing,
    unreachable or foreign containers remain registered.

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
    for sid, handle in data.items():
        if not isinstance(sid, str) or not re.fullmatch(r'sbx_[a-f0-9]{12}', sid):
            continue
        identity = _verified_container(sid, handle, registry_path)
        if identity is None:
            continue
        try:
            state = subprocess.run(
                ['docker', 'inspect', '-f', '{{.State.Running}}', identity],
                capture_output=True, text=True, timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if state.returncode == 0 and state.stdout.strip() == 'false':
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
            [
                "docker",
                "exec",
                container,
                "sh",
                "-c",
                "ls -1 /home/user/ 2>/dev/null | grep '^task_' || true",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        logger.warning("docker exec ls failed for %s: %s", container, exc)
        return []
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if re.fullmatch(r'task_[A-Za-z0-9][A-Za-z0-9_-]{0,79}', line.strip())]


def _copy_artifacts(container: str, task_dirs: list[str], dest_root: Path) -> None:
    dest_root.mkdir(parents=True, exist_ok=True)
    for tdir in task_dirs:
        if not isinstance(tdir, str) or not re.fullmatch(r'task_[A-Za-z0-9][A-Za-z0-9_-]{0,79}', tdir):
            continue
        target = dest_root / tdir
        if not target.resolve().is_relative_to(dest_root.resolve()) or target.is_symlink():
            continue
        target.mkdir(parents=True, exist_ok=True)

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

    handles = _read_registry_handles(registry_path)
    candidates = _collect_sandbox_ids(registry_path, plan_file, pre_run_ids)
    verified = {sid: identity for sid in candidates
                if (identity := _verified_container(sid, handles.get(sid), registry_path))}
    sandbox_ids = list(verified)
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

    for sid in sandbox_ids:
        identity = verified[sid]
        if not _container_alive(identity):
            logger.info("Sandbox %s no longer alive — skip copy.", sid)
            continue
        task_dirs = _list_task_dirs(identity)
        if task_dirs:
            _copy_artifacts(identity, task_dirs, artifacts_root)
            summary["copied"].extend(f"{sid}:{d}" for d in task_dirs)

    if report_path is not None:
        try:
            summary["rewritten_refs"] = _rewrite_report(report_path)
        except OSError as exc:
            logger.warning("Report rewrite failed: %s", exc)

    if debug:
        try:
            from eulerflow.utils.sandbox_replay import build_replay_notebooks

            replays = build_replay_notebooks(ops_dir, sandbox_ids, artifacts_root)
            summary["replays"] = [str(p) for p in replays]
        except Exception as exc:
            logger.warning("Replay notebook build failed: %s", exc)

    if keep_alive:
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
        if _destroy_container(verified[sid]):
            summary["destroyed"].append(sid)

    _prune_registry(registry_path, summary["destroyed"])
    _delete_ops_files(ops_dir, summary["destroyed"])

    return summary
