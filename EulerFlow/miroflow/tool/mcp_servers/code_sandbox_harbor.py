# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Harbor-attach code sandbox MCP server.

Same contract as ``code_sandbox_docker`` plus Harbor ``write_file``, but
``create_sandbox`` attaches to the already-running Harbor task container
instead of ``docker run miroflow-sandbox``. Never labels or removes that
container.

Review support (coordinator artifact review):
  - ``list_artifacts`` / ``read_artifact`` / ``review_bundle`` are read-only views of
    ``/app/results``, ``/app/coding``, ``/app/logs``, ``/app/report.md`` and
    ``/workspace/results`` so the coordinator can check artifact validity and
    evidence consistency without being able to execute code.
  - every ``run_command`` / ``run_python_code`` writes one JSON record
    (command or code, stdout, stderr, exit_code) under ``HARBOR_EXEC_LOG_DIR``
    and appends ``[exec_log: <path>]`` to the tool result.

Required env:
  HARBOR_SANDBOX_CONTAINER  docker name/id of the Harbor env-main service
Optional:
  HARBOR_SANDBOX_WORKDIR    default /app
  HARBOR_SANDBOX_USER       default root
  HARBOR_EXEC_LOG_DIR       default /app/logs/exec; empty disables exec logs
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import io
import json
import os
import shlex
import tarfile
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import docker
from docker.errors import APIError, NotFound
from docker.models.containers import Container
from fastmcp import FastMCP

SANDBOX_WORKDIR = os.environ.get("HARBOR_SANDBOX_WORKDIR", "/app")
SANDBOX_USER = os.environ.get("HARBOR_SANDBOX_USER", "root")
HARBOR_CONTAINER = os.environ.get("HARBOR_SANDBOX_CONTAINER", "").strip()
MLS_CUSTOM_TRAINING = (
    "/workspace/torchvision/references/seti_mls/custom_training.py"
)
LOGS_DIR = os.environ.get("LOGS_DIR", "./logs")
DEFAULT_TIMEOUT = int(os.environ.get("DEFAULT_TIMEOUT", "600"))
EXEC_RETRIES = max(1, int(os.environ.get("HARBOR_SANDBOX_EXEC_RETRIES", "3")))
MAX_RESULT_LEN = 20_000
MAX_ERROR_LEN = 4_000

EXEC_LOG_DIR = os.environ.get("HARBOR_EXEC_LOG_DIR", "/app/logs/exec").strip().rstrip("/")
MAX_EXEC_LOG_STREAM = 100_000
READ_ROOTS = ("/app/results", "/app/coding", "/app/logs", "/workspace/results")
READ_FILES = ("/app/report.md",)
DEFAULT_READ_CHARS = 8_000
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".npy", ".npz", ".pkl",
    ".pickle", ".pt", ".pth", ".h5", ".hdf5", ".parquet", ".xlsx", ".xls",
    ".zip", ".gz", ".tar", ".feather",
}
TEXT_EXTENSIONS = {
    ".csv", ".tsv", ".txt", ".json", ".jsonl", ".md", ".py", ".log", ".yaml",
    ".yml", ".tex", ".dat", ".out", ".r", ".sh",
}
MAX_LIST_ENTRIES = 500
MAX_BATCH_FILES = 12
MAX_BUNDLE_EXEC_LOGS = 20
MAX_BUNDLE_CHARS = 30_000

_tmpfiles_env = os.environ.get("SANDBOX_TMPFILES_DIR", "")
SANDBOX_TMPFILES_DIR: str = (
    str(Path(_tmpfiles_env).resolve())
    if _tmpfiles_env
    else os.path.join(LOGS_DIR, "tmpfiles")
    if LOGS_DIR
    else ""
)

INVALID_SANDBOX_IDS = {
    "default",
    "sandbox1",
    "sandbox",
    "some_id",
    "new_sandbox",
    "python",
    "create_sandbox",
    "sandbox123",
    "temp",
    "sandbox-0",
    "sandbox-1",
    "sandbox_0",
    "sandbox_1",
    "new",
    "0",
    "auto",
    "default_sandbox",
    "none",
    "sandbox_12345",
    "dummy",
    "sandbox_01",
}

mcp = FastMCP("tool-code-sandbox")


@dataclass
class AttachHandle:
    sandbox_id: str
    container_name: str
    workdir: str
    timeout: int
    created_at: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "sandbox_id": self.sandbox_id,
            "container_name": self.container_name,
            "workdir": self.workdir,
            "timeout": self.timeout,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AttachHandle":
        return cls(
            sandbox_id=str(data["sandbox_id"]),
            container_name=str(data["container_name"]),
            workdir=str(data.get("workdir") or SANDBOX_WORKDIR),
            timeout=int(data.get("timeout") or DEFAULT_TIMEOUT),
            created_at=float(data.get("created_at") or time.time()),
        )


