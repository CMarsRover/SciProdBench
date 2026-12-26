# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Build the authoritative :class:`Trajectory` tree from the canonical event
stream.

This is the **single** builder shared by every consumer: the live SSE view, the
persisted refresh view and the HTML export all call it, so running display,
page refresh and export are guaranteed identical (root-cause fix for the
"refresh loses trajectory" / "export differs" bugs).

Event shapes (see ``miroflow/logging/task_tracer.py``):

- ``agent_run`` start ``{subtask}`` / end ``{status, summary, summary_prompt}``
- ``message`` append ``{role, content}`` / pop ``{}``  (content = raw block list)
- ``plan`` ``{items}``

The structure comes from ``seq`` ordering (worker runs are slotted into the main
turn whose assistant message immediately precedes them); ``parent_span_id`` is a
bonus signal but is only populated when span_start step events were recorded, so
``seq`` is the primary one.
"""

from __future__ import annotations

import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

from ..models.task import PlanItem
from ..models.trajectory import (
    Block,
    ContextMessage,
    LiveContext,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    Trajectory,
    TurnNode,
    WorkerRun,
)

MAIN_AGENT = "main_agent"

# Plain user/system messages carrying these markers are framework prompts, not
# part of the narrative — kept out of turns (they still appear in the raw
# Context panel). Ported from the old frontend ``isInternalPromptMessage``.
_INTERNAL_MARKERS = (
    "EXECUTION MODEL",
    "You are a research orchestrator",
    "You are a research worker executing a focused subtask",
    "## Research Plan",
    "### Execution Sequence",
)


def _ev(ev: Any, field: str, default: Any = None) -> Any:
    """Read a field from an Event model or a plain dict (disk JSON)."""
    if isinstance(ev, dict):
        return ev.get(field, default)
    return getattr(ev, field, default)


def _content_to_blocks(content: Any) -> List[Block]:
    """Normalise a message ``content`` (str or block list) into typed Blocks.

    Unknown block types degrade to a TextBlock JSON dump so no information is
    silently dropped."""
    if content is None:
        return []
    if isinstance(content, str):
        return [TextBlock(text=content)] if content else []
    if isinstance(content, list):
        blocks: List[Block] = []
        for item in content:
            if not isinstance(item, dict):
                blocks.append(TextBlock(text=str(item)))
                continue
            t = item.get("type")
            if t == "text":
                blocks.append(TextBlock(text=item.get("text", "") or ""))
            elif t == "thinking":
                blocks.append(ThinkingBlock(thinking=item.get("thinking", "") or ""))
            elif t == "tool_use":
                blocks.append(
                    ToolUseBlock(
                        id=item.get("id"),
                        name=item.get("name", "") or "",
                        input=item.get("input") or {},
                    )
                )
            elif t == "tool_result":
                blocks.append(
                    ToolResultBlock(
                        tool_use_id=item.get("tool_use_id"),
                        content=item.get("content", ""),
                        is_error=bool(item.get("is_error", False)),
                    )
                )
            else:
                blocks.append(TextBlock(text=json.dumps(item, ensure_ascii=False)))
        return blocks
    return [TextBlock(text=str(content))]


# --------------------------------------------------------------------------
# Text-protocol normalisation
#
# OpenAI-compatible clients (OpenRouter / GPT5 / MiroThinker) do not use
# Anthropic-native content blocks. A tool *call* is ``<use_mcp_tool>`` XML inside
# the assistant's string content, and the tool *results* are flattened into one
# user text message ("I have processed N valid tool calls... Valid tool call i
# result:\n{...}"). The builder/frontend expect structured ``tool_use`` /
# ``tool_result`` blocks, so we reconstruct them here as a projection (turn/tool
# is a build_trajectory concept, not a storage one). Native block lists, plain
# final answers and framework prompts all pass through untouched.
# --------------------------------------------------------------------------

# Same complete pattern the harness parser uses (parsing_utils.py) — here only to
# strip the tool blocks back out of the assistant text to recover the prose.
_FULL_MCP_RE = re.compile(
    r"<use_mcp_tool[^>]*?>\s*<server_name[^>]*?>(.*?)</server_name>\s*"
    r"<tool_name[^>]*?>(.*?)</tool_name>\s*<arguments[^>]*?>\s*([\s\S]*?)\s*"
    r"</arguments>\s*</use_mcp_tool>",
    re.DOTALL | re.IGNORECASE,
)

# Per-result markers in a multi-call result message.
_RESULT_MARKER_RE = re.compile(r"(?m)^(Valid|Failed) tool call (\d+) result:[ \t]*\n?")


def _looks_error(text: str) -> bool:
    """Heuristic for a tool-level failure string (tool_utils.format_tool_result)."""
    return text.startswith("Tool call to ") and "failed. Error:" in text


def _parse_assistant_tool_calls(text: str, seq: int) -> Optional[Tuple[List[dict], List[str]]]:
    """Split a text-protocol assistant message into prose + ``tool_use`` blocks.

    Reuses the harness' own ``parse_llm_response_for_tool_calls`` so the number
    and order of extracted calls is byte-identical to what the harness actually
    executed (and therefore to the result segments). Returns ``None`` when there
    are no tool calls, so plain answers stay as text. Never raises."""
    if "<use_mcp_tool" not in text.lower():
        return None

    tool_calls: List[dict] = []
    try:
        from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls

        tool_calls, _bad = parse_llm_response_for_tool_calls(text)
    except Exception:
        # Fall back to a plain structural scan so the builder never crashes.
        for m in _FULL_MCP_RE.finditer(text):
            args_raw = m.group(3).strip()
            try:
                args: Any = json.loads(args_raw)
            except Exception:
                args = {"_raw": args_raw} if args_raw else {}
            tool_calls.append({"tool_name": m.group(2).strip(), "arguments": args})

    if not tool_calls:
        return None

    blocks: List[dict] = []
    prose = _FULL_MCP_RE.sub("", text).strip()
    if prose:
        blocks.append({"type": "text", "text": prose})

    ids: List[str] = []
    for i, tc in enumerate(tool_calls):
        cid = f"c{seq}_{i}"
        ids.append(cid)
        args = tc.get("arguments")
        blocks.append(
            {
                "type": "tool_use",
                "id": cid,
                "name": tc.get("tool_name", "") or "",
                "input": args if isinstance(args, dict) else {"_raw": args},
            }
        )
    return blocks, ids


def _unwrap_result_text(content: Any) -> Optional[str]:
    """Flatten a tool-result message's content to text. ``None`` when the content
    is already a structured block list (native path) — left untouched."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        if all(isinstance(b, dict) and b.get("type") == "text" for b in content):
            return "".join(b.get("text", "") or "" for b in content)
        return None
    return None


