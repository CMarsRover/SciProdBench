# SPDX-FileCopyrightText: 2026 SciProdBench
#
# SPDX-License-Identifier: Apache-2.0

"""How tool calls are exchanged with a model — a configuration, not code.

A tool protocol is a file under ``config/tool_protocol/``:

    name: text | native
    native: false | true      # declare the tools to the API?
    instructions: |           # the tool section of the system prompt (Jinja,
      ...                     # gets ``mcp_server_definitions``)

An LLM config selects one with ``tool_protocol: text`` (the default),
``tool_protocol: native`` or a path to such a file. A prompt template inserts
the section with ``{{ tool_use_instructions }}`` and says nothing about the
call format itself, so the same prompt serves both protocols.

``text``    The request declares no tools. The model writes ``<use_mcp_tool>``
            blocks in its reply, which miroflow/utils/parsing_utils.py parses;
            results go back as plain user text.
``native``  The request declares the tools; calls and results travel in the
            API's own structures. In the message history they are kept as
            ``tool_use`` / ``tool_result`` blocks whatever the provider; a
            client converts them to its wire format when it sends a request.

This module also holds what the native protocol needs on every provider: tool
naming, history repair, and the conversion to OpenAI chat-completions messages.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, StrictUndefined
from omegaconf import OmegaConf

PROTOCOL_DIR = Path(__file__).resolve().parents[2] / "config" / "tool_protocol"
DEFAULT_PROTOCOL = "text"

NATIVE_SEP = "__"
MISSING_RESULT = "No result: this tool call was not executed."
# What LLMClientBase._remove_tool_result_from_messages leaves in place of an old result.
_OMITTED_PREFIX = "Tool result is omitted"


@dataclass(frozen=True)
class ToolProtocol:
    name: str
    native: bool
    instructions: str


@lru_cache(maxsize=None)
def load_tool_protocol(spec: str = DEFAULT_PROTOCOL) -> ToolProtocol:
    """``text`` / ``native`` (a file in config/tool_protocol/) or a path to a protocol file."""
    spec = str(spec or DEFAULT_PROTOCOL)
    candidates = [PROTOCOL_DIR / f"{spec}.yaml", Path(spec), PROTOCOL_DIR.parents[1] / spec]
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        known = sorted(p.stem for p in PROTOCOL_DIR.glob("*.yaml"))
        raise FileNotFoundError(f"Unknown tool protocol {spec!r}: expected one of {known} or a path to a protocol file")
    cfg = OmegaConf.to_container(OmegaConf.load(path))
    missing = {"native", "instructions"} - set(cfg)
    if missing:
        raise ValueError(f"Tool protocol file {path} lacks {sorted(missing)}")
    return ToolProtocol(name=str(cfg.get("name", path.stem)), native=bool(cfg["native"]), instructions=str(cfg["instructions"]))


def resolve_tool_protocol(llm_cfg) -> ToolProtocol:
    """The protocol an LLM config asks for.

    ``native_tool_calls: true`` is the earlier spelling of ``tool_protocol: native``.
    """
    spec = llm_cfg.get("tool_protocol", None) if llm_cfg is not None else None
    if spec is None:
        legacy = bool(llm_cfg.get("native_tool_calls", False)) if llm_cfg is not None else False
        spec = "native" if legacy else DEFAULT_PROTOCOL
    return load_tool_protocol(str(spec))


def render_tool_instructions(protocol: ToolProtocol, mcp_server_definitions) -> str:
    """The tool section of a system prompt for this protocol."""
    template = Environment(undefined=StrictUndefined).from_string(protocol.instructions)
    return template.render(mcp_server_definitions=mcp_server_definitions).strip()


# ── native protocol: naming ──────────────────────────────────────────────────


def native_tool_name(server: str, tool: str) -> str:
    """``<server>__<tool>``; API tool names must match ^[a-zA-Z0-9_-]{1,64}$."""
    return re.sub(r"[^a-zA-Z0-9_-]", "_", f"{server}{NATIVE_SEP}{tool}")[:64]


def native_tool_specs(tool_definitions) -> tuple[list[dict], dict[str, tuple[str, str]]]:
    """Provider-neutral tool declarations, and the way back from a declared name.

    Returns ([{name, description, schema}], {name: (server, tool)}).
    """
    specs, names = [], {}
    for server in tool_definitions or []:
        for tool in server.get("tools", []):
            name = native_tool_name(server["name"], tool["name"])
            names[name] = (server["name"], tool["name"])
            schema = dict(tool.get("schema") or {})
            schema.setdefault("type", "object")
            schema.setdefault("properties", {})
            specs.append({"name": name, "description": (tool.get("description") or "")[:10_000], "schema": schema})
    return specs, names


def split_native_name(name: str, names: dict[str, tuple[str, str]] | None = None) -> tuple[str, str]:
    """(server, tool) of a name the model called."""
    mapped = (names or {}).get(name)
    if mapped:
        return mapped
    for sep in ("::", NATIVE_SEP):
        if sep in name:
            server, _, tool = name.rpartition(sep)
            return server, tool
    return "", name


# ── native protocol: history ─────────────────────────────────────────────────


def as_blocks(content) -> list[dict]:
    if isinstance(content, list):
        return [dict(b) for b in content]
    return [{"type": "text", "text": str(content or "")}]


def block_text(block: dict) -> str:
    if block.get("type") == "text":
        return block.get("text", "")
    if block.get("type") == "tool_result":
        inner = block.get("content", "")
        if isinstance(inner, list):
            return "\n".join(b.get("text", "") for b in inner if isinstance(b, dict))
        return str(inner)
    return ""


def repair_tool_pairing(messages: list[dict]) -> list[dict]:
    """Make a history valid for an API in native tool mode.

    Every assistant tool_use must be answered by a tool_result in the next user
    turn. Middleware can break that (a nudge appended after a tool-calling
    reply, a call dropped before execution, an old result trimmed to a plain
    string, an assistant turn popped on retry), so missing results are filled,
    orphaned results become text, and consecutive same-role turns are merged.
    Keys other than role and content (e.g. a provider's reasoning) are kept.
    """
    merged: list[dict] = []
    for msg in messages:
        blocks = as_blocks(msg.get("content"))
        if merged and merged[-1]["role"] == msg["role"]:
            merged[-1]["content"].extend(blocks)
        else:
            merged.append({**msg, "content": blocks})

    repaired: list[dict] = []
    pending: list[str] = []
    for msg in merged:
        blocks = msg["content"]
        if msg["role"] == "user":
            answered = {b.get("tool_use_id") for b in blocks if b.get("type") == "tool_result"}
            results, other = [], []
            for b in blocks:
                if b.get("type") == "tool_result" and b.get("tool_use_id") not in pending:
                    other.append({"type": "text", "text": block_text(b)})
                elif b.get("type") == "tool_result":
                    results.append(b)
                else:
                    other.append(b)
            omitted = [
                b.get("text", "")
                for b in blocks
                if b.get("type") == "text" and b.get("text", "").startswith(_OMITTED_PREFIX)
            ]
            filler = omitted[0] if omitted else MISSING_RESULT
            results += [
                {"type": "tool_result", "tool_use_id": tid, "content": filler} for tid in pending if tid not in answered
            ]
            other = [b for b in other if b.get("type") != "text" or b.get("text")]
            blocks = results + (other or ([] if results else [{"type": "text", "text": " "}]))
            pending = []
        else:
            if pending:  # assistant follows an unanswered assistant: answer first
                repaired.append(
                    {
                        "role": "user",
                        "content": [{"type": "tool_result", "tool_use_id": tid, "content": MISSING_RESULT} for tid in pending],
                    }
                )
            pending = [b["id"] for b in blocks if b.get("type") == "tool_use"]
            blocks = [b for b in blocks if b.get("type") != "text" or b.get("text")] or [{"type": "text", "text": " "}]
        repaired.append({**msg, "content": blocks})
    return repaired


def flatten_tool_blocks(messages: list[dict]) -> list[dict]:
    """Render tool_use / tool_result blocks as text (for a call that declares no tools)."""
    flat = []
    for msg in messages:
        parts = []
        for b in as_blocks(msg.get("content")):
            if b.get("type") == "tool_use":
                parts.append(f"[called {b.get('name')} with {json.dumps(b.get('input'), ensure_ascii=False)}]")
            elif b.get("type") in ("text", "tool_result"):
                parts.append(block_text(b))
        flat.append({"role": msg["role"], "content": [{"type": "text", "text": "\n".join(p for p in parts if p) or " "}]})
    return flat


def tool_results_message(tool_call_info, tool_calls_exceeded: bool = False, tool_use_ids=None) -> dict:
    """The user turn that carries tool results as tool_result blocks.

    ``tool_use_ids`` are the calls the preceding assistant turn made; a result for
    any other id (a failed parse, a call made in text) is passed as plain text.
    Without it every result with a real id becomes a tool_result — a stray one is
    turned into text by ``repair_tool_pairing`` when the request is built.
    """
    content = []
    for call_id, result in tool_call_info:
        text = result.get("text", "") if isinstance(result, dict) else str(result)
        paired = call_id in tool_use_ids if tool_use_ids is not None else bool(call_id) and call_id != "FAILED"
        if paired:
            content.append({"type": "tool_result", "tool_use_id": call_id, "content": text or " "})
        else:
            content.append({"type": "text", "text": text or " "})
    if tool_calls_exceeded:
        content.append({"type": "text", "text": "Too many tool calls in one turn; only the first ones were executed."})
    return {"role": "user", "content": content or [{"type": "text", "text": " "}]}


def append_tool_results(message_history: list[dict], tool_call_info, tool_calls_exceeded: bool = False) -> list[dict]:
    """Append the user turn that answers the last assistant turn's tool_use blocks."""
    last = message_history[-1] if message_history else {}
    tool_use_ids = {
        b.get("id")
        for b in (last.get("content") if last.get("role") == "assistant" else None) or []
        if isinstance(b, dict) and b.get("type") == "tool_use"
    }
    message_history.append(tool_results_message(tool_call_info, tool_calls_exceeded, tool_use_ids))
    return message_history


# ── native protocol: OpenAI chat-completions wire format ─────────────────────


def openai_tools(specs: list[dict]) -> list[dict]:
    return [
        {"type": "function", "function": {"name": s["name"], "description": s["description"], "parameters": s["schema"]}}
        for s in specs
    ]


def to_openai_messages(messages: list[dict]) -> list[dict]:
    """Block history → chat-completions messages.

    An assistant turn's tool_use blocks become ``tool_calls``; a user turn's
    tool_result blocks become ``tool`` messages, followed by a user message for
    whatever text the turn also carries. Expects a repaired history.
    """
    wire: list[dict] = []
    for msg in messages:
        role, content = msg["role"], msg.get("content")
        if role == "assistant":
            blocks = as_blocks(content)
            text = "\n\n".join(b.get("text", "") for b in blocks if b.get("type") == "text" and b.get("text", "").strip())
            out = {"role": "assistant", "content": text or None}
            calls = [
                {
                    "id": b["id"],
                    "type": "function",
                    "function": {"name": b["name"], "arguments": json.dumps(b.get("input") or {}, ensure_ascii=False)},
                }
                for b in blocks
                if b.get("type") == "tool_use"
            ]
            if calls:
                out["tool_calls"] = calls
            elif out["content"] is None:
                out["content"] = " "
            if msg.get("reasoning_content"):
                out["reasoning_content"] = msg["reasoning_content"]
            wire.append(out)
        elif role == "user" and isinstance(content, list) and any(b.get("type") == "tool_result" for b in content):
            rest = []
            for b in content:
                if b.get("type") == "tool_result":
                    wire.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": block_text(b) or " "})
                else:
                    rest.append(b)
            if rest:
                wire.append({"role": "user", "content": rest})
        else:
            wire.append(msg)
    return wire
