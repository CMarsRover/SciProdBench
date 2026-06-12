"""Evaluation gate that aggregates all harness validators."""

from __future__ import annotations

from typing import Any, Mapping

from ..harnessruntime.contracts import EvalReport, TaskBundle, VisibleContext
from .attribution_validator import validate_attribution
from .hidden_info_validator import validate_hidden_info
from .level_language_validator import validate_level_language
from .numeric_provenance_validator import validate_numeric_provenance
from .openness_validator import validate_openness
from .provenance_validator import validate_provenance
from .quota_validator import validate_quota
from .redundancy_checker import check_redundancy
from .salience_coverage_validator import validate_salience_coverage
from .schema_validator import validate_schema
from .scientific_directionality_validator import validate_scientific_directionality


def run_evaluation_gate(
    rubrics: Any,
    context: TaskBundle | VisibleContext,
    policy: Mapping[str, Any] | None = None,
    *,
    enabled: Mapping[str, bool] | None = None,
) -> EvalReport:
    enabled = dict(enabled or {})
    issues = []

    if enabled.get("schema_validator", True):
        issues.extend(validate_schema(rubrics, policy))
    if enabled.get("quota_validator", True):
        issues.extend(validate_quota(rubrics, policy))
    if enabled.get("provenance_validator", True):
        issues.extend(validate_provenance(rubrics))
    if enabled.get("hidden_info_validator", True):
        issues.extend(validate_hidden_info(rubrics, context))
    if enabled.get("openness_validator", True):
        issues.extend(validate_openness(rubrics))
    if enabled.get("level_language_validator", True):
        issues.extend(validate_level_language(rubrics))
    if enabled.get("redundancy_checker", True):
        issues.extend(check_redundancy(rubrics))
    if enabled.get("salience_coverage_validator", True):
        issues.extend(validate_salience_coverage(rubrics, context))
    if enabled.get("scientific_directionality_validator", True):
        issues.extend(validate_scientific_directionality(rubrics))
    if enabled.get("numeric_provenance_validator", True):
        issues.extend(validate_numeric_provenance(rubrics))
    # SI/CQ axis-boundary backstop. Inert on master/passthrough条 (no acting
    # altitude self-tag → zero issues); only fires on SI/CQ acting output.
    if enabled.get("attribution_validator", True):
        issues.extend(validate_attribution(rubrics))

    error_count = sum(1 for item in issues if item.severity == "error")
    warning_count = sum(1 for item in issues if item.severity == "warning")
    return EvalReport(
        passed=error_count == 0,
        issues=issues,
        metrics={"error_count": error_count, "warning_count": warning_count},
    )
