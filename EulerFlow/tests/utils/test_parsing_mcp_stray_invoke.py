# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""deepseek-v4-pro-0813 closes <use_mcp_tool> blocks with a stray </invoke>."""

from __future__ import annotations

from miroflow.utils.parsing_utils import (
    _strip_stray_invoke_close,
    parse_llm_response_for_tool_calls,
)

EDIT_PLAN = (
    "<use_mcp_tool>\n"
    "<server_name>plan-manager-mcp-server</server_name>\n"
    "<tool_name>edit_plan</tool_name>\n"
    "<arguments>\n"
    '{"operations": [{"op": "add", "descriptions": ["step"], "parent_id": "3"}]}\n'
    "</arguments>\n"
)
RUN_COMMAND = (
    "<use_mcp_tool>\n"
    "<server_name>tool-code-sandbox</server_name>\n"
    "<tool_name>run_command</tool_name>\n"
    "<arguments>\n"
    '{"command": "ls -la /app/data"}\n'
    "</arguments>\n"
)


def _tool_names(text: str) -> list[str]:
    calls, _bad = parse_llm_response_for_tool_calls(text)
    return [c["tool_name"] for c in calls]


def test_stray_invoke_before_use_mcp_close_is_dropped():
    text = "Registering steps.\n\n" + EDIT_PLAN + "</invoke>\n</use_mcp_tool>"
    assert _tool_names(text) == ["edit_plan"]


def test_stray_invoke_replacing_use_mcp_close_then_next_block():
    text = (
        EDIT_PLAN + "</invoke>\n"
        + RUN_COMMAND + "</invoke>\n</use_mcp_tool>"
    )
    assert _tool_names(text) == ["edit_plan", "run_command"]


def test_well_formed_use_mcp_unchanged():
    text = EDIT_PLAN + "</use_mcp_tool>\n" + RUN_COMMAND + "</use_mcp_tool>"
    assert _strip_stray_invoke_close(text) == text
    assert _tool_names(text) == ["edit_plan", "run_command"]


def test_block_with_invoke_opener_left_alone():
    text = (
        "<use_mcp_tool>\n"
        '<invoke name="run_command"><parameter name="command">ls</parameter></invoke>\n'
        "</use_mcp_tool>"
    )
    assert _strip_stray_invoke_close(text) == text


def test_plain_invoke_without_use_mcp_untouched():
    text = '<invoke name="run_command"><parameter name="command">ls</parameter></invoke>'
    assert _strip_stray_invoke_close(text) == text
