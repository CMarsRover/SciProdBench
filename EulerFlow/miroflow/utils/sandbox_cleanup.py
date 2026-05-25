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


def _collect_sandbox_ids(
    registry_path: Path, plan_file: Path
) -> list[str]:
    """Registry is the source of truth; plan.json contributes any extras."""
    seen: set[str] = set()
    ordered: list[str] = []
    for sid in _extract_from_registry(registry_path) + _extract_from_plan(plan_file):
        if sid not in seen:
            seen.add(sid)
            ordered.append(sid)
    return ordered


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


def cleanup_task_sandboxes(
    *,
    plan_file: Path,
    output_dir: Path,
    report_path: Path | None,
    registry_path: Path | None = None,
) -> dict[str, object]:
    """Run the post-task cleanup pipeline.

    Returns a small summary dict so callers can log it.
    """
    if registry_path is None:
        registry_path = Path("logs/sandboxes/registry.json")

    sandbox_ids = _collect_sandbox_ids(registry_path, plan_file)
    summary: dict[str, object] = {
        "sandbox_ids": sandbox_ids,
        "copied": [],
        "rewritten_refs": 0,
        "destroyed": [],
    }
    if not sandbox_ids:
        return summary

    artifacts_root = output_dir / "artifacts"

    for sid in sandbox_ids:
        if not _container_alive(sid):
            logger.info("Sandbox %s no longer alive — skip copy.", sid)
            continue
        task_dirs = _list_task_dirs(sid)
        if task_dirs:
            _copy_artifacts(sid, task_dirs, artifacts_root)
            summary["copied"].extend(f"{sid}:{d}" for d in task_dirs)

    if report_path is not None:
        try:
            summary["rewritten_refs"] = _rewrite_report(report_path)
        except OSError as exc:
            logger.warning("Report rewrite failed: %s", exc)

    for sid in sandbox_ids:
        if _destroy_container(sid):
            summary["destroyed"].append(sid)

    _prune_registry(registry_path, sandbox_ids)

    return summary
