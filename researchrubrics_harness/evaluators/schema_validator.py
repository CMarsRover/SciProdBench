"""Schema validator for expanded research rubrics."""

from __future__ import annotations

from typing import Any, List, Mapping

from ..harnessruntime.contracts import DIMENSION_NAMES, EvalIssue
from .base import as_rubric_list, issue, policy_value


VALID_POLARITIES = {"positive", "negative"}
VALID_LEVELS = {"must", "nice"}
VALID_OPENNESS = {"closed", "semi_open", "open"}
VALID_STRENGTHS = {"hard", "medium", "soft"}


def validate_schema(rubrics: Any, policy: Mapping[str, Any] | None = None) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    required_fields = policy_value(policy, "required_fields")
    issues: List[EvalIssue] = []

    seen_ids: set[str] = set()
    for index, rubric in enumerate(items):
        rid = str(rubric.get("id") or rubric.get("title") or "")
        if not rid:
            issues.append(issue("schema_validator", "error", "Rubric is missing id/title", rubric, index, "id"))
        elif rid in seen_ids:
            issues.append(issue("schema_validator", "error", "Duplicate rubric id", rubric, index, "id"))
        seen_ids.add(rid)

        for field in required_fields:
            if field not in rubric or rubric.get(field) in (None, ""):
                issues.append(issue("schema_validator", "error", "Missing required field", rubric, index, field))

        code = rubric.get("dimension_code")
        if code and code not in DIMENSION_NAMES:
            issues.append(issue("schema_validator", "error", "Unknown dimension_code", rubric, index, "dimension_code"))
        if code and rubric.get("dimension") and rubric["dimension"] != DIMENSION_NAMES.get(code):
            issues.append(issue("schema_validator", "warning", "Dimension name does not match dimension_code", rubric, index, "dimension"))

        if rubric.get("polarity") and rubric["polarity"] not in VALID_POLARITIES:
            issues.append(issue("schema_validator", "error", "Invalid polarity", rubric, index, "polarity"))
        if rubric.get("level") and rubric["level"] not in VALID_LEVELS:
            issues.append(issue("schema_validator", "error", "Invalid level", rubric, index, "level"))
        if rubric.get("openness_level") and rubric["openness_level"] not in VALID_OPENNESS:
            issues.append(issue("schema_validator", "error", "Invalid openness_level", rubric, index, "openness_level"))
        if rubric.get("constraint_strength") and rubric["constraint_strength"] not in VALID_STRENGTHS:
            issues.append(issue("schema_validator", "error", "Invalid constraint_strength", rubric, index, "constraint_strength"))

    return issues
