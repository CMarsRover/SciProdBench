"""Redundancy checks for repeated or double-penalized criteria."""

from __future__ import annotations

from itertools import combinations
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue, normalized_tokens


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


# SI/CQ 分离支线（架构甲）：涉及 SI/CQ 的去重交给支线 reviewer 语义裁决
# （选项 3，见 docs/SI_CQ_INTEGRATION_DATAFLOW.md），redundancy_checker 不对含
# SI/CQ 的对发声，避免机械 criterion-Jaccard 顶回 reviewer 裁决 / 误触 self_evolve。
_SI_CQ_BRANCH_DIMS = frozenset({"SI", "CQ"})


def check_redundancy(rubrics: Any, duplicate_threshold: float = 0.82, negative_threshold: float = 0.72) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []
    tokenized = [(index, item, normalized_tokens(str(item.get("criterion", "")))) for index, item in enumerate(items)]

    for (left_index, left, left_tokens), (right_index, right, right_tokens) in combinations(tokenized, 2):
        if (
            str(left.get("dimension_code")) in _SI_CQ_BRANCH_DIMS
            or str(right.get("dimension_code")) in _SI_CQ_BRANCH_DIMS
        ):
            continue
        similarity = _jaccard(left_tokens, right_tokens)
        if similarity >= duplicate_threshold:
            issues.append(
                issue(
                    "redundancy_checker",
                    "warning",
                    "Rubrics appear to duplicate the same criterion",
                    left,
                    left_index,
                    duplicate_rubric_id=right.get("id") or right.get("title"),
                    similarity=round(similarity, 3),
                )
            )

        if left.get("polarity") == right.get("polarity") == "negative" and similarity >= negative_threshold:
            issues.append(
                issue(
                    "redundancy_checker",
                    "error",
                    "Negative rubrics appear to double-penalize the same failure",
                    left,
                    left_index,
                    duplicate_rubric_id=right.get("id") or right.get("title"),
                    similarity=round(similarity, 3),
                )
            )

    return issues
