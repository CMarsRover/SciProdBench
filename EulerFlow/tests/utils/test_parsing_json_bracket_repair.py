# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0
"""LLM tool arguments with a stray leading "{{" or missing closing brackets."""

from __future__ import annotations

import json

from miroflow.utils.parsing_utils import (
    _close_unbalanced_brackets,
    loads_tool_arguments,
)


def test_missing_final_brace_is_closed():
    raw = '{"operations": [{"op": "add", "parent_id": "0", "descriptions": ["a", "b"]}]'
    assert loads_tool_arguments(raw) == {
        "operations": [{"op": "add", "parent_id": "0", "descriptions": ["a", "b"]}]
    }


def test_missing_bracket_and_brace_are_closed_in_order():
    assert _close_unbalanced_brackets('{"a": [1, {"b": 2}') == '{"a": [1, {"b": 2}]}'


def test_leading_double_brace_with_single_close():
    raw = '{{\n"operations": [\n  {"op": "init", "items": ["x"]}\n]}'
    assert loads_tool_arguments(raw) == {"operations": [{"op": "init", "items": ["x"]}]}


def test_full_double_brace_wrap_still_fixed():
    assert loads_tool_arguments('{{\n  "subtask": "hi"\n}}') == {"subtask": "hi"}


def test_brackets_inside_strings_ignored():
    raw = '{"command": "echo \\"[{\\" && ls"'
    assert loads_tool_arguments(raw) == {"command": 'echo "[{" && ls'}


def test_mismatched_close_left_unchanged():
    text = '{"a": [1, 2}'
    assert _close_unbalanced_brackets(text) == text


def test_balanced_json_unchanged():
    text = json.dumps({"a": [1, {"b": "]"}]})
    assert _close_unbalanced_brackets(text) == text
