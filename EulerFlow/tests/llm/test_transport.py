"""Offline contracts for shared SDK lifetime and task-local billing."""

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from omegaconf import OmegaConf
from tenacity import stop_after_attempt, wait_none

from eulerflow.llm.gpt5_openai import GPT5OpenAIClient
from eulerflow.llm.transport import LLMTransport
from eulerflow.runtime.context import TaskIdentity, TaskRuntimeContext


def config(**extra):
    return OmegaConf.create(
        dict(
            provider_class="GPT5OpenAIClient",
            model_name="offline",
            temperature=0.1,
            top_p=1.0,
            min_p=0.0,
            top_k=-1,
            reasoning_effort="medium",
            repetition_penalty=1.0,
            max_tokens=1024,
            max_context_length=4096,
            async_client=True,
            use_tool_calls=False,
            disable_cache_control=True,
            billing_enabled=True,
            billing_price_input=2.0,
            billing_price_cached_input=0.5,
            billing_price_output=4.0,
            **extra,
        )
    )


def context(tmp_path, name):
    records = []
    ctx = TaskRuntimeContext.create(tmp_path, TaskIdentity(name, "run"))
    return replace(
        ctx, billing_scope=SimpleNamespace(record_usage=records.append)
    ), records


def response(prompt=17, cached=11):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content="answer"), finish_reason="stop"
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=prompt,
            completion_tokens=5,
            prompt_tokens_details=SimpleNamespace(cached_tokens=cached),
        ),
    )


def sdk(create):
    return SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
        close=AsyncMock(),
    )


def client(transport, ctx, **extra):
    return GPT5OpenAIClient(
        config(**extra), transport=transport, context=ctx, agent_run_id="agent"
    )


@pytest.mark.asyncio
async def test_concurrent_usage_is_task_local_and_close_is_owner_only(tmp_path):
    async def create(**params):
        await asyncio.sleep(0)
        return response(int(params["messages"][0]["content"][0]["text"]), 2)

    provider = sdk(create)
    transport = LLMTransport(provider, max_concurrency=8)
    pairs = [context(tmp_path, f"task-{n}") for n in range(100)]
    clients = [client(transport, ctx) for ctx, _ in pairs]
    outputs = await asyncio.gather(
        *(c.create_message(message_text=str(n + 3)) for n, c in enumerate(clients))
    )
    assert all(out.response_text == "answer" for out in outputs)
    for n, (c, (ctx, records)) in enumerate(zip(clients, pairs)):
        assert c.total_tokens["prompt_tokens"] == n + 3
        assert records[0]["scope_key"] == ctx.identity.scope_key
        assert records[0]["cached_tokens"] == 2
        assert records[0]["cost_usd"] == pytest.approx(
            ((n + 1) * 2 + 1 + 20) / 1_000_000
        )
    clients[0].close()
    await clients[0].aclose()
    await clients[1].create_message(message_text="9")
    provider.close.assert_not_awaited()
    await asyncio.gather(transport.aclose(), transport.aclose())
    provider.close.assert_awaited_once()
    with pytest.raises(RuntimeError, match="closed"):
        await clients[1].create_message(message_text="9")


