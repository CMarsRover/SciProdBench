# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Local Docker sandbox MCP server.

Drop-in alternative to ``code_sandbox.py`` (E2B backend). Implements the same
six tools with identical return-string contracts, so compute-worker prompts,
agent yaml, and middlewares are backend-agnostic.

Backend choice is made by which ``config/tool/tool-code-sandbox*.yaml`` the
agent yaml mounts; both backends are never loaded at the same time within a
single agent run.

Architecture
------------
* Each sandbox is a Docker container running ``jupyter kernel_gateway``.
* ``create_sandbox`` boots a container, allocates a host port via ``-p 0:8888``,
  creates one long-lived python3 kernel via the gateway HTTP API, registers
  the handle, and returns ``sandbox_id``.
* ``run_python_code`` connects a WebSocket to the kernel and submits an
  ``execute_request``; outputs (stream / execute_result / display_data /
  error) are collected until the ``status=idle`` reply arrives, then formatted
  to look like the E2B ``CommandResult(...)`` string the rest of the system
  already parses.
* Variable state survives across ``run_python_code`` calls because the kernel
  is long-lived — matching the E2B behaviour.
* ``run_command`` shells into the container via ``docker exec``.
* File IO uses ``put_archive`` / ``get_archive`` (tar streams) to avoid
  spawning a host ``docker cp`` subprocess.
* A background reaper task removes containers whose ``expires_at`` lapsed.
* On startup, containers labelled ``miroflow.sandbox=1`` that are not in the
  on-disk registry are re-adopted instead of being torn down.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import logging
import os
import shlex
import sys
import tarfile
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import docker
import httpx
import websockets
from docker.errors import APIError, ImageNotFound, NotFound
from docker.models.containers import Container
from fastmcp import FastMCP

# ─────────────────────────────────────────────
# Configuration (env-driven, mirrors code_sandbox.py style)
# ─────────────────────────────────────────────
SANDBOX_IMAGE = os.environ.get("SANDBOX_IMAGE", "miroflow-sandbox:latest")
SANDBOX_MEM_LIMIT = os.environ.get("SANDBOX_MEM_LIMIT", "2g")
SANDBOX_CPU_COUNT = float(os.environ.get("SANDBOX_CPU_COUNT", "2"))
SANDBOX_PIDS_LIMIT = int(os.environ.get("SANDBOX_PIDS_LIMIT", "512"))
SANDBOX_NETWORK = os.environ.get("SANDBOX_NETWORK", "bridge")
SANDBOX_REGISTRY_DIR = Path(
    os.environ.get("SANDBOX_REGISTRY_DIR", "./logs/sandboxes")
).resolve()
LOGS_DIR = os.environ.get("LOGS_DIR", "./logs")
DEFAULT_TIMEOUT = int(os.environ.get("DEFAULT_TIMEOUT", "600"))
SANDBOX_BOOT_TIMEOUT = int(os.environ.get("SANDBOX_BOOT_TIMEOUT", "30"))
REAPER_INTERVAL = int(os.environ.get("SANDBOX_REAPER_INTERVAL", "30"))

# Debug mode: when on, every run_python_code / run_command is recorded to a
# per-sandbox jsonl under <registry_dir>/ops/ so the post-task cleanup pipeline
# can build a replayable .ipynb. Default off → zero overhead on normal/eval runs.
SANDBOX_DEBUG = os.environ.get("SANDBOX_DEBUG", "").lower() in {"1", "true", "yes"}
SANDBOX_OPS_DIR = SANDBOX_REGISTRY_DIR / "ops"

# Where _archive_sandbox_artifacts writes its fallback archives.  Callers
# (run_eval_batch, run_single_task) set SANDBOX_ARCHIVE_DIR so archives land
# inside their batch/run output tree instead of the global registry dir.
_archive_env = os.environ.get("SANDBOX_ARCHIVE_DIR", "")
SANDBOX_ARCHIVE_DIR: Path = (
    Path(_archive_env).resolve() if _archive_env
    else SANDBOX_REGISTRY_DIR / "artifacts"
)

# Where download_file_from_sandbox_to_local writes Agent-downloaded files.
# Callers set SANDBOX_TMPFILES_DIR so downloads land inside their batch/run
# output tree instead of the global logs/tmpfiles/.
_tmpfiles_env = os.environ.get("SANDBOX_TMPFILES_DIR", "")
SANDBOX_TMPFILES_DIR: str = (
    str(Path(_tmpfiles_env).resolve()) if _tmpfiles_env
    else os.path.join(LOGS_DIR, "tmpfiles") if LOGS_DIR
    else ""
)

MAX_RESULT_LEN = 20_000
MAX_ERROR_LEN = 4_000

LABEL_KEY = "miroflow.sandbox"
TASK_LABEL_KEY = "miroflow.task_id"
BATCH_LABEL_KEY = "miroflow.batch_id"
LABEL_VALUE = "1"

INVALID_SANDBOX_IDS = {
    "default", "sandbox1", "sandbox", "some_id", "new_sandbox", "python",
    "create_sandbox", "sandbox123", "temp", "sandbox-0", "sandbox-1",
    "sandbox_0", "sandbox_1", "new", "0", "auto", "default_sandbox", "none",
    "sandbox_12345", "dummy", "sandbox_01",
}

logger = logging.getLogger("miroflow.sandbox.docker")
mcp = FastMCP("tool-code-sandbox")


# ─────────────────────────────────────────────
# Handle + registry
# ─────────────────────────────────────────────
@dataclass
class SandboxHandle:
    sandbox_id: str
    container_name: str
    container_id: str
    host_port: int
    kernel_id: str
    timeout: int
    created_at: float
    expires_at: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class _Globals:
    docker_client: docker.DockerClient | None = None
    registry: dict[str, SandboxHandle] = field(default_factory=dict)
    reaper_task: asyncio.Task | None = None
    init_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    initialized: bool = False
    boot_time: float = field(default_factory=time.time)


