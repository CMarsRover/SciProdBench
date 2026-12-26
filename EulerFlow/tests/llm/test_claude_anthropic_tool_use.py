# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Preserve historical structured Claude blocks without synthesizing XML."""

from types import SimpleNamespace as NS

from miroflow.llm.claude_anthropic import ClaudeAnthropicClient


def test_mixed_text_and_tool_use_remain_separate():
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    reply = NS(content=[
        NS(type="text", text="Switching to compute."),
        NS(type="tool_use", id="t1", name="tool-code-sandbox__create_sandbox", input={}),
    ])
    text, invalid, message = client.process_llm_response(reply)
    assert not invalid and text == "Switching to compute."
    assert [b["type"] for b in message["content"]] == ["text", "tool_use"]
    calls, bad = client.extract_tool_calls_info(reply, text)
    assert bad == [] and calls[0]["server_name"] == "tool-code-sandbox"


def test_tool_only_reply_preserves_arguments_and_id():
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    args = {"subtask": "Plan item ID: 0 — 文献检索"}
    reply = NS(content=[NS(type="tool_use", id="t2", name="agent-worker::execute_subtask", input=args)])
    text, invalid, message = client.process_llm_response(reply)
    assert not invalid and text == "" and message["content"][0]["id"] == "t2"
    calls, bad = client.extract_tool_calls_info(reply, text)
    assert not bad and calls == [
        {"server_name": "agent-worker", "tool_name": "execute_subtask", "id": "t2", "arguments": args}
    ]


def test_text_is_not_parsed_for_additional_calls():
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    xml = (
        "<use_mcp_tool>\n<server_name>compute-worker</server_name>\n"
        "<tool_name>execute_subtask</tool_name>\n"
        '<arguments>{"subtask": "y"}</arguments>\n</use_mcp_tool>'
    )
    assert client.extract_tool_calls_info(NS(content=[NS(type="text", text=xml)]), xml) == ([], [])
