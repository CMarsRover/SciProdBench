"""Salience-coverage validator.

Detects divergence between *importance* (salience, derived from query /
expert rubrics) and *graph node supply* (how many knowledge-graph nodes are
available as evidence for each claim).

2 × 2 matrix
────────────────────────────────────────────────────────────────
                 node_supply = 0          node_supply > 0
 salience HIGH │ ERROR                  │ ERROR
               │ salient_claim_         │ salient_claim_
               │ unanchorable           │ uncovered_despite_nodes
               │ → escalate: external   │ → re-run stratified
               │   retrieval required   │   generation pass
 ──────────────┼────────────────────────┼──────────────────────
 salience LOW  │ info (acceptable)      │ WARNING
               │                        │ over_represented
               │                        │ (if disproportionate)
────────────────────────────────────────────────────────────────

Salience is always HIGH for every expert rubric (Ri).  It is LOW only for
generated rubrics that carry no expert source and no query anchor.

Node supply for expert rubric Ri is determined by tokenised text overlap
between Ri's criterion and the visible graph-node texts.  Zero overlap →
the graph genuinely cannot ground this claim.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, List, Mapping, Set, Tuple

from ..harnessruntime.contracts import (
    DEFAULT_RUBRIC_POLICY,
    EvalIssue,
    GraphNode,
    TaskBundle,
    VisibleContext,
)
from .base import as_rubric_list


VALIDATOR = "salience_coverage_validator"

# Minimum normalised-token overlap to call a node "related" to an expert rubric.
_NODE_OVERLAP_THRESHOLD = 0.20   # ≥20 % of claim tokens found in node text
# Fraction of unsourced rubrics in a dimension to trigger over_represented.
_OVER_REPRESENTED_RATIO = 0.60
# Minimum rubric count in a dimension before we bother checking over_representation.
_OVER_REPRESENTED_MIN_COUNT = 2


# ── text helpers ─────────────────────────────────────────────────────────────

_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "of", "in", "to", "and",
    "or", "for", "with", "on", "at", "from", "by", "be", "it", "its",
    "that", "this", "as", "not", "does", "do", "can", "should", "will",
    # common Chinese stopwords (tokenised as single chars below)
    "的", "是", "在", "和", "或", "与", "及", "对", "为", "中", "有",
    "以", "不", "也", "从", "其", "上", "了", "等",
}

def _tokens(text: str) -> Set[str]:
    """Return a normalised token set, stripping punctuation and stop-words."""
    raw = re.findall(r"[A-Za-z0-9一-鿿]+", text.lower())
    return {t for t in raw if len(t) > 1 and t not in _STOP}


def _overlap_ratio(claim_tokens: Set[str], node_text: str) -> float:
    if not claim_tokens:
        return 0.0
    node_tokens = _tokens(node_text)
    shared = claim_tokens & node_tokens
    return len(shared) / len(claim_tokens)


# ── node-supply helpers ───────────────────────────────────────────────────────

def _graph_nodes_dict(context: "TaskBundle | VisibleContext") -> Dict[str, Any]:
    """Return a {node_id: node} dict regardless of context type."""
    if isinstance(context, TaskBundle):
        return context.graph_nodes          # Dict[str, GraphNode]
    if isinstance(context, VisibleContext):
        return context.graph_nodes          # Dict[str, JsonDict]
    return {}


def _node_text(node: Any) -> str:
    if isinstance(node, GraphNode):
        return node.text
    if isinstance(node, Mapping):
        return str(node.get("text", ""))
    return ""


def _node_supply(
    claim_tokens: Set[str],
    graph_nodes: Dict[str, Any],
) -> Tuple[int, List[str]]:
    """Return (count_of_related_nodes, list_of_related_node_ids)."""
    related: List[str] = []
    for nid, node in graph_nodes.items():
        if _overlap_ratio(claim_tokens, _node_text(node)) >= _NODE_OVERLAP_THRESHOLD:
            related.append(nid)
    return len(related), related


# ── coverage helpers ──────────────────────────────────────────────────────────

def _build_coverage_index(
    rubric_list: List[Dict[str, Any]],
    expert_ids: Set[str],
) -> Dict[str, List[Dict[str, Any]]]:
    """Map each expert rubric id → list of generated rubrics that reference it."""
    index: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rubric in rubric_list:
        for src in (rubric.get("source_rubrics") or []):
            if str(src) in expert_ids:
                index[str(src)].append(rubric)
    return index


# ── main validator ────────────────────────────────────────────────────────────

def validate_salience_coverage(
    rubrics: Any,
    context: "TaskBundle | VisibleContext",
) -> List[EvalIssue]:
    """Run the 2×2 salience × node-supply check.

    Returns a (possibly empty) list of EvalIssue objects.
    """
    rubric_list = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    # ── context accessors ────────────────────────────────────────────────────
    er_list: List[Dict[str, Any]] = list(
        getattr(context, "expert_rubrics", None) or []
    )
    graph_nodes = _graph_nodes_dict(context)

    if not er_list:
        # No expert rubrics → nothing to check
        return issues

    expert_ids: Set[str] = {
        str(er.get("id", "")) for er in er_list if er.get("id")
    }
    coverage_index = _build_coverage_index(rubric_list, expert_ids)

    # ── Check 1 & 2: per expert rubric ───────────────────────────────────────
    for er in er_list:
        eid = str(er.get("id", ""))
        if not eid:
            continue

        criterion_text = str(
            er.get("criterion") or er.get("text") or er.get("description") or ""
        )
        claim_tokens = _tokens(criterion_text)
        ns, related_nodes = _node_supply(claim_tokens, graph_nodes)

        covering_rubrics = coverage_index.get(eid, [])
        is_covered = bool(covering_rubrics)

        if not is_covered:
            # Expert rubric has NO generated counterpart at all
            if ns == 0:
                # ┌─────────────────────────────────────────────────────────┐
                # │ HIGH salience  ×  node_supply = 0  →  UNANCHORABLE ERROR│
                # └─────────────────────────────────────────────────────────┘
                issues.append(EvalIssue(
                    validator=VALIDATOR,
                    severity="error",
                    message="Salient expert claim is unanchorable: no rubric and no graph nodes",
                    rubric_id=None,
                    field="source_rubrics",
                    details={
                        "issue_code": "salient_claim_unanchorable",
                        "expert_rubric_id": eid,
                        "expert_criterion_preview": criterion_text[:120],
                        "salience": "high",
                        "node_supply": 0,
                        "repair_policy": "escalate_to_external_retrieval",
                        "note": (
                            "This claim is critical to the query but the knowledge graph "
                            "contains no grounding evidence.  External knowledge retrieval "
                            "should be prioritised to cover it."
                        ),
                    },
                ))
            else:
                # ┌──────────────────────────────────────────────────────────────┐
                # │ HIGH salience  ×  node_supply > 0  →  UNCOVERED-DESPITE ERROR│
                # └──────────────────────────────────────────────────────────────┘
                issues.append(EvalIssue(
                    validator=VALIDATOR,
                    severity="error",
                    message="Salient expert claim has graph nodes but no rubric was generated for it",
                    rubric_id=None,
                    field="source_rubrics",
                    details={
                        "issue_code": "salient_claim_uncovered_despite_nodes",
                        "expert_rubric_id": eid,
                        "expert_criterion_preview": criterion_text[:120],
                        "salience": "high",
                        "node_supply": ns,
                        "related_node_ids": related_nodes[:6],
                        "repair_policy": "rerun_stratified_generation_pass",
                        "note": (
                            f"{ns} graph node(s) relate to this claim, but no rubric was "
                            "allocated during generation.  Re-run the stratified dimension "
                            "pass so these nodes are consumed."
                        ),
                    },
                ))

        else:
            # Expert rubric IS covered — check whether all covering rubrics are
            # evidence-free despite nodes existing in the graph (soft warning only:
            # the provenance_validator already fires a hard error for this).
            all_evidence_empty = all(
                not (r.get("evidence_nodes") or r.get("evidence_refs"))
                for r in covering_rubrics
            )
            if all_evidence_empty and ns > 0:
                # ┌─────────────────────────────────────────────────────────────┐
                # │ Covered rubric exists but none of them reference any node    │
                # │ despite nodes being available → soft "unanchorable" warning  │
                # └─────────────────────────────────────────────────────────────┘
                issues.append(EvalIssue(
                    validator=VALIDATOR,
                    severity="warning",
                    message="Covered expert claim has graph nodes but its rubric(s) cite no evidence anchor",
                    rubric_id=covering_rubrics[0].get("id") if covering_rubrics else None,
                    field="evidence_nodes",
                    details={
                        "issue_code": "salient_claim_unanchorable",
                        "expert_rubric_id": eid,
                        "salience": "high",
                        "node_supply": ns,
                        "related_node_ids": related_nodes[:4],
                        "repair_policy": "add_evidence_nodes_to_covering_rubric",
                    },
                ))

    # ── Check 3: over_represented ─────────────────────────────────────────────
    # A LOW-salience rubric = no source_rubrics AND no query_anchors.
    # If such rubrics dominate a dimension beyond the threshold, warn.
    dim_total: Dict[str, int] = defaultdict(int)
    dim_unsourced: Dict[str, int] = defaultdict(int)

    for rubric in rubric_list:
        dim = str(rubric.get("dimension_code", "?"))
        dim_total[dim] += 1
        has_expert_anchor = bool(rubric.get("source_rubrics"))
        has_query_anchor = bool(rubric.get("query_anchors"))
        if not has_expert_anchor and not has_query_anchor:
            dim_unsourced[dim] += 1

    dim_policy_max = DEFAULT_RUBRIC_POLICY.get("dimension_counts", {})
    for dim, total in dim_total.items():
        if total < _OVER_REPRESENTED_MIN_COUNT:
            continue
        unsourced = dim_unsourced.get(dim, 0)
        ratio = unsourced / total
        policy_max = dim_policy_max.get(dim, 0)
        # Only flag if dimension is at/above policy count AND ratio is high
        if ratio >= _OVER_REPRESENTED_RATIO and total >= max(1, policy_max):
            issues.append(EvalIssue(
                validator=VALIDATOR,
                severity="warning",
                message="Dimension over-represented by low-salience unsourced rubrics",
                rubric_id=None,
                field="dimension_code",
                details={
                    "issue_code": "over_represented",
                    "dimension_code": dim,
                    "unsourced_count": unsourced,
                    "total_count": total,
                    "unsourced_ratio": round(ratio, 2),
                    "repair_policy": "rebalance_toward_expert_anchored_claims",
                    "note": (
                        f"{unsourced}/{total} rubrics in dimension {dim} have neither "
                        "expert source_rubrics nor query_anchors — these are low-salience "
                        "additions that may be diluting coverage of expert-annotated claims."
                    ),
                },
            ))

    return issues