_G = _Globals()


def _registry_path() -> Path:
    return SANDBOX_REGISTRY_DIR / "registry.json"


def _persist_registry_sync() -> None:
    SANDBOX_REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    payload = {sid: h.to_dict() for sid, h in _G.registry.items()}
    tmp = SANDBOX_REGISTRY_DIR / (
        f".registry.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp"
    )
    try:
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(_registry_path())
    finally:
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()


async def _persist_registry() -> None:
    await asyncio.to_thread(_persist_registry_sync)


def _load_registry_sync() -> dict[str, SandboxHandle]:
    path = _registry_path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text())
    except Exception as exc:
        logger.warning("Failed to load sandbox registry: %s", exc)
        return {}
    return {sid: SandboxHandle(**data) for sid, data in raw.items()}


def _docker() -> docker.DockerClient:
    if _G.docker_client is None:
        if not os.environ.get("DOCKER_HOST"):
            desktop_sock = Path.home() / ".docker" / "run" / "docker.sock"
            if desktop_sock.exists():
                os.environ["DOCKER_HOST"] = f"unix://{desktop_sock}"
        _G.docker_client = docker.from_env()
    return _G.docker_client


def _container_host_port(container: Container) -> int | None:
    container.reload()
    ports = container.attrs.get("NetworkSettings", {}).get("Ports", {}) or {}
    binding = ports.get("8888/tcp")
    if not binding:
        return None
    try:
        return int(binding[0]["HostPort"])
    except (KeyError, IndexError, TypeError, ValueError):
        return None


async def _wait_gateway_ready(host_port: int, timeout_s: int) -> None:
    """Probe the gateway root API endpoint (not /api/kernels, which is gated by
    ``list_kernels`` and returns 403 by default in kernel_gateway 2.5+).
    """
    deadline = time.time() + timeout_s
    url = f"http://localhost:{host_port}/api"
    last_err: Exception | None = None
    async with httpx.AsyncClient(timeout=2.0) as client:
        while time.time() < deadline:
            try:
                resp = await client.get(url)
                # 200 = healthy. 404 also means the HTTP server is up (some
                # configurations don't expose /api). Anything < 500 is enough
                # signal that the gateway has accepted connections.
                if resp.status_code < 500:
                    return
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            await asyncio.sleep(0.5)
    raise RuntimeError(
        f"Kernel gateway on port {host_port} did not become ready within "
        f"{timeout_s}s. Last error: {last_err}"
    )


async def _create_kernel(host_port: int) -> str:
    url = f"http://localhost:{host_port}/api/kernels"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(url, json={"name": "python3"})
        resp.raise_for_status()
        return resp.json()["id"]


async def _adopt_orphan_containers() -> None:
    """Scan host for labelled containers and merge them into the registry.

    A container is "orphan" if it carries the miroflow.sandbox label but was
    not found in the on-disk registry — e.g. MCP server crashed before the
    persist happened, or the registry file was deleted. We attempt to recover
    its kernel by listing the gateway's kernels and reusing the first one
    (each sandbox is single-kernel by design).
    """
    try:
        containers: list[Container] = await asyncio.to_thread(
            _docker().containers.list,
            all=True,
            filters={"label": f"{LABEL_KEY}={LABEL_VALUE}"},
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not list docker containers: %s", exc)
        return

    on_disk = _load_registry_sync()
    now = time.time()

    owner_task = os.environ.get("EULER_TASK_ID", "").strip()

    for container in containers:
        sandbox_id = container.labels.get("miroflow.sandbox_id") or container.name
        if owner_task:
            label_task = (container.labels.get(TASK_LABEL_KEY) or "").strip()
            if label_task != owner_task:
                logger.debug(
                    "Skipping adopt of %s (task_id=%r, owner=%r)",
                    sandbox_id,
                    label_task or None,
                    owner_task,
                )
                continue
        if container.status != "running":
            try:
                await asyncio.to_thread(container.remove, force=True)
                logger.info("Removed dead sandbox container %s", sandbox_id)
            except Exception:  # noqa: BLE001
                pass
            continue

        host_port = _container_host_port(container)
        if host_port is None:
            logger.warning(
                "Sandbox %s has no host port binding, removing", sandbox_id
            )
            with contextlib.suppress(Exception):
                await asyncio.to_thread(container.remove, force=True)
            continue

        try:
            await _wait_gateway_ready(host_port, timeout_s=5)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Sandbox %s gateway not ready, removing: %s", sandbox_id, exc
            )
            with contextlib.suppress(Exception):
                await asyncio.to_thread(container.remove, force=True)
            continue

        prior = on_disk.get(sandbox_id)
        kernel_id: str | None = prior.kernel_id if prior else None
        if kernel_id:
            # Validate that the kernel still exists
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.get(
                        f"http://localhost:{host_port}/api/kernels/{kernel_id}"
                    )
                if resp.status_code >= 400:
                    kernel_id = None
            except Exception:  # noqa: BLE001
                kernel_id = None

        if kernel_id is None:
            try:
                kernel_id = await _create_kernel(host_port)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Failed to create kernel for adopted sandbox %s: %s",
                    sandbox_id, exc,
                )
                continue

        handle = SandboxHandle(
            sandbox_id=sandbox_id,
            container_name=container.name,
            container_id=container.id[:12],
            host_port=host_port,
            kernel_id=kernel_id,
            timeout=prior.timeout if prior else DEFAULT_TIMEOUT,
            created_at=prior.created_at if prior else now,
            expires_at=prior.expires_at if prior else now + DEFAULT_TIMEOUT,
        )
        _G.registry[sandbox_id] = handle
        logger.info("Adopted sandbox %s (container %s)", sandbox_id, container.id[:12])

    await _persist_registry()


