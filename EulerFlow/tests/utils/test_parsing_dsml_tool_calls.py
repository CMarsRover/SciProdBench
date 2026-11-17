# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""DeepSeek DSML tool-call markup should parse like Claude <invoke> blocks."""

from __future__ import annotations

from miroflow.utils.parsing_utils import (
    looks_like_mcp_tool_call,
    normalize_dsml_tool_markup,
    parse_llm_response_for_tool_calls,
)

TOOL_DEFINITIONS = [
    {
        "name": "tool-code-sandbox",
        "tools": [
            {
                "name": "run_command",
                "description": "run shell",
                "schema": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string"},
                        "sandbox_id": {"type": "string"},
                    },
                    "required": ["command"],
                },
            }
        ],
    },
    {
        "name": "plan-manager-mcp-server",
        "tools": [
            {
                "name": "edit_plan",
                "description": "edit plan",
                "schema": {
                    "type": "object",
                    "properties": {
                        "operations": {"type": "array"},
                    },
                },
            }
        ],
    },
]

# Fullwidth vertical line U+FF5C as seen in DeepSeek-v4 Harbor logs.
_FW = "\uff5c"


def _open(rest: str) -> str:
    return f"<{_FW}{_FW}DSML{_FW}{_FW}{rest}"


def _close(rest: str) -> str:
    return f"</{_FW}{_FW}DSML{_FW}{_FW}{rest}"


def test_normalize_fullwidth_dsml_invoke_with_string_attr():
    raw = "\n".join(
        [
            _open("tool_calls>"),
            _open('invoke name="run_command">'),
            _open('parameter name="command" string="cd /app && python a.py">'),
            _close("invoke>"),
            _close("tool_calls>"),
        ]
    )
    normalized = normalize_dsml_tool_markup(raw)
    assert '<invoke name="run_command">' in normalized
    assert '<parameter name="command">cd /app && python a.py</parameter>' in normalized
    assert "DSML" not in normalized


def test_parse_broken_fullwidth_dsml_from_deepseek_log():
    """Exact dialect that previously exited the compute-worker mid-run."""
    raw = "\n".join(
        [
            "Environment ready and scripts written. Now I'll run both analyses.",
            "",
            _open("tool_calls>"),
            _open('invoke name="edit_plan">'),
            # Nested quotes inside string=; often no closing quote before </parameter>.
            _open('parameter name="operations" string="')
            + '[{"op": "update", "id": "1.0", "status": "done"}]'
            + "</parameter>",
            # Model closes tool_calls without </invoke> — normalizer must repair.
            _close("tool_calls>"),
            _open("tool_calls>"),
            _open('invoke name="run_command">'),
            _open(
                'parameter name="command" string="'
                "cd /app/coding/task_1 && python analysis_gitt.py"
                '">'
            ),
            _close("invoke>"),
        ]
    )
    assert looks_like_mcp_tool_call(raw)
    tool_calls, bad = parse_llm_response_for_tool_calls(raw, TOOL_DEFINITIONS)
    assert not bad
    assert {c["tool_name"] for c in tool_calls} == {"edit_plan", "run_command"}
    run = next(c for c in tool_calls if c["tool_name"] == "run_command")
    assert run["server_name"] == "tool-code-sandbox"
    assert "analysis_gitt.py" in run["arguments"]["command"]
    plan = next(c for c in tool_calls if c["tool_name"] == "edit_plan")
    assert plan["server_name"] == "plan-manager-mcp-server"
    assert isinstance(plan["arguments"]["operations"], list)


def test_parse_hybrid_dsml_wrapper_with_bare_invoke():
    raw = (
        _open("tool_calls>")
        + '<invoke name="run_command">'
        + '<parameter name="command">which python</parameter>'
        + "</invoke>"
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(raw, TOOL_DEFINITIONS)
    assert not bad
    assert len(tool_calls) == 1
    assert tool_calls[0]["tool_name"] == "run_command"
    assert tool_calls[0]["arguments"]["command"] == "which python"


def test_parse_ascii_pipe_dsml_variant():
    raw = "\n".join(
        [
            "<|DSML|tool_calls>",
            '<|DSML|invoke name="run_command">',
            '<|DSML|parameter name="command" string="ls /app">',
            "</|DSML|invoke>",
        ]
    )
    tool_calls, bad = parse_llm_response_for_tool_calls(raw, TOOL_DEFINITIONS)
    assert not bad
    assert tool_calls[0]["arguments"]["command"] == "ls /app"
