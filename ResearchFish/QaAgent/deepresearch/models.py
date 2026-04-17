"""
Data models for trajectory evolution.
"""

from enum import Enum
from typing import Optional
from dataclasses import dataclass, field
from datetime import datetime


class EvolutionAction(str, Enum):
    RUN = "RUN"
    REFINE_Q = "REFINE_Q"
    REVISE_A = "REVISE_A"
    RESCUE = "RESCUE"
    EMIT = "EMIT"
    ABORT = "ABORT"


class QualityTier(str, Enum):
    GOLD = "gold"         # score ≥ 0.85, no hard failures
    SILVER = "silver"     # 0.65 ≤ score < 0.85
    REJECTED = "rejected" # only as negative example


@dataclass
class Citation:
    source_id: str
    source_url: str
    source_title: str
    cited_text: str              # the snippet being cited
    citation_token: str          # raw token from GPT output
    trust_level: str = "unknown" # peer_reviewed | preprint | secondary | unknown


@dataclass 
class EUNode:
    id: str
    node_type: str   # Claim | Evidence | Mechanism | Assumption | 
                     # Boundary | Verdict | PremiseCheck | SubQuestion
    content: str
    citations: list[str] = field(default_factory=list)  # citation source_ids
    confidence: Optional[str] = None  # high | medium | low | unstated


@dataclass
class EUEdge:
    source_id: str
    target_id: str
    edge_type: str   # supports | contradicts | derives_from | decomposes_to |
                     # answers | bounded_by | synthesizes | audits


@dataclass
class EpistemicGraph:
    nodes: list[EUNode] = field(default_factory=list)
    edges: list[EUEdge] = field(default_factory=list)
    
    def summary(self) -> dict:
        type_counts = {}
        for n in self.nodes:
            type_counts[n.node_type] = type_counts.get(n.node_type, 0) + 1
        
        edge_type_counts = {}
        for e in self.edges:
            edge_type_counts[e.edge_type] = edge_type_counts.get(e.edge_type, 0) + 1
        
        # Citation coverage: nodes with at least one citation
        cited = sum(1 for n in self.nodes if n.citations)
        total_claim_like = sum(
            1 for n in self.nodes 
            if n.node_type in ("Claim", "Mechanism", "Evidence")
        )
        
        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "node_types": type_counts,
            "edge_types": edge_type_counts,
            "citation_coverage": cited / max(total_claim_like, 1),
            "has_verdict": any(n.node_type == "Verdict" for n in self.nodes),
            "has_premise_check": any(n.node_type == "PremiseCheck" for n in self.nodes),
            "synthesis_edges": edge_type_counts.get("synthesizes", 0),
        }


@dataclass
class RubricScores:
    dim_scores: dict[str, float] = field(default_factory=dict)
    criterion_scores: dict[str, float] = field(default_factory=dict)
    failure_flags: list[str] = field(default_factory=list)
    overall: float = 0.0
    
    def to_dict(self) -> dict:
        return {
            "dim_scores": self.dim_scores,
            "criterion_scores": self.criterion_scores,
            "failure_flags": self.failure_flags,
            "overall": self.overall,
        }


@dataclass
class Decision:
    iter: int
    action: EvolutionAction
    rule_fired: int
    triggering_signals: list[str] = field(default_factory=list)
    timestamp: str = ""
    
    def to_dict(self) -> dict:
        return {
            "iter": self.iter,
            "action": self.action.value,
            "rule_fired": self.rule_fired,
            "triggering_signals": self.triggering_signals,
            "timestamp": self.timestamp,
        }


@dataclass
class Trajectory:
    id: str
    Q: str
    Q_history: list[str] = field(default_factory=list)
    A: Optional[str] = None
    A_history: list[str] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    DAG: Optional[EpistemicGraph] = None
    scores: Optional[RubricScores] = None
    score_history: list[float] = field(default_factory=list)
    failure_flags: Optional[set[str]] = None
    decision_log: list[Decision] = field(default_factory=list)
    critiques: list[dict] = field(default_factory=list)
    
    # Meta
    iter: int = 0
    max_iters: int = 5
    emit_threshold: float = 0.80
    status: str = "pending"   # pending | running | completed | aborted | error
    quality_tier: Optional[QualityTier] = None
    training_tuples: Optional[list[dict]] = None
    seed_paper_context: Optional[str] = None
    error: Optional[str] = None
    
    # Internal state
    dag_parse_failed: bool = False
    dag_parse_error: Optional[str] = None
    last_sources: list = field(default_factory=list)
    
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