async def _reaper_loop() -> None:
    while True:
        try:
            await asyncio.sleep(REAPER_INTERVAL)
            now = time.time()
            expired = [
                sid for sid, h in list(_G.registry.items()) if h.expires_at < now
            ]
            for sid in expired:
                await _destroy_sandbox(sid, reason="ttl_expired")
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Reaper loop error: %s", exc)


async def _archive_sandbox_artifacts(
    sandbox_id: str, container: Container,
    *, created_at: float = 0.0,
) -> Path | None:
    """Best-effort copy of user-generated files from the container before removal.

    This is the infrastructure safety-net: when the reaper TTL fires or any
    code path calls ``_destroy_sandbox``, artifacts are archived to the host
    *before* ``container.remove`` destroys the filesystem. The task-level
    cleanup pipeline (``sandbox_cleanup.cleanup_task_sandboxes``) is the
    primary collection path; this function acts as a fallback for cases where
    the cleanup pipeline never ran (worker crash, SIGKILL, reaper timeout).

    Skips archiving for containers created before this MCP server booted
    (orphans from prior batches) to avoid cross-batch contamination.

    Archives to ``SANDBOX_ARCHIVE_DIR / sandbox_id /``.
    Returns the archive directory on success, ``None`` on failure or if
    there was nothing to archive.
    """
    if created_at and created_at < _G.boot_time:
        logger.info(
            "Skipping archive for pre-boot sandbox %s (created %.0fs before boot)",
            sandbox_id, _G.boot_time - created_at,
        )
        return None

    archive_dir = SANDBOX_ARCHIVE_DIR / sandbox_id
    try:
        # List non-dotfile entries under /home/user/ (task_0/, task_1/, data files, etc.)
        result = await asyncio.to_thread(
            container.exec_run,
            cmd=[
                "find", "/home/user/", "-maxdepth", "1",
                "-mindepth", "1", "-not", "-name", ".*",
                "-printf", "%f\n",
            ],
            demux=True,
            user="user",
        )
        stdout_b = result.output[0] if result.output else b""
        entries = [
            e.strip()
            for e in (stdout_b or b"").decode("utf-8", errors="replace").splitlines()
            if e.strip()
        ]
        if not entries:
            return None

        archive_dir.mkdir(parents=True, exist_ok=True)
        for entry in entries:
            src_path = f"/home/user/{entry}"
            try:
                stream, _ = await asyncio.to_thread(
                    container.get_archive, src_path
                )
                tar_bytes = b"".join(stream)
                buf = io.BytesIO(tar_bytes)
                with tarfile.open(fileobj=buf, mode="r") as tar:
                    tar.extractall(path=str(archive_dir), filter="data")
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "archive artifact %s from %s failed: %s",
                    entry, sandbox_id, exc,
                )
        logger.info(
            "Archived %d item(s) from sandbox %s to %s",
            len(entries), sandbox_id, archive_dir,
        )
        return archive_dir
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Failed to archive artifacts from sandbox %s: %s", sandbox_id, exc,
        )
        return None


async def _destroy_sandbox(sandbox_id: str, reason: str) -> None:
    handle = _G.registry.pop(sandbox_id, None)
    if handle is None:
        return
    logger.info("Reaping sandbox %s (%s)", sandbox_id, reason)
    try:
        container = await asyncio.to_thread(
            _docker().containers.get, handle.container_name
        )
        await _archive_sandbox_artifacts(
            sandbox_id, container, created_at=handle.created_at,
        )
        await asyncio.to_thread(container.remove, force=True)
    except NotFound:
        pass
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to remove container %s: %s", handle.container_name, exc)
    await _persist_registry()


async def _ensure_initialized() -> None:
    if _G.initialized:
        return
    async with _G.init_lock:
        if _G.initialized:
            return
        SANDBOX_REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
        try:
            await _adopt_orphan_containers()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Orphan adoption skipped: %s", exc)
        _G.reaper_task = asyncio.create_task(_reaper_loop())
        _G.initialized = True


# ─────────────────────────────────────────────
# Result formatting (parity with E2B `CommandResult(...)` string)
# ─────────────────────────────────────────────
def _truncate_result(result: str) -> str:
    if len(result) > MAX_RESULT_LEN:
        result = result[:MAX_RESULT_LEN] + " [Result truncated due to length limit]"
    return result


def _format_command_result(
    stdout: str, stderr: str, exit_code: int, error: str | None = None
) -> str:
    return (
        "CommandResult("
        f"stderr={stderr!r}, "
        f"stdout={stdout!r}, "
        f"exit_code={exit_code}, "
        f"error={error!r}"
        ")"
    )


def _validate_sandbox_id(sandbox_id: str) -> str | None:
    if sandbox_id in INVALID_SANDBOX_IDS:
        return (
            f"[ERROR]: '{sandbox_id}' is not a valid sandbox_id. "
            "Please create a real sandbox first using the create_sandbox tool."
        )
    if sandbox_id not in _G.registry:
        return (
            f"[ERROR]: Failed to connect to sandbox {sandbox_id}. "
            "Make sure the sandbox is created and the sandbox_id is correct."
        )
    return None


def _touch_handle(handle: SandboxHandle) -> None:
    handle.expires_at = time.time() + handle.timeout


