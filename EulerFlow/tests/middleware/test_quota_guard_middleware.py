# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for QuotaGuardMiddleware.

The guard inspects each tool result in after_tool_call and raises
QuotaExhaustedError when a search tool signals an exhausted quota/balance,
so the run unwinds and the batch can stop instead of burning the rest.
"""

from __future__ import annotations

import pytest
from omegaconf import OmegaConf

from miroflow.llm.base import QuotaExhaustedError
from miroflow.middleware.quota_guard import QuotaGuardMiddleware


def _mw(**overrides) -> QuotaGuardMiddleware:
    cfg = OmegaConf.create({"type": "QuotaGuardMiddleware", **overrides})
    return QuotaGuardMiddleware(cfg=cfg)


def _call(server_name: str, tool_name: str = "t") -> dict:
    return {"id": "c", "server_name": server_name, "tool_name": tool_name}


@pytest.mark.asyncio
async def test_jina_insufficient_balance_raises_with_jina_source():
    mw = _mw()
    call = _call("tool-jina-scrape", "scrape")
    result = {"result": '{"success": false, "error": "Insufficient balance"}'}
    with pytest.raises(QuotaExhaustedError) as ei:
        await mw.after_tool_call(call, result, {})
    assert ei.value.source == "jina"


@pytest.mark.asyncio
async def test_serper_quota_raises_with_serper_source():
    mw = _mw()
    call = _call("tool-serper-search", "google_search")
    result = {"result": "Unexpected error: 403 not enough credits"}
    with pytest.raises(QuotaExhaustedError) as ei:
        await mw.after_tool_call(call, result, {})
    assert ei.value.source == "serper"


@pytest.mark.asyncio
async def test_normal_result_passes_through_unchanged():
    mw = _mw()
    call = _call("tool-serper-search", "google_search")
    result = {"result": '{"organic": [{"title": "ok"}]}'}
    out = await mw.after_tool_call(call, result, {})
    assert out is result  # returned unchanged, no raise


@pytest.mark.asyncio
async def test_non_string_result_is_ignored():
    mw = _mw()
    call = _call("tool-serper-search")
    result = {"result": None}
    out = await mw.after_tool_call(call, result, {})
    assert out is result


@pytest.mark.asyncio
async def test_result_without_result_key_is_ignored():
    mw = _mw()
    call = _call("tool-jina-scrape")
    result = {"status": "ok"}
    out = await mw.after_tool_call(call, result, {})
    assert out is result


@pytest.mark.asyncio
async def test_disabled_guard_never_raises():
    mw = _mw(enabled=False)
    call = _call("tool-jina-scrape", "scrape")
    result = {"result": "Insufficient balance"}
    out = await mw.after_tool_call(call, result, {})
    assert out is result  # disabled → pass through even on a quota error


@pytest.mark.asyncio
async def test_unknown_tool_falls_back_to_server_name_source():
    mw = _mw()
    call = _call("some-other-tool", "do")
    result = {"result": "余额不足"}
    with pytest.raises(QuotaExhaustedError) as ei:
        await mw.after_tool_call(call, result, {})
    assert ei.value.source == "some-other-tool"
