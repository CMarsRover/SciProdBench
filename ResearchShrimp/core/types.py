"""
core/types.py — All shared dataclasses and enumerations for ResearchShrimp.

Design references:
  § 4.1  KSQ record structure
  § 5.1  KSQDonePayload
  § 7.3  SourceType (seed / citation / accumulated / web)
  § 4.3  GraphOp types (DELETE / MODIFY / RELINK)
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class KSQStatus(str, Enum):
    """Lifecycle status of a KSQ node in the dynamic graph."""

    pending = "pending"
    in_progress = "in_progress"
    completed = "completed"
    partial = "partial"       # accepted after max_attempts exhausted
    deleted = "deleted"       # soft-deleted; file kept for DPO provenance


class HarnessLevel(str, Enum):
    """Progressive Supervisor intervention level injected into Explorer context."""

    L0 = "L0"
    L1 = "L1"
    L2 = "L2"


class SourceType(str, Enum):
    """Provenance of a paper / source reference (§7.3)."""

    seed = "seed"
    citation = "citation"
    accumulated = "accumulated"
    web = "web"


class GraphOpType(str, Enum):
    """Atomic operations used by Path Harness graph corrections (§4.3)."""

    DELETE = "DELETE"
    MODIFY = "MODIFY"
    RELINK = "RELINK"


# ---------------------------------------------------------------------------
# Helper: generic dict serialisation
# ---------------------------------------------------------------------------


def _to_dict(obj: Any) -> Any:
    """Recursively convert a dataclass (or nested structure) to a plain dict."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {k: _to_dict(v) for k, v in dataclasses.asdict(obj).items()}
    if isinstance(obj, list):
        return [_to_dict(i) for i in obj]
    if isinstance(obj, Enum):
        return obj.value
    return obj


# ---------------------------------------------------------------------------
# SourceRef
# ---------------------------------------------------------------------------


@dataclass
class SourceRef:
    """Lightweight citation pointer stored inside KSQSummary / KSQDonePayload."""

    paper_id: str
    title: str
    source_type: SourceType
    url: Optional[str] = None

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "source_type": self.source_type.value,
            "url": self.url,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SourceRef":
        return cls(
            paper_id=data["paper_id"],
            title=data["title"],
            source_type=SourceType(data["source_type"]),
            url=data.get("url"),
        )


# ---------------------------------------------------------------------------
# KSQSummary
# ---------------------------------------------------------------------------