def _sandbox_container_labels(sandbox_id: str) -> dict[str, str]:
    labels: dict[str, str] = {
        LABEL_KEY: LABEL_VALUE,
        "miroflow.sandbox_id": sandbox_id,
    }
    task_id = os.environ.get("EULER_TASK_ID", "").strip()
    if task_id:
        labels[TASK_LABEL_KEY] = task_id
    batch_id = os.environ.get("EULER_BATCH_ID", "").strip()
    if batch_id:
        labels[BATCH_LABEL_KEY] = batch_id
    return labels


# ─────────────────────────────────────────────
# Debug op recording (side-channel; gated by SANDBOX_DEBUG)
# ─────────────────────────────────────────────
# Per-sandbox monotonically increasing cell number, used as the notebook
# execution_count when the replay .ipynb is built at cleanup time.
_exec_counts: dict[str, int] = {}


def _record_op(
    sandbox_id: str,
    kind: str,
    source: str,
    outputs: list[dict[str, Any]],
    exit_code: int,
) -> None:
    """Record one sandbox op to up to three sinks, best-effort (never raises):

    1. ``traces/sandbox_exec.jsonl`` — normalised, bounded exec log (§6.2), when
       ``EULER_SANDBOX_EXEC_JSONL`` is set (RunLayout single_task). Always on for
       such runs, not gated by ``SANDBOX_DEBUG``.
    2. ``workspace/console/console.md`` — human-readable projection (§3.1),
       appended live for ``tail -f``, when ``EULER_CONSOLE_MD`` is set.
    3. ``<registry>/ops/<sid>.jsonl`` — legacy replay source, only when
       ``SANDBOX_DEBUG`` is set (drives the .ipynb replay at cleanup).

    Records are written append-and-close so the files flush per op.
    """
    exec_jsonl = os.environ.get("EULER_SANDBOX_EXEC_JSONL")
    console_md = os.environ.get("EULER_CONSOLE_MD")
    if not (exec_jsonl or console_md or SANDBOX_DEBUG):
        return  # zero overhead on plain flat / non-debug runs
    try:
        # §6.2: bound the persisted outputs (byte cap + base64 image/png dedup)
        # so the logs can't grow unbounded from giant figures / runaway prints.
        from miroflow.workspace.stream_guard import bound_outputs

        _exec_counts[sandbox_id] = _exec_counts.get(sandbox_id, 0) + 1
        record = {
            "execution_count": _exec_counts[sandbox_id],
            "sandbox_id": sandbox_id,
            "kind": kind,  # "python" | "command"
            "source": source,
            "outputs": bound_outputs(outputs),
            "exit_code": exit_code,
            "ts": datetime.now(timezone.utc).isoformat(),
        }

        # 1 + 2: normalised exec log + live human-readable console (RunLayout).
        if exec_jsonl or console_md:
            from miroflow.workspace.console import (
                append_console_md,
                append_sandbox_exec,
            )

            if exec_jsonl:
                append_sandbox_exec(exec_jsonl, record)
            if console_md:
                append_console_md(console_md, record)

        # 3: legacy replay source (gated).
        if SANDBOX_DEBUG:
            SANDBOX_OPS_DIR.mkdir(parents=True, exist_ok=True)
            path = SANDBOX_OPS_DIR / f"{sandbox_id}.jsonl"
            with path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to record sandbox op for %s: %s", sandbox_id, exc)


# ─────────────────────────────────────────────
# Kernel execution over WebSocket
# ─────────────────────────────────────────────
def _build_execute_message(code: str, session_id: str) -> dict[str, Any]:
    msg_id = uuid.uuid4().hex
    return {
        "header": {
            "msg_id": msg_id,
            "msg_type": "execute_request",
            "session": session_id,
            "username": "user",
            "version": "5.3",
            "date": datetime.now(timezone.utc).isoformat(),
        },
        "parent_header": {},
        "metadata": {},
        "content": {
            "code": code,
            "silent": False,
            "store_history": True,
            "user_expressions": {},
            "allow_stdin": False,
            "stop_on_error": True,
        },
        "buffers": [],
        "channel": "shell",
    }


