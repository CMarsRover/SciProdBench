from __future__ import annotations

import weakref
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from omegaconf import OmegaConf
from tenacity import stop_after_attempt, wait_none

from miroflow.llm.base import ContextLimitError
from miroflow.llm.gpt5_openai import GPT5OpenAIClient


def _usage() -> SimpleNamespace:
    return SimpleNamespace(
        prompt_tokens=17,
        completion_tokens=5,
        prompt_tokens_details=SimpleNamespace(cached_tokens=11),
    )


def _chunk(
    content: str | None = None,
    *,
    finish_reason: str | None = None,
    usage=None,
    choices: bool = True,
) -> SimpleNamespace:
    chunk_choices = []
    if choices:
        chunk_choices.append(
            SimpleNamespace(
                delta=SimpleNamespace(content=content),
                finish_reason=finish_reason,
            )
        )
    return SimpleNamespace(choices=chunk_choices, usage=usage)


class _FakeAsyncStream:
    def __init__(self, chunks) -> None:
        self._chunks = iter(chunks)

    def __aiter__(self):
        return self

    async def __anext__(self):
        try:
            return next(self._chunks)
        except StopIteration:
            raise StopAsyncIteration from None


class _TrackedChunk:
    __slots__ = ("choices", "usage", "__weakref__")

    def __init__(self, content: str) -> None:
        self.choices = [
            SimpleNamespace(
                delta=SimpleNamespace(content=content), finish_reason=None
            )
        ]
        self.usage = None


class _ManySmallChunks:
    def __init__(self, count: int) -> None:
        self._count = count
        self._index = 0
        self.live_chunks: weakref.WeakSet[_TrackedChunk] = weakref.WeakSet()
        self.max_live_chunks = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= self._count:
            raise StopAsyncIteration
        self._index += 1
        chunk = _TrackedChunk("x")
        self.live_chunks.add(chunk)
        self.max_live_chunks = max(self.max_live_chunks, len(self.live_chunks))
        return chunk


class _InterruptedStream:
    def __init__(self) -> None:
        self._yielded = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        if not self._yielded:
            self._yielded = True
            return _chunk("partial")
        raise RuntimeError("fake SSE interrupted")


def _client(*, stream: bool | None) -> GPT5OpenAIClient:
    client = object.__new__(GPT5OpenAIClient)
    cfg = {"tool_mode": None}
    if stream is not None:
        cfg["stream"] = stream
    client.cfg = OmegaConf.create(cfg)
    client.async_client = True
    client.disable_cache_control = True
    client.temperature = 0.1
    client.top_k = -1
    client.min_p = 0.0
    client.repetition_penalty = 1.0
    client.model_name = "offline-test-model"
    client.max_tokens = 1024
    client.reasoning_effort = "medium"
    client.top_p = 1.0
    client.last_call_tokens = {}
    return client


@pytest.mark.asyncio
async def test_explicit_stream_false_is_not_overridden_by_environment(
    monkeypatch,
) -> None:
    monkeypatch.setenv("LLM_STREAM", "true")
    client = _client(stream=False)
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content="done"),
            )
        ],
        usage=None,
    )
    client._create_completion_with_service_tier_fallback = AsyncMock(
        return_value=response
    )

    result = await client._create_message("", [], [])

    params = client._create_completion_with_service_tier_fallback.await_args.args[0]
    assert params["stream"] is False
    assert "stream_options" not in params
    assert result is response


@pytest.mark.asyncio
async def test_explicit_stream_true_keeps_interactive_streaming(monkeypatch) -> None:
    monkeypatch.setenv("LLM_STREAM", "false")
    client = _client(stream=True)
    usage = _usage()
    stream = _FakeAsyncStream(
        [
            _chunk("hel"),
            _chunk("lo", finish_reason="stop"),
            _chunk(usage=usage, choices=False),
        ]
    )
    client._create_completion_with_service_tier_fallback = AsyncMock(
        return_value=stream
    )

    result = await client._create_message("", [], [])

    params = client._create_completion_with_service_tier_fallback.await_args.args[0]
    assert params["stream"] is True
    assert params["stream_options"] == {"include_usage": True}
    assert result.choices[0].message.content == "hello"
    assert result.choices[0].finish_reason == "stop"
    assert result.usage is usage
    assert client.last_call_tokens == {
        "prompt_tokens": 17,
        "completion_tokens": 5,
        "cached_tokens": 11,
    }


@pytest.mark.asyncio
async def test_environment_stream_fallback_only_applies_when_config_is_absent(
    monkeypatch,
) -> None:
    monkeypatch.setenv("LLM_STREAM", "true")
    client = _client(stream=None)
    client._create_completion_with_service_tier_fallback = AsyncMock(
        return_value=_FakeAsyncStream([_chunk("done", finish_reason="stop")])
    )

    result = await client._create_message("", [], [])

    params = client._create_completion_with_service_tier_fallback.await_args.args[0]
    assert params["stream"] is True
    assert result.choices[0].message.content == "done"


