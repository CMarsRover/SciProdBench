# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Middleware base class and result types.

Each middleware can implement any subset of hooks. All hooks have no-op
defaults so subclasses only override what they need.

Hook execution order (per turn):
  before_llm_call  →  [LLM call]  →  [parse]  →  after_parse  →  after_model
  →  before_tool_calls  →  [tool execution]  →  after_tool_dispatch_batch
  →  after_tool_call (per tool)
  →  after_turn

Lifecycle hooks:
  on_run_start  →  (loop)  →  on_run_end
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from omegaconf import DictConfig


@dataclass
class AfterModelResult:
    """Return value of after_model hook."""

    should_retry: bool = False
    retry_reason: str = ""
    # If set, appended to message_history before retry instead of popping last message.
    # Use when you want to inject corrective feedback rather than silently discard.
    inject_message: str | None = None


class ParseAction(str, Enum):
    """Control-flow action returned by the post-parse middleware hook."""

    CONTINUE = "continue"
    RETRY = "retry"
    ABORT = "abort"


@dataclass
class AfterParseResult:
    """Decision returned after parsing an LLM response into tool calls."""

    action: ParseAction = ParseAction.CONTINUE
    retry_reason: str = ""
    inject_message: str | None = None
    failure_reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseMiddleware(ABC):
    """
    Base class for all middleware. All hooks are no-ops by default.

    session: a per-run dict scoped to this middleware instance.
    Middleware should store all mutable run state in session[id(self)]
    so state is isolated between tasks and between middleware instances.
    """

    def __init__(self, cfg: DictConfig) -> None:
        self.cfg = cfg

    def _state(self, session: dict) -> dict:
        """Return this middleware's private state bucket for the current run."""
        # id(self) rather than type name: allows two instances of the same middleware
        # class in one chain (e.g. different RollbackMiddleware configs per agent)
        # to maintain independent state without collision.
        key = id(self)
        if key not in session:
            session[key] = self._init_state()
        return session[key]

    def _init_state(self) -> dict:
        """Override to provide initial per-run state. Default: empty dict."""
        return {}

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def on_run_start(self, ctx: Any, session: dict) -> None:
        """Called once before the iterative loop begins."""

    async def on_run_end(
        self, reached_limit: bool, task_failed: bool, session: dict
    ) -> None:
        """Called once after the iterative loop exits."""

    # ── LLM call ──────────────────────────────────────────────────────────────

    async def before_llm_call(
        self,
        system_prompt: str,
        message_history: list,
        session: dict,
    ) -> str:
        """
        Called before each LLM call. Return the (possibly modified) system_prompt.
        Default: return system_prompt unchanged.
        """
        return system_prompt

    async def after_model(
        self,
        llm_output: Any,
        tool_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterModelResult:
        """
        Called after each LLM response is received and parsed.
        Return AfterModelResult(should_retry=True) to trigger a retry.
        Default: proceed normally.
        """
        return AfterModelResult()

    async def after_parse(
        self,
        llm_output: Any,
        valid_calls: list,
        bad_calls: list,
        response_text: str,
        session: dict,
    ) -> AfterParseResult:
        """
        Called immediately after tool-call parsing and before ``after_model``.

        ``bad_calls`` contains only redacted parser metadata. Middleware may
        atomically retry or abort the batch by returning the corresponding
        :class:`ParseAction`. Default: proceed normally.
        """
        return AfterParseResult()

    # ── Tool calls ────────────────────────────────────────────────────────────

    async def after_tool_dispatch_batch(
        self,
        tool_calls: list,
        results: list,
        session: dict,
    ) -> None:
        """Observe raw ToolManager results immediately after dispatch returns."""

    async def before_tool_calls(
        self,
        tool_calls: list,
        session: dict,
    ) -> list:
        """
        Called before the tool call batch is dispatched.
        Return the (possibly filtered/modified) tool_calls list.
        Default: return tool_calls unchanged.
        """
        return tool_calls

    async def after_tool_call(
        self,
        call: dict,
        result: dict,
        session: dict,
    ) -> dict:
        """
        Called after each individual tool call completes.
        Return the (possibly modified) result dict.
        Default: return result unchanged.
        """
        return result

    async def after_tool_calls_batch(
        self,
        tool_calls: list,
        results: list,
        session: dict,
    ) -> None:
        """
        Called after the regular tool call batch completes (regardless of success/failure).
        Use for recording executed queries, metrics, etc.
        tool_calls: the list of call dicts that were dispatched.
        results: list of (call_id, result_dict) pairs.
        """

    # ── Turn ──────────────────────────────────────────────────────────────────

    async def after_turn(
        self,
        turn_count: int,
        message_history: list,
        session: dict,
    ) -> None:
        """Called at the end of each turn (after tool results are appended)."""
