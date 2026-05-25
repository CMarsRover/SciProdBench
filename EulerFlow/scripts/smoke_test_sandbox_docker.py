# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0

"""End-to-end smoke test for the local Docker sandbox MCP server.

Runs the 6 sandbox tools in the same order a compute-worker would, and
verifies kernel state is retained across run_python_code calls.

Usage:
    uv run python scripts/smoke_test_sandbox_docker.py
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path


def _ok(label: str, detail: str = "") -> None:
    print(f"  [PASS] {label}" + (f" -> {detail}" if detail else ""))


def _fail(label: str, detail: str) -> None:
    print(f"  [FAIL] {label} -> {detail}")
    sys.exit(1)


def _section(title: str) -> None:
    print(f"\n=== {title} ===")


async def main() -> None:
    os.environ.setdefault("LOGS_DIR", "./logs")
    os.environ.setdefault("SANDBOX_REGISTRY_DIR", "./logs/sandboxes")
    # Short reaper interval so we don't have to wait the default 30s
    os.environ.setdefault("SANDBOX_REAPER_INTERVAL", "5")

    # Import after env is set so module-level constants pick it up
    from miroflow.tool.mcp_servers import code_sandbox_docker as sb

    sandbox_id: str | None = None
    local_tmp_path: Path | None = None
    downloaded_path: Path | None = None

    try:
        _section("1. create_sandbox")
        result = await sb.create_sandbox(timeout=300)
        print(f"     {result}")
        if not result.startswith("Sandbox created with sandbox_id: "):
            _fail("create_sandbox", f"unexpected response: {result}")
        sandbox_id = result.split("sandbox_id: ", 1)[1].strip()
        _ok("create_sandbox", sandbox_id)

        _section("2. run_python_code (set variable)")
        result = await sb.run_python_code(
            "x = 42\nprint(f'x set to {x}')", sandbox_id
        )
        print(f"     {result}")
        if "x set to 42" not in result:
            _fail("run_python_code set", result)
        _ok("run_python_code set", "stdout captured")

        _section("3. run_python_code (read back -> kernel state retained)")
        result = await sb.run_python_code(
            "print(f'x is still {x}')\nimport numpy as np\nprint(f'np ok {np.__version__}')",
            sandbox_id,
        )
        print(f"     {result}")
        if "x is still 42" not in result:
            _fail(
                "kernel state retention",
                "variable x was lost between run_python_code calls",
            )
        if "np ok" not in result:
            _fail("numpy import", result)
        _ok("run_python_code read", "x survived; numpy importable")

        _section("4. run_python_code (Python error path)")
        result = await sb.run_python_code(
            "raise ValueError('boom on purpose')", sandbox_id
        )
        print(f"     {result}")
        if "exit_code=1" not in result or "ValueError" not in result:
            _fail("error path", f"expected exit_code=1 + ValueError, got: {result}")
        _ok("run_python_code error", "exit_code=1 + ValueError surfaced")

        _section("5. run_command (ls /home/user)")
        result = await sb.run_command("ls -la /home/user", sandbox_id)
        print(f"     {result}")
        if "exit_code=0" not in result:
            _fail("run_command", result)
        _ok("run_command", "exit_code=0")

        _section("6. upload_file_from_local_to_sandbox")
        local_tmp_path = Path(tempfile.gettempdir()) / "miroflow_smoke_upload.txt"
        local_tmp_path.write_text("hello from host\n", encoding="utf-8")
        result = await sb.upload_file_from_local_to_sandbox(
            sandbox_id, str(local_tmp_path), "/home/user/uploads"
        )
        print(f"     {result}")
        if not result.startswith("File uploaded to "):
            _fail("upload", result)
        # Verify inside sandbox
        verify = await sb.run_command(
            "cat /home/user/uploads/miroflow_smoke_upload.txt", sandbox_id
        )
        print(f"     verify: {verify}")
        if "hello from host" not in verify:
            _fail("upload verify", verify)
        _ok("upload + verify", "content readable in sandbox")

        _section("7. download_file_from_internet_to_sandbox (small)")
        # Use a small well-known text endpoint
        url = "https://raw.githubusercontent.com/datasets/co2-fossil-by-nation/master/datapackage.json"
        result = await sb.download_file_from_internet_to_sandbox(
            sandbox_id, url, "/home/user/downloads"
        )
        print(f"     {result}")
        if not result.startswith("File downloaded to "):
            _fail("download_internet", result)
        _ok("download_internet", "file present in sandbox")

        _section("8. download_file_from_sandbox_to_local")
        result = await sb.download_file_from_sandbox_to_local(
            sandbox_id,
            "/home/user/uploads/miroflow_smoke_upload.txt",
            "smoke_roundtrip.txt",
        )
        print(f"     {result}")
        if not result.startswith("File downloaded successfully to: "):
            _fail("download_local", result)
        downloaded_path = Path(result.split("to: ", 1)[1].strip())
        if not downloaded_path.exists():
            _fail("download_local exists", str(downloaded_path))
        content = downloaded_path.read_text(encoding="utf-8")
        if "hello from host" not in content:
            _fail("download_local content", content)
        _ok("download_local + roundtrip", str(downloaded_path))

        _section("9. validate INVALID_SANDBOX_IDS guard")
        result = await sb.run_python_code("print(1)", "default")
        if "is not a valid sandbox_id" not in result:
            _fail("invalid id guard", result)
        _ok("invalid id guard", "rejected 'default' as expected")

        print("\nALL SMOKE TESTS PASSED ✓")
    finally:
        if sandbox_id:
            _section("cleanup: destroy sandbox")
            await sb._destroy_sandbox(sandbox_id, reason="smoke_test_done")
            print(f"     removed {sandbox_id}")
        if local_tmp_path and local_tmp_path.exists():
            local_tmp_path.unlink(missing_ok=True)
        if downloaded_path and downloaded_path.exists():
            downloaded_path.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
