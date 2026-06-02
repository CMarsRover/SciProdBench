"""Provenance checks for every rubric."""

from __future__ import annotations

from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, field_list, issue


def validate_provenance(rubrics: Any, require_expert_anchor_for_must: bool = True) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        if not field_list(rubric.get("query_anchors")):
            issues.append(issue("provenance_validator", "error", "Rubric lacks a query anchor", rubric, index, "query_anchors"))

        has_expert_anchor = bool(field_list(rubric.get("source_rubrics")))
        # A must-level rubric without source_rubrics but with a query anchor is a
        # legitimate agent-derived rubric (the system prompt explicitly allows
        # empty source_rubrics for query-derived SI/CQ/RC items). Surface it as a
        # warning rather than blocking the gate.
        if require_expert_anchor_for_must and rubric.get("level") == "must" and not has_expert_anchor:
            issues.append(
                issue(
                    "provenance_validator",
                    "warning",
                    "Must-level rubric lacks source_rubrics anchor (agent-derived from query)",
                    rubric,
                    index,
                    "source_rubrics",
                )
            )

        if not field_list(rubric.get("evidence_nodes")) and not field_list(rubric.get("evidence_refs")) and not has_expert_anchor:
            issues.append(
                issue(
                    "provenance_validator",
                    "warning",
                    "Rubric has no expert, graph, or reference evidence anchor",
                    rubric,
                    index,
                )
            )

    return issues
