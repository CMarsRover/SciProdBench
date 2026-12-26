# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Test how sandbox_exec.jsonl events are rendered in console.md."""

from __future__ import annotations

import json

from miroflow.workspace.console import (
    append_console_md,
    append_sandbox_exec,
    render_console_block,
)


def _rec(n=1, kind="python", source="print('hi')", outputs=None, exit_code=0):
    return {
        "execution_count": n,
        "sandbox_id": "sbx1",
        "kind": kind,
        "source": source,
        "outputs": outputs if outputs is not None else
        [{"type": "stream", "name": "stdout", "text": "hi\n"}],
        "exit_code": exit_code,
        "ts": "2026-06-23T07:00:00Z",
    }


def test_render_block_python_stdout():
    md = render_console_block(_rec())
    assert "### [1] python · ok" in md
    assert "```python\nprint('hi')\n```" in md
    assert "**stdout:**" in md and "hi" in md


def test_render_block_error_exit():
    rec = _rec(outputs=[{"type": "error", "ename": "ValueError", "evalue": "bad"}], exit_code=1)
    md = render_console_block(rec)
    assert "exit 1" in md
    assert "**stderr:**" in md and "ValueError: bad" in md


def test_render_block_command_and_image_ref():
    rec = _rec(kind="command", source="ls -la", outputs=[
        {"type": "display_data", "data": {"image/png__ref": {"bytes": 200000, "elided": True}}},
    ])
    md = render_console_block(rec)
    assert "```bash\nls -la\n```" in md
    assert "image/png elided" in md and "200000" in md


def test_append_sandbox_exec_is_jsonl(tmp_path):
    p = tmp_path / "traces" / "sandbox_exec.jsonl"
    append_sandbox_exec(p, _rec(1))
    append_sandbox_exec(p, _rec(2, source="x=1"))
    lines = [json.loads(l) for l in p.read_text("utf-8").splitlines() if l.strip()]
    assert [r["execution_count"] for r in lines] == [1, 2]
    assert lines[1]["source"] == "x=1"


def test_append_console_md_accumulates(tmp_path):
    p = tmp_path / "workspace" / "console" / "console.md"
    append_console_md(p, _rec(1, source="a=1"))
    append_console_md(p, _rec(2, source="b=2"))
    text = p.read_text("utf-8")
    # both blocks present, in order — appended live (real-time tail-able)
    assert text.index("a=1") < text.index("b=2")
    assert text.count("### [") == 2


# --- _record_op wiring (the real integration point in the docker MCP server) ---

def test_record_op_writes_exec_and_console_when_env_set(tmp_path, monkeypatch):
    from miroflow.tool.mcp_servers import code_sandbox_docker as m

    exec_jsonl = tmp_path / "traces" / "sandbox_exec.jsonl"
    console_md = tmp_path / "workspace" / "console" / "console.md"
    monkeypatch.setenv("EULER_SANDBOX_EXEC_JSONL", str(exec_jsonl))
    monkeypatch.setenv("EULER_CONSOLE_MD", str(console_md))
    monkeypatch.delenv("SANDBOX_DEBUG", raising=False)
    m._exec_counts.clear()

    m._record_op("sbxT", "python", "print(42)",
                 [{"type": "stream", "name": "stdout", "text": "42\n"}], 0)

    assert exec_jsonl.exists() and console_md.exists()
    rec = json.loads(exec_jsonl.read_text("utf-8").splitlines()[0])
    assert rec["source"] == "print(42)" and rec["exit_code"] == 0
    assert "### [1] python · ok" in console_md.read_text("utf-8")


def test_record_op_noop_without_env(tmp_path, monkeypatch):
    from miroflow.tool.mcp_servers import code_sandbox_docker as m

    for k in ("EULER_SANDBOX_EXEC_JSONL", "EULER_CONSOLE_MD", "SANDBOX_DEBUG"):
        monkeypatch.delenv(k, raising=False)
    m._exec_counts.clear()
    # No targets set → no-op, no crash.
    m._record_op("sbxN", "python", "x=1", [], 0)
