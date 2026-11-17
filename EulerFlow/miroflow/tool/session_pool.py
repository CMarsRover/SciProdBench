# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Per-ToolManager pool of long-lived MCP client sessions.

The legacy code path in ``ToolManager.execute_tool_call`` opens a fresh
``stdio_client`` + ``ClientSession`` for *every* tool call. Each call therefore
re-spawns the MCP server subprocess, runs the JSON-RPC handshake, executes the
tool, and tears the subprocess down again. Four blocking points (spawn /
handshake / call_tool / close) each get a fresh chance to deadlock on every
single tool invocation — which is exactly what the production runs showed
(see ``docs/HANDOFF_mcp_session_pool.md``).

This pool keeps one ``ClientSession`` per MCP server alive for the lifetime
of its owning ``ToolManager``. The first call to ``call_tool`` for a server
spawns the subprocess; subsequent calls reuse the same stdio pipes. The pool
must be explicitly closed via ``close()`` (the parent ``ToolManager`` does
this in ``aclose()``).

Concurrency rules:
- MCP stdio is a single request/reply stream — interleaved ``call_tool`` on
  the same session would scramble responses. Each server gets its own
  ``asyncio.Lock`` to serialize callers.
- Pool spawn is also locked, so racing first-callers do not double-spawn.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)

# Same env knobs as the legacy short-conn path in manager.py — overridable per
# deployment without code changes.
INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))
CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))


class MCPSessionPool:
    """One ``ClientSession`` per server, reused across all tool calls.

    Sessions are lazily spawned on first use and kept open in an
    ``AsyncExitStack`` until ``close()`` is called. The stack guarantees that
    ``ClientSession.__aexit__`` runs before ``stdio_client.__aexit__`` (LIFO),
    which matches the order the MCP SDK expects.
    """

    def __init__(self) -> None:
        self._exit_stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}
        self._server_locks: dict[str, asyncio.Lock] = {}
        self._spawn_lock = asyncio.Lock()
        self._entered = False
        self._closed = False

    async def __aenter__(self) -> "MCPSessionPool":
        if not self._entered:
            await self._exit_stack.__aenter__()
            self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def _ensure_entered(self) -> None:
        """Lazily enter the exit stack so the pool can be used without ``async with``."""
        if self._closed:
            raise RuntimeError("MCPSessionPool is closed")
        if not self._entered:
            await self._exit_stack.__aenter__()
            self._entered = True

    async def get_session(
        self, server_name: str, server_params: Any
    ) -> ClientSession:
        await self._ensure_entered()
        if server_name in self._sessions:
            return self._sessions[server_name]
        async with self._spawn_lock:
            # Re-check inside the lock to avoid double-spawn races.
            if server_name in self._sessions:
                return self._sessions[server_name]
            session = await self._open(server_params)
            self._sessions[server_name] = session
            self._server_locks[server_name] = asyncio.Lock()
            logger.info(
                "MCPSessionPool: opened session for server %r", server_name
            )
            return session

    async def _open(self, params: Any) -> ClientSession:
        if isinstance(params, StdioServerParameters):
            transport_cm = stdio_client(params)
        elif isinstance(params, str) and params.startswith(("http://", "https://")):
            transport_cm = sse_client(params)
        else:
            raise TypeError(f"Unsupported MCP server params type: {type(params)!r}")

        read, write = await self._exit_stack.enter_async_context(transport_cm)
        session = await self._exit_stack.enter_async_context(
            ClientSession(read, write, sampling_callback=None)
        )
        await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
        return session

    async def call_tool(
        self,
        server_name: str,
        server_params: Any,
        tool_name: str,
        arguments: dict,
    ) -> Any:
        """Call a tool, spawning the session on first use.

        Raises ``asyncio.TimeoutError`` if ``initialize()`` or ``call_tool()``
        exceeds the configured wall-clock budget. The caller is responsible
        for converting that into an LLM-friendly error.
        """
        session = await self.get_session(server_name, server_params)
        lock = self._server_locks[server_name]
        async with lock:
            return await asyncio.wait_for(
                session.call_tool(tool_name, arguments=arguments),
                timeout=CALL_TIMEOUT_S,
            )

    async def list_tools(self, server_name: str, server_params: Any) -> Any:
        """List tools on a server using the long-lived session."""
        session = await self.get_session(server_name, server_params)
        lock = self._server_locks[server_name]
        async with lock:
            return await asyncio.wait_for(
                session.list_tools(),
                timeout=INIT_TIMEOUT_S,
            )

    async def close(self) -> None:
        """Tear down every open session. Safe to call multiple times."""
        if self._closed:
            return
        self._closed = True
        self._sessions.clear()
        self._server_locks.clear()
        if not self._entered:
            return
        try:
            await self._exit_stack.aclose()
        except Exception as exc:  # noqa: BLE001
            # Closing a half-broken transport can raise — log and swallow,
            # the alternative is leaking a zombie subprocess in the host.
            logger.warning("MCPSessionPool: error while closing sessions: %s", exc)
        finally:
            self._entered = False
