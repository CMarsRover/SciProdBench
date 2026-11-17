# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""Tool protocols as configuration: config/tool_protocol/, prompts, OpenAI-compatible client."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace as NS

import pytest
from jinja2 import Environment
from omegaconf import OmegaConf

from miroflow.llm.base import LLMClientBase
from miroflow.llm.gpt5_openai import GPT5OpenAIClient
from miroflow.llm.tool_protocol import (
    load_tool_protocol,
    render_tool_instructions,
    repair_tool_pairing,
    resolve_tool_protocol,
    to_openai_messages,
)
from miroflow.utils.prompt_utils import PromptManager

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
# prompt → the text protocol its config uses by default
PROMPTS = {
    "prompt_outer_deep_research_compute_harbor_phased": "text",
    "prompt_worker_deep_research": "text",
    "prompt_compute_worker_harbor": "text",
    "prompt_reviewer": "text",
    "prompt_baseline_search_code_harbor": "text_harbor",  # the single-agent Harbor baseline
}


# ── the protocol files ───────────────────────────────────────────────────────


def test_protocol_files():
    text, native = load_tool_protocol("text"), load_tool_protocol("native")
    assert (text.native, native.native) == (False, True)
    harbor = load_tool_protocol("text_harbor")
    assert not harbor.native and "<markdown>" in harbor.instructions  # long bodies as XML child tags
    assert "<use_mcp_tool>" in text.instructions and "<use_mcp_tool>" not in native.instructions
    assert load_tool_protocol("config/tool_protocol/native.yaml") == native
    with pytest.raises(FileNotFoundError):
        load_tool_protocol("xml")


def test_llm_config_selects_the_protocol():
    assert resolve_tool_protocol(OmegaConf.create({})).name == "text"
    assert resolve_tool_protocol(OmegaConf.create({"tool_protocol": "native"})).native
    # the earlier spelling still works, and an explicit protocol wins over it
    assert resolve_tool_protocol(OmegaConf.create({"native_tool_calls": True})).native
    assert not resolve_tool_protocol(OmegaConf.create({"native_tool_calls": True, "tool_protocol": "text"})).native


def test_client_without_native_support_refuses_the_native_protocol():
    class TextOnly(LLMClientBase):
        _create_client = _create_message = process_llm_response = extract_tool_calls_info = None
        update_message_history = handle_max_turns_reached_summary_prompt = None

    with pytest.raises(ValueError, match="native"):
        TextOnly(OmegaConf.create({"tool_protocol": "native"}))


# ── prompts take their tool section from the protocol ────────────────────────


@pytest.mark.parametrize("prompt", PROMPTS)
@pytest.mark.parametrize("native", [False, True])
def test_prompt_tool_section_follows_the_protocol(prompt, native):
    protocol = "native" if native else PROMPTS[prompt]
    manager = PromptManager(f"config/prompts/{prompt}.yaml")
    assert "use_mcp_tool" not in json.dumps(manager.config), "the call format belongs to the protocol file"
    manager.env = Environment()  # tolerate the context keys this test does not set
    system = manager.render_prompt(
        "system_prompt",
        dict(
            formatted_date="2026-01-01",
            mcp_server_definitions="<<TOOLS>>",
            tool_use_instructions=render_tool_instructions(load_tool_protocol(protocol), "<<TOOLS>>"),
            native_tool_calls=native,
            worker_continuation=True,
            max_worker_calls=4,
        ),
    )
    assert "<<TOOLS>>" in system
    assert "one tool per message" not in system or not native  # native: several calls per turn
    if native:  # advice on how to write arguments belongs to the text protocols
        assert "<content>" not in system and "<markdown>" not in system and "<arguments>" not in system
    assert ("<use_mcp_tool>" in system) == (not native)
    assert ("native tool-calling interface" in system) == native


# ── OpenAI-compatible client ─────────────────────────────────────────────────


def _client(protocol="native"):
    client = GPT5OpenAIClient.__new__(GPT5OpenAIClient)
    client.cfg = OmegaConf.create({"tool_protocol": protocol})
    client.tool_definitions = TOOL_DEFS
    client.async_client = False
    client.disable_cache_control = True
    client.model_name, client.temperature, client.max_tokens = "m", 1.0, 100
    client.top_p, client.top_k, client.min_p, client.repetition_penalty = 1.0, -1, 0.0, 1.0
    client.reasoning_effort = "medium"
    client.last_call_tokens = {}
    return client


