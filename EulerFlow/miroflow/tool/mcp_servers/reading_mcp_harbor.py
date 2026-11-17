# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Harbor reading MCP.

Same ``read_file`` tool as ``reading_mcp_server``. ``file:/app/...`` is copied
out of the Harbor task container before markitdown runs. The original reading
server is not modified.
"""

from __future__ import annotations

import argparse
import atexit
import io
import os
import tarfile
import tempfile
from pathlib import Path

import docker
from docker.errors import NotFound
from fastmcp import FastMCP

from miroflow.tool.mcp_servers.reading_mcp_server import read_file as _orig_read_file

mcp = FastMCP("reading-mcp-server")
HARBOR_CONTAINER = os.environ.get("HARBOR_SANDBOX_CONTAINER", "").strip()


def _ensure_docker_host() -> None:
    if os.environ.get("DOCKER_HOST"):
        return
    desktop_sock = Path.home() / ".docker" / "run" / "docker.sock"
    if desktop_sock.exists():
        os.environ["DOCKER_HOST"] = f"unix://{desktop_sock}"


def _host_path(uri: str) -> str:
    raw = (uri or "").strip()
    lower = raw.lower()
    if lower.startswith("file://"):
        return raw[7:]
    if lower.startswith("file:"):
        return raw[5:]
    return raw


def _is_harbor_container_path(path: str) -> bool:
    return (
        path == "/app"
        or path.startswith("/app/")
        or path == "/workspace"
        or path.startswith("/workspace/")
    )


def _copy_from_container(path: str) -> str:
    if not HARBOR_CONTAINER:
        return (
            "[ERROR]: Harbor container is not attached. Use "
            "tool-code-sandbox::create_sandbox then "
            "tool-code-sandbox::run_command (cat /app/...) to read task files."
        )
    _ensure_docker_host()
    try:
        container = docker.from_env().containers.get(HARBOR_CONTAINER)
    except NotFound:
        return f"[ERROR]: Harbor container '{HARBOR_CONTAINER}' was not found."
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to open Harbor container '{HARBOR_CONTAINER}': {exc}. "
            "Use tool-code-sandbox::run_command after create_sandbox."
        )
    try:
        bits, _stat = container.get_archive(path)
        chunks = b"".join(bits)
        buf = io.BytesIO(chunks)
        with tarfile.open(fileobj=buf, mode="r") as tar:
            members = [m for m in tar.getmembers() if m.isfile()]
            if not members:
                return f"[ERROR]: {path} is not a regular file in the Harbor container."
            extracted = tar.extractfile(members[0])
            if extracted is None:
                return f"[ERROR]: could not read {path} from the Harbor container."
            data = extracted.read()
    except NotFound:
        return (
            f"[ERROR]: {path} does not exist in the Harbor container. "
            "Use tool-code-sandbox::write_file or run_command to create it, "
            "then read again. This is a missing file, not a missing container."
        )
    except Exception as exc:  # noqa: BLE001
        return (
            f"[ERROR]: Failed to copy {path} from Harbor container: {exc}. "
            "Use tool-code-sandbox::run_command after create_sandbox."
        )

    suffix = Path(path).suffix or ".txt"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(data)
    tmp.flush()
    tmp.close()

    def _cleanup(p: str) -> None:
        try:
            os.remove(p)
        except OSError:
            pass

    atexit.register(_cleanup, tmp.name)
    return f"file:{tmp.name}"


@mcp.tool()
async def read_file(uri: str) -> str:
    """Read various types of resources (Doc, PPT, PDF, Excel, CSV, ZIP file etc.)
    described by an file: or data: URI.

    Args:
        uri: Required. The URI of the resource to read. Need to start with 'file:' or 'data:' schemes. Files from sandbox are not supported. You should use the local file path.

    Returns:
        str: The content of the resource, or an error message if reading fails.
    """
    if not uri or not uri.strip():
        return "[ERROR]: URI parameter is required and cannot be empty."

    path = _host_path(uri)
    if _is_harbor_container_path(path):
        uri = _copy_from_container(path)
        if uri.startswith("[ERROR]"):
            return uri
    return await _orig_read_file(uri)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Harbor Reading MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="Transport method: 'stdio' or 'http' (default: stdio)",
    )
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--path", type=str, default="/mcp")
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run(transport="stdio", show_banner=False)
    else:
        mcp.run(
            transport="streamable-http",
            port=args.port,
            path=args.path,
            show_banner=False,
        )
