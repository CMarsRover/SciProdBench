"""Level-language checks for must/nice rubric policy."""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue


NICE_POSITIVE_FORBIDDEN = [
    r"\bmust\b",
    r"\brequired\b",
    r"必须",
    r"不得",
    r"不得分",
    r"扣分",
    r"失败",
    r"fail(?:s|ed)?\s+if",
]


def _matches(patterns: List[str], text: str) -> List[str]:
    return [pattern for pattern in patterns if re.search(pattern, text, flags=re.IGNORECASE)]


def validate_level_language(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []
    for index, rubric in enumerate(items):
        if rubric.get("level") != "nice" or rubric.get("polarity") != "positive":
            continue
        text = " ".join(str(rubric.get(field, "")) for field in ("criterion", "scoring_note", "failure_mode"))
        hits = _matches(NICE_POSITIVE_FORBIDDEN, text)
        if hits:
            issues.append(
                issue(
                    "level_language_validator",
                    "error",
                    "Positive nice rubric uses must/penalty language",
                    rubric,
                    index,
                    "level",
                    patterns=hits,
                    repair_policy="rewrite_as_bonus_or_reclassify",
                )
            )
    return issues