@dataclass
class _Globals:
    docker_client: docker.DockerClient | None = None
    handle: AttachHandle | None = None
    init_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


_G = _Globals()


def _stable_sandbox_id() -> str:
    """One id per Harbor container, so create_sandbox does not mint a new uuid."""
    raw = (HARBOR_CONTAINER or "unknown").encode()
    return "sbx_harbor_" + hashlib.sha1(raw).hexdigest()[:10]


def _handle_path() -> Path:
    safe = "".join(ch if ch.isalnum() else "_" for ch in (HARBOR_CONTAINER or "unknown"))
    base = Path(SANDBOX_TMPFILES_DIR) if SANDBOX_TMPFILES_DIR else Path("/tmp")
    return base / f"harbor_attach_{safe}.json"


def _load_handle() -> AttachHandle | None:
    if _G.handle is not None:
        return _G.handle
    path = _handle_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        handle = AttachHandle.from_dict(data)
    except Exception:
        return None
    if handle.container_name != HARBOR_CONTAINER:
        return None
    _G.handle = handle
    return handle


def _save_handle(handle: AttachHandle) -> None:
    _G.handle = handle
    path = _handle_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(handle.to_dict()), encoding="utf-8")
    tmp.replace(path)


def _adopt_handle(sandbox_id: str) -> AttachHandle | None:
    """Rebind this MCP process to the Harbor container.

    EulerFlow starts a fresh stdio MCP server per tool call, so the in-memory
    handle from ``create_sandbox`` is gone unless we persist/adopt it.
    """
    if not HARBOR_CONTAINER or sandbox_id in INVALID_SANDBOX_IDS:
        return None
    loaded = _load_handle()
    if loaded is not None:
        if loaded.sandbox_id != sandbox_id:
            loaded.sandbox_id = sandbox_id
            _save_handle(loaded)
        return loaded
    handle = AttachHandle(
        sandbox_id=sandbox_id,
        container_name=HARBOR_CONTAINER,
        workdir=SANDBOX_WORKDIR,
        timeout=DEFAULT_TIMEOUT,
        created_at=time.time(),
    )
    _save_handle(handle)
    return handle


def _docker() -> docker.DockerClient:
    if _G.docker_client is None:
        if not os.environ.get("DOCKER_HOST"):
            desktop_sock = Path.home() / ".docker" / "run" / "docker.sock"
            if desktop_sock.exists():
                os.environ["DOCKER_HOST"] = f"unix://{desktop_sock}"
        _G.docker_client = docker.from_env()
    return _G.docker_client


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


def _resolve_sandbox_id(sandbox_id: str | None) -> tuple[str | None, str | None]:
    """Harbor has one task container; missing/placeholder ids fall back to it."""
    sid = (sandbox_id or "").strip()
    if not sid or sid in INVALID_SANDBOX_IDS:
        loaded = _load_handle()
        if loaded is not None:
            sid = loaded.sandbox_id
        elif HARBOR_CONTAINER:
            sid = _stable_sandbox_id()
        else:
            return None, (
                "[ERROR]: No Harbor sandbox is attached. "
                "Call create_sandbox once, then retry."
            )
    handle = _adopt_handle(sid)
    if handle is None:
        return None, (
            f"[ERROR]: Failed to connect to sandbox {sid}. "
            "Make sure the sandbox is created and the sandbox_id is correct."
        )
    return handle.sandbox_id, None


def _validate_sandbox_id(sandbox_id: str) -> str | None:
    _sid, err = _resolve_sandbox_id(sandbox_id)
    return err


def _looks_like_dir(path: str) -> bool:
    if path.endswith("/") or not os.path.splitext(path)[1]:
        return True
    return False


def _tar_bytes_for_local_file(local_path: str, arcname: str) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.add(local_path, arcname=arcname)
    return buf.getvalue()


def _tar_bytes_for_content(
    content: str, arcname: str, mtime: float | None = None
) -> bytes:
    data = content.encode("utf-8")
    buf = io.BytesIO()
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    if mtime is not None:
        info.mtime = int(mtime)
    with tarfile.open(fileobj=buf, mode="w") as tar:
        tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _normalize_app_write_path(path: str) -> str | None:
    """Allow Harbor DP paths plus the MLS editable training file."""
    raw = (path or "").strip()
    if not raw:
        return None
    if not raw.startswith("/"):
        raw = f"{SANDBOX_WORKDIR.rstrip('/')}/{raw.lstrip('./')}"
    norm = os.path.normpath(raw).replace("\\", "/")
    if ".." in Path(norm).parts:
        return None
    if norm == "/app/report.md" or norm == MLS_CUSTOM_TRAINING:
        return norm
    if norm.startswith("/app/coding/") or norm.startswith("/app/results/"):
        if norm.rstrip("/") in {"/app/coding", "/app/results"}:
            return None
        return norm
    if norm.startswith("/workspace/results/"):
        if norm.rstrip("/") == "/workspace/results":
            return None
        return norm
    return None


