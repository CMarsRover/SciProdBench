"""Offline stdio MCP server used by session-lifecycle integration tests."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from fastmcp import FastMCP


def _record(event: str) -> None:
    lifecycle_file = Path(os.environ["FAKE_MCP_LIFECYCLE_FILE"])
    lifecycle_file.parent.mkdir(parents=True, exist_ok=True)
    with lifecycle_file.open("a", encoding="utf-8") as handle:
        handle.write(
            f"{event}|{os.getpid()}|{os.environ.get('PLAN_FILE_PATH', '')}\n"
        )
        handle.flush()


_record("start")
mcp = FastMCP("fake-session-lifecycle")
_active_calls = 0


@mcp.tool()
async def echo(value: str, delay_s: float = 0.0) -> str:
    """Return the input together with this process's task-local plan path."""
    global _active_calls
    _active_calls += 1
    _record(f"active:{_active_calls}")
    try:
        await asyncio.sleep(delay_s)
        return f"{value}|{os.environ.get('PLAN_FILE_PATH', '')}"
    finally:
        _active_calls -= 1


@mcp.tool()
async def hang(delay_s: float = 60.0) -> str:
    """Sleep long enough for the client timeout/cancellation tests."""
    _record("hang")
    await asyncio.sleep(delay_s)
    return "finished"


@mcp.tool()
async def terminate_process(delay_s: float = 0.05) -> str:
    """Terminate this fake server to exercise shared-session recovery."""
    _record("terminate")
    await asyncio.sleep(delay_s)
    os._exit(17)


if __name__ == "__main__":
    try:
        mcp.run(transport="stdio", show_banner=False)
    finally:
        _record("exit")
