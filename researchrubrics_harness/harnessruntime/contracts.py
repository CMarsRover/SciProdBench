"""Shared contracts for the research rubrics harness.

These dataclasses keep the runtime, validators, trace writer, and memory gate on
the same schema without binding the agent to any one task source format.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional


JsonDict = Dict[str, Any]


DIMENSION_NAMES = {
    "EC": "Explicit Criteria",
    "SI": "Synthesis of Information",
    "CQ": "Communication Quality",
    "IF": "Instruction Following",
    "RC": "References & Citation",
}

DEFAULT_RUBRIC_POLICY: JsonDict = {
    "total_count": 25,
    "positive_count": 21,
    "negative_count": 4,
    "dimension_counts": {"EC": 9, "SI": 6, "CQ": 4, "IF": 3, "RC": 3},
    "level_counts": {"must": 16, "nice": 9},
    "open_research_bonus_min": 2,
    "quota_contract": "target_not_hard",
    "required_fields": [
        "id",
        "dimension",
        "dimension_code",
        "polarity",
        "level",
        "openness_level",
        "constraint_strength",
        "source_rubrics",
        "query_anchors",
        "evidence_nodes",
        "evidence_refs",
        "external_knowledge_allowed",
        "criterion",
        "scoring_note",
        "failure_mode",
    ],
}


@dataclass(frozen=True)
class Reference:
    """Reference metadata with an explicit visibility bit."""

    ref_id: str
    metadata: JsonDict = dc_field(default_factory=dict)
    visible_to_agent: bool = True


@dataclass(frozen=True)
class GraphNode:
    """Graph node used as soft evidence, never as an answer boundary."""

    node_id: str
    text: str = ""
    dimension: str = ""
    metadata: JsonDict = dc_field(default_factory=dict)
    visible_to_agent: bool = True


@dataclass
class TaskBundle:
    """All task inputs plus visibility metadata."""

    task_id: str
    query: str
    expert_rubrics: List[JsonDict] = dc_field(default_factory=list)
    graph_nodes: Dict[str, GraphNode] = dc_field(default_factory=dict)
    graph_edges: List[JsonDict] = dc_field(default_factory=list)
    references: Dict[str, Reference] = dc_field(default_factory=dict)
    search_config: JsonDict = dc_field(default_factory=dict)
    rubric_policy: JsonDict = dc_field(default_factory=lambda: dict(DEFAULT_RUBRIC_POLICY))
    raw: JsonDict = dc_field(default_factory=dict)

    @property
    def visible_graph_node_ids(self) -> set[str]:
        return {node_id for node_id, node in self.graph_nodes.items() if node.visible_to_agent}

    @property
    def visible_ref_ids(self) -> set[str]:
        return {ref_id for ref_id, ref in self.references.items() if ref.visible_to_agent}


@dataclass
class VisibleContext:
    """Context passed to the agent after applying manifest visibility policy."""

    task_id: str
    query: str
    expert_rubrics: List[JsonDict]
    graph_nodes: Dict[str, JsonDict]
    graph_edges: List[JsonDict]
    references: Dict[str, JsonDict]
    search_config: JsonDict
    policy_notes: List[str] = dc_field(default_factory=list)

    def to_dict(self) -> JsonDict:
        return {
            "task_id": self.task_id,
            "query": self.query,
            "expert_rubrics": self.expert_rubrics,
            "graph": {
                "nodes": self.graph_nodes,
                "edges": self.graph_edges,
                "policy": "soft_evidence_not_answer_boundary",
            },
            "references": self.references,
            "search_config": self.search_config,
            "policy_notes": self.policy_notes,
        }


@dataclass
class EvalIssue:
    """Single validator finding."""

    validator: str
    severity: str
    message: str
    rubric_id: Optional[str] = None
    field: Optional[str] = None
    details: JsonDict = dc_field(default_factory=dict)

    def to_dict(self) -> JsonDict:
        data = {
            "validator": self.validator,
            "severity": self.severity,
            "message": self.message,
            "rubric_id": self.rubric_id,
            "field": self.field,
            "details": self.details,
        }
        return {key: value for key, value in data.items() if value not in (None, {}, [])}


@dataclass
class EvalReport:
    """Aggregated evaluation gate result."""

    passed: bool
    issues: List[EvalIssue] = dc_field(default_factory=list)
    metrics: JsonDict = dc_field(default_factory=dict)
    degraded: bool = False
    """True when a repair step was skipped due to an error.

    Downstream consumers MUST check this field before accepting the report.
    When ``degraded`` is True the rubrics were not repaired and the eval result
    reflects the *unrepaired* candidate — treat it as unreliable and refuse to
    promote/consume the output.
    """

    def to_dict(self) -> JsonDict:
        result: JsonDict = {
            "passed": self.passed,
            "metrics": self.metrics,
            "issues": [issue.to_dict() for issue in self.issues],
        }
        if self.degraded:
            # Surface this at the top level so downstream can gate on a single key.
            result["degraded"] = True
        return result


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_rubric_id(rubric: Mapping[str, Any], index: int) -> str:
    return str(rubric.get("id") or rubric.get("title") or f"rubric_{index + 1}")
