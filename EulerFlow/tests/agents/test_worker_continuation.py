# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""continue_subtask resumes the worker session that produced a submission."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from miroflow.agents.base import BaseAgent
from miroflow.utils.tool_utils import expose_sub_agents_as_tools


class _Worker:
    """Fake sub-agent: records the context it was run with, appends one reply."""

    runs: list = []

    async def run_as_mcp_tool(self, ctx, return_ctx_key):
        _Worker.runs.append(ctx)
        history = list(ctx.get("message_history") or [{"role": "user", "content": ctx["task_description"]}])
        history.append({"role": "assistant", "content": f"report {len(_Worker.runs)}"})
        self.last_run_ctx = {"message_history": history}
        self.last_system_prompt = ctx.get("system_prompt") or "SYSTEM"
        return {"server_name": "compute-worker", "tool_name": "execute_subtask", "result": f"report {len(_Worker.runs)}"}


def _parent(continuation=True):
    _Worker.runs = []
    parent = SimpleNamespace(
        sub_agents={"compute-worker": {"return_ctx_key": "summary"}},
        cfg={"worker_continuation": continuation},
        create_sub_module=lambda cfg, name=None: _Worker(),
        _aggregate_sub_agent_stats=lambda sub: None,
    )
    return parent, BaseAgent._make_sub_agent_dispatch(parent, None)


def _run(dispatch, call):
    return asyncio.run(dispatch(call))[1]["result"]


def test_execute_then_continue_resumes_same_history():
    parent, dispatch = _parent()
    first = _run(dispatch, {"id": "1", "server_name": "compute-worker", "tool_name": "execute_subtask",
                            "arguments": {"subtask": "fit EIS"}})
    assert first.startswith("[worker_session_id: compute-worker#1]")

    second = _run(dispatch, {"id": "2", "server_name": "compute-worker", "tool_name": "continue_subtask",
                             "arguments": {"session_id": "compute-worker#1", "instruction": "add 7 DRT lambda rows"}})
    resumed = _Worker.runs[1]
    assert resumed["system_prompt"] == "SYSTEM"
    assert [m["content"] for m in resumed["message_history"]][:2] == ["fit EIS", "report 1"]
    assert "add 7 DRT lambda rows" in resumed["message_history"][-1]["content"]
    assert second.startswith("[worker_session_id: compute-worker#1]")
    # the session now holds the extended conversation
    assert len(parent._worker_sessions["compute-worker#1"]["message_history"]) == 4


def test_unknown_session_is_an_error_result():
    _, dispatch = _parent()
    out = _run(dispatch, {"id": "1", "server_name": "compute-worker", "tool_name": "continue_subtask",
                          "arguments": {"session_id": "compute-worker#9", "instruction": "x"}})
    assert out.startswith("[ERROR] Unknown worker_session_id")
    assert _Worker.runs == []


def test_continuation_off_keeps_plain_reports():
    _, dispatch = _parent(continuation=False)
    out = _run(dispatch, {"id": "1", "server_name": "compute-worker", "tool_name": "execute_subtask",
                          "arguments": {"subtask": "s"}})
    assert out == "report 1"


def test_tool_exposed_only_when_enabled():
    on = expose_sub_agents_as_tools(["compute-worker"], worker_continuation=True)[0]["tools"]
    off = expose_sub_agents_as_tools(["compute-worker"])[0]["tools"]
    assert [t["name"] for t in on] == ["execute_subtask", "continue_subtask"]
    assert [t["name"] for t in off] == ["execute_subtask"]


def test_resumed_ctx_reaches_output_processor():
    # Real crash: a resumed ctx already holds message_history, and the run-end
    # AgentContext(**ctx, message_history=...) raised "multiple values".
    from miroflow.agents.iterative_agent_with_rollback import IterativeAgentWithToolAndRollback

    seen = {}

    class _Out:
        async def run(self, ctx):
            seen.update(ctx)
            return {"summary": "ok"}

    async def create_message(**kw):
        return SimpleNamespace(is_invalid=True, response_text="", raw_response=None)

    agent = SimpleNamespace(
        name="compute-worker",
        cfg={"max_turns": 3},
        verbose=False,
        middleware=[],
        output_processor=_Out(),
        tool_definitions=[],
        llm_client=SimpleNamespace(max_context_length=0, model_name="m", request_timeout=1,
                                   create_message=create_message),
    )
    history = [{"role": "user", "content": "fit EIS"}, {"role": "user", "content": "follow-up"}]
    ctx = {"task_description": "fit EIS", "message_history": history, "system_prompt": "SYSTEM"}
    ret = asyncio.run(IterativeAgentWithToolAndRollback.run_internal(agent, ctx))
    assert ret["summary"] == "ok"
    assert seen["message_history"] is history and seen["system_prompt"] == "SYSTEM"
    assert agent.last_system_prompt == "SYSTEM"


def test_parallel_dispatches_get_distinct_sessions():
    # Both workers start before either finishes (ParallelWorkerMiddleware), so
    # the session id must be reserved at dispatch, not derived from stored sessions.
    class _SlowWorker:
        async def run_as_mcp_tool(self, ctx, return_ctx_key):
            await asyncio.sleep(0)
            task = ctx["task_description"]
            self.last_run_ctx = {"message_history": [{"role": "user", "content": task}]}
            return {"server_name": "compute-worker", "tool_name": "execute_subtask", "result": f"report {task}"}

    parent = SimpleNamespace(
        sub_agents={"compute-worker": {"return_ctx_key": "summary"}},
        cfg={"worker_continuation": True},
        create_sub_module=lambda cfg, name=None: _SlowWorker(),
        _aggregate_sub_agent_stats=lambda sub: None,
    )
    dispatch = BaseAgent._make_sub_agent_dispatch(parent, None)

    async def both():
        return await asyncio.gather(*(
            dispatch({"id": t, "server_name": "compute-worker", "tool_name": "execute_subtask",
                      "arguments": {"subtask": t}})
            for t in ("A", "B")
        ))

    reports = [result["result"] for _, result in asyncio.run(both())]
    assert reports[0].startswith("[worker_session_id: compute-worker#1]")
    assert reports[1].startswith("[worker_session_id: compute-worker#2]")
    sessions = parent._worker_sessions
    assert sessions["compute-worker#1"]["subtask"] == "A"
    assert sessions["compute-worker#2"]["subtask"] == "B"
