# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Pydantic models for the canonical research **trajectory** tree.

A ``Trajectory`` is the single authoritative view the web app renders, built
once from the event stream (``web_app/core/trajectory.py::build_trajectory``)
and shared by the live (SSE) and persisted (refresh/export) paths — so running
display, page refresh and HTML export are byte-identical.

Mirrors the event ``payload`` shapes (see
``miroflow/logging/task_tracer.py``): an assistant ``message`` carries
``text`` / ``thinking`` / ``tool_use`` blocks, and the following user
``message`` carries ``tool_result`` blocks.
"""

from __future__ import annotations

from typing import Annotated, Any, List, Literal, Optional, Union

from pydantic import BaseModel, Field

from .task import PlanItem


# --------------------------------------------------------------------------
# Discriminated block union (mirrors message_history content blocks)
# --------------------------------------------------------------------------


class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str = ""


class ThinkingBlock(BaseModel):
    type: Literal["thinking"] = "thinking"
    thinking: str = ""


class ToolUseBlock(BaseModel):
    type: Literal["tool_use"] = "tool_use"
    id: Optional[str] = None
    name: str = ""
    input: dict[str, Any] = Field(default_factory=dict)


class ToolResultBlock(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    tool_use_id: Optional[str] = None
    content: Any = ""
    is_error: bool = False


Block = Annotated[
    Union[TextBlock, ThinkingBlock, ToolUseBlock, ToolResultBlock],
    Field(discriminator="type"),
]


# --------------------------------------------------------------------------
# Tree nodes
# --------------------------------------------------------------------------


class WorkerRun(BaseModel):
    """One sub-agent invocation, nested under the main turn that spawned it.

    Parallel runs spawned by the same turn are siblings (same ``run_index``
    ordering preserved). ``status`` is ``done`` when the run emitted a summary,
    ``truncated`` when it was cut off (no summary on a finished task), or
    ``running`` while still live.
    """

    worker_name: str
    run_index: int = 0
    status: Literal["done", "truncated", "running"] = "done"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    subtask: Optional[str] = None
    blocks: List[Block] = Field(default_factory=list)
    sub_plan_ids: List[str] = Field(default_factory=list)


class TurnNode(BaseModel):
    """One main-agent turn: an assistant response plus the tool results that
    answered it, with any worker runs it spawned nested inside."""

    index: int
    agent: str = "main_agent"
    blocks: List[Block] = Field(default_factory=list)
    worker_runs: List[WorkerRun] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Live context windows (Context panel)
# --------------------------------------------------------------------------


class ContextMessage(BaseModel):
    """One message currently in an agent's LLM context window (post-rollback)."""

    role: str
    blocks: List[Block] = Field(default_factory=list)


class LiveContext(BaseModel):
    """The real context window of one agent run right now: the post-rollback
    ``message_history`` actually fed to the LLM (system prompt included).

    The main agent and every active worker each produce one; the Context panel
    shows the active ones side by side. ``token_estimate`` is a char-based
    heuristic (``ceil(char_count / 4)``)."""

    agent: str
    run_index: int = 0
    status: Literal["done", "truncated", "running"] = "running"
    messages: List[ContextMessage] = Field(default_factory=list)
    char_count: int = 0
    token_estimate: int = 0
    is_active: bool = False


# --------------------------------------------------------------------------
# Root
# --------------------------------------------------------------------------


class Trajectory(BaseModel):
    """The authoritative render model for one task, derived from its events."""

    task_id: str = ""
    status: str = "completed"
    current_turn: int = 0
    step_count: int = 0
    final_answer: Optional[str] = None
    summary: Optional[str] = None
    error: Optional[str] = None
    turns: List[TurnNode] = Field(default_factory=list)
    plan: List[PlanItem] = Field(default_factory=list)
    # Context panel: one window per agent run; active ones shown live.
    contexts: List[LiveContext] = Field(default_factory=list)
    # Sum of token_estimate over active contexts (or main's last run when idle)
    # — shown on the Context panel toggle badge even while the panel is closed.
    context_tokens: int = 0
    truncated: bool = False
    # Highest event seq folded in — the ``since`` cursor for SSE incremental.
    last_seq: int = 0
    last_event_at: str | None = None
    worker_retries: int = 0
    checkpoint_failed: bool = False
    run_id: str | None = None
