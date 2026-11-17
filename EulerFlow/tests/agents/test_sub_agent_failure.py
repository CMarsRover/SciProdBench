# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""A worker that dies after LLM retries is reported back, not fatal to the task."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from miroflow.agents.base import BaseAgent
from miroflow.llm.base import QuotaExhaustedError


class _Worker:
    def __init__(self, exc):
        self.exc = exc

    async def run_as_mcp_tool(self, ctx, return_ctx_key):
        raise self.exc


def _dispatch(exc):
    parent = SimpleNamespace(
        sub_agents={"compute-worker": {"return_ctx_key": "summary"}},
        create_sub_module=lambda cfg, name=None: _Worker(exc),
        _aggregate_sub_agent_stats=lambda sub: None,
    )
    return BaseAgent._make_sub_agent_dispatch(parent, None)


CALL = {"id": "c1", "server_name": "compute-worker", "arguments": {"subtask": "fit"}}


def test_connection_error_becomes_error_result():
    call_id, result = asyncio.run(_dispatch(RuntimeError("Connection error."))(CALL))
    assert call_id == "c1"
    assert result["result"].startswith("[ERROR] compute-worker aborted")
    assert "Connection error." in result["result"]


def test_quota_exhaustion_still_raises():
    with pytest.raises(QuotaExhaustedError):
        asyncio.run(_dispatch(QuotaExhaustedError("model", "balance"))(CALL))