async def _execute_in_kernel(
    handle: SandboxHandle, code: str, exec_timeout: int
) -> tuple[str, str, int, str | None, list[dict[str, Any]]]:
    """Run ``code`` in the sandbox's persistent kernel.

    Returns ``(stdout, stderr, exit_code, error, raw_outputs)``. The first four
    mirror the E2B contract (``exit_code`` is 0 on success, 1 on Python
    exception inside the kernel). ``raw_outputs`` is a debug side-channel: an
    ordered list of jupyter-style output dicts (stream / execute_result /
    display_data with full data bundle incl. image/png / error) used only to
    build the replay .ipynb — it does not affect the returned CommandResult.

    Wire format: jupyter_server 2.x WebSocket. We do NOT request the v1 binary
    subprotocol; without explicit subprotocol selection, the server speaks the
    legacy JSON protocol which is what we send.
    """
    ws_url = (
        f"ws://localhost:{handle.host_port}/api/kernels/"
        f"{handle.kernel_id}/channels"
    )
    session_id = uuid.uuid4().hex
    request = _build_execute_message(code, session_id)
    request_msg_id = request["header"]["msg_id"]
    debug = os.environ.get("SANDBOX_DEBUG_KERNEL", "").lower() in {"1", "true", "yes"}

    stdout_parts: list[str] = []
    stderr_parts: list[str] = []
    result_parts: list[str] = []
    raw_outputs: list[dict[str, Any]] = []
    error_payload: str | None = None
    exit_code = 0
    saw_reply = False
    msg_count = 0

    # §6.1 kernel accumulation cap: bound stdout/stderr at the append site so a
    # runaway print loop can't buffer the whole firehose into memory. raw_outputs
    # (replay side-channel) keeps the untruncated text; only the LLM-facing
    # stdout/stderr is bounded here (the returned string is further capped by
    # MAX_RESULT_LEN downstream).
    from miroflow.workspace.stream_guard import ByteBudget, stream_byte_budget

    _budget = stream_byte_budget()
    _stdout_budget = ByteBudget(_budget)
    _stderr_budget = ByteBudget(_budget)

    try:
        async with websockets.connect(
            ws_url,
            open_timeout=10,
            max_size=None,
            ping_interval=20,
            ping_timeout=20,
            origin=f"http://localhost:{handle.host_port}",
        ) as ws:
            if debug:
                print(
                    f"[sandbox.kernel] connected to {ws_url}, "
                    f"subprotocol={ws.subprotocol!r}",
                    file=sys.stderr,
                )
            await ws.send(json.dumps(request))
            if debug:
                print(
                    f"[sandbox.kernel] sent execute_request msg_id={request_msg_id}",
                    file=sys.stderr,
                )

            deadline = time.time() + exec_timeout
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise asyncio.TimeoutError(
                        f"Kernel did not return within {exec_timeout}s "
                        f"(received {msg_count} msgs, saw_reply={saw_reply})"
                    )
                # Short per-message timeout so a silently dropped request
                # fails quickly instead of hanging until exec_timeout.
                per_msg_timeout = min(remaining, 15.0 if msg_count == 0 else remaining)
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=per_msg_timeout)
                except asyncio.TimeoutError:
                    if msg_count == 0:
                        raise asyncio.TimeoutError(
                            "Kernel did not respond to execute_request within 15s. "
                            "Likely WebSocket protocol mismatch or kernel crash. "
                            "Set SANDBOX_DEBUG_KERNEL=1 to inspect raw frames."
                        )
                    raise
                msg_count += 1
                if isinstance(raw, bytes):
                    if debug:
                        print(
                            f"[sandbox.kernel] dropped binary frame ({len(raw)} bytes)",
                            file=sys.stderr,
                        )
                    continue
                msg = json.loads(raw)
                parent = msg.get("parent_header") or {}
                msg_type = msg.get("header", {}).get("msg_type")
                if debug:
                    print(
                        f"[sandbox.kernel] #{msg_count} type={msg_type} "
                        f"parent={parent.get('msg_id')}",
                        file=sys.stderr,
                    )
                if parent.get("msg_id") != request_msg_id:
                    continue

                content = msg.get("content") or {}
                if msg_type == "stream":
                    text = content.get("text", "")
                    name = content.get("name") or "stdout"
                    if name == "stderr":
                        stderr_parts.append(_stderr_budget.take(text))
                    else:
                        stdout_parts.append(_stdout_budget.take(text))
                    raw_outputs.append(
                        {"type": "stream", "name": name, "text": text}
                    )
                elif msg_type in {"execute_result", "display_data"}:
                    data = content.get("data") or {}
                    text = data.get("text/plain")
                    if text:
                        result_parts.append(text)
                    raw_outputs.append({"type": msg_type, "data": data})
                elif msg_type == "error":
                    ename = content.get("ename", "")
                    evalue = content.get("evalue", "")
                    tb_list = content.get("traceback") or []
                    traceback = "\n".join(tb_list)
                    error_payload = f"{ename}: {evalue}"[:MAX_ERROR_LEN]
                    stderr_parts.append(traceback + "\n")
                    exit_code = 1
                    raw_outputs.append(
                        {
                            "type": "error",
                            "ename": ename,
                            "evalue": evalue,
                            "traceback": tb_list,
                        }
                    )
                elif msg_type == "execute_reply":
                    saw_reply = True
                    if content.get("status") == "error" and exit_code == 0:
                        exit_code = 1
                elif msg_type == "status":
                    state = content.get("execution_state")
                    if state == "idle" and saw_reply:
                        break
    except asyncio.TimeoutError as exc:
        return (
            "".join(stdout_parts),
            "".join(stderr_parts),
            1,
            f"Timeout: {exc}",
            raw_outputs,
        )
    except websockets.exceptions.ConnectionClosed as exc:
        if error_payload is None and (
            saw_reply or stdout_parts or stderr_parts or result_parts
        ):
            stdout = "".join(stdout_parts) + (
                "\n".join(result_parts) if result_parts else ""
            )
            return stdout, "".join(stderr_parts), exit_code, None
        return (
            "".join(stdout_parts),
            "".join(stderr_parts),
            1,
            f"{type(exc).__name__}: {exc}"[:MAX_ERROR_LEN],
        )
    except Exception as exc:  # noqa: BLE001
        return (
            "".join(stdout_parts),
            "".join(stderr_parts),
            1,
            f"{type(exc).__name__}: {exc}"[:MAX_ERROR_LEN],
            raw_outputs,
        )

    stdout = "".join(stdout_parts) + ("\n".join(result_parts) if result_parts else "")
    stderr = "".join(stderr_parts)
    return stdout, stderr, exit_code, error_payload, raw_outputs


# ─────────────────────────────────────────────
# File IO helpers via tar streams
# ─────────────────────────────────────────────
def _tar_bytes_for_local_file(local_path: str, arcname: str) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.add(local_path, arcname=arcname)
    return buf.getvalue()


def _read_single_file_from_tar(stream: Any) -> bytes:
    chunks = b"".join(stream)
    buf = io.BytesIO(chunks)
    with tarfile.open(fileobj=buf, mode="r") as tar:
        members = [m for m in tar.getmembers() if m.isfile()]
        if not members:
            raise FileNotFoundError("tar stream contained no regular files")
        f = tar.extractfile(members[0])
        if f is None:
            raise FileNotFoundError("could not open file inside tar stream")
        return f.read()


