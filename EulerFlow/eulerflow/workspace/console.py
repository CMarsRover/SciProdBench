# SPDX-FileCopyrightText: 2026 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""sandbox_exec.jsonl (machine) + console.md (human) — real-time exec trace.

Each sandbox op (run_python_code / run_command) is, the moment it completes,
appended to two run-dir files:

- ``traces/sandbox_exec.jsonl`` — one bounded JSON record per op ( normalised
  exec log, the machine-readable source of truth).
- ``workspace/console/console.md`` — a human-readable projection of the same
  record, appended live so ``tail -f`` shows progress during the run.

Both append-and-close per op (no long-lived handle) so the on-disk file is
always flushed and readable mid-run. Pure render + thin append helpers, kept
out of the docker MCP server so they are unit-testable without a sandbox.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

_LANG = {"python": "python", "command": "bash"}


def _outputs_to_md(outputs: List[Dict[str, Any]]) -> str:
    """Render a jupyter-style outputs list to readable markdown fragments."""
    stdout_parts: List[str] = []
    stderr_parts: List[str] = []
    result_parts: List[str] = []
    notes: List[str] = []
    for item in outputs or []:
        itype = item.get("type")
        if itype == "stream":
            (stderr_parts if item.get("name") == "stderr" else stdout_parts).append(
                item.get("text", "")
            )
        elif itype in ("execute_result", "display_data"):
            data = item.get("data") or {}
            tp = data.get("text/plain")
            if isinstance(tp, str):
                result_parts.append(tp)
            if "image/png__ref" in data:
                ref = data["image/png__ref"]
                notes.append(f"_[image/png elided, {ref.get('bytes', '?')} bytes]_")
            elif "image/png" in data:
                notes.append("_[image/png inline]_")
        elif itype == "error":
            ename = item.get("ename", "")
            evalue = item.get("evalue", "")
            stderr_parts.append(f"{ename}: {evalue}")
        elif itype == "truncated":
            notes.append(f"_[output truncated: {item.get('reason', '')}]_")

    blocks: List[str] = []
    if stdout_parts:
        blocks.append(
            "**stdout:**\n\n```\n" + "".join(stdout_parts).rstrip("\n") + "\n```"
        )
    if stderr_parts:
        blocks.append(
            "**stderr:**\n\n```\n" + "\n".join(stderr_parts).rstrip("\n") + "\n```"
        )
    if result_parts:
        blocks.append(
            "**result:**\n\n```\n" + "\n".join(result_parts).rstrip("\n") + "\n```"
        )
    blocks.extend(notes)
    return "\n\n".join(blocks)


def render_console_block(record: Dict[str, Any]) -> str:
    """Render one exec record to a markdown block for console.md."""
    n = record.get("execution_count", "?")
    kind = record.get("kind", "python")
    exit_code = record.get("exit_code", 0)
    ts = record.get("ts", "")
    lang = _LANG.get(kind, "")
    src = (record.get("source") or "").rstrip("\n")
    status = "ok" if exit_code == 0 else f"exit {exit_code}"

    parts = [
        f"### [{n}] {kind} · {status}" + (f" · {ts}" if ts else ""),
        f"```{lang}\n{src}\n```",
    ]
    out_md = _outputs_to_md(record.get("outputs") or [])
    if out_md:
        parts.append(out_md)
    return "\n\n".join(parts) + "\n\n"


def _append(path: Path, text: str) -> None:
    """Append text and close immediately (flush → readable mid-run)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def append_sandbox_exec(path: "Path | str", record: Dict[str, Any]) -> None:
    """Append one record as a JSON line to sandbox_exec.jsonl."""
    _append(Path(path), json.dumps(record, ensure_ascii=False, default=str) + "\n")


def append_console_md(path: "Path | str", record: Dict[str, Any]) -> None:
    """Append the human-readable projection of one record to console.md."""
    _append(Path(path), render_console_block(record))