def _normalize_read_path(path: str) -> str | None:
    """Allow read-only access to deliverables, scripts and exec logs only."""
    raw = (path or "").strip()
    if not raw:
        return None
    if not raw.startswith("/"):
        raw = f"{SANDBOX_WORKDIR.rstrip('/')}/{raw.lstrip('./')}"
    norm = os.path.normpath(raw).replace("\\", "/")
    if ".." in Path(norm).parts:
        return None
    if norm in READ_FILES:
        return norm
    for root in READ_ROOTS:
        if norm == root or norm.startswith(root + "/"):
            return norm
    return None


def _read_path_error(path: str) -> str:
    allowed = ", ".join([f"{r}/..." for r in READ_ROOTS] + list(READ_FILES))
    return f"[ERROR]: '{path}' is outside the readable area. Allowed: {allowed}."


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


def _require_container_name() -> str:
    if not HARBOR_CONTAINER:
        raise RuntimeError(
            "HARBOR_SANDBOX_CONTAINER is not set. The Harbor adapter must "
            "export the env-main container name before starting EulerFlow."
        )
    return HARBOR_CONTAINER


async def _get_container() -> Container:
    name = _require_container_name()
    return await asyncio.to_thread(_docker().containers.get, name)


async def _exec(
    command: str,
    *,
    workdir: str | None = None,
    timeout: int | None = None,
) -> tuple[str, str, int]:
    last_exc: Exception | None = None
    for attempt in range(EXEC_RETRIES):
        try:
            container = await _get_container()
            exec_workdir = workdir if workdir is not None else SANDBOX_WORKDIR
            exec_result = await asyncio.to_thread(
                container.exec_run,
                cmd=["bash", "-lc", command],
                demux=True,
                workdir=exec_workdir,
                user=SANDBOX_USER,
            )
            stdout_b, stderr_b = exec_result.output if exec_result.output else (b"", b"")
            stdout = (stdout_b or b"").decode("utf-8", errors="replace")
            stderr = (stderr_b or b"").decode("utf-8", errors="replace")
            _ = timeout
            return stdout, stderr, int(exec_result.exit_code)
        except (NotFound, APIError, ConnectionError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt + 1 >= EXEC_RETRIES:
                break
            await asyncio.sleep(2**attempt)
    raise last_exc or RuntimeError("Harbor sandbox exec failed")


@mcp.tool()
async def create_sandbox(timeout: int = DEFAULT_TIMEOUT) -> str:
    """Attach to the Harbor task container. Call once and reuse the sandbox_id.

    This does **not** start a new Docker container. Code runs inside the
    already-isolated Harbor environment (workdir /app).
    """
    timeout = min(max(timeout, 60), DEFAULT_TIMEOUT)
    sandbox_id = _stable_sandbox_id()
    existing = _load_handle()
    if existing is not None:
        return f"Sandbox created with sandbox_id: {existing.sandbox_id}"

    name = _require_container_name()
    try:
        container = await asyncio.to_thread(_docker().containers.get, name)
        container.reload()
        status = (container.status or "").lower()
        if status not in {"running", "created"}:
            return (
                f"[ERROR]: Harbor container '{name}' is not running "
                f"(status={container.status})."
            )
    except NotFound:
        return f"[ERROR]: Harbor container '{name}' was not found."
    except Exception as exc:  # noqa: BLE001
        return f"[ERROR]: Failed to attach Harbor sandbox: {str(exc)[:MAX_ERROR_LEN]}"

    _save_handle(
        AttachHandle(
            sandbox_id=sandbox_id,
            container_name=name,
            workdir=SANDBOX_WORKDIR,
            timeout=timeout,
            created_at=time.time(),
        )
    )
    dirs = "/app/coding /app/results/figures /workspace/results"
    if EXEC_LOG_DIR:
        dirs += f" {shlex.quote(EXEC_LOG_DIR)}"
    await _exec(f"mkdir -p {dirs}", workdir="/")
    return f"Sandbox created with sandbox_id: {sandbox_id}"


async def _put_app_text_file(dest: str, content: str, sandbox_id: str) -> str:
    parent = os.path.dirname(dest) or "/"
    basename = os.path.basename(dest)
    try:
        # MLS torchvision tree is a-w except custom_training.py; write via /tmp then cp.
        put_parent = "/tmp" if dest == MLS_CUSTOM_TRAINING else parent
        _stdout, stderr, code = await _exec(
            f"mkdir -p {shlex.quote(put_parent)}",
            workdir="/",
        )
        if code != 0:
            return f"[ERROR]: Failed to create directory {put_parent}: {stderr}"
        tar_bytes = _tar_bytes_for_content(content, basename)
        container = await _get_container()
        ok = await asyncio.to_thread(container.put_archive, put_parent, tar_bytes)
        if not ok:
            return f"[ERROR]: docker put_archive returned False for {dest}"
        if dest == MLS_CUSTOM_TRAINING:
            tmp = f"{put_parent}/{basename}"
            _stdout, stderr, code = await _exec(
                f"cp {shlex.quote(tmp)} {shlex.quote(dest)}",
                workdir="/",
            )
            if code != 0:
                return f"[ERROR]: Failed to copy onto {dest}: {stderr}"
        nbytes = len(content.encode("utf-8"))
        return f"Wrote {nbytes} bytes to {dest}"
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to write {dest} in Harbor sandbox {sandbox_id}: "
            f"{str(exc)[:MAX_ERROR_LEN]}"
        )


