# SPDX-FileCopyrightText: 2026 SciProdBench
# SPDX-License-Identifier: Apache-2.0

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[5]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from harborformat.agents.report_sync import (
    extract_eulerflow_final_answer,
    is_scored_dp_report,
)
from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls  # noqa: E402


def test_extract_strips_euler_wrapper_headers():
    raw = """# Task Report

**Date:** 2026-09-07 16:43:00
**Model:** grok-4.6
**Task ID:** abc
**Status:** completed

## Final Answer

## Conclusion
The mechanism is gradient noise, not LR scaling.
""" + ("Evidence from the sandbox tables is in `/app/results/`.\n" * 20)
    body = extract_eulerflow_final_answer(raw)
    assert body.startswith("## Conclusion")
    assert "Task ID" not in body
    assert "Status:" not in body


def test_reject_na_and_python_dump_and_receipt():
    assert not is_scored_dp_report("N/A")
    python_dump = """# Task Report

## Final Answer

```
python3 -c "
import csv
print('inspect')
"
```
"""
    assert not is_scored_dp_report(python_dump)
    receipt = (
        "## Done\nThe report has been written to /app/report.md. "
        "I cannot proceed with additional tool calls.\n"
    )
    assert not is_scored_dp_report(receipt)


def test_accept_real_argumentative_report():
    body = (
        "## Question\n"
        "We test whether the accuracy gain is from noise or LR.\n\n"
        "## Method\n"
        "Sandbox integration of the published tables.\n\n"
        "## Results\n"
        "The gradient-noise ratio matches sqrt(B_small/B_large).\n\n"
        "## Conclusion\n"
        "The gain remains after scaling the learning rate, so noise is not "
        "the sole cause. The conclusion fails if LR is not scaled linearly.\n\n"
        "## References\n"
        "1. [Paper](https://example.com)\n"
        + ("The sandbox CSV columns were checked against the rubric.\n" * 12)
    )
    assert is_scored_dp_report(body)


def test_write_report_xml_arguments_parse():
    text = """
<use_mcp_tool>
<server_name>tool-code-sandbox</server_name>
<tool_name>write_report</tool_name>
<arguments>
<markdown>
## Conclusion
The orbit drift is from the relaxation stencil.
</markdown>
</arguments>
</use_mcp_tool>
"""
    calls, _bad = parse_llm_response_for_tool_calls(text)
    assert calls[0]["tool_name"] == "write_report"
    assert "relaxation stencil" in calls[0]["arguments"]["markdown"]