def _looks_like_dir(path: str) -> bool:
    if os.path.isdir(path):
        return True
    if path.endswith("/") or not os.path.splitext(path)[1]:
        return True
    return False


# ─────────────────────────────────────────────
# Tools
# ─────────────────────────────────────────────
@mcp.tool()
async def create_sandbox(timeout: int = DEFAULT_TIMEOUT) -> str:
    """Create a linux sandbox.

    Call **once per task** and reuse the returned ``sandbox_id``. Do not create
    a replacement sandbox after code errors or timeouts — fix the script and
    retry in the same sandbox.

    Args:
        timeout: Time in seconds before the sandbox is automatically shutdown. The default is 600 seconds.

    Returns:
        The sandbox_id of the newly created sandbox. You should use this sandbox_id to run other tools in the sandbox.
    """
    await _ensure_initialized()
    timeout = min(max(timeout, 60), DEFAULT_TIMEOUT)
    sandbox_id = f"sbx_{uuid.uuid4().hex[:12]}"

    max_retries = 3
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        container: Container | None = None
        try:
            try:
                container = await asyncio.to_thread(
                    _docker().containers.run,
                    image=SANDBOX_IMAGE,
                    name=sandbox_id,
                    detach=True,
                    auto_remove=False,
                    mem_limit=SANDBOX_MEM_LIMIT,
                    nano_cpus=int(SANDBOX_CPU_COUNT * 1_000_000_000),
                    pids_limit=SANDBOX_PIDS_LIMIT,
                    network=SANDBOX_NETWORK,
                    ports={"8888/tcp": None},
                    labels=_sandbox_container_labels(sandbox_id),
                )
            except ImageNotFound:
                return (
                    f"[ERROR]: Sandbox image '{SANDBOX_IMAGE}' not found. "
                    "Build it first: ./docker/sandbox/build.sh"
                )

            host_port = _container_host_port(container)
            if host_port is None:
                raise RuntimeError("Container started but no host port bound")

            await _wait_gateway_ready(host_port, timeout_s=SANDBOX_BOOT_TIMEOUT)
            kernel_id = await _create_kernel(host_port)

            now = time.time()
            handle = SandboxHandle(
                sandbox_id=sandbox_id,
                container_name=container.name,
                container_id=container.id[:12],
                host_port=host_port,
                kernel_id=kernel_id,
                timeout=timeout,
                created_at=now,
                expires_at=now + timeout,
            )
            _G.registry[sandbox_id] = handle
            await _persist_registry()
            return f"Sandbox created with sandbox_id: {sandbox_id}"
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if container is not None:
                with contextlib.suppress(Exception):
                    await asyncio.to_thread(container.remove, force=True)
            if attempt == max_retries:
                error_details = str(exc)[:MAX_ERROR_LEN]
                return (
                    f"[ERROR]: Failed to create sandbox after {max_retries} "
                    f"attempts: {error_details}, please retry later."
                )
            await asyncio.sleep(attempt**2)
    return f"[ERROR]: Failed to create sandbox: {last_err}"


@mcp.tool()
async def run_command(command: str, sandbox_id: str) -> str:
    """Execute a lightweight shell command in the linux sandbox (no long-running, blocking, or resource-heavy processes).

    Args:
        command: The command to execute.
        sandbox_id: The id of the sandbox to execute the command in. To create a new sandbox, use tool `create_sandbox`.

    Returns:
        A CommandResult object containing the result of the command execution, format like CommandResult(stderr=..., stdout=..., exit_code=..., error=...)
    """
    await _ensure_initialized()
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err

    handle = _G.registry[sandbox_id]
    _touch_handle(handle)

    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            container = await asyncio.to_thread(
                _docker().containers.get, handle.container_name
            )
            exec_result = await asyncio.to_thread(
                container.exec_run,
                cmd=["bash", "-lc", command],
                demux=True,
                workdir="/home/user",
                user="user",
            )
            stdout_b, stderr_b = exec_result.output if exec_result.output else (b"", b"")
            stdout = (stdout_b or b"").decode("utf-8", errors="replace")
            stderr = (stderr_b or b"").decode("utf-8", errors="replace")
            cmd_outputs: list[dict[str, Any]] = []
            if stdout:
                cmd_outputs.append({"type": "stream", "name": "stdout", "text": stdout})
            if stderr:
                cmd_outputs.append({"type": "stream", "name": "stderr", "text": stderr})
            _record_op(
                sandbox_id, "command", command, cmd_outputs, exec_result.exit_code
            )
            return _truncate_result(
                _format_command_result(stdout, stderr, exec_result.exit_code, None)
            )
        except NotFound:
            _G.registry.pop(sandbox_id, None)
            await _persist_registry()
            return (
                f"[ERROR]: Sandbox {sandbox_id} no longer exists "
                "(container was removed). Create a new one with create_sandbox."
            )
        except Exception as exc:  # noqa: BLE001
            if attempt == max_retries:
                details = str(exc)[:MAX_ERROR_LEN]
                return (
                    f"[ERROR]: Failed to run command after {max_retries} attempts.\n\n"
                    f"Exception type: {type(exc).__name__}\n"
                    f"Details: {details}\n\n"
                    "[HINT]: For multi-step or heavy computation, write a `.py` file "
                    "with `run_command` and execute `python3 script.py` instead of "
                    "large `run_python_code` blocks.\n"
                    "[PERMISSION HINT]: You are running as user, not root. Use `sudo` "
                    "for commands that require administrator privileges."
                )
            await asyncio.sleep(attempt**2)
    return "[ERROR]: unreachable"


