"""
core/events.py — Event sourcing types for ResearchShrimp.

§9.3 of plan.md defines the 8 canonical event types; PATH_HARNESS_TRIGGERED is
added as a supplement to distinguish the trigger moment from GRAPH_CORRECTED
(which records the completed correction diff).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional


# ---------------------------------------------------------------------------
# EventType  (§9.3 + supplement)
# ---------------------------------------------------------------------------


class EventType(str, Enum):
    """All event types that the Recorder appends to the JSONL event log."""

    KSQ_CREATED = "KSQ_CREATED"
    """Initial decomposition or dynamic spawn of a new KSQ node."""

    KSQ_STARTED = "KSQ_STARTED"
    """Explorer begins executing a KSQ (Search / Read cycle starts)."""

    KSQ_DONE = "KSQ_DONE"
    """Explorer calls signal_done(); triggers Supervisor KSQ-level review."""

    KSQ_APPROVED = "KSQ_APPROVED"
    """Supervisor accepts the KSQDonePayload; downstream KSQs are unblocked."""

    KSQ_ROLLED_BACK = "KSQ_ROLLED_BACK"
    """KSQ failed Supervisor review; checkpoint rollback + Harness injected."""

    KSQ_SPAWNED = "KSQ_SPAWNED"
    """A new child KSQ was dynamically created during Search/Read execution."""

    GRAPH_CORRECTED = "GRAPH_CORRECTED"
    """Path Harness completed; graph_ops applied and diff recorded."""

    TRAJECTORY_DONE = "TRAJECTORY_DONE"
    """All KSQs passed; gold-standard trajectory is finalised."""

    PATH_HARNESS_TRIGGERED = "PATH_HARNESS_TRIGGERED"
    """Supervisor detected a path-level anomaly and injected a Path Harness.
    Recorded *before* GRAPH_CORRECTED to preserve the trigger reason."""

    SYNTHESIS_DONE = "SYNTHESIS_DONE"
    """Synthesis Agent finished generating the research report (report.md)."""


# ---------------------------------------------------------------------------
# Event dataclass
# ---------------------------------------------------------------------------


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Event:
    """A single immutable event appended to the JSONL event log by the Recorder."""

    event_type: EventType
    query_id: str
    payload: Dict[str, Any]
    ksq_id: Optional[str] = None
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=_utcnow_iso)

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "query_id": self.query_id,
            "ksq_id": self.ksq_id,
            "payload": dict(self.payload),
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        return cls(
            event_id=data["event_id"],
            event_type=EventType(data["event_type"]),
            query_id=data["query_id"],
            ksq_id=data.get("ksq_id"),
            payload=dict(data.get("payload", {})),
            timestamp=data["timestamp"],
        )
