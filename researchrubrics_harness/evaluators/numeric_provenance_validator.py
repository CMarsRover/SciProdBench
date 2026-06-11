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


# ── patterns that signal a numeric threshold being used as a criterion ────────

_NUMERIC_THRESHOLD = [
    r"\b\d+(?:\.\d+)?\s*[-–]?\s*fold\b",              # fold-change: 2-fold, 3fold
    r"\blog[DPK]\s*[><=≥≤]{1,2}\s*-?\d",              # logD/logP/logK > 2
    r"[><=≥≤]{1,2}\s*\d+(?:\.\d+)?\s*%",              # ≥ 50%, > 0.8%
    r"\b\d+(?:\.\d+)?\s*(?:mM|µM|μM|nM|pM|mg/kg|mg/L|g/L|mmol)\b",  # concentration
    r"\bR[²2]?\s*[><=≥≤]{1,2}\s*0\.\d+",             # R² ≥ 0.9
    r"\b(?:slope|gradient|rate\s+constant)\s+of\s+\d", # slope of 1.5
    r"threshold\s+of\s+\d",                             # threshold of 2
    r"cut[-\s]?off\s+(?:at|of)?\s+\d",                 # cut-off of 50
    r"\b\d+(?:\.\d+)?\s*(?:×|x)\s*(?:higher|lower|greater|more)\b",  # 3× higher
    r"阈值.{0,6}\d|折.{0,4}\d|倍.{0,4}\d",            # Chinese threshold patterns
]

# ── source indicators that justify a stated numeric threshold ─────────────────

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

# ── disclaimer patterns that make a bare number acceptable ───────────────────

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
        # Only enforce on hard-constraint or must-level rubrics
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