def _reply(content=None, calls=(), finish="tool_calls", reasoning=None):
    tool_calls = [NS(id=i, type="function", function=NS(name=n, arguments=a)) for i, n, a in calls] or None
    message = NS(content=content, tool_calls=tool_calls, reasoning_content=reasoning)
    return NS(choices=[NS(finish_reason=finish, message=message)], usage=None)


def _send(client, history):
    """Run _create_message against a fake endpoint; return the request it would send."""
    sent = {}

    def create(**params):
        sent.update(params)
        return _reply("done", finish="stop")

    client.client = NS(chat=NS(completions=NS(create=create)))
    asyncio.run(client._create_message("SYSTEM", history, TOOL_DEFS))
    return sent


def test_native_round_trip():
    client = _client()
    reply = _reply(
        "Running it.",
        [
            ("call_1", "tool-code-sandbox__run_python_code", '{"code_block": "1+1"}'),
            ("call_2", "agent-worker__execute_subtask", '{"subtask": "s"}'),
        ],
        reasoning="think",
    )
    text, invalid, assistant = client.process_llm_response(reply)
    assert not invalid and text == "Running it."
    assert [b["type"] for b in assistant["content"]] == ["text", "tool_use", "tool_use"]
    assert assistant["reasoning_content"] == "think"

    calls, bad = client.extract_tool_calls_info(reply, text)
    assert bad == []
    assert [(c["server_name"], c["tool_name"], c["id"], c["arguments"]) for c in calls] == [
        ("tool-code-sandbox", "run_python_code", "call_1", {"code_block": "1+1"}),
        ("agent-worker", "execute_subtask", "call_2", {"subtask": "s"}),
    ]

    history = [{"role": "user", "content": "task"}, assistant]
    client.update_message_history(
        history, [("call_1", {"type": "text", "text": "2"}), ("call_2", {"type": "text", "text": "report"})]
    )
    assert [b["type"] for b in history[-1]["content"]] == ["tool_result", "tool_result"]

    sent = _send(client, history)
    assert [t["function"]["name"] for t in sent["tools"]] == [
        "tool-code-sandbox__run_python_code",
        "agent-worker__execute_subtask",
    ]
    assert sent["tools"][1]["function"]["parameters"] == {"type": "object", "properties": {}}
    system, user, assistant_wire, result_1, result_2 = sent["messages"]
    assert (system["role"], user["role"]) == ("system", "user")
    assert assistant_wire["content"] == "Running it." and assistant_wire["reasoning_content"] == "think"
    assert [c["id"] for c in assistant_wire["tool_calls"]] == ["call_1", "call_2"]
    assert json.loads(assistant_wire["tool_calls"][0]["function"]["arguments"]) == {"code_block": "1+1"}
    assert result_1 == {"role": "tool", "tool_call_id": "call_1", "content": "2"}
    assert result_2 == {"role": "tool", "tool_call_id": "call_2", "content": "report"}


def test_native_reply_without_calls_is_a_plain_answer():
    client = _client()
    reply = _reply("All done.", finish="stop")
    text, invalid, assistant = client.process_llm_response(reply)
    assert (text, invalid, assistant) == ("All done.", False, {"role": "assistant", "content": "All done."})
    assert client.extract_tool_calls_info(reply, text) == ([], [])


def test_native_call_without_id_gets_one_that_stays_stable():
    client = _client()
    reply = _reply(None, [(None, "tool-code-sandbox__run_python_code", "{}")])
    _, _, assistant = client.process_llm_response(reply)
    calls, _ = client.extract_tool_calls_info(reply, "")
    assert calls[0]["id"] and calls[0]["id"] == assistant["content"][0]["id"]


def test_native_history_broken_by_middleware_is_still_sendable():
    client = _client()
    history = [
        {"role": "user", "content": "task"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "agent-worker__execute_subtask", "input": {}}]},
        # a nudge instead of the result (e.g. a phase gate rejected the call before it ran)
        {"role": "user", "content": [{"type": "text", "text": "Not allowed in this phase."}]},
        {"role": "assistant", "content": "ok"},
        {"role": "user", "content": "Tool result is omitted to save tokens."},
    ]
    roles = [(m["role"], m.get("tool_call_id")) for m in _send(client, history)["messages"]]
    assert roles == [
        ("system", None), ("user", None), ("assistant", None), ("tool", "c1"), ("user", None), ("assistant", None), ("user", None),
    ]


