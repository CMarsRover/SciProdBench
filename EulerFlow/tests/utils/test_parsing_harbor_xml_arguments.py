# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0

"""Harbor MCP argument parsing: XML children, close-tag typos, Python literals."""

from __future__ import annotations

from miroflow.tool.mcp_servers.code_sandbox_harbor import _normalize_app_write_path
from miroflow.utils.parsing_utils import (
    loads_tool_arguments,
    parse_escaped_json_string,
    parse_llm_response_for_tool_calls,
    robust_json_loads,
)


def test_xml_write_file_arguments_keep_python_literals_and_newlines():
    raw = (
        "<path>/app/coding/batch_analysis.py</path>\n"
        "<content>\n"
        "import os\n"
        "os.makedirs('/app/results', exist_ok=True)\n"
        "print(False)\n"
        "</content>"
    )
    args = loads_tool_arguments(raw)
    assert args["path"] == "/app/coding/batch_analysis.py"
    assert "exist_ok=True" in args["content"]
    assert "print(False)" in args["content"]


def test_json_command_heredoc_does_not_rewrite_true_false():
    raw = (
        '{"command": "mkdir -p /app/coding && cat > /app/coding/x.py << \'EOF\'\n'
        "import os\n"
        "os.makedirs('/app/results', exist_ok=True)\n"
        "EOF\"}"
    )
    fixed = parse_escaped_json_string(raw)
    args = robust_json_loads(fixed)
    assert "exist_ok=True" in args["command"]
    assert "exist_ok=true" not in args["command"]


def test_broken_use_mcp_close_tag_does_not_drop_python_run():
    text = """
<use_mcp_tool>
<server_name>tool-reading</server_name>
<tool_name>read_file</tool_name>
<arguments>
{"uri": "file:/app/coding/batch_analysis.py"}
</arguments>
</use_mcp>
<use_mcp_tool>
<server_name>tool-code-sandbox</server_name>
<tool_name>run_command</tool_name>
<arguments>
{"command": "python3 /app/coding/batch_analysis.py"}
</arguments>
</use_mcp_tool>
"""
    calls, _bad = parse_llm_response_for_tool_calls(text)
    names = [(c["server_name"], c["tool_name"]) for c in calls]
    assert ("tool-reading", "read_file") in names
    assert ("tool-code-sandbox", "run_command") in names
    run = next(c for c in calls if c["tool_name"] == "run_command")
    assert "python3 /app/coding/batch_analysis.py" in run["arguments"]["command"]


def test_write_file_mcp_block_parses():
    text = """
<use_mcp_tool>
<server_name>tool-code-sandbox</server_name>
<tool_name>write_file</tool_name>
<arguments>
<path>/app/coding/analysis.py</path>
<content>
import pandas as pd
x = True
</content>
</arguments>
</use_mcp_tool>
"""
    calls, bad = parse_llm_response_for_tool_calls(text)
    assert not bad
    assert calls[0]["tool_name"] == "write_file"
    assert calls[0]["arguments"]["path"] == "/app/coding/analysis.py"
    assert "x = True" in calls[0]["arguments"]["content"]


def test_normalize_app_write_path():
    assert _normalize_app_write_path("/app/coding/foo.py") == "/app/coding/foo.py"
    assert _normalize_app_write_path("/app/results/out.csv") == "/app/results/out.csv"
    assert _normalize_app_write_path("/app/report.md") == "/app/report.md"
    assert _normalize_app_write_path("/app/data/secret.csv") is None
    assert _normalize_app_write_path("/app/coding/../data/secret.csv") is None
    assert _normalize_app_write_path("/etc/passwd") is None
    assert _normalize_app_write_path("/app/coding") is None
    assert (
        _normalize_app_write_path(
            "/workspace/torchvision/references/seti_mls/custom_training.py"
        )
        == "/workspace/torchvision/references/seti_mls/custom_training.py"
    )
    assert _normalize_app_write_path("/workspace/results/history.json") == (
        "/workspace/results/history.json"
    )
    assert _normalize_app_write_path("/workspace/torchvision/README.md") is None