def _split_tool_results(text: str, tool_ids: List[str]) -> List[dict]:
    """Split a flattened tool-result message into ``tool_result`` blocks, paired
    to the assistant's tool calls by order."""
    k = len(tool_ids)
    if k <= 1:
        return [
            {
                "type": "tool_result",
                "tool_use_id": tool_ids[0] if tool_ids else None,
                "content": text,
                "is_error": _looks_error(text),
            }
        ]

    marks = list(_RESULT_MARKER_RE.finditer(text))
    if not marks:
        # Unexpected for k > 1, but degrade gracefully: whole text → first call.
        return [
            {"type": "tool_result", "tool_use_id": tool_ids[0], "content": text, "is_error": _looks_error(text)}
        ]

    out: List[dict] = []
    for idx, m in enumerate(marks):
        start = m.end()
        end = marks[idx + 1].start() if idx + 1 < len(marks) else len(text)
        body = text[start:end].strip()
        if m.group(1) == "Failed":
            out.append({"type": "tool_result", "tool_use_id": None, "content": body, "is_error": True})
            continue
        n = int(m.group(2))
        tid = tool_ids[n - 1] if 1 <= n <= k else None
        out.append({"type": "tool_result", "tool_use_id": tid, "content": body, "is_error": _looks_error(body)})
    return out


