# SPDX-FileCopyrightText: 2026 SciProdBench
#
# SPDX-License-Identifier: Apache-2.0

"""Prepare the local task container for a web task that runs the review harness.

The review harness works in one task container under ``/app``. During evaluation
Harbor provides it, with the task's data in ``/app/data``. For the web app,
``web_app/run_review_web.sh`` starts a long-lived local container instead and
sets ``EULERFLOW_WEB_SANDBOX_PREP=1``; this module then does, before each task,
what Harbor does for a trial:

  1. empty ``/app`` (a fresh workspace per task) and recreate its directories;
  2. put the file uploaded with the task into ``/app/data`` — a ``.zip`` is
     unpacked there, so one upload can carry a whole data set;
  3. tell the agent which input files exist.

Nothing happens when the flag is unset or the task's config does not use the
Harbor sandbox tool.
"""

from __future__ import annotations

import logging
import os
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

logger = logging.getLogger(__name__)

# The web launcher shares one container. Serialize snapshots with resets so a
# historical task can only read its own archived output.
_lock = threading.Lock()
_owner: Path | None = None


def _autosave(directory: Path) -> None:
    # A closed panel or disconnected browser must not stop archiving.
    while True:
        time.sleep(15)
        try:
            if not snapshot(directory):
                return
        except (OSError, subprocess.SubprocessError, zipfile.BadZipFile):
            (directory / "sandbox.failed").touch()
            logger.warning("Sandbox snapshot failed for %s", directory, exc_info=True)


def prepare_run(directory: Path, description: str, upload: str | None) -> str:
    global _owner
    with _lock:
        if _owner is not None:
            raise RuntimeError("计算沙箱正在使用中，请等待上一任务结束。")
        prompt = prepare(description, upload)
        _owner = directory
        (directory / "snapshot.live").touch()
        threading.Thread(target=_autosave, args=(directory,), daemon=True).start()
        return prompt


def snapshot(directory: Path, *, finish: bool = False) -> bool:
    global _owner
    with _lock:
        if _owner != directory:
            return False
        target = directory / "sandbox.zip"
        pending = directory / "sandbox.zip.tmp"
        try:
            command = [
                "docker", "exec", "-i", "--user", os.getenv("HARBOR_SANDBOX_USER", "user"),
                os.environ["HARBOR_SANDBOX_CONTAINER"], "python", "-I", "-",
            ]
            with pending.open("wb") as out:
                subprocess.run(command, input=Path(__file__).with_name("snapshot_outputs.py").read_bytes(),
                               stdout=out, stderr=subprocess.PIPE, timeout=15, check=True)
            if not zipfile.is_zipfile(pending):
                raise zipfile.BadZipFile("Invalid sandbox snapshot")
            pending.replace(target)
            (directory / "sandbox.failed").unlink(missing_ok=True)
            return True
        finally:
            if finish:
                _owner = None
                (directory / "snapshot.live").unlink(missing_ok=True)
            pending.unlink(missing_ok=True)


def finish_run(directory: Path) -> None:
    try:
        snapshot(directory, finish=True)
    except Exception:
        logger.exception("Failed to archive sandbox outputs")
        try:
            (directory / "sandbox.failed").touch()
        except OSError:
            logger.warning("Cannot write archive failure marker")

DATA_DIR = "/app/data"
_DIRS = "/app/data /app/results /app/coding /app/logs"


def enabled(cfg) -> bool:
    """True when this task runs on the web app's local task container."""
    if os.environ.get("EULERFLOW_WEB_SANDBOX_PREP", "").lower() not in ("1", "true", "yes"):
        return False
    if not os.environ.get("HARBOR_SANDBOX_CONTAINER"):
        return False
    return "tool-code-sandbox-harbor" in str(cfg)


def _docker(*args: str, timeout: int = 120) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if done.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:2])} failed: {done.stderr.strip()[:300]}")
    return done.stdout


def prepare(task_description: str, upload_path: str | None) -> str:
    """Reset the container, load the uploaded data, return the task text for the agent."""
    container = os.environ["HARBOR_SANDBOX_CONTAINER"]
    user = os.environ.get("HARBOR_SANDBOX_USER", "root")
    _docker(
        "exec", "--user", "root", container, "sh", "-c",
        f"rm -rf /app/* /app/.[!.]* 2>/dev/null; mkdir -p {_DIRS}",
    )
    if upload_path:
        src = Path(upload_path)
        if src.suffix.lower() == ".zip":
            with tempfile.TemporaryDirectory() as tmp:
                with zipfile.ZipFile(src) as archive:
                    archive.extractall(tmp)
                for junk in list(Path(tmp).rglob("__MACOSX")) + list(Path(tmp).rglob(".DS_Store")):
                    if junk.is_dir():
                        subprocess.run(["rm", "-rf", str(junk)], check=False)
                    else:
                        junk.unlink(missing_ok=True)
                # A zip of one folder: use the folder's content, not the folder.
                entries = list(Path(tmp).iterdir())
                root = entries[0] if len(entries) == 1 and entries[0].is_dir() else Path(tmp)
                _docker("cp", f"{root}/.", f"{container}:{DATA_DIR}/")
        else:
            _docker("cp", str(src), f"{container}:{DATA_DIR}/{src.name}")
    _docker("exec", "--user", "root", container, "chown", "-R", user, "/app")
    listing = _docker(
        "exec", container, "sh", "-c",
        f"cd {DATA_DIR} && find . -type f | sed 's|^\\./||' | sort | head -200",
    ).splitlines()
    listing = [name for name in listing if name.strip()]
    logger.info("web sandbox %s prepared: %d input file(s)", container, len(listing))
    if not listing:
        return task_description
    files = "\n".join(f"- `{DATA_DIR}/{name}`" for name in listing)
    return (
        f"{task_description}\n\n## 输入文件\n\n"
        f"以下文件已放在任务容器中，只读，不得修改：\n\n{files}\n\n"
        "代码写到 `/app/coding/`，结果写到 `/app/results/`。"
    )