@mcp.tool()
async def run_python_code(code_block: str, sandbox_id: str) -> str:
    """Run **short** Python snippets in the sandbox (quick tests, small probes).

    For models, scans, Monte Carlo, or plotting, write a ``.py`` file via
    ``run_command`` and execute ``python3 /home/user/script.py`` instead — large
    ``run_python_code`` blocks often time out.

    Args:
        code_block: The python code to run (keep small; prefer scripts for heavy work).
        sandbox_id: Reuse the existing sandbox from ``create_sandbox``. Do not create a new sandbox after errors.

    Returns:
        A CommandResult object containing the result of the command execution, format like CommandResult(stderr=..., stdout=..., exit_code=..., error=...)
    """
    await _ensure_initialized()
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err

    handle = _G.registry[sandbox_id]
    _touch_handle(handle)

    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            stdout, stderr, exit_code, error, raw_outputs = await _execute_in_kernel(
                handle, code_block, exec_timeout=DEFAULT_TIMEOUT
            )
            _record_op(sandbox_id, "python", code_block, raw_outputs, exit_code)
            return _truncate_result(
                _format_command_result(stdout, stderr, exit_code, error)
            )
        except Exception as exc:  # noqa: BLE001
            if attempt == max_retries:
                details = str(exc)[:MAX_ERROR_LEN]
                return (
                    f"[ERROR]: Failed to run code in sandbox {sandbox_id} after "
                    f"{max_retries} attempts. Exception type: {type(exc).__name__}, "
                    f"Details: {details}"
                )
            await asyncio.sleep(attempt**2)
    return "[ERROR]: unreachable"


@mcp.tool()
async def upload_file_from_local_to_sandbox(
    sandbox_id: str, local_file_path: str, sandbox_file_path: str = "/home/user"
) -> str:
    """Upload a local file to the `/home/user` dir of the remote python interpreter.

    Args:
        sandbox_id: The id of the sandbox to run the code in. Reuse existing sandboxes whenever possible. To create a new sandbox, use tool `create_sandbox`.
        local_file_path: The path of the file on local machine to upload.
        sandbox_file_path: The path of directory to upload the file to in the sandbox. Default is `/home/user/`.

    Returns:
        The path of the uploaded file in the remote python interpreter if the upload is successful.
    """
    await _ensure_initialized()
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err

    handle = _G.registry[sandbox_id]
    _touch_handle(handle)

    if not os.path.exists(local_file_path):
        return f"[ERROR]: Local file does not exist: {local_file_path}"
    if not os.path.isfile(local_file_path):
        return f"[ERROR]: Path is not a file: {local_file_path}"

    basename = os.path.basename(local_file_path)
    uploaded_file_path = os.path.normpath(
        os.path.join(sandbox_file_path, basename)
    ).replace("\\", "/")
    parent_dir = os.path.dirname(uploaded_file_path) or "/"

    try:
        container = await asyncio.to_thread(
            _docker().containers.get, handle.container_name
        )
        if parent_dir != "/":
            mkdir_result = await asyncio.to_thread(
                container.exec_run,
                cmd=["bash", "-lc", f"mkdir -p {shlex.quote(parent_dir)}"],
                user="user",
            )
            if mkdir_result.exit_code != 0:
                return (
                    f"[ERROR]: Failed to create directory {parent_dir} "
                    f"in sandbox {sandbox_id}"
                )

        tar_bytes = await asyncio.to_thread(
            _tar_bytes_for_local_file, local_file_path, basename
        )
        ok = await asyncio.to_thread(
            container.put_archive, parent_dir, tar_bytes
        )
        if not ok:
            return f"[ERROR]: docker put_archive returned False for {uploaded_file_path}"
        return f"File uploaded to {uploaded_file_path}"
    except Exception as exc:  # noqa: BLE001
        details = str(exc)[:MAX_ERROR_LEN]
        return (
            f"[ERROR]: Failed to upload file {local_file_path} to sandbox "
            f"{sandbox_id}: {details}"
        )


@mcp.tool()
async def download_file_from_internet_to_sandbox(
    sandbox_id: str, url: str, sandbox_file_path: str = "/home/user"
) -> str:
    """Download a file from the internet to the `/home/user` dir of the sandbox (avoid large or slow URLs).

    Args:
        sandbox_id: The id of the sandbox to run the code in. Reuse existing sandboxes whenever possible. To create a new sandbox, use tool `create_sandbox`.
        url: The URL of the file to download.
        sandbox_file_path: The path of directory to download the file to in the sandbox. Default is `/home/user/`.

    Returns:
        The path of the downloaded file in the sandbox if the download is successful.
    """
    await _ensure_initialized()
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err

    handle = _G.registry[sandbox_id]
    _touch_handle(handle)

    parsed = urlparse(url)
    basename = os.path.basename(parsed.path) or "downloaded_file"
    if "?" in basename:
        basename = basename.split("?")[0]
    if "#" in basename:
        basename = basename.split("#")[0]

    if _looks_like_dir(sandbox_file_path):
        downloaded_path = os.path.join(sandbox_file_path, basename)
    else:
        downloaded_path = sandbox_file_path
    downloaded_path = os.path.normpath(downloaded_path).replace("\\", "/")
    parent_dir = os.path.dirname(downloaded_path) or "/"

    try:
        container = await asyncio.to_thread(
            _docker().containers.get, handle.container_name
        )
        if parent_dir != "/":
            mkdir_result = await asyncio.to_thread(
                container.exec_run,
                cmd=["bash", "-lc", f"mkdir -p {shlex.quote(parent_dir)}"],
                user="user",
            )
            if mkdir_result.exit_code != 0:
                return (
                    f"[ERROR]: Failed to create directory {parent_dir} "
                    f"in sandbox {sandbox_id}"
                )

        max_retries = 3
        for attempt in range(1, max_retries + 1):
            cmd = f"wget {shlex.quote(url)} -O {shlex.quote(downloaded_path)}"
            try:
                result = await asyncio.to_thread(
                    container.exec_run,
                    cmd=["bash", "-lc", cmd],
                    demux=True,
                    user="user",
                )
                if result.exit_code == 0:
                    return f"File downloaded to {downloaded_path}"
                if attempt < max_retries:
                    await asyncio.sleep(4**attempt)
                    continue
                stderr_b = result.output[1] if result.output else b""
                stderr = (stderr_b or b"").decode("utf-8", errors="replace")
                return (
                    f"[ERROR]: Failed to download file from {url} to "
                    f"{downloaded_path} after {max_retries} attempts.\n\n"
                    f"exit_code: {result.exit_code}\n\nDetails: stderr: "
                    f"{stderr[:MAX_ERROR_LEN]}"
                )
            except Exception as exc:  # noqa: BLE001
                if attempt == max_retries:
                    return (
                        f"[ERROR]: Failed to download file from {url} to "
                        f"{downloaded_path}. Exception: "
                        f"{str(exc)[:MAX_ERROR_LEN]}"
                    )
                await asyncio.sleep(4**attempt)
        return "[ERROR]: unreachable"
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to download file from {url}: "
            f"{str(exc)[:MAX_ERROR_LEN]}"
        )


