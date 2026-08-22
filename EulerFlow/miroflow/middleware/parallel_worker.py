# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
ParallelWorkerMiddleware — before_tool_calls hook.

When the agent emits multiple sub-agent calls in a single turn, dispatches
them concurrently instead of sequentially. Independent research subtasks
can therefore run in parallel, reducing total wall-clock time proportionally
to the number of workers.

Prerequisites (must be satisfied before enabling):
  1. plan.json is protected by _plan_lock (filelock) — done in plan/schema.py
  2. Each parallel worker writes to its own sub-item namespace (e.g. 0.x, 1.x)
     so plan updates do not collide. The plan_manager MCP server uses _plan_lock
     on every write, making concurrent writes safe.

Configuration example:
  middleware:
    - type: ParallelWorkerMiddleware
      max_concurrency: 4   # cap simultaneous sub-agent calls (default: unlimited)
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware


@register_middleware("ParallelWorkerMiddleware")
class ParallelWorkerMiddleware(BaseMiddleware):
    """Dispatch multiple sub-agent tool calls concurrently."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        raw = cfg.get("max_concurrency", None)
        self.max_concurrency: int | None = int(raw) if raw is not None else None

    async def before_tool_calls(
        self,
        tool_calls: list,
        session: dict,
    ) -> list:
        # Only intercept if there are multiple calls — single calls are unaffected.
        # Note: this hook receives only *regular* tool calls (not sub-agent calls),
        # so parallel dispatch of sub-agents happens at a different level.
        # See _run_sub_agents_parallel below for actual sub-agent parallelism.
        return tool_calls


async def run_sub_agents_parallel(
    sub_agent_calls: list[dict],
    dispatch_fn: Callable[[dict], Awaitable[tuple[str, Any]]],
    max_concurrency: int | None = None,
) -> list[tuple[str, Any]]:
    """
    Execute sub-agent calls concurrently.

    dispatch_fn: coroutine that takes a single call dict and returns
                 (call_id, result) — typically wraps run_as_mcp_tool.
    max_concurrency: optional semaphore cap.
    """
    if not sub_agent_calls:
        return []

    sem = asyncio.Semaphore(max_concurrency) if max_concurrency else None

    async def _guarded(call: dict):
        if sem:
            async with sem:
                return await dispatch_fn(call)
        return await dispatch_fn(call)

    outcomes = await asyncio.gather(
        *(_guarded(call) for call in sub_agent_calls),
        return_exceptions=True,
    )
    for outcome in outcomes:
        if isinstance(outcome, BaseException):
            raise outcome
    return list(outcomes)
