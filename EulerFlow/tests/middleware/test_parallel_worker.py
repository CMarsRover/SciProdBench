from __future__ import annotations

import asyncio

import pytest

from eulerflow.middleware.parallel_worker import run_sub_agents_parallel


@pytest.mark.asyncio
async def test_parallel_workers_settle_all_then_raise_first_exception_by_input_order():
    calls = [{"id": "first"}, {"id": "second"}, {"id": "third"}]
    settled: list[str] = []

    async def dispatch(call):
        delays = {"first": 0.03, "second": 0.01, "third": 0.02}
        await asyncio.sleep(delays[call["id"]])
        settled.append(call["id"])
        if call["id"] == "first":
            raise ValueError("first failure")
        if call["id"] == "second":
            raise RuntimeError("second failure")
        return call["id"], {"result": "ok"}

    with pytest.raises(ValueError, match="first failure"):
        await run_sub_agents_parallel(calls, dispatch)

    assert set(settled) == {"first", "second", "third"}


@pytest.mark.asyncio
async def test_parallel_success_preserves_input_order_and_concurrency_cap():
    calls = [{"id": str(index)} for index in range(4)]
    active = 0
    max_active = 0

    async def dispatch(call):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return call["id"], {"result": call["id"]}

    results = await run_sub_agents_parallel(calls, dispatch, max_concurrency=2)

    assert [call_id for call_id, _ in results] == ["0", "1", "2", "3"]
    assert max_active == 2


@pytest.mark.asyncio
async def test_parallel_empty_batch_is_unchanged():
    assert await run_sub_agents_parallel([], None) == []
