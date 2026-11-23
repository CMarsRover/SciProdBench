"""Numeric provenance validator.

Detects rubrics that use bare numeric thresholds (fold-change, logD range, percentage
cut-off, concentration, slope, R² boundary, etc.) as hard/must criteria without citing
a provenance source (prompt text, figure, table, literature reference, or an explicit
"example value" disclaimer).

Only fires on rubrics with constraint_strength == "hard" or level == "must", since
soft thresholds in scoring_note are acceptable without full provenance.
"""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue, text_blob


_NUMERIC_THRESHOLD = [
    r"\b\d+(?:\.\d+)?\s*[-–]?\s*fold\b",
    r"\blog[DPK]\s*[><=≥≤]{1,2}\s*-?\d",
    r"[><=≥≤]{1,2}\s*\d+(?:\.\d+)?\s*%",
    r"\b\d+(?:\.\d+)?\s*(?:mM|µM|μM|nM|pM|mg/kg|mg/L|g/L|mmol)\b",
    r"\bR[²2]?\s*[><=≥≤]{1,2}\s*0\.\d+",
    r"\b(?:slope|gradient|rate\s+constant)\s+of\s+\d",
    r"threshold\s+of\s+\d",
    r"cut[-\s]?off\s+(?:at|of)?\s+\d",
    r"\b\d+(?:\.\d+)?\s*(?:×|x)\s*(?:higher|lower|greater|more)\b",
    r"阈值.{0,6}\d|折.{0,4}\d|倍.{0,4}\d",
]


_SOURCE_INDICATORS = [
    r"ref_\d+",
    r"\bEq(?:uation|\.)\s*\d",
    r"\b(?:Table|Figure|Fig\.)\s+\w",
    r"from\s+(?:the\s+)?(?:graph|figure|table|plot|paper|text)",
    r"\b(?:as\s+reported|as\s+measured|as\s+described)\b",
    r"\bexample\s+value\b",
    r"\bfor\s+(?:illustration|example)\b",
    r"假设值|示例值|来自图|来自表|如图|参考文献|文献中|据报道",
]


_DISCLAIMER = re.compile(
    r"\b(?:for\s+example|e\.g\.|e\.g,|such\s+as|illustrative|approximate)\b"
    r"|例如|比如|近似|约|大约|示例",
    re.IGNORECASE,
)

_NUMERIC_RE  = [re.compile(p, re.IGNORECASE) for p in _NUMERIC_THRESHOLD]
_SOURCE_RE   = [re.compile(p, re.IGNORECASE) for p in _SOURCE_INDICATORS]


def _has_numeric_threshold(text: str) -> bool:
    return any(r.search(text) for r in _NUMERIC_RE)


def _has_source(text: str) -> bool:
    return any(r.search(text) for r in _SOURCE_RE)


def _has_disclaimer(text: str) -> bool:
    return bool(_DISCLAIMER.search(text))


def validate_numeric_provenance(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):

        is_strict = (
            rubric.get("constraint_strength") == "hard"
            or rubric.get("level") == "must"
        )
        if not is_strict:
            continue

        blob = text_blob(rubric)
        if not _has_numeric_threshold(blob):
            continue

        if _has_source(blob) or _has_disclaimer(blob):
            continue

        issues.append(
            issue(
                "numeric_provenance_validator",
                "warning",
                "Hard/must rubric uses a numeric threshold without citing its provenance",
                rubric,
                index,
                "criterion",
                repair=(
                    "Cite the source of the threshold (prompt, figure, table, or literature ref), "
                    "or soften to an example value with 'e.g.' / 'for illustration'."
                ),
            )
        )

    return issues