@dataclass
class KSQSummary:
    """Structured answer recorded after a KSQ passes Supervisor verification."""

    answer: str
    confidence: float
    reasoning_summary: str
    key_sources: List[SourceRef] = field(default_factory=list)  # ≤5

    def to_dict(self) -> dict:
        return {
            "answer": self.answer,
            "confidence": self.confidence,
            "reasoning_summary": self.reasoning_summary,
            "key_sources": [s.to_dict() for s in self.key_sources],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KSQSummary":
        return cls(
            answer=data["answer"],
            confidence=float(data["confidence"]),
            reasoning_summary=data["reasoning_summary"],
            key_sources=[SourceRef.from_dict(s) for s in data.get("key_sources", [])],
        )


# ---------------------------------------------------------------------------
# AttemptRecord / RetryContext  — cross-attempt search memory
# ---------------------------------------------------------------------------


@dataclass
class AttemptRecord:
    """Records what was searched/browsed during a single KSQ attempt, plus
    the Supervisor's rejection reason and search advice for the next retry."""

    attempt_n: int
    searched_queries: List[str] = field(default_factory=list)
    browsed_urls: List[str] = field(default_factory=list)
    rejection_reason: str = ""
    search_advice: str = ""

    def to_dict(self) -> dict:
        return {
            "attempt_n": self.attempt_n,
            "searched_queries": list(self.searched_queries),
            "browsed_urls": list(self.browsed_urls),
            "rejection_reason": self.rejection_reason,
            "search_advice": self.search_advice,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AttemptRecord":
        return cls(
            attempt_n=int(data.get("attempt_n", 0)),
            searched_queries=list(data.get("searched_queries", [])),
            browsed_urls=list(data.get("browsed_urls", [])),
            rejection_reason=str(data.get("rejection_reason", "")),
            search_advice=str(data.get("search_advice", "")),
        )


@dataclass
class RetryContext:
    """Accumulated search history across all previous failed attempts for a KSQ.

    Written by the main loop on each rollback and injected into the Search
    Agent prompt at the start of the next attempt so the agent does not
    repeat exhausted queries.
    """

    records: List[AttemptRecord] = field(default_factory=list)

    @property
    def exhausted_queries(self) -> List[str]:
        """Deduplicated list of every query already searched, in order."""
        seen: List[str] = []
        for r in self.records:
            for q in r.searched_queries:
                if q not in seen:
                    seen.append(q)
        return seen

    @property
    def exhausted_urls(self) -> List[str]:
        """Deduplicated list of every URL already browsed, in order."""
        seen: List[str] = []
        for r in self.records:
            for u in r.browsed_urls:
                if u not in seen:
                    seen.append(u)
        return seen

    @property
    def latest_advice(self) -> str:
        """The Supervisor's search_advice from the most recent rejection."""
        return self.records[-1].search_advice if self.records else ""

    @property
    def latest_rejection(self) -> str:
        """The Supervisor's rejection_reason from the most recent rejection."""
        return self.records[-1].rejection_reason if self.records else ""

    def to_dict(self) -> dict:
        return {"records": [r.to_dict() for r in self.records]}

    @classmethod
    def from_dict(cls, data: dict) -> "RetryContext":
        return cls(
            records=[AttemptRecord.from_dict(r) for r in data.get("records", [])]
        )


# ---------------------------------------------------------------------------
# KSQ  (§4.1)
# ---------------------------------------------------------------------------


@dataclass
class KSQ:
    """A single Knowledge Sub-Question node in the dynamic KSQ graph."""

    id: str
    query_id: str
    question: str
    status: KSQStatus
    blocked_by: List[str]
    blocks: List[str]
    spawned_by: Optional[str]
    attempts: int = 0
    harness_level: Optional[HarnessLevel] = None
    summary: Optional[KSQSummary] = None
    retry_context: RetryContext = field(default_factory=RetryContext)
    created_at: str = ""   # ISO 8601, filled by ksq_create()
    updated_at: str = ""   # ISO 8601, filled on every write

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "query_id": self.query_id,
            "question": self.question,
            "status": self.status.value,
            "blocked_by": list(self.blocked_by),
            "blocks": list(self.blocks),
            "spawned_by": self.spawned_by,
            "attempts": self.attempts,
            "harness_level": self.harness_level.value if self.harness_level else None,
            "summary": self.summary.to_dict() if self.summary else None,
            "retry_context": self.retry_context.to_dict(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KSQ":
        raw_hl = data.get("harness_level")
        raw_summary = data.get("summary")
        raw_rc = data.get("retry_context")
        return cls(
            id=data["id"],
            query_id=data["query_id"],
            question=data["question"],
            status=KSQStatus(data["status"]),
            blocked_by=list(data.get("blocked_by", [])),
            blocks=list(data.get("blocks", [])),
            spawned_by=data.get("spawned_by"),
            attempts=int(data.get("attempts", 0)),
            harness_level=HarnessLevel(raw_hl) if raw_hl else None,
            summary=KSQSummary.from_dict(raw_summary) if raw_summary else None,
            retry_context=RetryContext.from_dict(raw_rc) if raw_rc else RetryContext(),
            created_at=data.get("created_at", ""),
            updated_at=data.get("updated_at", ""),
        )


# ---------------------------------------------------------------------------
# KSQDonePayload  (§5.1)
# ---------------------------------------------------------------------------


@dataclass
class KSQDonePayload:
    """Structured payload sent from Explorer to Supervisor via signal_done()."""

    ksq_id: str
    answer: str
    confidence: float
    evidence: List[SourceRef]           # ≤5
    reasoning_summary: str              # ≤300 tokens
    boundary_declarations: List[str]

    def to_dict(self) -> dict:
        return {
            "ksq_id": self.ksq_id,
            "answer": self.answer,
            "confidence": self.confidence,
            "evidence": [e.to_dict() for e in self.evidence],
            "reasoning_summary": self.reasoning_summary,
            "boundary_declarations": list(self.boundary_declarations),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "KSQDonePayload":
        return cls(
            ksq_id=data["ksq_id"],
            answer=data["answer"],
            confidence=float(data["confidence"]),
            evidence=[SourceRef.from_dict(e) for e in data.get("evidence", [])],
            reasoning_summary=data["reasoning_summary"],
            boundary_declarations=list(data.get("boundary_declarations", [])),
        )


# ---------------------------------------------------------------------------
# GraphOp  (§4.3)
# ---------------------------------------------------------------------------


@dataclass
class GraphOp:
    """Atomic graph mutation issued by Supervisor Path Harness (§4.3)."""

    op: GraphOpType
    ksq_id: str
    kwargs: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "op": self.op.value,
            "ksq_id": self.ksq_id,
            "kwargs": dict(self.kwargs),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GraphOp":
        return cls(
            op=GraphOpType(data["op"]),
            ksq_id=data["ksq_id"],
            kwargs=dict(data.get("kwargs", {})),
        )
