# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for RollbackMiddleware: truncated completions and unparsed MCP tags."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from omegaconf import OmegaConf

from miroflow.middleware.rollback import RollbackMiddleware


def _mw(**overrides) -> RollbackMiddleware:
    cfg = OmegaConf.create({"type": "RollbackMiddleware", **overrides})
    return RollbackMiddleware(cfg=cfg)


def _llm_output(finish_reason: str):
    choice = SimpleNamespace(finish_reason=finish_reason)
    raw = SimpleNamespace(choices=[choice])
    return SimpleNamespace(raw_response=raw)


TRUNCATED = (
    "<use_mcp_tool>\n"
    "<server_name>tool-serper-search</server_name>\n"
    "<tool_name>google_search</tool_name>\n"
    "<arguments>\n"
    '{"q": "Ratel'
)

PARSED_CALL = {
    "server_name": "tool-serper-search",
    "tool_name": "google_search",
    "arguments": {"q": "ok"},
}


@pytest.mark.asyncio
async def test_length_without_parsed_calls_retries_silently():
    mw = _mw()
    session: dict = {}
    result = await mw.after_model(_llm_output("length"), [], TRUNCATED, session)
    assert result.should_retry is True
    assert result.retry_reason == "finish_reason_length"
    assert result.inject_message is None


@pytest.mark.asyncio
async def test_mcp_tags_without_parsed_calls_retries_with_format_hint():
    mw = _mw()
    session: dict = {}
    result = await mw.after_model(_llm_output("stop"), [], TRUNCATED, session)
    assert result.should_retry is True
    assert result.retry_reason == "mcp_tag_without_tool_calls"
    assert result.inject_message is not None
    assert "OpenAI function calls" in result.inject_message
    assert "use_mcp_tool" not in result.inject_message
    assert result.pop_assistant is True


@pytest.mark.asyncio
async def test_dsml_tags_without_parsed_calls_also_retry():
    mw = _mw()
    fw = "\uff5c"
    text = f"<{fw}{fw}DSML{fw}{fw}tool_calls> garbbed markup"
    result = await mw.after_model(_llm_output("stop"), [], text, {})
    assert result.should_retry is True
    assert result.retry_reason == "mcp_tag_without_tool_calls"


@pytest.mark.asyncio
async def test_parsed_tool_calls_are_not_rolled_back_even_on_length():
    mw = _mw()
    session: dict = {}
    result = await mw.after_model(
        _llm_output("length"), [PARSED_CALL], TRUNCATED, session
    )
    assert result.should_retry is False


@pytest.mark.asyncio
async def test_plain_final_answer_is_not_rolled_back():
    mw = _mw()
    session: dict = {}
    result = await mw.after_model(
        _llm_output("stop"),
        [],
        "## Conclusion\nThe two mechanisms are distinct.",
        session,
    )
    assert result.should_retry is False


@pytest.mark.asyncio
async def test_max_consecutive_length_retries_then_proceeds():
    mw = _mw(max_consecutive=2)
    session: dict = {}
    r1 = await mw.after_model(_llm_output("length"), [], TRUNCATED, session)
    r2 = await mw.after_model(_llm_output("length"), [], TRUNCATED, session)
    r3 = await mw.after_model(_llm_output("length"), [], TRUNCATED, session)
    assert r1.should_retry is True
    assert r2.should_retry is True
    assert r3.should_retry is False
