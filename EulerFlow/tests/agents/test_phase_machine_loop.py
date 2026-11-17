# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""PhaseMachineMiddleware driving the real agent loop with a scripted model.

Covers what the unit tests cannot: that gate rejections, phase advances and
plan bookkeeping compose with the runner's retry semantics end to end.
"""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace

from omegaconf import OmegaConf

from miroflow.agents.iterative_agent_with_rollback import IterativeAgentWithToolAndRollback
from miroflow.middleware import build_middleware_chain
from miroflow.plan.schema import load_plan, save_plan

PLAN = "plan-manager-mcp-server"
SANDBOX = "tool-code-sandbox"


def _call(n: int, server: str, tool: str, **arguments) -> dict:
    return {"id": f"c{n}", "server_name": server, "tool_name": tool, "arguments": arguments}


def _run_script(plan_file, script):
    """Run the loop over ``script`` = [(reply text, tool calls), ...]."""
    seen_phases, dispatched, executed = [], [], []
    replies = iter(script)

    async def create_message(system_prompt, message_history, tool_definitions):
        seen_phases.append(re.search(r"## Current Phase: (\w+)", system_prompt).group(1))
        text, calls = next(replies)
        return SimpleNamespace(
            is_invalid=False,
            response_text=text,
            raw_response=calls,
            assistant_message={"role": "assistant", "content": text},
        )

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
    agent = SimpleNamespace(
        name="main_agent",
        cfg={"max_turns": 30},
        verbose=False,
        middleware=middleware,
        output_processor=_Out(),
        tool_definitions=[],
        _tool_calls={},
        _sub_agent_names=frozenset({"agent-worker", "compute-worker"}),
        _skill_server_names=frozenset(),
        llm_client=SimpleNamespace(
            max_context_length=0, model_name="m", request_timeout=1,
            create_message=create_message,
            extract_tool_calls_info=lambda raw, text: [raw],
            get_user_msg_from_tool_call=lambda results, exceeded: {"role": "user", "content": str(results)},
        ),
        tool_manager=SimpleNamespace(
            execute_tool_calls_batch=execute_tool_calls_batch,
            format_tool_results=lambda results: results,
        ),
        skill_manager=SimpleNamespace(execute_skill_calls_batch=no_skills),
        run_sub_agents_as_mcp_tools=run_sub_agents_as_mcp_tools,
    )
    ctx = {"task_description": "task", "message_history": [{"role": "user", "content": "task"}], "system_prompt": "SYSTEM"}
    ret = asyncio.run(IterativeAgentWithToolAndRollback.run_internal(agent, ctx))
    return ret, seen_phases, dispatched, executed


def test_full_protocol_is_driven_by_the_framework(tmp_path):
    plan_file = tmp_path / "plan.json"
    search = lambda n: _call(n, "agent-worker", "execute_subtask", subtask="find sources\nPlan item ID: 0")
    script = [
        ("Pre-plan analysis ...", [_call(1, PLAN, "edit_plan", items=["literature", "fit"])]),
        # dispatch without naming the plan item → rejected, nothing runs
        ("go", [_call(2, "agent-worker", "execute_subtask", subtask="find sources")]),
        ("go", [search(3)]),
        ("VERDICT[0]: PASS", []),
        # tries to finish although compute-worker is required and budget remains
        ("Research is complete.", []),
        ("go", [_call(4, "compute-worker", "execute_subtask", subtask="fit\nPlan item ID: 1")]),
        ("VERDICT[1]: REVISE - VAL: no uncertainty column", []),
        ("go", [_call(5, "compute-worker", "continue_subtask", session_id="compute-worker#1", instruction="add it")]),
        ("VERDICT[1]: PASS", []),
        # tries to end with a chat report instead of the required write_report
        ("Here is the final report ...", []),
        ("writing", [_call(6, SANDBOX, "write_report", markdown="# Report")]),
        ("Report written.", []),
    ]
    ret, seen_phases, dispatched, executed = _run_script(plan_file, script)

    assert seen_phases == [
        "PLAN", "DISPATCH", "DISPATCH", "REVIEW", "DISPATCH", "DISPATCH",
        "REVIEW", "REVISE", "REVIEW", "SYNTHESIZE", "SYNTHESIZE", "SYNTHESIZE",
    ]
    assert dispatched == [
        "agent-worker::execute_subtask",
        "compute-worker::execute_subtask",
        "compute-worker::continue_subtask",
    ]
    assert executed == [f"{PLAN}::edit_plan", f"{SANDBOX}::write_report"]
    assert ret["summary"] == "Report written."
    items = {i["id"]: i for i in load_plan(str(plan_file))["items"]}
    assert items["0"]["status"] == items["1"]["status"] == "done"
    assert "DEFICIENCY: VAL: no uncertainty column" in items["1"]["notes"]