def test_native_call_without_tool_definitions_sends_plain_text():
    client = _client()
    client.tool_definitions = None
    history = [
        {"role": "user", "content": "task"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "x__y", "input": {"a": 1}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "42"}]},
    ]
    sent = {}
    client.client = NS(chat=NS(completions=NS(create=lambda **p: sent.update(p) or _reply("s", finish="stop"))))
    asyncio.run(client._create_message("SYSTEM", history, None))
    assert "tools" not in sent
    assert all("tool_calls" not in m and m["role"] != "tool" for m in sent["messages"])
    assert "42" in json.dumps(sent["messages"])


def test_text_protocol_is_unchanged():
    client = _client("text")
    xml = (
        "Go.\n\n<use_mcp_tool>\n<server_name>tool-code-sandbox</server_name>\n<tool_name>run_python_code</tool_name>\n"
        '<arguments>\n{"code_block": "1+1"}\n</arguments>\n</use_mcp_tool>'
    )
    reply = _reply(xml, finish="stop")
    text, invalid, assistant = client.process_llm_response(reply)
    assert assistant == {"role": "assistant", "content": xml}
    calls, bad = client.extract_tool_calls_info(reply, text)
    assert [(c["server_name"], c["tool_name"]) for c in calls] == [("tool-code-sandbox", "run_python_code")]

    history = [{"role": "user", "content": "task"}, assistant]
    client.update_message_history(history, [(calls[0]["id"], {"type": "text", "text": "2"})])
    assert history[-1] == {"role": "user", "content": [{"type": "text", "text": "2"}]}
    sent = _send(client, history)
    assert "tools" not in sent
    assert [m["role"] for m in sent["messages"]] == ["system", "user", "assistant", "user"]


def test_openai_conversion_keeps_text_next_to_results():
    history = repair_tool_pairing(
        [
            {"role": "assistant", "content": [{"type": "tool_use", "id": "c1", "name": "a__b", "input": {}}]},
            {
                "role": "user",
                "content": [
                    {"type": "tool_result", "tool_use_id": "c1", "content": "r"},
                    {"type": "text", "text": "10 turns left."},
                ],
            },
        ]
    )
    wire = to_openai_messages(history)
    assert wire[0]["content"] is None and wire[0]["tool_calls"][0]["function"]["name"] == "a__b"
    assert wire[1] == {"role": "tool", "tool_call_id": "c1", "content": "r"}
    assert wire[2] == {"role": "user", "content": [{"type": "text", "text": "10 turns left."}]}


# ── the guard against a prompt that hard-codes the text format ───────────────


def _system_prompt(prompt_yaml, tool_definitions, protocol="native"):
    from miroflow.io_processor.input_message_generator import InputMessageGenerator

    generator = InputMessageGenerator.__new__(InputMessageGenerator)
    generator.cfg = OmegaConf.create({})
    generator.prompt_manager = PromptManager(prompt_yaml)
    ctx = dict(
        task_description="task",
        mcp_server_definitions=tool_definitions,
        native_tool_calls=load_tool_protocol(protocol).native,
        tool_use_instructions_template=load_tool_protocol(protocol).instructions,
    )
    return asyncio.run(generator.run_internal(ctx))["system_prompt"]


def test_tool_description_mentioning_the_text_format_is_not_a_hard_coded_prompt():
    # write_file's own description explains how to pass a file body "as text (<use_mcp_tool>)"
    definitions = "## Server name: tool-code-sandbox\n### Tool name: write_file\nWhen you write tool calls as text (``<use_mcp_tool>``), ..."
    system = _system_prompt("config/prompts/prompt_compute_worker_harbor.yaml", definitions)
    assert "native tool-calling interface" in system and definitions in system


def test_prompt_that_hard_codes_the_text_format_is_refused_on_native():
    with pytest.raises(ValueError, match="tool_use_instructions"):
        _system_prompt("config/prompts/prompt_baseline_search_code.yaml", "<<TOOLS>>")
    assert "<use_mcp_tool>" in _system_prompt("config/prompts/prompt_baseline_search_code.yaml", "<<TOOLS>>", "text")
