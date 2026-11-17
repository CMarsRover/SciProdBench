# SPDX-FileCopyrightText: 2026 SciProdBench
#
# SPDX-License-Identifier: Apache-2.0

"""The coordinator loop on the native tool protocol, with the real LLM clients.

The phase machine rejects turns, pops replies and injects nudges; in native mode
every request must still pair each tool call with its result or the provider
refuses it. Here the real loop, the real PhaseMachineMiddleware and the real
client run against a scripted endpoint that checks each request the way the
provider would.
"""

from __future__ import annotations

import asyncio
import json
import re
from types import SimpleNamespace as NS

import pytest
from omegaconf import OmegaConf

from miroflow.agents.iterative_agent_with_rollback import IterativeAgentWithToolAndRollback
from miroflow.llm.claude_anthropic import ClaudeAnthropicClient
from miroflow.llm.gpt5_openai import GPT5OpenAIClient
from miroflow.middleware import build_middleware_chain
from miroflow.plan.schema import load_plan, save_plan

PLAN = "plan-manager-mcp-server"
SANDBOX = "tool-code-sandbox"
TOOL_DEFS = [
    {"name": PLAN, "tools": [{"name": "edit_plan", "description": "d", "schema": {}}]},
    {"name": SANDBOX, "tools": [{"name": "write_report", "description": "d", "schema": {}}]},
    *[
        {
            "name": worker,
            "tools": [
                {"name": "execute_subtask", "description": "d", "schema": {}},
                {"name": "continue_subtask", "description": "d", "schema": {}},
            ],
        }
        for worker in ("agent-worker", "compute-worker")
    ],
]

# (reply text, [(server, tool, arguments)]) — the same course as test_phase_machine_loop.
SCRIPT = [
    ("Pre-plan analysis ...", [(PLAN, "edit_plan", {"items": ["literature", "fit"]})]),
    # dispatch without naming the plan item → rejected, nothing runs
    ("go", [("agent-worker", "execute_subtask", {"subtask": "find sources"})]),
    ("go", [("agent-worker", "execute_subtask", {"subtask": "find sources\nPlan item ID: 0"})]),
    ("VERDICT[0]: PASS", []),
    # tries to finish although compute-worker is required and budget remains
    ("Research is complete.", []),
    ("go", [("compute-worker", "execute_subtask", {"subtask": "fit\nPlan item ID: 1"})]),
    ("VERDICT[1]: REVISE - VAL: no uncertainty column", []),
    ("go", [("compute-worker", "continue_subtask", {"session_id": "compute-worker#1", "instruction": "add it"})]),
    ("VERDICT[1]: PASS", []),
    # tries to end with a chat report instead of the required write_report
    ("Here is the final report ...", []),
    ("writing", [(SANDBOX, "write_report", {"markdown": "# Report"})]),
    ("Report written.", []),
]


class Endpoint:
    """Scripted model endpoint that validates requests like the provider does."""

    def __init__(self):
        self.replies = iter(SCRIPT)
        self.turn = 0
        self.problems: list[str] = []
        self.phases: list[str] = []
        self.tool_results_seen = 0

    def next_reply(self, system_prompt: str):
        self.phases.append(re.search(r"## Current Phase: (\w+)", system_prompt).group(1))
        self.turn += 1
        text, calls = next(self.replies)
        return text, [(f"call_{self.turn}_{i}", f"{server}__{tool}", args) for i, (server, tool, args) in enumerate(calls)]

    # Anthropic Messages API
    def anthropic(self, *, system, messages, tools, **_):
        if not tools:
            self.problems.append(f"turn {self.turn + 1}: no tools declared")
        pending: list[str] = []
        previous = None
        for msg in messages:
            if msg["role"] == previous:
                self.problems.append(f"turn {self.turn + 1}: two consecutive {previous} turns")
            previous = msg["role"]
            blocks = msg["content"] if isinstance(msg["content"], list) else []
            if msg["role"] == "assistant":
                if pending:
                    self.problems.append(f"turn {self.turn + 1}: tool_use {pending} never answered")
                pending = [b["id"] for b in blocks if b.get("type") == "tool_use"]
            else:
                answered = [b["tool_use_id"] for b in blocks if b.get("type") == "tool_result"]
                self.tool_results_seen = max(self.tool_results_seen, len(answered))
                if sorted(answered) != sorted(pending):
                    self.problems.append(f"turn {self.turn + 1}: results {answered} do not answer calls {pending}")
                pending = []
        if messages[-1]["role"] != "user":
            self.problems.append(f"turn {self.turn + 1}: request does not end with a user turn")
        text, calls = self.next_reply(system[0]["text"])
        content = [NS(type="text", text=text)] + [NS(type="tool_use", id=i, name=n, input=a) for i, n, a in calls]
        return NS(content=content, usage=None, stop_reason="tool_use" if calls else "end_turn")

    # OpenAI chat completions
    def openai(self, *, messages, tools=None, **_):
        if not tools:
            self.problems.append(f"turn {self.turn + 1}: no tools declared")
        pending: list[str] = []
        for msg in messages[1:]:
            if msg["role"] == "tool":
                self.tool_results_seen += 1
                if msg["tool_call_id"] not in pending:
                    self.problems.append(f"turn {self.turn + 1}: tool message {msg['tool_call_id']} answers no call")
                else:
                    pending.remove(msg["tool_call_id"])
                continue
            if pending:
                self.problems.append(f"turn {self.turn + 1}: tool_calls {pending} never answered")
            pending = [c["id"] for c in msg.get("tool_calls") or []] if msg["role"] == "assistant" else []
        if pending:
            self.problems.append(f"turn {self.turn + 1}: tool_calls {pending} never answered")
        text, calls = self.next_reply(messages[0]["content"][0]["text"])
        tool_calls = [NS(id=i, type="function", function=NS(name=n, arguments=json.dumps(a))) for i, n, a in calls]
        message = NS(content=text, tool_calls=tool_calls or None, reasoning_content=None)
        return NS(choices=[NS(finish_reason="tool_calls" if calls else "stop", message=message)], usage=None)


