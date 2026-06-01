"""Schema validator for expanded research rubrics."""

from __future__ import annotations

import re
from typing import Any, List, Mapping

from ..harnessruntime.contracts import DIMENSION_NAMES, EvalIssue
from .base import as_rubric_list, issue, policy_value, text_blob


VALID_POLARITIES = {"positive", "negative"}
VALID_LEVELS = {"must", "nice"}
VALID_OPENNESS = {"closed", "semi_open", "open"}
VALID_STRENGTHS = {"hard", "medium", "soft"}

# Patterns that indicate the rubric is judging depth/quality/sufficiency —
# such rubrics should not be marked 'closed'.
_DEPTH_QUALITY_RE = re.compile(
    r"\b(?:depth|sufficiency|completeness|thoroughness|adequacy|calibration"
    r"|how\s+well|how\s+thoroughly|reasoning\s+quality|epistemic)\b"
    r"|深度|充分性|完整性|解释质量|证据质量|分析深度|归因|推理质量|校准",
    re.IGNORECASE,
)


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

        # Schema consistency: rubrics judging depth/quality/sufficiency must not be 'closed'
        if rubric.get("openness_level") == "closed":
            blob = text_blob(rubric)
            if _DEPTH_QUALITY_RE.search(blob):
                issues.append(
                    issue(
                        "schema_validator",
                        "warning",
                        "Rubric evaluates depth/quality/sufficiency but openness_level is 'closed'",
                        rubric,
                        index,
                        "openness_level",
                        repair="Change openness_level to 'semi_open' or 'open' so valid external approaches can receive credit",
                    )
                )

    return issues
