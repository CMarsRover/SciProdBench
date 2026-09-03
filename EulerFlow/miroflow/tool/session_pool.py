# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Per-ToolManager pool of long-lived MCP client sessions.

Each server transport is opened and closed by one owner task. Tool requests may
overlap on the shared ``ClientSession`` because the MCP SDK routes responses by
request ID. A per-server semaphore provides a configurable concurrency bound.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)

INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))
CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))
SESSION_MAX_CONCURRENCY = int(os.environ.get("MCP_SESSION_MAX_CONCURRENCY", "8"))


class MCPSharedSessionClosedError(RuntimeError):
    """A request was interrupted because its shared MCP session closed."""

    def __init__(self, detail: str) -> None:
        # ``connection aborted`` is a stable transient marker understood by
        # the harness reliability classifier without coupling that module to
        # this transport-specific exception class.
        super().__init__(f"MCP shared-session connection aborted: {detail}")


@dataclass
class _OpenedSession:
    session: ClientSession
    exit_stack: AsyncExitStack


@dataclass
class _Request:
    operation: str
    future: asyncio.Future[Any]
    tool_name: str | None = None
    arguments: dict[str, Any] | None = None


@dataclass
class _ServerWorker:
    queue: asyncio.Queue[_Request | None]
    ready: asyncio.Future[None]
    task: asyncio.Task[None]
    closing: bool = False