def _clip_stream(text: str) -> str:
    if len(text) > MAX_EXEC_LOG_STREAM:
        return text[:MAX_EXEC_LOG_STREAM] + "\n[truncated in exec log]"
    return text


async def _record_exec(
    *,
    tool: str,
    stdout: str,
    stderr: str,
    exit_code: int | None,
    error: str | None = None,
    command: str | None = None,
    code: str | None = None,
) -> str | None:
    """Persist one execution record in the container; best-effort, never raises."""
    if not EXEC_LOG_DIR:
        return None
    now = time.time()
    # Sortable by time: second + millisecond, then a random suffix for uniqueness.
    exec_id = (
        f"{time.strftime('%Y%m%dT%H%M%S', time.localtime(now))}"
        f"{int(now * 1000) % 1000:03d}_{uuid.uuid4().hex[:6]}"
    )
    record: dict[str, Any] = {
        "exec_id": exec_id,
        "tool": tool,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(now)),
        "workdir": SANDBOX_WORKDIR,
        "exit_code": exit_code,
        "error": error,
        "stdout": _clip_stream(stdout),
        "stderr": _clip_stream(stderr),
    }
    if command is not None:
        record["command"] = command
    if code is not None:
        record["code"] = code
    basename = f"{exec_id}.json"
    try:
        _stdout, _stderr, rc = await _exec(
            f"mkdir -p {shlex.quote(EXEC_LOG_DIR)}", workdir="/"
        )
        if rc != 0:
            return None
        tar_bytes = _tar_bytes_for_content(
            json.dumps(record, ensure_ascii=False, indent=1), basename, mtime=now
        )
        container = await _get_container()
        ok = await asyncio.to_thread(container.put_archive, EXEC_LOG_DIR, tar_bytes)
        return f"{EXEC_LOG_DIR}/{basename}" if ok else None
    except Exception:  # noqa: BLE001
        return None


def _with_exec_log(result: str, log_path: str | None) -> str:
    return f"{result}\n[exec_log: {log_path}]" if log_path else result


@mcp.tool()
async def write_file(path: str, content: str, sandbox_id: str = "") -> str:
    """Write a text file into the Harbor container.

    Use this for Python scripts and CSVs. For the scored report, prefer
    ``write_report``. Do not put file bodies inside ``run_command`` JSON.

    When you write tool calls as text (``<use_mcp_tool>``), do NOT pass the file
    as a JSON string: escaping every quote and newline of a long file by hand
    goes wrong and the call is lost. Give the arguments as tags and put the file
    text between them exactly as it should appear on disk, with no escaping::

        <arguments>
        <path>/app/coding/analyze.py</path>
        <content>
        import json
        print("hello")
        </content>
        </arguments>

    Keep one file per call to a few hundred lines; split larger programs into
    modules.
    Allowed paths: ``/app/coding/...``, ``/app/results/...``,
    ``/app/report.md``, MLS ``custom_training.py``, ``/workspace/results/...``.
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    sandbox_id = sid or sandbox_id
    dest = _normalize_app_write_path(path)
    if dest is None:
        return (
            "[ERROR]: write_file path must be a file under /app/coding/, "
            "/app/results/, /workspace/results/, exactly /app/report.md, "
            "or "
            + MLS_CUSTOM_TRAINING
            + "."
        )
    return await _put_app_text_file(dest, content or "", sandbox_id)


@mcp.tool()
async def write_report(
    markdown: str = "", content: str = "", sandbox_id: str = ""
) -> str:
    """Write the scored Harbor report to ``/app/report.md``.

    Chat and host ``report_*.md`` wrappers are not scored. Put the markdown in
    XML ``<markdown>`` or ``<content>``. Do not write a receipt, a shell
    script, or ``N/A``.

    PNG/SVG under ``/app/results/figures/`` are rewritten to Markdown image
    embeds (``![...](results/figures/...)``) when possible.
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    sandbox_id = sid or sandbox_id
    body = (markdown or content or "").strip()
    if not body:
        return "[ERROR]: write_report requires markdown or content."
    figure_paths: list[str] = []
    try:
        stdout, _stderr, code = await _exec(
            "find /app/results/figures -type f "
            "\\( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' "
            "-o -iname '*.gif' -o -iname '*.svg' -o -iname '*.webp' \\) "
            "2>/dev/null | sort",
            workdir="/",
        )
        if code == 0 and stdout:
            figure_paths = [
                line.strip() for line in stdout.splitlines() if line.strip()
            ]
    except Exception:  # noqa: BLE001
        figure_paths = []
    try:
        from harborformat.agents.report_figure_embed import (  # type: ignore
            embed_figures_in_report_markdown,
        )

        body, _stats = embed_figures_in_report_markdown(body, figure_paths)
    except Exception:  # noqa: BLE001
        pass
    return await _put_app_text_file("/app/report.md", body, sandbox_id)


