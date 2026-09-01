from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from omegaconf import OmegaConf

from miroflow.agents.context import AgentContext
from miroflow.agents.errors import AgentRunFailure
from miroflow.agents.iterative_agent_with_rollback import (
    IterativeAgentWithToolAndRollback,
)
from miroflow.llm.base import LLMOutput
from miroflow.middleware.base import AfterParseResult, BaseMiddleware
from miroflow.middleware.duplicate_detection import DuplicateDetectionMiddleware
from miroflow.middleware.metrics import MetricsMiddleware
from miroflow.middleware.plan_completion_guard import PlanCompletionGuardMiddleware
from miroflow.middleware.tool_call_validation import ToolCallValidationMiddleware
from miroflow.tool_protocol import build_tool_protocol_codec
from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls


class _Tracer:
    def __init__(self) -> None:
        self.logs: list[dict] = []
        self.saved_states: list[str] = []

    def log(self, message, **kwargs) -> None:
        self.logs.append({"message": message, **kwargs})

    def save_agent_states(self, *_args, **kwargs) -> None:
        self.saved_states.append(repr(kwargs.get("states")))

    def flush(self) -> None:
        return None


class _InputProcessor:
    async def run(self, _ctx):
        return AgentContext(system_prompt="system", initial_user_message="task")


class _OutputProcessor:
    def __init__(self) -> None:
        self.contexts: list[AgentContext] = []

    async def run(self, ctx):
        self.contexts.append(ctx)
        return AgentContext(summary="summary", final_boxed_answer="answer")


class _ObserverMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        super().__init__(OmegaConf.create({}))
        self.parse_events: list[tuple[int, int]] = []
        self.run_end: list[tuple[bool, bool]] = []

    async def after_parse(
        self, llm_output, valid_calls, bad_calls, response_text, session
    ) -> AfterParseResult:
        self.parse_events.append((len(valid_calls), len(bad_calls)))
        return AfterParseResult()

    async def on_run_end(self, reached_limit, task_failed, session) -> None:
        self.run_end.append((reached_limit, task_failed))


class _RaisingAfterToolMiddleware(BaseMiddleware):
    async def after_tool_call(self, call, result, session):
        raise RuntimeError("result_policy_failed")


class _FailingRunEndMiddleware(BaseMiddleware):
    async def on_run_end(self, reached_limit, task_failed, session) -> None:
        raise ValueError("cleanup-details-must-not-replace-original")


class _LLMClient:
    max_context_length = 0
    model_name = "offline"
    request_timeout = 1.0
    billing_enabled = False

    def __init__(self, batches: list[tuple[list[dict], list[dict]]]) -> None:
        self.batches = list(batches)
        self.call_count = 0
        self.histories: list[list[dict]] = []
        self.total_tokens = {}

    async def create_message(self, **kwargs):
        self.histories.append(list(kwargs["message_history"]))
        index = self.call_count
        self.call_count += 1
        return LLMOutput(
            response_text=f"response-{index}",
            is_invalid=False,
            assistant_message={
                "role": "assistant",
                "content": f"unsafe-arguments-{index}",
                "tool_calls": [{"function": {"arguments": "private-query"}}],
            },
            raw_response=None,
        )

    def extract_tool_calls_info(self, *_args):
        return self.batches.pop(0)

    def get_user_msg_from_tool_call(self, results, exceeded):
        return {"role": "user", "content": str((results, exceeded))}


class _TextParsingLLMClient(_LLMClient):
    def __init__(self, responses: list[str]) -> None:
        super().__init__([])
        self.responses = list(responses)

    async def create_message(self, **kwargs):
        self.histories.append(list(kwargs["message_history"]))
        response_text = self.responses[self.call_count]
        self.call_count += 1
        return LLMOutput(
            response_text=response_text,
            is_invalid=False,
            assistant_message={"role": "assistant", "content": response_text},
            raw_response=None,
        )

    def extract_tool_calls_info(self, _raw_response, assistant_response_text):
        return parse_llm_response_for_tool_calls(assistant_response_text)


