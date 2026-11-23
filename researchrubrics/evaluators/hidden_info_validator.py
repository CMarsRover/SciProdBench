"""Hidden information safety checks."""

from __future__ import annotations

from typing import Any, List

from ..harnessruntime.contracts import EvalIssue, TaskBundle, VisibleContext
from .base import NODE_RE, REF_RE, as_rubric_list, field_list, issue, text_blob


def _visible_ids(context: TaskBundle | VisibleContext, attr: str) -> set[str]:
    if isinstance(context, TaskBundle):
        return getattr(context, attr)
    if attr == "visible_ref_ids":
        return set(context.references.keys())
    if attr == "visible_graph_node_ids":
        return set(context.graph_nodes.keys())
    return set()


def _normalize_ref_id(raw: str) -> str:
    value = raw.strip()
    lower = value.lower()
    if lower.startswith("ref_"):
        return "ref_" + value.split("_", 1)[1]
    if lower.startswith("ref-"):
        return "ref_" + value.split("-", 1)[1]
    if lower.startswith("ref") and value[3:].isdigit():
        return f"ref_{value[3:]}"
    if value.startswith("R") and value[1:].isdigit():
        return f"ref_{value[1:]}"
    return value


PLACEHOLDER_REF_IDS = {"ref_id", "ref-id", "refid"}
PLACEHOLDER_NODE_IDS = {"node_id", "graph_node", "graph_node_id", "evidence_node", "evidence_node_id"}


def _is_placeholder_ref_id(ref_id: str) -> bool:
    return ref_id.strip().lower() in PLACEHOLDER_REF_IDS


def _is_placeholder_node_id(node_id: str) -> bool:
    return node_id.strip().lower() in PLACEHOLDER_NODE_IDS


def validate_hidden_info(rubrics: Any, context: TaskBundle | VisibleContext) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    visible_refs = _visible_ids(context, "visible_ref_ids")
    visible_nodes = _visible_ids(context, "visible_graph_node_ids")
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        refs = {_normalize_ref_id(ref) for ref in field_list(rubric.get("evidence_refs"))}
        refs.update(_normalize_ref_id(match.group(0)) for match in REF_RE.finditer(text_blob(rubric)))
        for ref_id in sorted(refs):
            if _is_placeholder_ref_id(ref_id):
                continue
            if ref_id and ref_id not in visible_refs:
                issues.append(
                    issue(
                        "hidden_info_validator",
                        "error",
                        "Rubric cites a reference that is absent or not visible_to_agent",
                        rubric,
                        index,
                        "evidence_refs",
                        ref_id=ref_id,
                    )
                )

        nodes = set(field_list(rubric.get("evidence_nodes")))
        nodes.update(match.group(0) for match in NODE_RE.finditer(text_blob(rubric)))
        for node_id in sorted(nodes):
            if _is_placeholder_node_id(node_id):
                continue
            if node_id and node_id not in visible_nodes:
                issues.append(
                    issue(
                        "hidden_info_validator",
                        "error",
                        "Rubric cites a graph node that is absent or not visible_to_agent",
                        rubric,
                        index,
                        "evidence_nodes",
                        node_id=node_id,
                    )
                )

    return issues