@mcp.tool()
async def run_command(command: str, sandbox_id: str = "") -> str:
    """Execute a shell command in the Harbor task container (workdir /app)."""
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    sandbox_id = sid or sandbox_id
    try:
        stdout, stderr, exit_code = await _exec(command)
    except Exception as exc:  # noqa: BLE001
        message = (
            f"[ERROR]: Failed to run command in Harbor sandbox {sandbox_id}: "
            f"{str(exc)[:MAX_ERROR_LEN]}"
        )
        log_path = await _record_exec(
            tool="run_command", command=command, stdout="", stderr="",
            exit_code=None, error=message,
        )
        return _with_exec_log(message, log_path)
    log_path = await _record_exec(
        tool="run_command", command=command, stdout=stdout, stderr=stderr,
        exit_code=exit_code,
    )
    return _with_exec_log(
        _truncate_result(_format_command_result(stdout, stderr, exit_code, None)),
        log_path,
    )


@mcp.tool()
async def run_python_code(code_block: str, sandbox_id: str = "") -> str:
    """Run a short Python snippet in the Harbor container (no persistent kernel).

    For models or long scans, call write_file under /app/coding/ and execute
    with run_command.
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    sandbox_id = sid or sandbox_id
    remote = f"/tmp/harbor_snippet_{uuid.uuid4().hex[:8]}.py"
    host_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as fh:
            fh.write(code_block)
            host_path = fh.name
        container = await _get_container()
        tar_bytes = await asyncio.to_thread(
            _tar_bytes_for_local_file, host_path, os.path.basename(remote)
        )
        ok = await asyncio.to_thread(container.put_archive, "/tmp", tar_bytes)
        if not ok:
            return f"[ERROR]: docker put_archive returned False for {remote}"
        stdout, stderr, exit_code = await _exec(f"python3 {shlex.quote(remote)}")
    except Exception as exc:  # noqa: BLE001
        message = (
            f"[ERROR]: Failed to run code in Harbor sandbox {sandbox_id}: "
            f"{str(exc)[:MAX_ERROR_LEN]}"
        )
        log_path = await _record_exec(
            tool="run_python_code", code=code_block, stdout="", stderr="",
            exit_code=None, error=message,
        )
        return _with_exec_log(message, log_path)
    finally:
        if host_path:
            with contextlib.suppress(OSError):
                os.unlink(host_path)
    log_path = await _record_exec(
        tool="run_python_code", code=code_block, stdout=stdout, stderr=stderr,
        exit_code=exit_code,
    )
    return _with_exec_log(
        _truncate_result(_format_command_result(stdout, stderr, exit_code, None)),
        log_path,
    )


@mcp.tool()
async def upload_file_from_local_to_sandbox(
    sandbox_id: str, local_file_path: str, sandbox_file_path: str = "/app"
) -> str:
    """Upload a host file into the Harbor container."""
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err
    if not os.path.exists(local_file_path):
        return f"[ERROR]: Local file does not exist: {local_file_path}"
    if not os.path.isfile(local_file_path):
        return f"[ERROR]: Path is not a file: {local_file_path}"

    basename = os.path.basename(local_file_path)
    uploaded = os.path.normpath(os.path.join(sandbox_file_path, basename)).replace(
        "\\", "/"
    )
    parent = os.path.dirname(uploaded) or "/"
    try:
        container = await _get_container()
        if parent != "/":
            stdout, stderr, code = await _exec(f"mkdir -p {shlex.quote(parent)}")
            if code != 0:
                return f"[ERROR]: Failed to create directory {parent}: {stderr}"
        tar_bytes = await asyncio.to_thread(
            _tar_bytes_for_local_file, local_file_path, basename
        )
        ok = await asyncio.to_thread(container.put_archive, parent, tar_bytes)
        if not ok:
            return f"[ERROR]: docker put_archive returned False for {uploaded}"
        return f"File uploaded to {uploaded}"
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to upload {local_file_path} to Harbor sandbox "
            f"{sandbox_id}: {str(exc)[:MAX_ERROR_LEN]}"
        )


@mcp.tool()
async def download_file_from_internet_to_sandbox(
    sandbox_id: str, url: str, sandbox_file_path: str = "/app"
) -> str:
    """Download a URL into the Harbor container with wget/curl."""
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err
    parsed = urlparse(url)
    basename = os.path.basename(parsed.path) or "downloaded_file"
    basename = basename.split("?")[0].split("#")[0]
    if _looks_like_dir(sandbox_file_path):
        dest = os.path.join(sandbox_file_path, basename)
    else:
        dest = sandbox_file_path
    dest = os.path.normpath(dest).replace("\\", "/")
    parent = os.path.dirname(dest) or "/"
    await _exec(f"mkdir -p {shlex.quote(parent)}")
    cmd = (
        f"(wget -q {shlex.quote(url)} -O {shlex.quote(dest)} "
        f"|| curl -fsSL {shlex.quote(url)} -o {shlex.quote(dest)})"
    )
    stdout, stderr, code = await _exec(cmd)
    if code == 0:
        return f"File downloaded to {dest}"
    return (
        f"[ERROR]: Failed to download {url} to {dest}. "
        f"exit_code={code} stderr={stderr[:MAX_ERROR_LEN]}"
    )


@mcp.tool()
async def download_file_from_sandbox_to_local(
    sandbox_id: str, sandbox_file_path: str, local_filename: str | None = None
) -> str:
    """Copy a file from the Harbor container to the host run tree."""
    err = _validate_sandbox_id(sandbox_id)
    if err:
        return err
    if not LOGS_DIR:
        return "[ERROR]: LOGS_DIR is not set."
    tmpfiles_dir = SANDBOX_TMPFILES_DIR or os.path.join(LOGS_DIR, "tmpfiles")
    os.makedirs(tmpfiles_dir, exist_ok=True)
    try:
        container = await _get_container()
        stdout, _stderr, _code = await _exec(
            f"if [ -d {shlex.quote(sandbox_file_path)} ]; then echo DIR; "
            f"elif [ -f {shlex.quote(sandbox_file_path)} ]; then echo FILE; "
            "else echo MISSING; fi"
        )
        kind = stdout.strip()
        if kind == "DIR":
            return f"[ERROR]: Cannot download '{sandbox_file_path}': path is a directory."
        if kind == "MISSING":
            return f"[ERROR]: Cannot download '{sandbox_file_path}': file does not exist."
        name = (local_filename or "").strip() or (
            os.path.basename(sandbox_file_path) or "downloaded_file"
        )
        local_path = os.path.join(tmpfiles_dir, f"sandbox_{sandbox_id}_{name}")
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        stream, _stat = await asyncio.to_thread(container.get_archive, sandbox_file_path)
        content = await asyncio.to_thread(_read_single_file_from_tar, stream)
        Path(local_path).write_bytes(content)
        return f"File downloaded successfully to: {local_path}"
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to download '{sandbox_file_path}' from Harbor "
            f"sandbox {sandbox_id}: {str(exc)[:MAX_ERROR_LEN]}"
        )


async def _list_one(target: str) -> str:
    stdout, stderr, code = await _exec(
        f"if [ -e {shlex.quote(target)} ]; then "
        f"find {shlex.quote(target)} -maxdepth 4 "
        "-printf '%y\\t%s\\t%TY-%Tm-%Td %TH:%TM\\t%p\\n' | sort -k4 "
        f"| head -n {MAX_LIST_ENTRIES + 1}; "
        "else echo MISSING; fi",
        workdir="/",
    )
    if code != 0:
        return f"[ERROR]: Failed to list '{target}': {stderr[:MAX_ERROR_LEN]}"
    lines = [line for line in stdout.splitlines() if line.strip()]
    if lines == ["MISSING"]:
        return f"'{target}' does not exist."
    if len(lines) > MAX_LIST_ENTRIES:
        lines = lines[:MAX_LIST_ENTRIES] + [f"[listing truncated at {MAX_LIST_ENTRIES} entries]"]
    return "\n".join(lines) if lines else f"'{target}' is empty."


async def _read_bytes(target: str) -> bytes:
    """Raw file bytes; raises NotFound / IsADirectoryError."""
    container = await _get_container()
    stream, stat = await asyncio.to_thread(container.get_archive, target)
    if stat and stat.get("mode", 0) & 0x80000000:  # os.ModeDir in docker stat
        raise IsADirectoryError(target)
    return await asyncio.to_thread(_read_single_file_from_tar, stream)


async def _read_one(target: str, offset: int, max_chars: int, sid: str) -> str:
    try:
        data = await _read_bytes(target)
    except IsADirectoryError:
        return f"[ERROR]: '{target}' is a directory; use list_artifacts."
    except NotFound:
        return f"[ERROR]: '{target}' does not exist."
    except Exception as exc:  # noqa: BLE001
        return f"[ERROR]: Failed to read '{target}' in Harbor sandbox {sid}: {str(exc)[:MAX_ERROR_LEN]}"
    ext = os.path.splitext(target)[1].lower()
    try:
        text = data.decode("utf-8")
        is_binary = ext in BINARY_EXTENSIONS or "\0" in text[:8192]
    except UnicodeDecodeError:
        # Non-UTF-8 tables/logs stay readable; anything else is treated as binary.
        is_binary = ext not in TEXT_EXTENSIONS or b"\0" in data[:8192]
        text = data.decode("utf-8", errors="replace")
    if is_binary:
        digest = hashlib.sha256(data).hexdigest()
        return f"{target}: binary file, {len(data)} bytes, sha256={digest}. Content not displayed."
    chunk = text[offset : offset + max_chars]
    end = offset + len(chunk)
    header = (
        f"{target}: {len(data)} bytes, {text.count(chr(10)) + 1} lines, "
        f"showing chars {offset}-{end} of {len(text)}"
    )
    if end < len(text):
        header += f" (more: offset={end})"
    return f"{header}\n{chunk}"


async def _read_many(paths: list[str], max_chars_total: int, sid: str) -> str:
    targets = [(p, _normalize_read_path(p)) for p in paths[:MAX_BATCH_FILES]]
    per_file = max(500, max_chars_total // max(1, len(targets)))
    results = await asyncio.gather(
        *[
            _read_one(t, 0, per_file, sid) if t else asyncio.sleep(0, _read_path_error(p))
            for p, t in targets
        ]
    )
    out = [f"===== {p} =====\n{r}" for (p, _t), r in zip(targets, results)]
    if len(paths) > MAX_BATCH_FILES:
        out.append(f"[only the first {MAX_BATCH_FILES} of {len(paths)} paths were read]")
    return "\n\n".join(out)


def _tail(text: str, n: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else "…" + text[-n:]


async def _exec_log_summary(limit: int) -> str:
    if not EXEC_LOG_DIR:
        return "Execution logging is disabled."
    stdout, _stderr, code = await _exec(
        f"ls -1 {shlex.quote(EXEC_LOG_DIR)} 2>/dev/null | grep '\\.json$' | sort | tail -n {limit}",
        workdir="/",
    )
    names = [n.strip() for n in stdout.splitlines() if n.strip()] if code == 0 else []
    if not names:
        return f"No execution logs under {EXEC_LOG_DIR}."

    async def one(name: str) -> str:
        path = f"{EXEC_LOG_DIR}/{name}"
        try:
            rec = json.loads((await _read_bytes(path)).decode("utf-8", errors="replace"))
        except Exception as exc:  # noqa: BLE001
            return f"- {path}: unreadable ({str(exc)[:120]})"
        what = rec.get("command") if rec.get("command") is not None else rec.get("code", "")
        line = (
            f"- {path} | {rec.get('tool')} | exit_code={rec.get('exit_code')}"
            f"{' | error=' + str(rec.get('error'))[:160] if rec.get('error') else ''}\n"
            f"    ran: {_tail(str(what).replace(chr(10), ' ⏎ '), 240)}\n"
            f"    stdout(tail): {_tail(rec.get('stdout', ''), 500)}"
        )
        if rec.get("exit_code") not in (0, None) or rec.get("error"):
            line += f"\n    stderr(tail): {_tail(rec.get('stderr', ''), 300)}"
        return line

    lines = await asyncio.gather(*[one(n) for n in names])
    return f"Last {len(names)} execution logs (oldest first):\n" + "\n".join(lines)


def _clip_section(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "\n[section truncated]"


@mcp.tool()
async def list_artifacts(path: str = "/app/results", sandbox_id: str = "") -> str:
    """List files (read-only) under a deliverable directory of the Harbor container.

    Use this to check which promised artifacts exist. Readable areas:
    ``/app/results``, ``/app/coding``, ``/app/logs`` (execution logs under
    ``/app/logs/exec``), ``/workspace/results`` and ``/app/report.md``.
    Each line is ``<type>\\t<bytes>\\t<modified>\\t<path>`` (type f=file, d=dir).
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    target = _normalize_read_path(path)
    if target is None:
        return _read_path_error(path)
    try:
        return await _list_one(target)
    except Exception as exc:  # noqa: BLE001
        return f"[ERROR]: Failed to list '{target}' in Harbor sandbox {sid}: {str(exc)[:MAX_ERROR_LEN]}"