def _normalize_text_protocol_messages(
    msgs: List[Tuple[int, str, Any]]
) -> List[Tuple[int, str, Any]]:
    """Rewrite text-protocol assistant/result message pairs into structured
    block lists so the narrative renders rich tool cards. Returns a new list;
    native block lists, final-answer text and framework prompts pass through."""
    out: List[Tuple[int, str, Any]] = []
    i = 0
    n = len(msgs)
    while i < n:
        seq, role, content = msgs[i]
        if role == "assistant" and isinstance(content, str):
            parsed = _parse_assistant_tool_calls(content, seq)
            if parsed is not None:
                blocks, ids = parsed
                out.append((seq, role, blocks))
                # Try to consume the next message as this call's results.
                if i + 1 < n:
                    nseq, nrole, ncontent = msgs[i + 1]
                    if nrole in ("user", "tool"):
                        res_text = _unwrap_result_text(ncontent)
                        if res_text is not None:
                            multi = len(ids) > 1
                            ok = (
                                ("Valid tool call 1 result:" in res_text)
                                if multi
                                else not _is_internal_text(res_text)
                            )
                            if ok:
                                out.append((nseq, nrole, _split_tool_results(res_text, ids)))
                                i += 2
                                continue
                i += 1
                continue
        out.append((seq, role, content))
        i += 1
    return out


def _blocks_text(blocks: List[Block]) -> str:
    """Flatten blocks to text for char/token estimation."""
    parts: List[str] = []
    for b in blocks:
        if isinstance(b, TextBlock):
            parts.append(b.text)
        elif isinstance(b, ThinkingBlock):
            parts.append(b.thinking)
        elif isinstance(b, ToolUseBlock):
            parts.append(b.name)
            try:
                parts.append(json.dumps(b.input, ensure_ascii=False))
            except Exception:
                parts.append(str(b.input))
        elif isinstance(b, ToolResultBlock):
            parts.append(
                b.content if isinstance(b.content, str) else json.dumps(b.content, ensure_ascii=False, default=str)
            )
    return "\n".join(p for p in parts if p)


def _is_internal_text(text: str) -> bool:
    return any(m in text for m in _INTERNAL_MARKERS)


# --------------------------------------------------------------------------
# Replay
# --------------------------------------------------------------------------


class _Run:
    __slots__ = (
        "agent",
        "run_index",
        "start_seq",
        "started_at",
        "completed_at",
        "end_seq",
        "has_end",
        "subtask",
        "msgs",
    )

    def __init__(self, agent: str, run_index: int, start_seq: int, started_at: Any):
        self.agent = agent
        self.run_index = run_index
        self.start_seq = start_seq
        self.started_at = started_at
        self.completed_at: Any = None
        self.end_seq: Optional[int] = None
        self.has_end = False
        self.subtask = ""
        # (seq, role, content) — content kept raw for later block conversion
        self.msgs: List[Tuple[int, str, Any]] = []


def _replay(events: List[Any]) -> Tuple[Dict[Tuple[str, int], _Run], List[Tuple[str, int]], List[Any], int]:
    """Replay the event stream into per-(agent, run_index) runs.

    Returns (runs, creation_order, latest_plan_items, last_seq). ``msgs`` holds
    the post-rollback message_history (pop removes the last appended message).
    """
    runs: Dict[Tuple[str, int], _Run] = {}
    order: List[Tuple[str, int]] = []
    latest_plan: List[Any] = []
    last_seq = 0

    def _ensure(agent: Any, ri: Any, seq: int, ts: Any) -> _Run:
        rk = (agent, ri if isinstance(ri, int) else 0)
        if rk not in runs:
            runs[rk] = _Run(rk[0], rk[1], seq, ts)
            order.append(rk)
        return runs[rk]

    for ev in sorted(events or [], key=lambda e: _ev(e, "seq", 0) or 0):
        kind = _ev(ev, "kind")
        agent = _ev(ev, "agent")
        ri = _ev(ev, "run_index")
        phase = _ev(ev, "phase")
        seq = _ev(ev, "seq", 0) or 0
        ts = _ev(ev, "ts")
        payload = _ev(ev, "payload") or {}
        last_seq = max(last_seq, seq)

        if kind == "plan":
            items = payload.get("items")
            if items:
                latest_plan = items
            continue

        if kind == "agent_run" and phase == "start":
            run = _ensure(agent, ri, seq, ts)
            run.subtask = payload.get("subtask", "") or run.subtask
        elif kind == "message" and phase == "append":
            run = _ensure(agent, ri, seq, ts)
            run.msgs.append((seq, payload.get("role"), payload.get("content")))
        elif kind == "message" and phase == "pop":
            run = _ensure(agent, ri, seq, ts)
            if run.msgs:
                run.msgs.pop()
        elif kind == "agent_run" and phase == "end":
            run = _ensure(agent, ri, seq, ts)
            run.has_end = True
            run.end_seq = seq
            run.completed_at = ts

    return runs, order, latest_plan, last_seq


