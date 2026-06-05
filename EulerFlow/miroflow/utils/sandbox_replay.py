# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Build replayable Jupyter notebooks from recorded sandbox operations.

When ``SANDBOX_DEBUG`` is set, ``code_sandbox_docker.py`` appends one JSON line
per ``run_python_code`` / ``run_command`` call to
``<registry_dir>/ops/<sandbox_id>.jsonl``. This module turns each such jsonl
into a ``<sandbox_id>.replay.ipynb`` — a human-reviewable, re-runnable record of
exactly what the model did inside the sandbox, with matplotlib PNGs rendered
inline.

The notebook JSON is hand-built to the stable nbformat v4 schema so we add no
host-side dependency (the kernel/jupyter stack only exists inside the sandbox
image, not on the host running the agent).

Op record shape (one per jsonl line)::

    {
      "execution_count": 1,
      "kind": "python" | "command",
      "source": "<code or shell command>",
      "outputs": [ <jupyter-style output dict>, ... ],
      "exit_code": 0,
      "ts": "2026-..."
    }

Output dict variants (produced by the MCP server)::

    {"type": "stream", "name": "stdout"|"stderr", "text": "..."}
    {"type": "execute_result"|"display_data", "data": {"text/plain": ..., "image/png": ...}}
    {"type": "error", "ename": "...", "evalue": "...", "traceback": ["...", ...]}
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

NBFORMAT_MAJOR = 4
NBFORMAT_MINOR = 5


def _to_nb_output(op_output: dict[str, Any]) -> dict[str, Any] | None:
    """Map a recorded op output dict to an nbformat v4 cell output dict."""
    otype = op_output.get("type")
    if otype == "stream":
        return {
            "output_type": "stream",
            "name": op_output.get("name") or "stdout",
            "text": op_output.get("text", ""),
        }
    if otype in {"execute_result", "display_data"}:
        data = op_output.get("data") or {}
        out: dict[str, Any] = {
            "output_type": otype,
            "data": data,
            "metadata": {},
        }
        if otype == "execute_result":
            out["execution_count"] = None
        return out
    if otype == "error":
        return {
            "output_type": "error",
            "ename": op_output.get("ename", ""),
            "evalue": op_output.get("evalue", ""),
            "traceback": op_output.get("traceback") or [],
        }
    return None


def _op_to_cell(op: dict[str, Any]) -> dict[str, Any]:
    """Turn one recorded operation into an nbformat v4 code cell.

    Shell commands are rendered as ``!<command>`` so the cell stays runnable in
    a real Jupyter kernel.
    """
    kind = op.get("kind", "python")
    source = op.get("source", "")
    if kind == "command":
        source = f"!{source}"

    outputs: list[dict[str, Any]] = []
    for op_out in op.get("outputs") or []:
        nb_out = _to_nb_output(op_out)
        if nb_out is not None:
            outputs.append(nb_out)

    return {
        "cell_type": "code",
        "execution_count": op.get("execution_count"),
        "metadata": {"sandbox_op": {"kind": kind, "exit_code": op.get("exit_code")}},
        "outputs": outputs,
        "source": source,
    }


def _read_ops(ops_file: Path) -> list[dict[str, Any]]:
    ops: list[dict[str, Any]] = []
    try:
        for line in ops_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ops.append(json.loads(line))
            except json.JSONDecodeError as exc:
                logger.warning("Skipping malformed op line in %s: %s", ops_file, exc)
    except OSError as exc:
        logger.warning("Could not read ops file %s: %s", ops_file, exc)
    return ops


def build_notebook(ops: list[dict[str, Any]], sandbox_id: str) -> dict[str, Any]:
    """Build the nbformat v4 notebook dict for one sandbox's ops."""
    header = {
        "cell_type": "markdown",
        "metadata": {},
        "source": (
            f"# Sandbox replay — `{sandbox_id}`\n\n"
            f"Auto-generated from recorded operations "
            f"({len(ops)} cell(s)). Each code cell is one "
            f"`run_python_code` / `run_command` call, in order."
        ),
    }
    cells: list[dict[str, Any]] = [header]
    cells.extend(_op_to_cell(op) for op in ops)
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
            "sandbox_id": sandbox_id,
        },
        "nbformat": NBFORMAT_MAJOR,
        "nbformat_minor": NBFORMAT_MINOR,
    }


def build_replay_notebooks(
    ops_dir: Path,
    sandbox_ids: list[str],
    dest_dir: Path,
) -> list[Path]:
    """Build ``<sandbox_id>.replay.ipynb`` for each sandbox that has an ops file.

    Returns the list of notebook paths written. Sandboxes without an ops file
    (e.g. created but never used in debug mode) are skipped silently.
    """
    written: list[Path] = []
    if not ops_dir.exists():
        return written
    dest_dir.mkdir(parents=True, exist_ok=True)

    for sid in sandbox_ids:
        ops_file = ops_dir / f"{sid}.jsonl"
        if not ops_file.exists():
            continue
        ops = _read_ops(ops_file)
        if not ops:
            continue
        notebook = build_notebook(ops, sid)
        out_path = dest_dir / f"{sid}.replay.ipynb"
        try:
            out_path.write_text(
                json.dumps(notebook, indent=1, ensure_ascii=False),
                encoding="utf-8",
            )
            written.append(out_path)
        except OSError as exc:
            logger.warning("Failed to write replay notebook %s: %s", out_path, exc)

    return written