@mcp.tool()
async def download_file_from_sandbox_to_local(
    sandbox_id: str, sandbox_file_path: str, local_filename: str | None = None
) -> str:
    """Download a file from the sandbox to local system. Files in sandbox cannot be processed by tools from other servers - only local files and internet URLs can be processed by them.

    Args:
        sandbox_id: The id of the sandbox to download the file from. To have a sandbox, use tool `create_sandbox`.
        sandbox_file_path: The path of the file to download on the sandbox.
        local_filename: Optional filename to save as. If not provided, uses the original filename from sandbox_file_path.

    Returns:
        The local path of the downloaded file if successful, otherwise error message.
    """
    await _ensure_initialized()
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err

    if not LOGS_DIR:
        return (
            "[ERROR]: LOGS_DIR environment variable is not set. "
            "Cannot determine where to save the file."
        )

    handle = _G.registry[sandbox_id]
    _touch_handle(handle)

    tmpfiles_dir = SANDBOX_TMPFILES_DIR or os.path.join(LOGS_DIR, "tmpfiles")
    os.makedirs(tmpfiles_dir, exist_ok=True)

    try:
        container = await asyncio.to_thread(
            _docker().containers.get, handle.container_name
        )
        # Distinguish file vs directory vs missing
        probe = await asyncio.to_thread(
            container.exec_run,
            cmd=[
                "bash",
                "-lc",
                (
                    f"if [ -d {shlex.quote(sandbox_file_path)} ]; then echo DIR; "
                    f"elif [ -f {shlex.quote(sandbox_file_path)} ]; then echo FILE; "
                    "else echo MISSING; fi"
                ),
            ],
            demux=True,
            user="user",
        )
        stdout_b = probe.output[0] if probe.output else b""
        kind = (stdout_b or b"").decode("utf-8", errors="replace").strip()
        if kind == "DIR":
            return (
                f"[ERROR]: Cannot download '{sandbox_file_path}' from sandbox "
                f"{sandbox_id}: path is a directory, not a file."
            )
        if kind == "MISSING":
            return (
                f"[ERROR]: Cannot download '{sandbox_file_path}' from sandbox "
                f"{sandbox_id}: file does not exist."
            )

        if not local_filename or not local_filename.strip():
            local_filename = os.path.basename(sandbox_file_path) or "downloaded_file"

        local_file_path = os.path.join(
            tmpfiles_dir, f"sandbox_{sandbox_id}_{local_filename}"
        )
        os.makedirs(os.path.dirname(local_file_path), exist_ok=True)

        try:
            stream, _stat = await asyncio.to_thread(
                container.get_archive, sandbox_file_path
            )
            content = await asyncio.to_thread(_read_single_file_from_tar, stream)
        except Exception as exc:  # noqa: BLE001
            return (
                f"[ERROR]: Failed to read file '{sandbox_file_path}' from sandbox "
                f"{sandbox_id}: {str(exc)[:MAX_ERROR_LEN]}"
            )

        with open(local_file_path, "wb") as fh:
            fh.write(content)
        return f"File downloaded successfully to: {local_file_path}"
    except NotFound:
        _G.registry.pop(sandbox_id, None)
        await _persist_registry()
        return (
            f"[ERROR]: Sandbox {sandbox_id} no longer exists (container was removed)."
        )
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to download file '{sandbox_file_path}' from sandbox "
            f"{sandbox_id}: {str(exc)[:MAX_ERROR_LEN]}"
        )


# ─────────────────────────────────────────────
# Standalone CLI for manual maintenance
# ─────────────────────────────────────────────
def _cleanup_all_sync() -> int:
    client = docker.from_env()
    containers = client.containers.list(
        all=True, filters={"label": f"{LABEL_KEY}={LABEL_VALUE}"}
    )
    removed = 0
    for c in containers:
        try:
            c.remove(force=True)
            removed += 1
        except APIError as exc:
            print(f"Failed to remove {c.name}: {exc}")
    return removed


if __name__ == "__main__":
    import sys

    if "--cleanup" in sys.argv:
        removed = _cleanup_all_sync()
        print(f"Removed {removed} sandbox containers.")
        sys.exit(0)
    mcp.run(transport="stdio", show_banner=False)
