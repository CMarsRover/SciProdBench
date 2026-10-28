# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path

CST = timezone(timedelta(hours=8))


def save_task_report(
    output_dir: Path,
    task_id: str,
    status: str,
    full_answer: str,
    *,
    model_info: str = "unknown",
    ground_truth: str | None = None,
    judge_result: str | None = None,
    error_message: str | None = None,
) -> Path:
    """Write a markdown task report to output_dir/report_{task_id}.md.

    Returns the path of the written file.
    """
    lines = [
        "# Task Report",
        "",
        f"**Date:** {datetime.now(CST).strftime('%Y-%m-%d %H:%M:%S')}",
        f"**Model:** {model_info}",
        f"**Task ID:** {task_id}",
        f"**Status:** {status}",
        "",
        "## Final Answer",
        "",
        full_answer,
    ]

    if ground_truth:
        lines += [
            "",
            "## Ground Truth",
            "",
            ground_truth,
            "",
            f"**Correct:** {judge_result or 'N/A'}",
        ]

    if error_message:
        lines += ["", "## Error", "", error_message]

    report_path = Path(output_dir) / f"report_{task_id}.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path
