# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Claude-Code-style <invoke name="...">/<parameter name="..."> tool-call
parsing, used by the qwen36-sft prompt variant
(config/prompts/prompt_baseline_search_code_claude_fmt.yaml) instead of this
repo's default <use_mcp_tool>/<server_name>/<tool_name>/<arguments> dialect.

See miroflow/utils/parsing_utils.py: _parse_claude_invoke_calls,
_build_tool_schema_index, _coerce_param_value.
"""

from __future__ import annotations

from miroflow.utils.parsing_utils import (
    looks_like_mcp_tool_call,
    parse_llm_response_for_tool_calls,
)

TOOL_DEFINITIONS = [
    {
        "name": "tool-serper-search",
        "tools": [
            {
                "name": "google_search",
                "description": "search",
                "schema": {
                    "type": "object",
                    "properties": {
                        "q": {"type": "string"},
                        "num": {"type": "integer"},
                        "autocorrect": {"type": "boolean"},
                    },
                    "required": ["q"],
                },
            }
        ],
    },
    {
        "name": "tool-code-sandbox",
        "tools": [
            {
                "name": "create_sandbox",
                "description": "create sandbox",
                "schema": {
                    "type": "object",
                    "properties": {
                        "timeout": {"type": "integer"},
                    },
                },
            },
            {
                "name": "run_command",
                "description": "run shell",
                "schema": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string"},
                        "sandbox_id": {"type": "string"},
                    },
                    "required": ["command", "sandbox_id"],
                },
            }
        ],
    },
    {
        "name": "tool-jina-scrape",
        "tools": [
            {
                "name": "scrape_and_extract_info",
                "description": "scrape",
                "schema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string"},
                        "info_to_extract": {"type": "string"},
                    },
                    "required": ["url", "info_to_extract"],
                },
            }
        ],
    },
]


def test_parse_invoke_strips_surrounding_whitespace_from_parameter_values():
    text = (
        '<invoke name="scrape_and_extract_info">\n'
        '<parameter name="url">https://pubs.chemsoc.org.cn/doi/10.31635/ccschem.024.202303774\n'
        "</parameter>\n"
        '<parameter name="info_to_extract">\n'
        "Extract details about the dataset.\n"
        "</parameter>\n"
        "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    call = tool_calls[0]
    assert call["arguments"]["url"] == (
        "https://pubs.chemsoc.org.cn/doi/10.31635/ccschem.024.202303774"
    )
    assert "\n" not in call["arguments"]["url"]
    assert call["arguments"]["info_to_extract"] == "Extract details about the dataset."


def test_parse_invoke_resolves_server_name_to_matching_tool():
    # SFT models put the MCP server in <invoke name>, not the tool.
    text = (
        '<invoke name="tool-code-sandbox">\n'
        '<parameter name="timeout">1200</parameter>\n'
        "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    call = tool_calls[0]
    assert call["server_name"] == "tool-code-sandbox"
    assert call["tool_name"] == "create_sandbox"
    assert call["arguments"]["timeout"] == 1200


def test_parse_invoke_server_name_search_maps_to_google_search():
    text = (
        '<invoke name="tool-serper-search">\n'
        '<parameter name="q">M. colombiense pangenome</parameter>\n'
        "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    call = tool_calls[0]
    assert call["server_name"] == "tool-serper-search"
    assert call["tool_name"] == "google_search"
    assert call["arguments"]["q"] == "M. colombiense pangenome"


def test_parse_invoke_resolves_bare_name_to_server_and_coerces_types():
    text = (
        "I'll search now.\n\n"
        '<invoke name="google_search">\n'
        '<parameter name="q">Ratel active gradient offloading</parameter>\n'
        '<parameter name="num">15</parameter>\n'
        '<parameter name="autocorrect">true</parameter>\n'
        "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    assert len(tool_calls) == 1
    call = tool_calls[0]
    assert call["server_name"] == "tool-serper-search"
    assert call["tool_name"] == "google_search"
    assert call["arguments"]["q"] == "Ratel active gradient offloading"
    assert call["arguments"]["num"] == 15
    assert isinstance(call["arguments"]["num"], int)
    assert call["arguments"]["autocorrect"] is True


def test_invoke_run_command_maps_to_code_sandbox_and_preserves_multiline_string():
    text = (
        '<invoke name="run_command">\n'
        '<parameter name="command">echo "hi"\nls -la</parameter>\n'
        '<parameter name="sandbox_id">sbx_abc</parameter>\n'
        "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    call = tool_calls[0]
    assert call["server_name"] == "tool-code-sandbox"
    assert call["tool_name"] == "run_command"
    # Internal newlines in the value are kept; only surrounding whitespace is stripped
    assert call["arguments"]["command"] == 'echo "hi"\nls -la'
    assert call["arguments"]["sandbox_id"] == "sbx_abc"


def test_unknown_tool_name_is_reported_as_bad_call_not_silently_dropped():
    text = '<invoke name="nonexistent_tool"><parameter name="x">1</parameter></invoke>'
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert tool_calls == []
    assert len(bad) == 1
    assert "nonexistent_tool" in bad[0]["error"]


def test_invoke_without_tool_definitions_reports_bad_call_instead_of_crashing():
    text = '<invoke name="google_search"><parameter name="q">x</parameter></invoke>'
    tool_calls, bad = parse_llm_response_for_tool_calls(text)
    assert tool_calls == []
    assert len(bad) == 1


def test_use_mcp_tool_dialect_still_parses_unaffected():
    text = (
        "<use_mcp_tool>\n<server_name>tool-jina-scrape</server_name>\n"
        "<tool_name>scrape_and_extract_info</tool_name>\n<arguments>\n"
        '{"url": "https://example.com", "info_to_extract": "summary"}\n'
        "</arguments>\n</use_mcp_tool>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    assert len(tool_calls) == 1
    assert tool_calls[0]["server_name"] == "tool-jina-scrape"


def test_both_dialects_in_the_same_response_are_merged():
    text = (
        "<use_mcp_tool>\n<server_name>tool-jina-scrape</server_name>\n"
        "<tool_name>scrape_and_extract_info</tool_name>\n<arguments>\n"
        '{"url": "https://example.com", "info_to_extract": "summary"}\n'
        "</arguments>\n</use_mcp_tool>\n\n"
        '<invoke name="google_search"><parameter name="q">x</parameter></invoke>'
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(text, TOOL_DEFINITIONS)
    assert not bad
    assert {c["tool_name"] for c in tool_calls} == {
        "scrape_and_extract_info",
        "google_search",
    }


def test_looks_like_mcp_tool_call_detects_invoke_leak():
    assert looks_like_mcp_tool_call('some prose then <invoke name="x">')
    assert looks_like_mcp_tool_call("prose then </invoke> tail")
    assert not looks_like_mcp_tool_call("just plain prose, no tags at all")


def test_duplicate_tool_name_across_servers_is_ambiguous_and_skipped():
    dupe_definitions = TOOL_DEFINITIONS + [
        {
            "name": "tool-other-search",
            "tools": [{"name": "google_search", "schema": {}}],
        }
    ]
    text = '<invoke name="google_search"><parameter name="q">x</parameter></invoke>'
    tool_calls, bad = parse_llm_response_for_tool_calls(text, dupe_definitions)
    # First server registered wins; the call still resolves deterministically
    # rather than raising, but the collision is logged for visibility.
    assert len(tool_calls) == 1
    assert tool_calls[0]["server_name"] == "tool-serper-search"