@pytest.mark.asyncio
async def test_cancel_one_request_does_not_retry_or_close_other_requests(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def create(**params):
        text = params["messages"][0]["content"][0]["text"]
        calls.append(text)
        if text == "cancel":
            entered.set()
            await release.wait()
        return response()

    provider = sdk(create)
    transport = LLMTransport(provider)
    first = client(transport, context(tmp_path, "a")[0])
    second = client(transport, context(tmp_path, "b")[0])
    first._create_message = first._create_message.retry_with(
        wait=wait_none(), stop=stop_after_attempt(2)
    ).__get__(first)
    pending = asyncio.create_task(first.create_message(message_text="cancel"))
    await entered.wait()
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(pending, 1)
    assert calls == ["cancel"]
    assert (await second.create_message(message_text="ok")).response_text == "answer"
    provider.close.assert_not_awaited()
    await transport.aclose()


@pytest.mark.asyncio
async def test_owner_close_drains_inflight_and_survives_waiter_cancellation(tmp_path):
    entered, release = asyncio.Event(), asyncio.Event()

    async def create(**params):
        entered.set()
        await release.wait()
        return response()

    provider = sdk(create)
    transport = LLMTransport(provider, max_concurrency=1)
    bound = client(transport, context(tmp_path, "a")[0])
    pending = asyncio.create_task(bound.create_message(message_text="ok"))
    await entered.wait()
    closer = asyncio.create_task(transport.aclose())
    await asyncio.sleep(0)
    closer.cancel()
    with pytest.raises(asyncio.CancelledError):
        await closer
    provider.close.assert_not_awaited()
    release.set()
    await pending
    await transport.aclose()
    provider.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_missing_usage_does_not_rebill_previous_response(tmp_path):
    missing = response()
    missing.usage = None
    provider = sdk(AsyncMock(side_effect=[response(), missing]))
    transport = LLMTransport(provider)
    ctx, records = context(tmp_path, "a")
    bound = client(transport, ctx)
    await bound.create_message(message_text="one")
    await bound.create_message(message_text="two")
    assert bound.total_tokens["prompt_tokens"] == 17
    assert records[1]["prompt_tokens"] == 0
    await transport.aclose()


@pytest.mark.asyncio
async def test_stream_cancel_closes_only_response_stream(tmp_path):
    entered = asyncio.Event()

    class Stream:
        closed = 0

        def __aiter__(self):
            return self

        async def __anext__(self):
            entered.set()
            await asyncio.Event().wait()

        async def close(self):
            self.closed += 1

    stream = Stream()
    provider = sdk(AsyncMock(return_value=stream))
    transport = LLMTransport(provider)
    bound = client(transport, context(tmp_path, "a")[0], stream=True)
    pending = asyncio.create_task(bound.create_message(message_text="one"))
    await entered.wait()
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(pending, 1)
    assert stream.closed == 1
    provider.close.assert_not_awaited()
    await transport.aclose()


@pytest.mark.asyncio
async def test_pending_bound_cancel_and_close_reject_waiters(tmp_path):
    from eulerflow.llm.transport import LLMTransportBusy

    transport = LLMTransport(sdk(AsyncMock()), max_concurrency=1, max_pending=1)
    ctx = context(tmp_path, "a")[0]
    entered, release = asyncio.Event(), asyncio.Event()

    async def hold():
        async with transport.request(ctx):
            entered.set()
            await release.wait()

    active = asyncio.create_task(hold())
    await entered.wait()
    waiting = asyncio.create_task(hold())
    await asyncio.sleep(0)
    with pytest.raises(LLMTransportBusy):
        async with transport.request(ctx):
            pass
    waiting.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting
    waiting = asyncio.create_task(hold())
    await asyncio.sleep(0)
    close = asyncio.create_task(transport.aclose())
    await asyncio.sleep(0)
    release.set()
    await active
    with pytest.raises(RuntimeError, match="closed"):
        await waiting
    await close


@pytest.mark.asyncio
@pytest.mark.parametrize("queued", [False, True])
async def test_deadline_covers_queue_and_request(tmp_path, queued):
    transport = LLMTransport(sdk(AsyncMock()), max_concurrency=1)
    ctx = context(tmp_path, "a")[0]
    deadline_ctx = replace(ctx, deadline=asyncio.get_running_loop().time() + 0.03)
    started = asyncio.get_running_loop().time()

    async def expired_request():
        async with transport.request(deadline_ctx):
            await asyncio.Event().wait()

    if queued:
        async with transport.request(ctx):
            with pytest.raises(TimeoutError):
                await asyncio.wait_for(expired_request(), 0.5)
    else:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(expired_request(), 0.5)
    assert asyncio.get_running_loop().time() - started < 0.3
    await transport.aclose()


@pytest.mark.asyncio
async def test_billing_failure_does_not_repeat_provider_request(tmp_path):
    def reject(usage):
        raise RuntimeError("billing unavailable")

    ctx = replace(
        context(tmp_path, "a")[0], billing_scope=SimpleNamespace(record_usage=reject)
    )
    provider = sdk(AsyncMock(return_value=response()))
    transport = LLMTransport(provider)
    with pytest.raises(RuntimeError, match="billing unavailable"):
        await client(transport, ctx).create_message(message_text="ok")
    provider.chat.completions.create.assert_awaited_once()
    await transport.aclose()


@pytest.mark.asyncio
async def test_same_agentrun_is_not_an_unbounded_waiting_queue(tmp_path):
    from eulerflow.llm.transport import LLMTransportBusy

    entered, release = asyncio.Event(), asyncio.Event()

    async def create(**params):
        entered.set()
        await release.wait()
        return response()

    transport = LLMTransport(sdk(create))
    bound = client(transport, context(tmp_path, "a")[0])
    pending = asyncio.create_task(bound.create_message(message_text="one"))
    await entered.wait()
    with pytest.raises(LLMTransportBusy):
        await asyncio.wait_for(bound.create_message(message_text="two"), 0.1)
    release.set()
    await pending
    await transport.aclose()


@pytest.mark.asyncio
async def test_stream_success_retains_usage_and_closes_stream(tmp_path):
    class Stream:
        close = AsyncMock()

        def __aiter__(self):
            async def chunks():
                yield SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            delta=SimpleNamespace(content="hello"), finish_reason="stop"
                        )
                    ],
                    usage=None,
                )
                yield SimpleNamespace(choices=[], usage=response().usage)

            return chunks()

    stream = Stream()
    provider = sdk(AsyncMock(return_value=stream))
    transport = LLMTransport(provider)
    ctx, records = context(tmp_path, "a")
    output = await client(transport, ctx, stream=True).create_message(
        message_text="one"
    )
    assert output.response_text == "hello"
    assert records[0]["cached_tokens"] == 11
    stream.close.assert_awaited_once()
    await transport.aclose()


