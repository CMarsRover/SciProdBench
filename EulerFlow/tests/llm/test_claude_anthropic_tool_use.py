# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Claude tool_use blocks are folded into the <use_mcp_tool> text protocol."""

from __future__ import annotations

from types import SimpleNamespace as NS

from miroflow.llm.claude_anthropic import ClaudeAnthropicClient
from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls


def _process(*blocks):
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    return client.process_llm_response(NS(content=list(blocks)))


def _calls(text):
    calls = parse_llm_response_for_tool_calls(text)
    return calls[0] if isinstance(calls, tuple) else calls


def test_use_mcp_tool_block_becomes_parseable_text():
    text, invalid, message = _process(
        NS(type="text", text="Switching to compute."),
        NS(
            type="tool_use",
            id="t1",
            name="use_mcp_tool",
            input={"server_name": "tool-code-sandbox", "tool_name": "create_sandbox", "arguments": {}},
        ),
    )
    assert not invalid
    assert text.startswith("Switching to compute.")
    assert [(c["server_name"], c["tool_name"]) for c in _calls(text)] == [
        ("tool-code-sandbox", "create_sandbox")
    ]
    assert message["content"] == [{"type": "text", "text": text}]


def test_tool_use_only_reply_is_not_empty():
    text, invalid, _ = _process(
        NS(
            type="tool_use",
            id="t2",
            name="use_mcp_tool",
            input={
                "server_name": "agent-worker",
                "tool_name": "execute_subtask",
                "arguments": {"subtask": "Plan item ID: 0 — 文献检索"},
            },
        )
    )
    calls = _calls(text)
    assert calls[0]["tool_name"] == "execute_subtask"
    assert "文献检索" in str(calls[0]["arguments"])


def test_qualified_tool_name_is_split():
    text, _, _ = _process(
        NS(type="tool_use", id="t3", name="agent-worker::execute_subtask", input={"subtask": "x"})
    )
    assert [(c["server_name"], c["tool_name"]) for c in _calls(text)] == [
        ("agent-worker", "execute_subtask")
    ]
    xml = (
        "<use_mcp_tool>\n<server_name></server_name>\n"
        "<tool_name>compute-worker::execute_subtask</tool_name>\n"
        '<arguments>{"subtask": "y"}</arguments>\n</use_mcp_tool>'
    )
    assert [(c["server_name"], c["tool_name"]) for c in _calls(xml)] == [
        ("compute-worker", "execute_subtask")
    ]