def _client(kind: str, endpoint: Endpoint):
    cls = {"anthropic": ClaudeAnthropicClient, "openai": GPT5OpenAIClient}[kind]
    client = cls.__new__(cls)
    client.cfg = OmegaConf.create({"tool_protocol": "native"})
    client.tool_definitions = TOOL_DEFS
    client.async_client = False
    client.disable_cache_control = True
    client.model_name, client.temperature, client.max_tokens = "m", 1.0, 100
    client.top_p, client.top_k, client.min_p, client.repetition_penalty = 1.0, -1, 0.0, 1.0
    client.reasoning_effort = "medium"
    client.keep_tool_result = -1
    client.max_context_length = 0
    client.request_timeout = 1
    client.last_call_tokens = {}
    client.total_tokens = {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0}
    if kind == "anthropic":
        client.client = NS(messages=NS(create=endpoint.anthropic))
    else:
        client.client = NS(chat=NS(completions=NS(create=endpoint.openai)))
    return client


@pytest.mark.parametrize("kind", ["anthropic", "openai"])
def test_coordinator_loop_on_the_native_protocol(tmp_path, kind):
    plan_file = tmp_path / "plan.json"
    endpoint = Endpoint()
    dispatched, executed = [], []

    async def execute_tool_calls_batch(calls):
        for call in calls:
            executed.append(f"{call['server_name']}::{call['tool_name']}")
            if call["tool_name"] == "edit_plan":  # stand-in for the plan MCP server
                save_plan(str(plan_file), {"items": [
                    {"id": str(i), "description": d, "status": "pending", "notes": ""}
                    for i, d in enumerate(call["arguments"]["items"])
                ]})
        return [(c["id"], {"server_name": c["server_name"], "tool_name": c["tool_name"], "result": "ok"}) for c in calls], False

    async def run_sub_agents_as_mcp_tools(calls):
        dispatched.extend(f"{c['server_name']}::{c['tool_name']}" for c in calls)
        return [(c["id"], {"server_name": c["server_name"], "tool_name": c["tool_name"], "result": "report"}) for c in calls]

    async def no_skills(calls):
        return [], False

    class _Out:
        async def run(self, ctx):
            return {"summary": ctx["message_history"][-1]["content"]}

    middleware = build_middleware_chain(OmegaConf.create([{
        "type": "PhaseMachineMiddleware",
        "plan_file": str(plan_file),
        "workers": ["agent-worker", "compute-worker"],
        "max_worker_calls": 2,
        "revision_calls": 1,
        "required_workers": ["compute-worker"],
        "phases": {"synthesize": {
            "tools": [f"{SANDBOX}::write_report"],
            "require_calls": [f"{SANDBOX}::write_report"],
        }},
    }]))
    from miroflow.tool.manager import ToolManager

    agent = NS(
        name="main_agent",
        cfg={"max_turns": 30},
        verbose=False,
        middleware=middleware,
        output_processor=_Out(),
        tool_definitions=TOOL_DEFS,
        _tool_calls={},
        _sub_agent_names=frozenset({"agent-worker", "compute-worker"}),
        _skill_server_names=frozenset(),
        llm_client=_client(kind, endpoint),
        tool_manager=NS(
            execute_tool_calls_batch=execute_tool_calls_batch,
            format_tool_results=lambda results: ToolManager.format_tool_results(None, results),
        ),
        skill_manager=NS(execute_skill_calls_batch=no_skills),
        run_sub_agents_as_mcp_tools=run_sub_agents_as_mcp_tools,
    )
    ctx = {"task_description": "task", "message_history": [{"role": "user", "content": "task"}], "system_prompt": "SYSTEM"}
    asyncio.run(IterativeAgentWithToolAndRollback.run_internal(agent, ctx))

    assert endpoint.problems == [], "a request the provider would have refused"
    assert endpoint.tool_results_seen > 0, "results must travel as structured tool results"
    # The framework ran the same protocol as with the text format.
    assert endpoint.phases == [
        "PLAN", "DISPATCH", "DISPATCH", "REVIEW", "DISPATCH", "DISPATCH",
        "REVIEW", "REVISE", "REVIEW", "SYNTHESIZE", "SYNTHESIZE", "SYNTHESIZE",
    ]
    assert dispatched == [
        "agent-worker::execute_subtask",
        "compute-worker::execute_subtask",
        "compute-worker::continue_subtask",
    ]
    assert executed == [f"{PLAN}::edit_plan", f"{SANDBOX}::write_report"]
    items = {i["id"]: i for i in load_plan(str(plan_file))["items"]}
    assert items["0"]["status"] == items["1"]["status"] == "done"