class _NativeLLMClient(_LLMClient):
    uses_provider_native_tools = True

    def __init__(self, batches: list[tuple[list[dict], list[dict]]]) -> None:
        super().__init__(batches)
        self.assistant_batches = [list(valid_calls) for valid_calls, _ in batches]

    async def create_message(self, **kwargs):
        self.histories.append(list(kwargs["message_history"]))
        index = self.call_count
        self.call_count += 1
        calls = (
            self.assistant_batches[index]
            if index < len(self.assistant_batches)
            else []
        )
        return LLMOutput(
            response_text=f"response-{index}",
            is_invalid=False,
            assistant_message={
                "role": "assistant",
                "content": f"response-{index}",
                **(
                    {
                        "tool_calls": [
                            {
                                "id": call["id"],
                                "type": "function",
                                "function": {
                                    "name": f"{call['server_name']}__{call['tool_name']}",
                                    "arguments": json.dumps(call["arguments"]),
                                },
                            }
                            for call in calls
                        ]
                    }
                    if calls
                    else {}
                ),
            },
            raw_response=None,
        )

    def update_message_history(self, message_history, results, exceeded=False):
        del exceeded
        for call_id, _result in results:
            message_history.append(
                {"role": "tool", "tool_call_id": call_id, "content": "ok"}
            )
        return message_history


class _ToolManager:
    def __init__(self) -> None:
        self.batches: list[list[dict]] = []

    async def execute_tool_calls_batch(self, calls):
        self.batches.append(list(calls))
        return [(call["id"], {"result": "ok"}) for call in calls], False

    def format_tool_results(self, results):
        return results


class _SkillManager:
    async def execute_skill_calls_batch(self, _calls):
        return [], False


def _call(call_id: str) -> dict:
    return {
        "server_name": "browse",
        "tool_name": "search",
        "arguments": {"query": "safe"},
        "id": call_id,
    }


def _bad(call_id: str) -> dict:
    return {
        "error_code": "ARGUMENTS_JSON_INVALID",
        "server_name": "browse",
        "tool_name": "search",
        "id": call_id,
    }


def _make_agent(
    batches, *, include_metrics: bool = True
) -> tuple[IterativeAgentWithToolAndRollback, _ObserverMiddleware]:
    agent = object.__new__(IterativeAgentWithToolAndRollback)
    agent.name = "offline-agent"
    agent.cfg = OmegaConf.create({"max_turns": 8, "plan_file": ""})
    agent.verbose = False
    agent.input_processor = _InputProcessor()
    agent.output_processor = _OutputProcessor()
    agent.prompt_manager = SimpleNamespace()
    agent.tool_definitions = []
    agent.mcp_server_definitions = ""
    agent._sub_agent_names = frozenset()
    agent._skill_server_names = frozenset()
    agent._tool_calls = {}
    agent._metrics_enabled = include_metrics
    agent._tool_call_stats = (
        {
            stage: {}
            for stage in (
                "attempted",
                "arguments_valid",
                "dispatched",
                "succeeded",
            )
        }
        if include_metrics
        else None
    )
    validator = ToolCallValidationMiddleware(
        OmegaConf.create({"max_retries": 2, "atomic_batch": True})
    )
    observer = _ObserverMiddleware()
    metrics = MetricsMiddleware(OmegaConf.create({"billing_log_path": ""}))
    agent.middleware = [validator, observer]
    if include_metrics:
        agent.middleware.append(metrics)
    agent.tool_manager = _ToolManager()
    agent.skill_manager = _SkillManager()
    agent.run_sub_agents_as_mcp_tools = AsyncMock(return_value=[])
    agent.llm_client = _LLMClient(batches)
    return agent, observer


@pytest.mark.asyncio
async def test_after_parse_is_broadcast_and_retry_is_atomic(monkeypatch) -> None:
    agent, observer = _make_agent(
        [
            ([_call("suppressed")], [_bad("bad")]),
            ([_call("executed")], []),
            ([], []),
        ]
    )
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    result = await agent.run_internal(AgentContext())

    assert result["final_boxed_answer"] == "answer"
    assert observer.parse_events == [(1, 1), (1, 0), (0, 0)]
    assert [[call["id"] for call in batch] for batch in agent.tool_manager.batches] == [
        ["executed"]
    ]
    assert agent._tool_calls == {"browse::search": 3}
    assert agent._tool_call_stats == {
        "attempted": {"browse::search": 3},
        "arguments_valid": {"browse::search": 2},
        "dispatched": {"browse::search": 1},
        "succeeded": {"browse::search": 1},
    }
    assert "private-query" not in repr(agent.llm_client.histories[1])
    assert "unsafe-arguments-0" not in repr(tracer.saved_states)


