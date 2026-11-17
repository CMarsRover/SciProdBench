# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Native tool calling for ClaudeAnthropicClient (native_tool_calls: true)."""

from __future__ import annotations

from types import SimpleNamespace as NS

from omegaconf import OmegaConf

from miroflow.llm.claude_anthropic import ClaudeAnthropicClient, _repair_tool_pairing

TOOL_DEFS = [
    {
        "name": "tool-code-sandbox",
        "tools": [
            {
                "name": "run_python_code",
                "description": "Run code.",
                "schema": {"type": "object", "properties": {"code_block": {"type": "string"}}},
            }
        ],
    },
    {"name": "agent-worker", "tools": [{"name": "execute_subtask", "description": "d", "schema": {}}]},
]


def _client(native=True):
    client = ClaudeAnthropicClient.__new__(ClaudeAnthropicClient)
    client.cfg = OmegaConf.create({"native_tool_calls": native})
    client.tool_definitions = TOOL_DEFS
    return client


def _reply(*blocks):
    return NS(content=list(blocks))


def test_tools_declared_with_server_prefixed_names():
    tools = _client()._native_tools(TOOL_DEFS)
    assert [t["name"] for t in tools] == [
        "tool-code-sandbox__run_python_code",
        "agent-worker__execute_subtask",
    ]
    assert tools[1]["input_schema"] == {"type": "object", "properties": {}}


def test_tool_use_round_trip():
    client = _client()
    client._native_tools(TOOL_DEFS)
    reply = _reply(
        NS(type="text", text="Running it."),
        NS(type="tool_use", id="tu_1", name="tool-code-sandbox__run_python_code", input={"code_block": "1+1"}),
        NS(type="tool_use", id="tu_2", name="agent-worker__execute_subtask", input={"subtask": "s"}),
    )
    text, invalid, assistant = client.process_llm_response(reply)
    assert not invalid and text == "Running it."
    calls, bad = client.extract_tool_calls_info(reply, text)
    assert [(c["server_name"], c["tool_name"], c["id"]) for c in calls] == [
        ("tool-code-sandbox", "run_python_code", "tu_1"),
        ("agent-worker", "execute_subtask", "tu_2"),
    ]
    history = client.update_message_history(
        [{"role": "user", "content": "task"}, assistant],
        [("tu_1", {"type": "text", "text": "2"}), ("tu_2", {"type": "text", "text": "report"})],
    )
    assert history[-1]["content"] == [
        {"type": "tool_result", "tool_use_id": "tu_1", "content": "2"},
        {"type": "tool_result", "tool_use_id": "tu_2", "content": "report"},
    ]


def _tool_use(tid):
    return {"role": "assistant", "content": [{"type": "tool_use", "id": tid, "name": "x__y", "input": {}}]}


def test_repair_fills_missing_results_and_merges_nudges():
    msgs = [
        {"role": "user", "content": "task"},
        _tool_use("a"),
        {"role": "user", "content": "Harbor scores only /app/report.md ..."},  # middleware nudge
    ]
    out = _repair_tool_pairing(msgs)
    assert out[2]["role"] == "user"
    assert out[2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "a",
        "content": "No result: this tool call was not executed.",
    }
    assert out[2]["content"][1]["text"].startswith("Harbor scores")


def test_repair_handles_trimmed_results_and_orphans():
    msgs = [
        {"role": "user", "content": "task"},
        _tool_use("a"),
        {"role": "user", "content": "Tool result is omitted to save tokens."},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "zz", "content": "old"}]},
    ]
    out = _repair_tool_pairing(msgs)
    assert len(out) == 3  # consecutive user turns merged
    blocks = out[2]["content"]
    assert blocks[0] == {"type": "tool_result", "tool_use_id": "a", "content": "Tool result is omitted to save tokens."}
    assert all(b.get("tool_use_id") != "zz" for b in blocks)


def test_repair_merges_back_to_back_assistant_turns():
    out = _repair_tool_pairing(
        [{"role": "user", "content": "task"}, _tool_use("a"), _tool_use("b"), {"role": "user", "content": "go"}]
    )
    assert [m["role"] for m in out] == ["user", "assistant", "user"]
    assert [b.get("tool_use_id") for b in out[2]["content"][:2]] == ["a", "b"]


def test_text_mode_unchanged():
    client = _client(native=False)
    text, _, assistant = client.process_llm_response(
        _reply(NS(type="tool_use", id="t", name="use_mcp_tool",
                  input={"server_name": "agent-worker", "tool_name": "execute_subtask", "arguments": {"subtask": "s"}}))
    )
    assert "<use_mcp_tool>" in text and assistant["content"][0]["type"] == "text"