def _path_list(value: list[str] | str | None) -> list[str]:
    """Accept a list, a JSON-encoded list string, or a single path string."""
    if not value:
        return []
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            try:
                value = json.loads(text)
            except json.JSONDecodeError:
                value = [p.strip(" \"'") for p in text.strip("[]").split(",")]
        else:
            value = [text]
    return [str(p).strip() for p in value if str(p).strip()]


@mcp.tool()
async def read_artifact(
    path: str = "",
    paths: list[str] | str | None = None,
    offset: int = 0,
    max_chars: int = DEFAULT_READ_CHARS,
    sandbox_id: str = "",
) -> str:
    """Read (read-only) text artifacts, scripts, execution logs or the report.

    Use this to check that file contents actually satisfy the requested
    analysis and that reported numbers match saved results and exec logs.
    Pass ``paths`` (a list, up to 12) to read several files in ONE call; the
    ``max_chars`` budget is then shared across them. With a single ``path``,
    returns characters ``[offset, offset+max_chars)``; page with ``offset``.
    Binary files (e.g. PNG) return size and sha256 only.
    Readable areas are the same as ``list_artifacts``.
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    max_chars = min(max(1, int(max_chars or DEFAULT_READ_CHARS)), MAX_RESULT_LEN)
    paths = _path_list(paths)
    if paths:
        budget = max(max_chars, min(MAX_RESULT_LEN, DEFAULT_READ_CHARS * len(paths)))
        return await _read_many(paths, budget, sid)
    target = _normalize_read_path(path)
    if target is None:
        return _read_path_error(path)
    return await _read_one(target, max(0, int(offset or 0)), max_chars, sid)


@mcp.tool()
async def review_bundle(
    paths: list[str] | str | None = None,
    list_dirs: list[str] | str | None = None,
    exec_logs: int = 5,
    max_chars_per_file: int = 2_500,
    sandbox_id: str = "",
) -> str:
    """One-call review snapshot (read-only) of a worker submission.

    Returns, in a single result: (1) listings of ``list_dirs`` (default
    ``/app/results`` and ``/app/coding``); (2) the beginning of each file in
    ``paths`` (up to 12; e.g. the task-required deliverables and the files a
    report cites), ``max_chars_per_file`` each; (3) a summary of the last
    ``exec_logs`` execution logs under ``/app/logs/exec`` (command or code,
    exit_code, stdout tail, stderr tail on failure). Use it instead of many
    separate list/read calls; follow up with ``read_artifact`` only for
    files that need a closer look.
    """
    sid, err = _resolve_sandbox_id(sandbox_id)
    if err:
        return err
    paths = _path_list(paths)
    dirs = _path_list(list_dirs) or ["/app/results", "/app/coding"]
    exec_logs = min(max(0, int(exec_logs or 0)), MAX_BUNDLE_EXEC_LOGS)
    per_file = min(max(200, int(max_chars_per_file or 2_500)), DEFAULT_READ_CHARS)

    async def listing(d: str) -> str:
        target = _normalize_read_path(d)
        if target is None:
            return f"## {d}\n{_read_path_error(d)}"
        try:
            return f"## {target}\n{await _list_one(target)}"
        except Exception as exc:  # noqa: BLE001
            return f"## {target}\n[ERROR]: {str(exc)[:MAX_ERROR_LEN]}"

    async def files() -> str:
        if not paths:
            return "(no paths requested)"
        return await _read_many(paths, per_file * min(len(paths), MAX_BATCH_FILES), sid)

    async def logs() -> str:
        if exec_logs == 0:
            return "(not requested)"
        try:
            return await _exec_log_summary(exec_logs)
        except Exception as exc:  # noqa: BLE001
            return f"[ERROR]: Failed to summarize exec logs: {str(exc)[:MAX_ERROR_LEN]}"

    listings, file_text, log_text = await asyncio.gather(
        asyncio.gather(*[listing(d) for d in dirs[:4]]), files(), logs()
    )
    return "\n\n".join(
        [
            "# Listings\n" + _clip_section("\n\n".join(listings), 5_000),
            "# Files\n" + _clip_section(file_text, MAX_BUNDLE_CHARS - 11_000),
            "# Execution logs\n" + _clip_section(log_text, 6_000),
        ]
    )


if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