@pytest.mark.asyncio
async def test_retry_policy_retained_and_success_billed_once(tmp_path):
    create = AsyncMock(
        side_effect=[RuntimeError("temporary"), RuntimeError("temporary"), response()]
    )
    transport = LLMTransport(sdk(create))
    ctx, records = context(tmp_path, "a")
    bound = client(transport, ctx)
    bound._create_message = bound._create_message.retry_with(
        wait=wait_none(), stop=stop_after_attempt(2)
    ).__get__(bound)
    await bound.create_message(message_text="one")
    assert create.await_count == 3
    assert len(records) == 1
    await transport.aclose()


@pytest.mark.asyncio
async def test_native_tools_stay_nonstream_in_shared_mode(tmp_path):
    result = response()
    result.choices[0].finish_reason = "tool_calls"
    result.choices[0].message.content = None
    result.choices[0].message.tool_calls = [
        SimpleNamespace(
            id="call-1",
            function=SimpleNamespace(name="search-find", arguments='{"q":"x"}'),
        )
    ]
    create = AsyncMock(return_value=result)
    transport = LLMTransport(sdk(create))
    bound = client(
        transport, context(tmp_path, "a")[0], tool_mode="provider_native", stream=True
    )
    output = await bound.create_message(
        message_text="one",
        tool_definitions=[
            {
                "name": "search",
                "tools": [
                    {
                        "name": "find",
                        "description": "find",
                        "schema": {"type": "object"},
                    }
                ],
            }
        ],
    )
    assert create.call_args.kwargs["stream"] is False
    assert create.call_args.kwargs["tools"][0]["function"]["name"] == "search-find"
    assert output.assistant_message["tool_calls"][0]["id"] == "call-1"
    await transport.aclose()


@pytest.mark.asyncio
async def test_close_error_replayed_without_second_sdk_close():
    provider = sdk(AsyncMock())
    provider.close.side_effect = RuntimeError("close failed")
    transport = LLMTransport(provider)
    for _ in range(2):
        with pytest.raises(RuntimeError, match="close failed"):
            await transport.aclose()
    provider.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_sync_owner_close_is_offloaded():
    import threading

    threads = []
    transport = LLMTransport(
        SimpleNamespace(close=lambda: threads.append(threading.get_ident()))
    )
    await transport.aclose()
    assert threads[0] != threading.get_ident()


@pytest.mark.asyncio
async def test_canonical_cancellation_scope_rejected_before_sdk(tmp_path):
    def cancel():
        raise asyncio.CancelledError

    ctx = replace(
        context(tmp_path, "a")[0],
        cancellation_scope=SimpleNamespace(raise_if_cancelled=cancel),
    )
    provider = sdk(AsyncMock())
    transport = LLMTransport(provider)
    with pytest.raises(asyncio.CancelledError):
        await client(transport, ctx).create_message(message_text="one")
    provider.chat.completions.create.assert_not_awaited()
    await transport.aclose()


def test_opt_in_requires_supported_provider_async_client_and_task_identity(tmp_path):
    class UnsupportedClient(GPT5OpenAIClient):
        supports_shared_transport = False

    from eulerflow.llm.transport import TaskLLMUsage

    transport = LLMTransport(sdk(AsyncMock()))
    ctx = context(tmp_path, "a")[0]
    with pytest.raises(ValueError, match="together"):
        GPT5OpenAIClient(config(), transport=transport)
    with pytest.raises(ValueError, match="validation"):
        UnsupportedClient(config(), transport=transport, context=ctx)
    cfg = config()
    cfg.async_client = False
    with pytest.raises(ValueError, match="async_client"):
        GPT5OpenAIClient(cfg, transport=transport, context=ctx)
    with pytest.raises(TypeError, match="TaskRuntimeContext"):
        TaskLLMUsage(None, "agent")
    with pytest.raises(ValueError, match="non-empty"):
        TaskLLMUsage(ctx, "")
    for size in (0, True, 1.5):
        with pytest.raises(ValueError, match="max_concurrency"):
            LLMTransport(None, max_concurrency=size)
    for size in (-1, True, 1.5):
        with pytest.raises(ValueError, match="max_pending"):
            LLMTransport(None, max_pending=size)


