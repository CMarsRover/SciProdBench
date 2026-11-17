# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for TurnClockMiddleware.

An agent that keeps investigating until max_turns ends without a conclusion
(seen with the independent reviewer: 40 tool-call turns, final answer None).
The middleware must tell the model how many turns are left and, in the last
turn, refuse a tool call and ask for the conclusion instead.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from omegaconf import OmegaConf

from miroflow.agents.iterative_agent_with_rollback import IterativeAgentWithToolAndRollback
from miroflow.middleware import build_middleware_chain
from miroflow.middleware.turn_clock import TurnClockMiddleware

CALL = {"id": "c", "server_name": "tool-code-sandbox", "tool_name": "run_command", "arguments": {}}


def _mw(**overrides) -> TurnClockMiddleware:
    cfg = {"type": "TurnClockMiddleware", "max_turns": 10, "remind_at": [5, 2], "deliverable": "the review"}
    return TurnClockMiddleware(cfg=OmegaConf.create({**cfg, **overrides}))


def _after_turn(mw, session, turn, history):
    asyncio.run(mw.after_turn(turn, history, session))


def _after_model(mw, session, calls):
    return asyncio.run(mw.after_model(None, calls, "", session))


def test_reminder_is_added_to_the_latest_tool_results_once_per_threshold():
    mw, session = _mw(), {}
    history = [{"role": "user", "content": "tool output"}]
    for turn in range(1, 5):
        _after_turn(mw, session, turn, history)
    assert history == [{"role": "user", "content": "tool output"}]  # 6 left: nothing yet

    _after_turn(mw, session, 5, history)
    assert "5 of your 10 turns are left" in history[-1]["content"]
    assert "the review" in history[-1]["content"]
    assert len(history) == 1  # appended to the tool results, no extra message

    history.append({"role": "user", "content": "more output"})
    _after_turn(mw, session, 6, history)
    assert history[-1]["content"] == "more output"  # 4 left: threshold 5 already announced

    _after_turn(mw, session, 8, history)
    assert "2 of your 10 turns are left" in history[-1]["content"]


def test_reminder_keeps_native_tool_result_blocks_intact():
    mw, session = _mw(remind_at=[9]), {}
    blocks = [{"type": "tool_result", "tool_use_id": "t1", "content": "out"}]
    history = [{"role": "assistant", "content": []}, {"role": "user", "content": blocks}]
    _after_turn(mw, session, 1, history)
    assert blocks[0] == {"type": "tool_result", "tool_use_id": "t1", "content": "out"}
    assert blocks[1]["type"] == "text" and "9 of your 10 turns" in blocks[1]["text"]


def test_reminder_becomes_its_own_message_when_the_last_one_is_not_tool_output():
    mw, session = _mw(remind_at=[9]), {}
    history = [{"role": "assistant", "content": "thinking"}]
    _after_turn(mw, session, 1, history)
    assert history[-1]["role"] == "user" and "9 of your 10 turns" in history[-1]["content"]


def test_tool_call_in_the_last_turn_is_refused_a_bounded_number_of_times():
    mw, session = _mw(max_conclude_retries=2), {}
    _after_turn(mw, session, 8, [])
    assert not _after_model(mw, session, [CALL]).should_retry  # turn 9: tools still fine

    _after_turn(mw, session, 9, [])
    for _ in range(2):  # turn 10, the last one
        result = _after_model(mw, session, [CALL])
        assert result.should_retry and result.pop_assistant
        assert "was not executed" in result.inject_message and "the review" in result.inject_message
    assert not _after_model(mw, session, [CALL]).should_retry  # retries used up: let it through


def test_a_conclusion_in_the_last_turn_is_not_touched():
    mw, session = _mw(), {}
    _after_turn(mw, session, 9, [])
    assert not _after_model(mw, session, []).should_retry


def test_no_limit_means_no_clock():
    mw, session = _mw(max_turns=-1), {}
    history = [{"role": "user", "content": "out"}]
    _after_turn(mw, session, 500, history)
    assert history[0]["content"] == "out"
    assert not _after_model(mw, session, [CALL]).should_retry