def _run_status(run: _Run, task_running: bool) -> str:
    if run.has_end:
        return "done"
    return "running" if task_running else "truncated"


# --------------------------------------------------------------------------
# Turns + worker nesting
# --------------------------------------------------------------------------


def _build_turns(main_msgs: List[Tuple[int, str, Any]]) -> Tuple[List[TurnNode], List[int]]:
    """Group the main agent's message_history into narrative turns.

    A turn = one assistant message + the tool-result user messages that follow
    it. The leading system message, the first plain user (task) message and
    framework-prompt user messages are kept out of the narrative (they live in
    the Context panel). Returns (turns, turn_assistant_seqs)."""
    turns: List[TurnNode] = []
    turn_seqs: List[int] = []
    first_user_skipped = False

    for seq, role, content in main_msgs:
        if role == "system":
            continue
        blocks = _content_to_blocks(content)
        if role == "assistant":
            turns.append(TurnNode(index=len(turns), blocks=list(blocks)))
            turn_seqs.append(seq)
            continue
        # user / tool role
        has_tool_result = any(isinstance(b, ToolResultBlock) for b in blocks)
        if has_tool_result:
            if turns:
                turns[-1].blocks.extend(blocks)
            else:
                turns.append(TurnNode(index=len(turns), blocks=list(blocks)))
                turn_seqs.append(seq)
            continue
        # plain user text: skip the first (task prompt) and framework prompts
        if not first_user_skipped:
            first_user_skipped = True
            continue
        if _is_internal_text(_blocks_text(blocks)):
            continue
        # genuine follow-up user message → its own turn so it is not lost
        turns.append(TurnNode(index=len(turns), blocks=list(blocks)))
        turn_seqs.append(seq)

    return turns, turn_seqs


def _worker_blocks(msgs: List[Tuple[int, str, Any]]) -> List[Block]:
    """Flatten a worker run's message_history into a readable transcript
    (assistant blocks + tool results), skipping its system + subtask prompt."""
    blocks: List[Block] = []
    first_user_skipped = False
    for _seq, role, content in msgs:
        if role == "system":
            continue
        bs = _content_to_blocks(content)
        if role == "assistant":
            blocks.extend(bs)
            continue
        has_tool_result = any(isinstance(b, ToolResultBlock) for b in bs)
        if has_tool_result:
            blocks.extend(bs)
            continue
        if not first_user_skipped:
            first_user_skipped = True
            continue
        if _is_internal_text(_blocks_text(bs)):
            continue
        blocks.extend(bs)
    return blocks


def _assign_turn_index(worker_start_seq: int, turn_seqs: List[int]) -> Optional[int]:
    """The main turn that spawned a worker = the latest assistant turn whose seq
    precedes the worker's start."""
    best: Optional[int] = None
    for idx, s in enumerate(turn_seqs):
        if s <= worker_start_seq:
            best = idx
    if best is None and turn_seqs:
        return 0
    return best


# --------------------------------------------------------------------------
# Public builder
# --------------------------------------------------------------------------


