# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import pytest

from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls

# Superseded: this file predates the qwen36-sft-facing <invoke> parser
# (_parse_claude_invoke_calls in miroflow/utils/parsing_utils.py) and encodes
# a different, never-implemented dialect (<tool_calls> wrapper,
# string="true"/"false" attributes on <parameter>, implicit name->server
# mapping). Confirmed stale, not the target format — see
# tests/utils/test_parsing_claude_invoke_calls.py for the current spec.
pytestmark = pytest.mark.skip(reason="stale spec, superseded by the <invoke> parser's actual (bare tag, JSON-schema-typed) dialect")


DEEPSEEK_INVOKE = """<tool_calls>
<invoke name="google_search">
<parameter name="q" string="true">circular DNA validation junction-spanning PCR</parameter>
<parameter name="num" string="false">10</parameter>
</invoke>
</tool_calls>"""


def test_parse_invoke_format_maps_to_mcp_server():
    tool_calls, bad = parse_llm_response_for_tool_calls(DEEPSEEK_INVOKE)
    assert not bad
    assert len(tool_calls) == 1
    assert tool_calls[0]["server_name"] == "tool-serper-search"
    assert tool_calls[0]["tool_name"] == "google_search"
    assert tool_calls[0]["arguments"]["q"].startswith("circular DNA")
    assert tool_calls[0]["arguments"]["num"] == 10


def test_mcp_format_still_preferred_over_invoke():
    text = (
        "<use_mcp_tool>\n<server_name>tool-jina-scrape</server_name>\n"
        "<tool_name>scrape_and_extract_info</tool_name>\n<arguments>\n"
        '{"url": "https://example.com", "info_to_extract": "summary"}\n'
        "</arguments>\n</use_mcp_tool>"
    )
    tool_calls, _ = parse_llm_response_for_tool_calls(text)
    assert len(tool_calls) == 1
    assert tool_calls[0]["server_name"] == "tool-jina-scrape"


def test_invoke_run_command_maps_to_code_sandbox():
    text = """<tool_calls>
<invoke name="run_command">
<parameter name="command" string="true">echo hi</parameter>
<parameter name="sandbox_id" string="true">sbx_abc</parameter>
</invoke>
</tool_calls>"""
    tool_calls, _ = parse_llm_response_for_tool_calls(text)
    assert tool_calls[0]["server_name"] == "tool-code-sandbox"
    assert tool_calls[0]["tool_name"] == "run_command"
    assert tool_calls[0]["arguments"]["sandbox_id"] == "sbx_abc"