@pytest.mark.asyncio
async def test_native_duplicate_retry_rolls_back_unexecuted_assistant_batch(
    monkeypatch,
) -> None:
    first = _call("first")
    duplicate = _call("duplicate")
    agent, _observer = _make_agent([([first], []), ([duplicate], []), ([], [])])
    agent.llm_client = _NativeLLMClient(
        [([first], []), ([duplicate], []), ([], [])]
    )
    agent.middleware.insert(
        1,
        DuplicateDetectionMiddleware(
            OmegaConf.create({"max_duplicate_rollbacks": 3})
        ),
    )
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    await agent.run_internal(AgentContext())

    assert [[call["id"] for call in batch] for batch in agent.tool_manager.batches] == [
        ["first"]
    ]
    retry_history = agent.llm_client.histories[2]
    assert not any(
        message.get("role") == "assistant"
        and any(
            call.get("id") == "duplicate" for call in message.get("tool_calls", [])
        )
        for message in retry_history
    )
    assert retry_history[-1]["role"] == "user"
    assert "already called" in retry_history[-1]["content"]


@pytest.mark.asyncio
async def test_native_retry_persists_closed_history_before_next_provider_call(
    monkeypatch,
) -> None:
    first = _call("first")
    duplicate = _call("duplicate")
    agent, _observer = _make_agent([([first], []), ([duplicate], [])])
    agent.llm_client = _NativeLLMClient([([first], []), ([duplicate], [])])
    agent.middleware.insert(
        1,
        DuplicateDetectionMiddleware(
            OmegaConf.create({"max_duplicate_rollbacks": 3})
        ),
    )
    original_create_message = agent.llm_client.create_message

    async def fail_after_retry(**kwargs):
        if agent.llm_client.call_count == 2:
            agent.llm_client.histories.append(list(kwargs["message_history"]))
            raise asyncio.TimeoutError()
        return await original_create_message(**kwargs)

    agent.llm_client.create_message = fail_after_retry
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    with pytest.raises(asyncio.TimeoutError):
        await agent.run_internal(AgentContext())

    assert "already called" in tracer.saved_states[-1]
    assert "'id': 'duplicate'" not in tracer.saved_states[-1]


@pytest.mark.asyncio
async def test_mixed_protocol_text_retries_atomically_without_dispatch(monkeypatch):
    secret = "Grey Goose private subtask"
    mixed_response = (
        "<use_mcp_tool><server_name>browse</server_name>"
        "<tool_name>search</tool_name>"
        '<arguments>{"query": "Johnnie Walker"}</arguments></use_mcp_tool>'
        f'<invoke name="execute_subtask"><subtask>{secret}</subtask></invoke>'
        '<INVOKE name="execute_subtask"><arguments>private-two</arguments></INVOKE>'
        '<  invoke\n name="execute_subtask"><subtask>private-three</subtask>'
        "</  invoke  >"
    )
    agent, observer = _make_agent([])
    agent.llm_client = _TextParsingLLMClient(
        [mixed_response, "Corrected turn completed without tool calls."]
    )
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    await agent.run_internal(AgentContext())

    assert observer.parse_events == [(1, 3), (0, 0)]
    assert agent.llm_client.call_count == 2
    assert agent.tool_manager.batches == []
    persisted = repr((tracer.logs, tracer.saved_states, agent.llm_client.histories))
    assert secret not in persisted
    assert "private-two" not in persisted
    assert "private-three" not in persisted


@pytest.mark.asyncio
async def test_json_v1_malformed_sibling_retries_atomically_without_dispatch(
    monkeypatch,
) -> None:
    secret = "private malformed JSON payload"
    first_response = (
        '<tool_calls> {"calls":['
        '{"server_name":"browse","tool_name":"search",'
        '"arguments":{"query":"safe sibling"}},'
        '{"server_name":"worker","tool_name":"execute_subtask",'
        f'"arguments":["{secret}"]}}]}}'
    )
    corrected_response = (
        '<tool_calls> {"calls":['
        '{"server_name":"browse","tool_name":"search",'
        '"arguments":{"query":"corrected"}}]}'
    )
    agent, observer = _make_agent([])
    agent.tool_protocol = build_tool_protocol_codec("json_v1")
    agent.llm_client = _TextParsingLLMClient(
        [first_response, corrected_response, "Completed after the tool result."]
    )
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    await agent.run_internal(AgentContext())

    assert observer.parse_events == [(1, 1), (1, 0), (0, 0)]
    assert agent.llm_client.call_count == 3
    assert len(agent.tool_manager.batches) == 1
    assert agent.tool_manager.batches[0][0]["arguments"] == {"query": "corrected"}
    persisted = repr((tracer.logs, tracer.saved_states, agent.llm_client.histories))
    assert secret not in persisted