@pytest.mark.asyncio
async def test_repeated_cancel_waits_for_response_cleanup_before_owner_close(tmp_path):
    entered, closing, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

    class Stream:
        def __aiter__(self):
            return self

        async def __anext__(self):
            entered.set()
            await asyncio.Event().wait()

        async def close(self):
            closing.set()
            await release.wait()

    provider = sdk(AsyncMock(return_value=Stream()))
    transport = LLMTransport(provider)
    bound = client(transport, context(tmp_path, "a")[0], stream=True)
    pending = asyncio.create_task(bound.create_message(message_text="one"))
    await entered.wait()
    pending.cancel()
    await closing.wait()
    pending.cancel()
    owner_close = asyncio.create_task(transport.aclose())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert not pending.done()
    provider.close.assert_not_awaited()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await pending
    await owner_close


@pytest.mark.asyncio
async def test_expired_deadline_rejected_even_when_sdk_does_not_yield(tmp_path):
    ctx = replace(
        context(tmp_path, "a")[0], deadline=asyncio.get_running_loop().time() - 1
    )
    provider = sdk(AsyncMock(return_value=response()))
    transport = LLMTransport(provider)
    with pytest.raises(TimeoutError):
        await client(transport, ctx).create_message(message_text="one")
    provider.chat.completions.create.assert_not_awaited()
    await transport.aclose()


@pytest.mark.asyncio
async def test_uncooperative_response_cleanup_is_bounded_and_quarantines_transport(
    tmp_path,
):
    from eulerflow.llm.transport import LLMTransportCleanupError

    closing, release, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()

    class Stream:
        async def close(self):
            closing.set()
            try:
                while not release.is_set():
                    try:
                        await release.wait()
                    except asyncio.CancelledError:
                        pass
            finally:
                finished.set()

    provider = sdk(AsyncMock())
    transport = LLMTransport(provider, cleanup_timeout=0.03)
    ctx = context(tmp_path, "a")[0]
    other_entered, other_release = asyncio.Event(), asyncio.Event()

    async def other_request():
        async with transport.request(ctx):
            other_entered.set()
            await other_release.wait()
        return "completed"

    other = asyncio.create_task(other_request())
    await other_entered.wait()

    async def clean_request():
        async with transport.request(ctx):
            await transport.close_response(Stream())

    pending = asyncio.create_task(clean_request())
    try:
        await closing.wait()
        pending.cancel()
        await asyncio.sleep(0)
        pending.cancel()
        done, _ = await asyncio.wait({pending}, timeout=0.3)
        assert pending in done, "cleanup swallowed cancellation beyond hard deadline"
        with pytest.raises(LLMTransportCleanupError, match="deadline"):
            await pending
        assert transport.pending_cleanup_count == 1
        with pytest.raises(RuntimeError, match="closed"):
            async with transport.request(ctx):
                pass
        owner_close = asyncio.create_task(transport.aclose())
        await asyncio.sleep(0)
        assert not owner_close.done()
        provider.close.assert_not_awaited()
        assert not other.done()
        other_release.set()
        assert await other == "completed"
        done, _ = await asyncio.wait({owner_close}, timeout=0.3)
        assert owner_close in done, "owner waited indefinitely for residual cleanup"
        with pytest.raises(LLMTransportCleanupError, match="deadline"):
            await owner_close
        with pytest.raises(LLMTransportCleanupError, match="deadline"):
            await transport.aclose()
        provider.close.assert_awaited_once()
    finally:
        release.set()
        other_release.set()
        await finished.wait()
        await asyncio.gather(pending, other, return_exceptions=True)
    await asyncio.sleep(0)
    assert transport.pending_cleanup_count == 0


@pytest.mark.asyncio
async def test_uncooperative_sdk_close_has_bounded_owner_result():
    from eulerflow.llm.transport import LLMTransportCleanupError

    release = asyncio.Event()

    async def close():
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                pass

    transport = LLMTransport(SimpleNamespace(close=close), cleanup_timeout=0.03)
    pending = asyncio.create_task(transport.aclose())
    try:
        done, _ = await asyncio.wait({pending}, timeout=0.3)
        assert pending in done, "owner close exceeded its wait deadline"
        with pytest.raises(LLMTransportCleanupError, match="deadline"):
            await pending
        assert transport.pending_cleanup_count == 1
    finally:
        release.set()
        await asyncio.gather(pending, return_exceptions=True)
        await asyncio.sleep(0)