class MCPSessionPool:
    """Keep at most one live MCP process/session per server and manager."""

    def __init__(self, max_concurrency: int | None = None) -> None:
        concurrency = (
            SESSION_MAX_CONCURRENCY
            if max_concurrency is None
            else int(max_concurrency)
        )
        if concurrency < 1:
            raise ValueError("MCP session max_concurrency must be at least 1")
        self._max_concurrency = concurrency
        self._workers: dict[str, _ServerWorker] = {}
        self._state_lock = asyncio.Lock()
        self._closed = False

    async def __aenter__(self) -> "MCPSessionPool":
        if self._closed:
            raise RuntimeError("MCPSessionPool is closed")
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def _open(self, params: Any) -> _OpenedSession:
        """Open and initialize one session in its worker/owner task."""
        exit_stack = AsyncExitStack()
        await exit_stack.__aenter__()
        try:
            if isinstance(params, StdioServerParameters):
                transport_cm = stdio_client(params)
            elif isinstance(params, str) and params.startswith(("http://", "https://")):
                transport_cm = sse_client(params)
            else:
                raise TypeError(
                    f"Unsupported MCP server params type: {type(params)!r}"
                )

            read, write = await exit_stack.enter_async_context(transport_cm)
            session = await exit_stack.enter_async_context(
                ClientSession(read, write, sampling_callback=None)
            )
            await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
            return _OpenedSession(session=session, exit_stack=exit_stack)
        except BaseException:
            try:
                await exit_stack.aclose()
            except BaseException as close_error:  # pragma: no cover - SDK cleanup
                logger.warning(
                    "MCPSessionPool: error closing failed initialization: %s",
                    close_error,
                )
            raise

    @staticmethod
    def _unwrap_opened(opened: Any) -> tuple[Any, AsyncExitStack | None]:
        """Accept test doubles that return a bare ClientSession-like object."""
        if isinstance(opened, _OpenedSession):
            return opened.session, opened.exit_stack
        return opened, None

    async def _execute_request(
        self,
        server_name: str,
        session: Any,
        semaphore: asyncio.Semaphore,
        request: _Request,
    ) -> None:
        try:
            async with semaphore:
                if request.future.cancelled():
                    return
                if request.operation == "list_tools":
                    result = await asyncio.wait_for(
                        session.list_tools(), timeout=INIT_TIMEOUT_S
                    )
                else:
                    result = await asyncio.wait_for(
                        session.call_tool(
                            request.tool_name,
                            arguments=request.arguments,
                        ),
                        timeout=CALL_TIMEOUT_S,
                    )
        except asyncio.CancelledError:
            if not request.future.done():
                request.future.set_exception(
                    MCPSharedSessionClosedError(
                        f"server {server_name!r} closed while the request was in flight"
                    )
                )
            raise
        except BaseException as exc:
            if not request.future.done():
                request.future.set_exception(exc)
        else:
            if not request.future.done():
                request.future.set_result(result)

    async def _worker_main(
        self,
        server_name: str,
        server_params: Any,
        queue: asyncio.Queue[_Request | None],
        ready: asyncio.Future[None],
    ) -> None:
        opened: Any = None
        request_tasks: set[asyncio.Task[None]] = set()
        try:
            opened = await self._open(server_params)
            session, _ = self._unwrap_opened(opened)
            semaphore = asyncio.Semaphore(self._max_concurrency)
            if not ready.done():
                ready.set_result(None)
            logger.info("MCPSessionPool: opened session for server %r", server_name)

            while True:
                request = await queue.get()
                if request is None:
                    break
                task = asyncio.create_task(
                    self._execute_request(
                        server_name, session, semaphore, request
                    ),
                    name=f"mcp-request:{server_name}:{request.operation}",
                )
                request_tasks.add(task)
                task.add_done_callback(request_tasks.discard)
        except asyncio.CancelledError:
            if not ready.done():
                ready.set_exception(
                    MCPSharedSessionClosedError(
                        f"server {server_name!r} closed before initialization completed"
                    )
                )
                # The caller that triggered shutdown may already be cancelled;
                # retrieving does not prevent concurrent waiters from raising it.
                ready.exception()
            raise
        except BaseException as exc:
            if not ready.done():
                ready.set_exception(exc)
        finally:
            active_tasks = list(request_tasks)
            for task in active_tasks:
                if not task.done():
                    task.cancel()
            if active_tasks:
                await asyncio.gather(*active_tasks, return_exceptions=True)

            close_error: BaseException | None = None
            if opened is not None:
                _, exit_stack = self._unwrap_opened(opened)
                if exit_stack is not None:
                    try:
                        await exit_stack.aclose()
                    except BaseException as exc:  # pragma: no cover - SDK cleanup
                        close_error = exc
                        logger.warning(
                            "MCPSessionPool: error closing server %r: %s",
                            server_name,
                            exc,
                        )

            failure = MCPSharedSessionClosedError(
                f"server {server_name!r} closed"
            )
            if close_error is not None:
                failure.add_note(
                    f"Session cleanup also raised {type(close_error).__name__}"
                )
            while not queue.empty():
                pending = queue.get_nowait()
                if pending is not None and not pending.future.done():
                    pending.future.set_exception(failure)

    async def _get_worker(
        self, server_name: str, server_params: Any
    ) -> _ServerWorker:
        while True:
            wait_for_task: asyncio.Task[None] | None = None
            async with self._state_lock:
                if self._closed:
                    raise RuntimeError("MCPSessionPool is closed")
                worker = self._workers.get(server_name)
                if worker is None:
                    queue: asyncio.Queue[_Request | None] = asyncio.Queue()
                    ready = asyncio.get_running_loop().create_future()
                    task = asyncio.create_task(
                        self._worker_main(server_name, server_params, queue, ready),
                        name=f"mcp-session:{server_name}",
                    )
                    worker = _ServerWorker(queue=queue, ready=ready, task=task)
                    self._workers[server_name] = worker
                    return worker
                if not worker.closing and not worker.task.done():
                    return worker
                wait_for_task = worker.task

            await asyncio.gather(wait_for_task, return_exceptions=True)
            async with self._state_lock:
                if self._workers.get(server_name) is worker:
                    self._workers.pop(server_name, None)

    async def _discard_worker(
        self, server_name: str, worker: _ServerWorker
    ) -> None:
        async with self._state_lock:
            if self._workers.get(server_name) is worker:
                worker.closing = True
        if not worker.task.done():
            worker.task.cancel()
        await asyncio.gather(worker.task, return_exceptions=True)
        async with self._state_lock:
            if self._workers.get(server_name) is worker:
                self._workers.pop(server_name, None)

    async def _request(
        self,
        server_name: str,
        server_params: Any,
        operation: str,
        *,
        tool_name: str | None = None,
        arguments: dict[str, Any] | None = None,
    ) -> Any:
        worker = await self._get_worker(server_name, server_params)
        future: asyncio.Future[Any] | None = None
        try:
            await asyncio.shield(worker.ready)
            future = asyncio.get_running_loop().create_future()
            request = _Request(
                operation=operation,
                future=future,
                tool_name=tool_name,
                arguments=arguments,
            )
            await worker.queue.put(request)
            return await asyncio.shield(future)
        except BaseException as exc:
            if future is not None:
                future.cancel()
            current_task = asyncio.current_task()
            if isinstance(exc, asyncio.CancelledError) and current_task is not None:
                for _ in range(current_task.cancelling()):
                    current_task.uncancel()
            await self._discard_worker(server_name, worker)
            raise

    async def call_tool(
        self,
        server_name: str,
        server_params: Any,
        tool_name: str,
        arguments: dict,
    ) -> Any:
        return await self._request(
            server_name,
            server_params,
            "call_tool",
            tool_name=tool_name,
            arguments=arguments,
        )

    async def list_tools(self, server_name: str, server_params: Any) -> Any:
        return await self._request(server_name, server_params, "list_tools")

    async def close(self) -> None:
        """Cancel and join all owner tasks. Safe to call multiple times."""
        async with self._state_lock:
            if self._closed:
                return
            self._closed = True
            workers = list(self._workers.values())
            for worker in workers:
                worker.closing = True

        for worker in workers:
            if not worker.task.done():
                worker.task.cancel()
        if workers:
            await asyncio.gather(
                *(worker.task for worker in workers), return_exceptions=True
            )
        async with self._state_lock:
            self._workers.clear()
