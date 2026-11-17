# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""A whole file inside a JSON tool argument survives one missed escape."""

from __future__ import annotations

from pathlib import Path

from miroflow.utils.parsing_utils import loads_tool_arguments


def test_real_write_file_call_with_one_unescaped_quote_is_recovered():
    # Live run: 14 kB of Python in "content"; a single quote left unescaped deep
    # inside made the call "Failed to parse arguments" after minutes of generation.
    raw = (Path(__file__).parent / "fixtures" / "write_file_args_unescaped_quote.txt").read_text(encoding="utf-8")
    args = loads_tool_arguments(raw)
    assert args["path"] == "/app/coding/audit.py"
    assert args["sandbox_id"].startswith("sbx_harbor_")
    assert set(args) == {"path", "content", "sandbox_id"}
    content = args["content"]
    assert content.startswith('"""Input data audit') and content.endswith('DATA_DIR = "/app/data"\n')
    assert '"battery replicates."' in content  # the quote that broke the JSON
    assert len(content.splitlines()) == 349 and "\\n" not in content.splitlines()[0]  # escapes decoded
    # Recovery returns what the model wrote, glitch included: where it lost track of
    # the escaping it also corrupted the source itself (line 164). Parsing cannot
    # undo that — which is why write_file documents the raw <content> form.
    assert content.splitlines()[163].strip() == '}" if True else None,'


def test_long_value_ends_at_the_last_quote_before_a_parseable_tail():
    raw = '{"path": "/app/a.py", "content": "d = {"k": "v", "sandbox_id": "not-this"}\\nprint(d)", "sandbox_id": "sbx_1"}'
    args = loads_tool_arguments(raw)
    assert args == {"path": "/app/a.py", "content": 'd = {"k": "v", "sandbox_id": "not-this"}\nprint(d)', "sandbox_id": "sbx_1"}


def test_lenient_decoding_keeps_what_strict_json_rejects():
    from miroflow.utils.parsing_utils import _decode_json_string_leniently as decode

    assert decode('re.match("\\d+", s)\\n') == 're.match("\\d+", s)\n'   # bare quotes, non-JSON escape
    assert decode('a\\"b\\\\c\\u00e9') == 'a"b\\c\u00e9'              # regular escapes still decoded


def test_valid_json_is_untouched():
    assert loads_tool_arguments('{"path": "/a", "content": "x = \\"1\\"\\n"}') == {"path": "/a", "content": 'x = "1"\n'}


def test_garbage_still_reports_a_parse_failure():
    assert loads_tool_arguments("not arguments at all")["error"] == "Failed to parse arguments"
