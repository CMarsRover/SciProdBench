# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""``SANDBOX_FS_BACKEND`` resolution — platform-adaptive bind vs copy (D2, §5.1).

The bind-mount zero-copy win only holds on **native Linux** (same kernel, same
inode). On Docker Desktop (Windows/Mac) the container runs in a hidden Linux VM,
so a bind-mounted host path becomes per-op gRPC-FUSE/virtiofs RPC across the VM
boundary plus uid drift — slower than a single ``docker cp`` tar at teardown for
the hundreds of small files a bio/data task produces. So ``auto`` picks:

    Docker Desktop (Server OS contains "Docker Desktop")  -> copy   (Win + Mac)
    native Linux dockerd (platform.system() == "Linux")   -> bind
    fallback (daemon unreachable / unknown)               -> copy

Explicit ``bind`` / ``copy`` override ``auto``.
"""

from __future__ import annotations

import logging
import os
import platform
import subprocess
from typing import Callable, Optional

logger = logging.getLogger(__name__)

VALID_BACKENDS = ("auto", "bind", "copy")


def _docker_server_os(timeout: float = 10.0) -> Optional[str]:
    """Return ``docker info``'s Server ``OperatingSystem`` string, or ``None``
    when the daemon is unreachable / docker is absent."""
    try:
        result = subprocess.run(
            ["docker", "info", "--format", "{{.OperatingSystem}}"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (subprocess.SubprocessError, FileNotFoundError) as exc:
        logger.warning("docker info failed during FS backend probe: %s", exc)
        return None
    if result.returncode != 0:
        logger.warning(
            "docker info returned %s during FS backend probe: %s",
            result.returncode,
            (result.stderr or "").strip(),
        )
        return None
    return result.stdout.strip()


def resolve_fs_backend(
    requested: Optional[str] = None,
    *,
    server_os_probe: Callable[[], Optional[str]] = _docker_server_os,
    system: Optional[str] = None,
) -> str:
    """Resolve the effective FS backend (``"bind"`` or ``"copy"``).

    ``requested`` defaults to ``$SANDBOX_FS_BACKEND`` (then ``auto``). Explicit
    ``bind``/``copy`` are returned verbatim. ``auto`` consults the daemon's
    Server OS and the host platform per the table above.

    ``server_os_probe`` / ``system`` are injectable for tests (no real docker).
    """
    if requested is None:
        requested = os.environ.get("SANDBOX_FS_BACKEND", "auto")
    requested = (requested or "auto").strip().lower()
    if requested not in VALID_BACKENDS:
        logger.warning(
            "Unknown SANDBOX_FS_BACKEND=%r; falling back to 'auto'.", requested
        )
        requested = "auto"

    if requested in ("bind", "copy"):
        return requested

    # auto
    server_os = server_os_probe()
    if server_os and "docker desktop" in server_os.lower():
        return "copy"  # Win + Mac: VM boundary makes bind a tax, not a win
    if (system or platform.system()) == "Linux":
        return "bind"  # native dockerd: real zero-copy
    return "copy"  # daemon unreachable / unknown host → safe default