def build_trajectory(
    events: List[Any],
    plan_items: Optional[List[Any]] = None,
    *,
    task_id: str = "",
    status: str = "completed",
    final_answer: Optional[str] = None,
    summary: Optional[str] = None,
    error: Optional[str] = None,
    step_count: int = 0,
) -> Trajectory:
    """Build a :class:`Trajectory` from the canonical event stream.

    ``plan_items`` (from ``plan.json``) takes precedence over any plan events;
    pass ``None`` to fall back to the latest ``plan`` event.
    """
    task_running = status in ("running", "pending")
    runs, order, plan_events, last_seq = _replay(events)

    # --- choose the main run (normally a single run_index 0) ---
    main_keys = [rk for rk in order if rk[0] == MAIN_AGENT]
    main_key = max(main_keys, key=lambda rk: len(runs[rk].msgs), default=None)
    main_msgs = runs[main_key].msgs if main_key else []

    turns, turn_seqs = _build_turns(_normalize_text_protocol_messages(main_msgs))

    # --- nest worker runs into the turn that spawned them (by seq) ---
    truncated = False
    for rk in order:
        agent, ri = rk
        if agent == MAIN_AGENT or agent is None:
            continue
        run = runs[rk]
        wstatus = _run_status(run, task_running)
        if wstatus == "truncated":
            truncated = True
        wr = WorkerRun(
            worker_name=agent,
            run_index=ri,
            status=wstatus,
            started_at=run.started_at,
            completed_at=run.completed_at,
            subtask=run.subtask or None,
            blocks=_worker_blocks(_normalize_text_protocol_messages(run.msgs)),
        )
        idx = _assign_turn_index(run.start_seq, turn_seqs)
        if idx is None:
            # No main turns yet (worker-only / pre-turn) — create a holder turn.
            turns.append(TurnNode(index=len(turns)))
            turn_seqs.append(run.start_seq)
            idx = len(turns) - 1
        turns[idx].worker_runs.append(wr)

    # keep parallel siblings ordered by (start_seq, run_index)
    for t in turns:
        t.worker_runs.sort(key=lambda w: (w.run_index,))

    # --- contexts (Context panel): one window per run, post-rollback ---
    contexts: List[LiveContext] = []
    main_last_tokens = 0
    active_tokens = 0
    for rk in order:
        agent, ri = rk
        run = runs[rk]
        msgs = [
            ContextMessage(role=role or "", blocks=_content_to_blocks(content))
            for _seq, role, content in run.msgs
        ]
        char_count = sum(len(_blocks_text(m.blocks)) for m in msgs)
        token_estimate = int(math.ceil(char_count / 4)) if char_count else 0
        is_active = task_running and not run.has_end and bool(run.msgs or run.start_seq)
        contexts.append(
            LiveContext(
                agent=agent or "",
                run_index=ri,
                status=_run_status(run, task_running),
                messages=msgs,
                char_count=char_count,
                token_estimate=token_estimate,
                is_active=is_active,
            )
        )
        if is_active:
            active_tokens += token_estimate
        if agent == MAIN_AGENT:
            main_last_tokens = token_estimate

    context_tokens = active_tokens if active_tokens else main_last_tokens

    # --- plan: plan.json wins, else latest plan event ---
    raw_plan = plan_items if plan_items is not None else plan_events
    plan: List[PlanItem] = []
    for item in raw_plan or []:
        try:
            plan.append(item if isinstance(item, PlanItem) else PlanItem(**item))
        except Exception:
            continue

    return Trajectory(
        task_id=task_id,
        status=status,
        current_turn=len(turns),
        step_count=step_count or last_seq,
        final_answer=final_answer,
        summary=summary,
        error=error,
        turns=turns,
        plan=plan,
        contexts=contexts,
        context_tokens=context_tokens,
        truncated=truncated,
        last_seq=last_seq,
        last_event_at=(str(_ev(events[-1], "ts") or "") or None) if events else None,
    )


# --------------------------------------------------------------------------
# Legacy fallback (pre-event-sourcing logs)
# --------------------------------------------------------------------------


def synthesize_events_from_legacy(agent_states: Dict[str, Any]) -> List[dict]:
    """Build a synthetic event stream from a legacy ``agent_states`` dict so old
    logs (no ``events``) render through the same builder.

    Main agent first, then workers (each slotted after the main turns). Ordering
    is best-effort — legacy logs lack per-message seq — but it never crashes and
    keeps the same tree/context structure as live."""
    events: List[dict] = []
    seq = 0

    def _emit(**kw):
        nonlocal seq
        seq += 1
        kw["seq"] = seq
        events.append(kw)

    def _emit_agent(agent: str, entry: Any):
        state = entry.get("state", {}) if isinstance(entry, dict) else {}
        ri = 0
        _emit(kind="agent_run", phase="start", agent=agent, run_index=ri, payload={})
        for m in state.get("message_history", []) or []:
            if isinstance(m, dict):
                _emit(
                    kind="message",
                    phase="append",
                    agent=agent,
                    run_index=ri,
                    payload={"role": m.get("role"), "content": m.get("content")},
                )
        if state.get("summary"):
            _emit(
                kind="agent_run",
                phase="end",
                agent=agent,
                run_index=ri,
                payload={"status": "done", "summary": state.get("summary")},
            )

    if MAIN_AGENT in agent_states:
        _emit_agent(MAIN_AGENT, agent_states[MAIN_AGENT])
    for name, entry in agent_states.items():
        if name == MAIN_AGENT:
            continue
        _emit_agent(name, entry)
    return events
