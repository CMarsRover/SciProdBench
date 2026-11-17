# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Sub-agent reports pass through the same result middleware as tool results."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from omegaconf import OmegaConf

from miroflow.agents.iterative_agent_with_rollback import IterativeAgentWithToolAndRollback
from miroflow.middleware import build_middleware_chain

WORKER_CALL = {"id": "w1", "server_name": "agent-worker", "tool_name": "execute_subtask",
               "arguments": {"subtask": "find sources"}}


def _run(script, middleware_cfg, worker_report="x" * 100):
    """Run the loop over ``script`` = [tool calls per turn]; return (history, dispatch count)."""
    replies = iter(script)
    dispatched = []

    async def create_message(system_prompt, message_history, tool_definitions):
        calls = next(replies)
        return SimpleNamespace(is_invalid=False, response_text="", raw_response=calls,
                               assistant_message={"role": "assistant", "content": "turn"})

    async def execute_tool_calls_batch(calls):
        return [], False

    async def run_sub_agents_as_mcp_tools(calls):
        dispatched.extend(calls)
        return [(c["id"], {"server_name": c["server_name"], "tool_name": c["tool_name"],
                           "result": worker_report}) for c in calls]

    async def no_skills(calls):
        return [], False

    class _Out:
        async def run(self, ctx):
            return {"summary": "done"}

    agent = SimpleNamespace(
        name="main_agent", cfg={"max_turns": 10}, verbose=False,
        middleware=build_middleware_chain(OmegaConf.create(middleware_cfg)),
        output_processor=_Out(), tool_definitions=[], _tool_calls={},
        _sub_agent_names=frozenset({"agent-worker"}), _skill_server_names=frozenset(),
        llm_client=SimpleNamespace(
            max_context_length=0, model_name="m", request_timeout=1,
            create_message=create_message,
            extract_tool_calls_info=lambda raw, text: [raw],
            get_user_msg_from_tool_call=lambda results, exceeded: {"role": "user", "content": results},
        ),
        tool_manager=SimpleNamespace(execute_tool_calls_batch=execute_tool_calls_batch,
                                     format_tool_results=lambda results: results),
        skill_manager=SimpleNamespace(execute_skill_calls_batch=no_skills),
        run_sub_agents_as_mcp_tools=run_sub_agents_as_mcp_tools,
    )
    ctx = {"task_description": "t", "message_history": [{"role": "user", "content": "t"}], "system_prompt": "S"}
    ret = asyncio.run(IterativeAgentWithToolAndRollback.run_internal(agent, ctx))
    return ret["message_history"], len(dispatched)


def test_worker_report_is_truncated_like_a_tool_result():
    history, _ = _run([[WORKER_CALL], []], [{"type": "ResultTruncationMiddleware", "max_chars": 10}])
    (_, result), = history[2]["content"]
    assert result["result"].startswith("x" * 10 + "\n...[result truncated")


def test_identical_worker_dispatch_is_caught_as_duplicate():
    history, dispatch_count = _run(
        [[WORKER_CALL], [WORKER_CALL], []],
        [{"type": "DuplicateDetectionMiddleware", "max_duplicate_rollbacks": 3}],
    )
    assert dispatch_count == 1
    assert "You already called agent-worker::execute_subtask" in history[-2]["content"]