@pytest.mark.asyncio
async def test_pure_invoke_text_is_not_treated_as_natural_completion(monkeypatch):
    agent, observer = _make_agent([])
    agent.llm_client = _TextParsingLLMClient(
        [
            '<invoke name="execute_subtask"><subtask>private</subtask></invoke>',
            "Corrected natural-language completion.",
        ]
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    await agent.run_internal(AgentContext())

    assert observer.parse_events == [(0, 1), (0, 0)]
    assert agent.llm_client.call_count == 2
    assert agent.tool_manager.batches == []


@pytest.mark.asyncio
async def test_unsupported_invoke_exhaustion_does_not_persist_payload(
    monkeypatch,
) -> None:
    secret = "never persist this subtask"
    invoke_response = (
        f'<invoke name="execute_subtask"><subtask>{secret}</subtask></invoke>'
    )
    agent, _observer = _make_agent([])
    agent.llm_client = _TextParsingLLMClient([invoke_response] * 3)
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    with pytest.raises(AgentRunFailure) as exc_info:
        await agent.run_internal(AgentContext())

    persisted = repr((exc_info.value, tracer.logs, tracer.saved_states))
    assert secret not in persisted
    assert "<subtask>" not in persisted


@pytest.mark.asyncio
async def test_after_parse_abort_raises_generic_failure_after_run_end(
    monkeypatch,
) -> None:
    agent, observer = _make_agent(
        [([], [_bad("one")]), ([], [_bad("two")]), ([], [_bad("three")])]
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(
        AgentRunFailure, match="malformed_tool_arguments_exhausted"
    ) as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.reason == "malformed_tool_arguments_exhausted"
    assert observer.parse_events == [(0, 1), (0, 1), (0, 1)]
    assert observer.run_end == [(False, True)]
    assert agent.output_processor.contexts == []
    assert agent.tool_manager.batches == []


@pytest.mark.asyncio
async def test_validation_failure_survives_cleanup_failure(monkeypatch) -> None:
    agent, observer = _make_agent(
        [([], [_bad("one")]), ([], [_bad("two")]), ([], [_bad("three")])]
    )
    agent.middleware.append(_FailingRunEndMiddleware(OmegaConf.create({})))
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(
        AgentRunFailure, match="malformed_tool_arguments_exhausted"
    ) as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.reason == "malformed_tool_arguments_exhausted"
    assert exc_info.value.__notes__ == ["Middleware cleanup also failed: ValueError"]
    assert observer.run_end == [(False, True)]
    assert agent.output_processor.contexts == []


@pytest.mark.asyncio
async def test_final_turn_post_parse_retry_becomes_generic_failed_run(
    monkeypatch,
) -> None:
    agent, observer = _make_agent([([], [_bad("final-turn")])])
    agent.cfg.max_turns = 1
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(AgentRunFailure, match="post_parse_retry_exhausted") as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.reason == "post_parse_retry_exhausted"
    assert observer.run_end == [(True, True)]
    assert agent.output_processor.contexts == []
    assert agent.tool_manager.batches == []


@pytest.mark.parametrize(
    "resume_error",
    [
        AgentRunFailure("recovered_worker_failed"),
        RuntimeError("resume_transport_failed"),
    ],
)
@pytest.mark.asyncio
async def test_resume_failure_closes_started_middleware_lifecycle(
    monkeypatch, resume_error
) -> None:
    agent, observer = _make_agent([])
    agent._resume_dangling_sub_agent_calls = AsyncMock(side_effect=resume_error)
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(type(resume_error), match=str(resume_error)):
        await agent.run_internal(
            AgentContext(
                message_history=[{"role": "assistant", "content": "dangling"}],
                system_prompt="system",
                resume_trace_dir="offline-resume",
            )
        )

    assert observer.run_end == [(False, True)]


@pytest.mark.asyncio
async def test_controlled_child_failure_closes_started_middleware_lifecycle(
    monkeypatch,
) -> None:
    worker_call = _call("worker")
    worker_call["server_name"] = "worker"
    worker_call["tool_name"] = "execute_subtask"
    agent, first_observer = _make_agent([([worker_call], [])], include_metrics=False)
    second_observer = _ObserverMiddleware()
    first_observer.on_run_start = AsyncMock()
    second_observer.on_run_start = AsyncMock()
    agent.middleware = [first_observer, second_observer]
    agent._sub_agent_names = frozenset({"worker"})
    child_failure = AgentRunFailure("controlled_child_failed")
    agent.run_sub_agents_as_mcp_tools.side_effect = child_failure
    agent._resume_dangling_sub_agent_calls = AsyncMock(
        side_effect=AssertionError("resume path must not run")
    )
    tracer = _Tracer()
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: tracer
    )

    with pytest.raises(AgentRunFailure) as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value is child_failure
    assert exc_info.value.reason == "controlled_child_failed"
    assert first_observer.on_run_start.await_count == 1
    assert second_observer.on_run_start.await_count == 1
    assert first_observer.run_end == [(False, True)]
    assert second_observer.run_end == [(False, True)]
    assert agent.output_processor.contexts == []
    agent._resume_dangling_sub_agent_calls.assert_not_awaited()
    assert any(
        event.get("level") == "ERROR"
        and event.get("data") == {"reason": "controlled_child_failed"}
        for event in tracer.logs
    )


@pytest.mark.asyncio
async def test_agent_without_metrics_preserves_legacy_execution_batch_count(
    monkeypatch,
) -> None:
    agent, _observer = _make_agent(
        [
            ([_call("suppressed")], [_bad("malformed")]),
            ([_call("executed")], []),
            ([], []),
        ],
        include_metrics=False,
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    await agent.run_internal(AgentContext())

    assert agent._tool_calls == {"browse::search": 1}
    assert agent._tool_call_stats is None


@pytest.mark.parametrize("failure_site", ["llm", "tool", "child"])
@pytest.mark.asyncio
async def test_uncontrolled_failures_close_middleware_lifecycle_once(
    monkeypatch, failure_site
) -> None:
    call = _call("worker") if failure_site == "child" else _call("external")
    if failure_site == "child":
        call["server_name"] = "worker"
        call["tool_name"] = "execute_subtask"
    batches = [] if failure_site == "llm" else [([call], [])]
    agent, observer = _make_agent(batches)
    agent._sub_agent_names = frozenset({"worker"})
    if failure_site == "llm":
        agent.llm_client.create_message = AsyncMock(side_effect=asyncio.TimeoutError())
    elif failure_site == "tool":
        agent.tool_manager.execute_tool_calls_batch = AsyncMock(
            side_effect=RuntimeError("tool_transport_failed")
        )
    else:
        agent.run_sub_agents_as_mcp_tools.side_effect = RuntimeError(
            "child_runtime_failed"
        )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(BaseException):
        await agent.run_internal(AgentContext())

    assert observer.run_end == [(False, True)]


@pytest.mark.asyncio
async def test_verbose_malformed_response_does_not_echo_arguments(
    monkeypatch, capsys
) -> None:
    agent, _observer = _make_agent(
        [([], [_bad("one")]), ([], [_bad("two")]), ([], [_bad("three")])]
    )
    agent.verbose = True
    agent.llm_client.create_message = AsyncMock(
        return_value=LLMOutput(
            response_text="<arguments>private-query</arguments>",
            is_invalid=False,
            assistant_message={"role": "assistant", "content": "private-query"},
            raw_response=None,
        )
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(AgentRunFailure):
        await agent.run_internal(AgentContext())

    assert "private-query" not in capsys.readouterr().out


@pytest.mark.asyncio
async def test_metrics_records_dispatch_before_result_policy_failure(
    monkeypatch,
) -> None:
    agent, _observer = _make_agent([([_call("executed")], [])])
    agent.tool_manager.execute_tool_calls_batch = AsyncMock(
        return_value=([("executed", {"error": "tool_failed"})], False)
    )
    agent.middleware.append(_RaisingAfterToolMiddleware(OmegaConf.create({})))
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(RuntimeError, match="result_policy_failed"):
        await agent.run_internal(AgentContext())

    assert agent._tool_call_stats == {
        "attempted": {"browse::search": 1},
        "arguments_valid": {"browse::search": 1},
        "dispatched": {"browse::search": 1},
        "succeeded": {},
    }


@pytest.mark.asyncio
async def test_cleanup_failure_adds_type_note_without_replacing_run_failure(
    monkeypatch,
) -> None:
    agent, _observer = _make_agent([([_call("external")], [])])
    agent.middleware.append(_FailingRunEndMiddleware(OmegaConf.create({})))
    agent.tool_manager.execute_tool_calls_batch = AsyncMock(
        side_effect=RuntimeError("tool_transport_failed")
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(RuntimeError, match="tool_transport_failed") as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.__notes__ == ["Middleware cleanup also failed: ValueError"]


def _write_plan(path, statuses: list[str]) -> None:
    path.write_text(
        json.dumps(
            {
                "items": [
                    {
                        "id": str(index),
                        "description": f"scope-{index}",
                        "status": status,
                    }
                    for index, status in enumerate(statuses)
                ]
            }
        ),
        encoding="utf-8",
    )


@pytest.mark.asyncio
async def test_plan_guard_exhaustion_raises_generic_failure_without_summary(
    monkeypatch, tmp_path
) -> None:
    plan_file = tmp_path / "plan.json"
    _write_plan(plan_file, ["in_progress"] * 4)
    agent, observer = _make_agent([([], []), ([], [])])
    agent.cfg.plan_file = str(plan_file)
    agent.middleware.insert(
        1,
        PlanCompletionGuardMiddleware(
            OmegaConf.create({"plan_file": str(plan_file), "max_retries": 1})
        ),
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(
        AgentRunFailure, match="nonterminal_plan_completion_exhausted"
    ) as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.reason == "nonterminal_plan_completion_exhausted"
    assert observer.run_end == [(False, True)]
    assert agent.output_processor.contexts == []
    assert agent.tool_manager.batches == []


@pytest.mark.asyncio
async def test_tool_call_validation_keeps_error_ownership_with_plan_guard(
    monkeypatch, tmp_path
) -> None:
    plan_file = tmp_path / "plan.json"
    _write_plan(plan_file, ["in_progress"])
    agent, _observer = _make_agent(
        [([], [_bad("one")]), ([], [_bad("two")]), ([], [_bad("three")])]
    )
    agent.middleware.insert(
        1,
        PlanCompletionGuardMiddleware(
            OmegaConf.create({"plan_file": str(plan_file), "max_retries": 1})
        ),
    )
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    with pytest.raises(
        AgentRunFailure, match="malformed_tool_arguments_exhausted"
    ) as exc_info:
        await agent.run_internal(AgentContext())

    assert exc_info.value.reason == "malformed_tool_arguments_exhausted"
    assert agent.output_processor.contexts == []
    assert agent.tool_manager.batches == []


@pytest.mark.asyncio
async def test_agent_without_plan_guard_preserves_natural_completion(
    monkeypatch, tmp_path
) -> None:
    plan_file = tmp_path / "plan.json"
    _write_plan(plan_file, ["pending"])
    agent, _observer = _make_agent([([], [])])
    agent.cfg.plan_file = str(plan_file)
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    result = await agent.run_internal(AgentContext())

    assert result["final_boxed_answer"] == "answer"
    assert agent.llm_client.call_count == 1


@pytest.mark.asyncio
async def test_plan_guard_retry_then_valid_call_continues(
    monkeypatch, tmp_path
) -> None:
    plan_file = tmp_path / "plan.json"
    _write_plan(plan_file, ["in_progress"])
    agent, _observer = _make_agent([([], []), ([_call("remaining")], []), ([], [])])
    agent.cfg.plan_file = str(plan_file)
    guard = PlanCompletionGuardMiddleware(
        OmegaConf.create({"plan_file": str(plan_file), "max_retries": 1})
    )
    agent.middleware.insert(1, guard)
    original_execute = agent.tool_manager.execute_tool_calls_batch

    async def execute_and_finish(calls):
        result = await original_execute(calls)
        _write_plan(plan_file, ["done"])
        return result

    agent.tool_manager.execute_tool_calls_batch = execute_and_finish
    monkeypatch.setattr(
        "miroflow.agents.iterative_agent_with_rollback.get_tracer", lambda: _Tracer()
    )

    result = await agent.run_internal(AgentContext())

    assert result["final_boxed_answer"] == "answer"
    assert agent.llm_client.call_count == 3
    assert [[call["id"] for call in batch] for batch in agent.tool_manager.batches] == [
        ["remaining"]
    ]
