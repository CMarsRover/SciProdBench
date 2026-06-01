"""Scientific directionality validator.

Detects rubrics that assert a specific directional bias (overestimate / underestimate /
leads-to-increase / etc.) without citing a formula, reference, or explicit assumption
that justifies the direction.

Severity: warning (the direction may be correct but is unverifiable without a source).
"""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue, text_blob


# ── patterns that claim a specific direction ────────────────────────────────

_DIRECTIONAL = [
    r"\b(?:overestimate[sd]?|underestimate[sd]?)\b",
    r"\bbias(?:es|ed)?\s+(?:upward|upwards|downward|downwards|high|low)\b",
    r"\b(?:leads?\s+to|causes?|results?\s+in)\s+(?:an?\s+)?(?:increase|decrease|elevation|reduction)\b",
    r"\b(?:increase[sd]?|decrease[sd]?|inflate[sd]?|deflate[sd]?)\s+the\s+(?:estimate|score|value|result)\b",
    r"高估|低估|偏高|偏低|导致升高|导致降低|使.{0,12}升高|使.{0,12}降低",
]

# ── phrases that make directional language acceptable ────────────────────────

# 1. Uncertainty qualifiers: "may overestimate", "might bias high", etc.
_UNCERTAINTY_GUARD = re.compile(
    r"\b(?:may|might|could|possibly|potentially|perhaps|likely|often)\b"
    r"|可能|也许|有时|往往|倾向",
    re.IGNORECASE,
)

# 2. Instructional context: rubric is describing what the RESPONSE should explain,
#    not making an unsourced claim itself.  E.g. "the response explains that X leads to Y".
_INSTRUCTIONAL_GUARD = re.compile(
    r"\b(?:the\s+)?response\s+(?:explains?|notes?|recognizes?|states?|describes?|identifies?|"
    r"clarifies?|discusses?|articulates?|demonstrates?|shows?)\s+(?:that\s+)?",
    re.IGNORECASE,
)

# ── source indicators that justify a stated direction ────────────────────────
# Must be positive/anchored references, not just the word appearing in text.

_SOURCE_INDICATORS = [
    r"ref_\d+",                                                          # citation anchor
    r"\bEq(?:uation|\.)\s*\d",                                           # Eq. 3 / Equation 3
    r"\b(?:according\s+to|based\s+on|per\s+(?:the|Eq\.|equation)|following)\b",
    r"\b(?:from|using|via)\s+(?:the\s+)?(?:equation|formula|model)\b",   # from the equation
    r"\bTable\s+[A-Z0-9]|\bFig(?:ure|\.)\s+[A-Z0-9]",                   # Table 1, Figure S2
    r"from\s+(?:the\s+)?(?:graph|figure|table|plot)",
    r"已知|假设.*成立|前提条件|由公式|由方程|依据.*方程",                    # Chinese anchored forms
]

_DIRECTIONAL_RE  = [re.compile(p, re.IGNORECASE) for p in _DIRECTIONAL]
_SOURCE_RE       = [re.compile(p, re.IGNORECASE) for p in _SOURCE_INDICATORS]


def _has_directional(text: str) -> bool:
    return any(r.search(text) for r in _DIRECTIONAL_RE)


def _has_uncertainty(text: str) -> bool:
    return bool(_UNCERTAINTY_GUARD.search(text))


def _has_instructional_context(text: str) -> bool:
    """Return True if the directional phrase appears inside an instructional pattern.

    E.g. 'the response explains that reduced autoinduction leads to slower elimination'
    is asking the evaluatee to explain a mechanism, not making an unsourced claim.
    """
    return bool(_INSTRUCTIONAL_GUARD.search(text))


def _has_source(text: str) -> bool:
    return any(r.search(text) for r in _SOURCE_RE)


def validate_scientific_directionality(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        blob = text_blob(rubric)
        if not _has_directional(blob):
            continue
        # Acceptable when: uncertainty qualifier, instructional framing, or explicit source
        if _has_uncertainty(blob) or _has_instructional_context(blob) or _has_source(blob):
            continue
        issues.append(
            issue(
                "scientific_directionality_validator",
                "warning",
                "Rubric asserts a directional bias without citing a formula, assumption, or reference",
                rubric,
                index,
                "criterion",
                repair="Add a formula reference (Eq. X), evidence_ref, or change to 'may bias' language",
            )
        )

    return issues
