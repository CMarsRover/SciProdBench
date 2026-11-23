"""Quota checks for count, polarity, and dimension distribution."""

from __future__ import annotations

from collections import Counter
from typing import Any, List, Mapping

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, issue, policy_value


def validate_quota(rubrics: Any, policy: Mapping[str, Any] | None = None) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []


    _exceed_sev = "error"

    expected_total = policy_value(policy, "total_count")
    expected_positive = policy_value(policy, "positive_count")
    expected_negative = policy_value(policy, "negative_count")
    expected_dims = policy_value(policy, "dimension_counts")
    expected_levels = policy_value(policy, "level_counts")
    open_research_bonus_min = policy_value(policy, "open_research_bonus_min")

    quota_contract = policy_value(policy, "quota_contract") or "target_not_hard"
    if len(items) > expected_total:
        issues.append(issue("quota_validator", _exceed_sev, "Rubric total count exceeds policy target", count=len(items), expected_max=expected_total))
    elif len(items) < expected_total:
        severity = "warning" if quota_contract == "target_not_hard" else "error"
        issues.append(issue("quota_validator", severity, "Rubric total count below target after quality-first filtering", count=len(items), expected_target=expected_total))

    polarity_counts = Counter(str(item.get("polarity", "")) for item in items)
    positive = polarity_counts["positive"]
    negative = polarity_counts["negative"]
    if positive > expected_positive:
        issues.append(issue("quota_validator", _exceed_sev, "Positive rubric count exceeds policy target", count=positive, expected_max=expected_positive))
    elif positive < expected_positive:
        issues.append(issue("quota_validator", "warning", "Positive rubric count below target after quality-first filtering", count=positive, expected_target=expected_positive))
    if negative > expected_negative:
        issues.append(issue("quota_validator", _exceed_sev, "Negative rubric count exceeds policy target", count=negative, expected_max=expected_negative))
    elif negative < expected_negative:
        issues.append(issue("quota_validator", "warning", "Negative rubric count below target after quality-first filtering", count=negative, expected_target=expected_negative))

    dim_counts = Counter(str(item.get("dimension_code", "")) for item in items)
    for dim_code, expected in expected_dims.items():
        actual = dim_counts[dim_code]
        if actual > expected:
            issues.append(
                issue(
                    "quota_validator",
                    _exceed_sev,
                    "Dimension count exceeds policy target",
                    field="dimension_code",
                    dimension_code=dim_code,
                    count=actual,
                    expected_max=expected,
                )
            )
        elif actual < expected:
            issues.append(
                issue(
                    "quota_validator",
                    "warning",
                    "Dimension count below target after quality-first filtering",
                    field="dimension_code",
                    dimension_code=dim_code,
                    count=actual,
                    expected_target=expected,
                )
            )

    level_counts = Counter(str(item.get("level", "")) for item in items)
    for level, expected in expected_levels.items():
        actual = level_counts[level]
        if actual > expected:
            issues.append(
                issue(
                    "quota_validator",
                    _exceed_sev,
                    "Level count exceeds global level target",
                    field="level",
                    level=level,
                    count=actual,
                    expected_max=expected,
                )
            )
        elif actual < expected:
            issues.append(
                issue(
                    "quota_validator",
                    "warning",
                    "Level count below global level target after quality-first filtering",
                    field="level",
                    level=level,
                    count=actual,
                    expected_target=expected,
                )
            )

    open_bonus_count = sum(
        1
        for item in items
        if str(item.get("dimension_code", "")) in {"SI", "CQ"}
        and str(item.get("level", "")) == "nice"
        and str(item.get("openness_level", "")) in {"open", "semi_open"}
    )
    if open_bonus_count < open_research_bonus_min:
        issues.append(
            issue(
                "quota_validator",
                "error",
                "Open research bonus rubrics below minimum",
                field="openness_level",
                count=open_bonus_count,
                expected_min=open_research_bonus_min,
                requirement="At least 1-2 SI/CQ nice rubrics should reward reasonable graph-external research design or synthesis.",
            )
        )

    return issues