@pytest.mark.asyncio
async def test_streaming_collects_usage_from_trailing_empty_choices_chunk() -> None:
    client = _client(stream=True)
    usage = _usage()

    result = await client._collect_stream_response(
        _FakeAsyncStream(
            [
                _chunk(choices=False),
                _chunk(None),
                _chunk("answer"),
                _chunk("", finish_reason="stop"),
                _chunk(usage=usage, choices=False),
            ]
        )
    )

    assert result.choices[0].message.content == "answer"
    assert result.choices[0].finish_reason == "stop"
    assert result.usage is usage


@pytest.mark.asyncio
async def test_streaming_preserves_length_finish_reason() -> None:
    client = _client(stream=True)

    result = await client._collect_stream_response(
        _FakeAsyncStream([_chunk("partial", finish_reason="length")])
    )

    assert result.choices[0].message.content == "partial"
    assert result.choices[0].finish_reason == "length"


@pytest.mark.asyncio
async def test_streaming_empty_content_keeps_existing_stop_shape() -> None:
    client = _client(stream=True)

    result = await client._collect_stream_response(
        _FakeAsyncStream(
            [_chunk(choices=False), _chunk(None), _chunk("", finish_reason="stop")]
        )
    )

    assert result.choices[0].message.content == ""
    assert result.choices[0].finish_reason == "stop"


@pytest.mark.parametrize(
    "chunks",
    [
        [_chunk(choices=False)],
        [_chunk("", finish_reason="stop")],
    ],
)
@pytest.mark.asyncio
async def test_empty_stream_response_keeps_existing_error_handling(chunks) -> None:
    client = _client(stream=True)
    client._create_completion_with_service_tier_fallback = AsyncMock(
        return_value=_FakeAsyncStream(chunks)
    )
    single_attempt = GPT5OpenAIClient._create_message.retry_with(
        stop=stop_after_attempt(1), wait=wait_none()
    )

    with pytest.raises(Exception, match="finish_reason is 'stop', but content is empty"):
        await single_attempt(client, "", [], [])


@pytest.mark.asyncio
async def test_stream_and_non_stream_responses_have_the_same_normalized_shape() -> None:
    client = _client(stream=True)
    usage = _usage()
    non_stream = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="same"), finish_reason="stop"
            )
        ],
        usage=usage,
    )

    streamed = await client._collect_stream_response(
        _FakeAsyncStream(
            [
                _chunk("sa"),
                _chunk("me", finish_reason="stop"),
                _chunk(usage=usage, choices=False),
            ]
        )
    )

    def normalized(response) -> tuple[str, str, object]:
        choice = response.choices[0]
        return choice.message.content, choice.finish_reason, response.usage

    assert normalized(streamed) == normalized(non_stream)


@pytest.mark.asyncio
async def test_stream_does_not_retain_all_chunk_objects() -> None:
    client = _client(stream=True)
    stream = _ManySmallChunks(10_000)

    result = await client._collect_stream_response(stream)

    assert result.choices[0].message.content == "x" * 10_000
    assert stream.max_live_chunks <= 2
    assert len(stream.live_chunks) == 0


@pytest.mark.asyncio
async def test_stream_interruption_propagates_without_partial_response() -> None:
    client = _client(stream=True)

    with pytest.raises(RuntimeError, match="fake SSE interrupted"):
        await client._collect_stream_response(_InterruptedStream())


@pytest.mark.asyncio
async def test_stream_interruption_keeps_existing_retry_semantics() -> None:
    client = _client(stream=True)
    client._create_completion_with_service_tier_fallback = AsyncMock(
        side_effect=[
            _InterruptedStream(),
            _FakeAsyncStream([_chunk("complete", finish_reason="stop")]),
        ]
    )
    two_attempts_without_wait = GPT5OpenAIClient._create_message.retry_with(
        stop=stop_after_attempt(2), wait=wait_none()
    )

    result = await two_attempts_without_wait(client, "", [], [])

    assert result.choices[0].message.content == "complete"
    assert client._create_completion_with_service_tier_fallback.await_count == 2


@pytest.mark.asyncio
async def test_stream_length_keeps_context_limit_error_non_retriable() -> None:
    client = _client(stream=True)
    client._create_completion_with_service_tier_fallback = AsyncMock(
        return_value=_FakeAsyncStream(
            [_chunk("partial", finish_reason="length")]
        )
    )

    with pytest.raises(ContextLimitError, match="finish_reason=length"):
        await client._create_message("", [], [])

    assert client._create_completion_with_service_tier_fallback.await_count == 1