def test_agent_loop_ends_with_a_conclusion_instead_of_running_out_of_turns():
    """A model that would investigate forever, in the real loop: it concludes in its last turn."""
    executed, history = [], []

    async def create_message(system_prompt, message_history, tool_definitions):
        told_to_conclude = "was not executed" in str(message_history[-1]["content"])
        text, calls = ("<review>done</review>", []) if told_to_conclude else ("checking", [CALL])
        return SimpleNamespace(
            is_invalid=False, response_text=text, raw_response=calls,
            assistant_message={"role": "assistant", "content": text},
        )

    async def execute_tool_calls_batch(calls):
        executed.extend(calls)
        return [(c["id"], {"server_name": c["server_name"], "tool_name": c["tool_name"], "result": "ok"}) for c in calls], False

    async def no_calls(calls):
        return [], False

    async def no_sub_agents(calls):
        return []

    class _Out:
        async def run(self, ctx):
            history.extend(ctx["message_history"])
            return {"summary": ctx["message_history"][-1]["content"], "reached_limit": ctx["reached_limit"]}

    agent = SimpleNamespace(
        name="reviewer", cfg={"max_turns": 6}, verbose=False,
        middleware=build_middleware_chain(OmegaConf.create([
            {"type": "TurnClockMiddleware", "max_turns": 6, "remind_at": [3], "deliverable": "the review"}
        ])),
        output_processor=_Out(), tool_definitions=[], _tool_calls={},
        _sub_agent_names=frozenset(), _skill_server_names=frozenset(),
        llm_client=SimpleNamespace(
            max_context_length=0, model_name="m", request_timeout=1,
            create_message=create_message,
            extract_tool_calls_info=lambda raw, text: [raw],
            get_user_msg_from_tool_call=lambda results, exceeded: {"role": "user", "content": str(results)},
        ),
        tool_manager=SimpleNamespace(
            execute_tool_calls_batch=execute_tool_calls_batch, format_tool_results=lambda results: results,
        ),
        skill_manager=SimpleNamespace(execute_skill_calls_batch=no_calls),
        run_sub_agents_as_mcp_tools=no_sub_agents,
    )
    ctx = {"task_description": "t", "message_history": [{"role": "user", "content": "t"}], "system_prompt": "S"}
    ret = asyncio.run(IterativeAgentWithToolAndRollback.run_internal(agent, ctx))

    assert len(executed) == 5  # turns 1-5 ran their tool call; the sixth was refused
    assert ret["summary"] == "<review>done</review>"
    assert ret["reached_limit"] is False
    assert any("3 of your 6 turns are left" in str(m["content"]) for m in history)


# ── announcing the budget ─────────────────────────────────────────────────────

ANNOUNCE = "You have {max_turns} turns; {left} are left. Batch independent calls. Deliver {deliverable}."


def test_budget_is_announced_once_after_the_first_turn():
    mw, session = _mw(announce=ANNOUNCE), {}
    history = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "out"}]}]
    _after_turn(mw, session, 1, history)
    assert history[-1]["content"][0]["type"] == "tool_result"  # the result block is untouched
    assert history[-1]["content"][1]["text"] == "You have 10 turns; 9 are left. Batch independent calls. Deliver the review."

    history.append({"role": "user", "content": "more output"})
    _after_turn(mw, session, 2, history)
    assert history[-1]["content"] == "more output"  # said once

    _after_turn(mw, session, 5, history)
    assert "5 of your 10 turns are left" in history[-1]["content"]  # reminders still come


def test_no_announcement_unless_configured():
    mw, session = _mw(), {}
    history = [{"role": "user", "content": "tool output"}]
    _after_turn(mw, session, 1, history)
    assert history == [{"role": "user", "content": "tool output"}]


def test_clock_can_be_switched_off_from_the_environment():
    for off in (False, "false", "False", "0"):
        mw, session = _mw(announce=ANNOUNCE, enabled=off), {}
        history = [{"role": "user", "content": "tool output"}]
        for turn in range(1, 10):
            _after_turn(mw, session, turn, history)
        assert history == [{"role": "user", "content": "tool output"}]
        assert not _after_model(mw, session, [CALL]).should_retry
    assert _mw(enabled="true").max_turns == 10
