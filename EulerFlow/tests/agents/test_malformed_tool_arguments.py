from __future__ import annotations

from types import SimpleNamespace

import pytest

from eulerflow.utils.parsing_utils import parse_llm_response_for_tool_calls


SENSITIVE_ARGUMENTS = 'private query with "unescaped quote'


def _xml_call(arguments: str) -> str:
    return (
        "<use_mcp_tool><server_name>browse</server_name>"
        "<tool_name>search</tool_name><arguments>"
        f"{arguments}</arguments></use_mcp_tool>"
    )


@pytest.mark.parametrize(
    ("payload", "expected_id"),
    [
        (_xml_call(SENSITIVE_ARGUMENTS), None),
        (
            {
                "output": [
                    {
                        "type": "function_call",
                        "name": "browse-search",
                        "arguments": SENSITIVE_ARGUMENTS,
                        "call_id": "dict-call",
                    }
                ]
            },
            "dict-call",
        ),
        (
            [
                SimpleNamespace(
                    id="list-call",
                    function=SimpleNamespace(
                        name="browse-search", arguments=SENSITIVE_ARGUMENTS
                    ),
                )
            ],
            "list-call",
        ),
    ],
)
def test_unparseable_arguments_are_bad_only_and_redacted(
    payload, expected_id, monkeypatch
):
    log_messages = []
    monkeypatch.setattr(
        "eulerflow.utils.parsing_utils.logger",
        SimpleNamespace(debug=log_messages.append, info=log_messages.append),
    )

    valid, bad = parse_llm_response_for_tool_calls(payload)

    assert valid == []
    assert bad == [
        {
            "error_code": "ARGUMENTS_JSON_INVALID",
            "server_name": "browse",
            "tool_name": "search",
            "id": expected_id,
        }
    ]
    assert SENSITIVE_ARGUMENTS not in repr(bad)
    assert "raw" not in repr(bad).lower()
    assert "query" not in repr(bad).lower()
    assert SENSITIVE_ARGUMENTS not in repr(log_messages)


def test_parsed_arguments_must_be_a_json_object():
    valid, bad = parse_llm_response_for_tool_calls(_xml_call('["not", "an", "object"]'))

    assert valid == []
    assert bad == [
        {
            "error_code": "ARGUMENTS_NOT_OBJECT",
            "server_name": "browse",
            "tool_name": "search",
            "id": None,
        }
    ]


def test_mixed_mcp_and_unsupported_invoke_blocks_are_all_accounted_for():
    sensitive_payloads = ("Smirnoff secret", "Grey Goose secret", "Bacardi secret")
    invoke_blocks = "".join(
        f'<invoke name="execute_subtask"><subtask>{payload}</subtask></invoke>'
        for payload in sensitive_payloads
    )

    valid, bad = parse_llm_response_for_tool_calls(
        _xml_call('{"query": "Johnnie Walker"}') + invoke_blocks
    )

    assert valid == [
        {
            "server_name": "browse",
            "tool_name": "search",
            "arguments": {"query": "Johnnie Walker"},
            "id": None,
        }
    ]
    assert (
        bad
        == [
            {
                "error_code": "UNSUPPORTED_TOOL_PROTOCOL",
                "server_name": None,
                "tool_name": None,
                "id": None,
            }
        ]
        * 3
    )
    assert not any(payload in repr(bad) for payload in sensitive_payloads)
    assert "subtask" not in repr(bad).lower()
    assert "arguments" not in repr(bad).lower()


@pytest.mark.parametrize(
    "invoke_block",
    [
        '<invoke name="execute_subtask"></invoke>',
        '<INVOKE NAME="execute_subtask"></INVOKE>',
        '<  invoke\n name="execute_subtask"  ></  invoke  >',
    ],
)
def test_unsupported_invoke_case_and_whitespace_variants_are_bad(invoke_block):
    valid, bad = parse_llm_response_for_tool_calls(invoke_block)

    assert valid == []
    assert bad == [
        {
            "error_code": "UNSUPPORTED_TOOL_PROTOCOL",
            "server_name": None,
            "tool_name": None,
            "id": None,
        }
    ]


def test_invoker_like_prose_is_not_misclassified_as_a_tool_call():
    valid, bad = parse_llm_response_for_tool_calls(
        "The <invoker> element is ordinary documentation, not a call."
    )

    assert valid == []
    assert bad == []


def test_invoke_literal_inside_valid_mcp_arguments_is_not_a_sibling_call():
    valid, bad = parse_llm_response_for_tool_calls(
        _xml_call('{"query": "documentation for <invoke> elements"}')
    )

    assert valid == [
        {
            "server_name": "browse",
            "tool_name": "search",
            "arguments": {"query": "documentation for <invoke> elements"},
            "id": None,
        }
    ]
    assert bad == []
