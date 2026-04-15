"""
recorder/trajectory.py — Trajectory dataclasses, export helpers, and DPO pair extraction.

Dataclasses
-----------
TrajectoryStep   — one action taken by an Explorer during KSQ execution (§9.4)
GoldTrajectory   — the full approved trajectory for a query (§9.1)
DPOPair          — a (rejected, chosen) preference pair with context

Functions
---------
build_gold_trajectory(query_id, query, ksqs) → GoldTrajectory
extract_dpo_pairs(query_id)                  → {"ksq_level": [...], "path_level": [...]}
save_gold_trajectory(query_id, trajectory)   → Path
load_gold_trajectory(query_id)               → Optional[GoldTrajectory]
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import FILE_ENCODING, trajectories_dir
from core.events import EventType
from core.types import KSQ, SourceRef, SourceType

logger = logging.getLogger(__name__)

# Lazy import to avoid circular dependency; recorder is imported at call time.
# (recorder.py imports from config/core only, so no actual circular risk,
#  but we import inside functions to keep the module-level namespace clean.)


# ---------------------------------------------------------------------------
# TrajectoryStep  (§9.4)
# ---------------------------------------------------------------------------


@dataclass
class TrajectoryStep:
    """One action taken by an Explorer agent during KSQ execution."""

    step_id: int
    ksq_id: str
    action_type: str          # "search" | "read" | "reason" | "signal_done" | "plan"
    action_content: Dict[str, Any]
    confidence_snapshot: Dict[str, float]   # {ksq_id: float}
    sources_used: List[SourceRef]
    timestamp: str

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "step_id": self.step_id,
            "ksq_id": self.ksq_id,
            "action_type": self.action_type,
            "action_content": dict(self.action_content),
            "confidence_snapshot": dict(self.confidence_snapshot),
            "sources_used": [s.to_dict() for s in self.sources_used],
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrajectoryStep":
        return cls(
            step_id=int(data["step_id"]),
            ksq_id=data["ksq_id"],
            action_type=data["action_type"],
            action_content=dict(data.get("action_content", {})),
            confidence_snapshot={k: float(v) for k, v in data.get("confidence_snapshot", {}).items()},
            sources_used=[SourceRef.from_dict(s) for s in data.get("sources_used", [])],
            timestamp=data["timestamp"],
        )


# ---------------------------------------------------------------------------
# GoldTrajectory  (§9.1)
# ---------------------------------------------------------------------------


@dataclass
class GoldTrajectory:
    """The full, approved research trajectory for a single query."""

    query: str
    query_id: str
    ksqs: List[KSQ]
    steps: List[TrajectoryStep]
    final_answer: str
    rubric_scores: Optional[dict] = None   # filled by M8 evaluator; Recorder leaves as None

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "query_id": self.query_id,
            "ksqs": [k.to_dict() for k in self.ksqs],
            "steps": [s.to_dict() for s in self.steps],
            "final_answer": self.final_answer,
            "rubric_scores": self.rubric_scores,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GoldTrajectory":
        return cls(
            query=data["query"],
            query_id=data["query_id"],
            ksqs=[KSQ.from_dict(k) for k in data.get("ksqs", [])],
            steps=[TrajectoryStep.from_dict(s) for s in data.get("steps", [])],
            final_answer=data["final_answer"],
            rubric_scores=data.get("rubric_scores"),
        )


# ---------------------------------------------------------------------------
# DPOPair
# ---------------------------------------------------------------------------


@dataclass
class DPOPair:
    """A preference pair for Direct Preference Optimisation training."""

    rejected: Dict[str, Any]
    chosen: Dict[str, Any]
    context: Dict[str, Any]

    # -- serialisation --

    def to_dict(self) -> dict:
        return {
            "rejected": dict(self.rejected),
            "chosen": dict(self.chosen),
            "context": dict(self.context),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DPOPair":
        return cls(
            rejected=dict(data.get("rejected", {})),
            chosen=dict(data.get("chosen", {})),
            context=dict(data.get("context", {})),
        )


# ---------------------------------------------------------------------------
# _action_type_for_event  (internal helper)
# ---------------------------------------------------------------------------

_EVENT_TO_ACTION: Dict[str, str] = {
    EventType.KSQ_CREATED.value: "plan",
    EventType.KSQ_STARTED.value: "plan",
    EventType.KSQ_DONE.value: "signal_done",
    EventType.KSQ_APPROVED.value: "signal_done",
    EventType.KSQ_SPAWNED.value: "plan",
    EventType.GRAPH_CORRECTED.value: "reason",
    EventType.PATH_HARNESS_TRIGGERED.value: "reason",
    EventType.TRAJECTORY_DONE.value: "signal_done",
    EventType.KSQ_ROLLED_BACK.value: "reason",
}


def _action_type_for_event(event_type_value: str) -> str:
    return _EVENT_TO_ACTION.get(event_type_value, "reason")


# ---------------------------------------------------------------------------
# build_gold_trajectory
# ---------------------------------------------------------------------------


def build_gold_trajectory(
    query_id: str,
    query: str,
    ksqs: List[KSQ],
) -> GoldTrajectory:
    """Reconstruct a GoldTrajectory from persisted events.

    Only events on the approved path are included; events whose ksq_id is in the
    set of rolled-back KSQs (and *not* subsequently approved) are excluded.
    The final_answer is taken from the last TRAJECTORY_DONE event's payload.
    """
    from recorder.recorder import read_events  # local import avoids circular at module level

    all_events = read_events(query_id)

    # --- Determine rolled-back ksq_ids that were never approved ---
    rolled_back_ids: set[str] = set()
    approved_ids: set[str] = set()

    for evt in all_events:
        if evt.event_type == EventType.KSQ_ROLLED_BACK and evt.ksq_id:
            rolled_back_ids.add(evt.ksq_id)
        elif evt.event_type == EventType.KSQ_APPROVED and evt.ksq_id:
            approved_ids.add(evt.ksq_id)

    # ksq_ids that were rolled back AND never approved are excluded from gold steps
    excluded_ids = rolled_back_ids - approved_ids

    # --- Build steps from approved-path events ---
    steps: List[TrajectoryStep] = []
    step_id = 0

    for evt in all_events:
        # Skip rolled-back branches
        if evt.ksq_id and evt.ksq_id in excluded_ids:
            continue
        # Skip the rollback events themselves (they represent the bad branch)
        if evt.event_type == EventType.KSQ_ROLLED_BACK:
            continue

        # Extract sources_used from payload if present
        sources_used: List[SourceRef] = []
        raw_sources = evt.payload.get("sources_used") or evt.payload.get("evidence", [])
        for raw_s in raw_sources:
            try:
                sources_used.append(SourceRef.from_dict(raw_s))
            except Exception:
                pass  # tolerate missing/malformed source entries

        # Extract confidence snapshot
        confidence_snapshot: Dict[str, float] = {}
        raw_conf = evt.payload.get("confidence_snapshot") or {}
        if isinstance(raw_conf, dict):
            confidence_snapshot = {k: float(v) for k, v in raw_conf.items()}
        elif evt.ksq_id and isinstance(evt.payload.get("confidence"), (int, float)):
            confidence_snapshot = {evt.ksq_id: float(evt.payload["confidence"])}

        step = TrajectoryStep(
            step_id=step_id,
            ksq_id=evt.ksq_id or "",
            action_type=_action_type_for_event(evt.event_type.value),
            action_content=dict(evt.payload),
            confidence_snapshot=confidence_snapshot,
            sources_used=sources_used,
            timestamp=evt.timestamp,
        )
        steps.append(step)
        step_id += 1

    # --- Extract final_answer from TRAJECTORY_DONE ---
    final_answer = ""
    for evt in reversed(all_events):
        if evt.event_type == EventType.TRAJECTORY_DONE:
            final_answer = evt.payload.get("final_answer", "")
            break

    return GoldTrajectory(
        query=query,
        query_id=query_id,
        ksqs=list(ksqs),
        steps=steps,
        final_answer=final_answer,
        rubric_scores=None,
    )


# ---------------------------------------------------------------------------
# extract_dpo_pairs
# ---------------------------------------------------------------------------


def extract_dpo_pairs(query_id: str) -> Dict[str, List[DPOPair]]:
    """Extract KSQ-level and path-level DPO preference pairs from event log.

    Returns
    -------
    {
        "ksq_level":  List[DPOPair],  # one pair per rolled-back ksq_id
        "path_level": List[DPOPair],  # one pair per GRAPH_CORRECTED event
    }
    """
    from recorder.recorder import read_events  # local import

    all_events = read_events(query_id)

    # -----------------------------------------------------------------------
    # KSQ-level pairs
    # Single pass: snapshot the last KSQ_DONE payload at the moment each
    # KSQ_ROLLED_BACK event fires, then pair it against the final KSQ_APPROVED.
    # -----------------------------------------------------------------------

    # current last KSQ_DONE payload per ksq_id (updated as we scan forward)
    latest_done: Dict[str, dict] = {}
    # per-rollback records: list of (rejected_payload, rollback_context) per ksq_id
    rollback_records: Dict[str, List[tuple]] = {}
    # Map ksq_id → KSQ_APPROVED payload (last one wins)
    approved_payloads: Dict[str, dict] = {}

    for evt in all_events:
        if not evt.ksq_id:
            continue
        if evt.event_type == EventType.KSQ_DONE:
            latest_done[evt.ksq_id] = dict(evt.payload)
        elif evt.event_type == EventType.KSQ_ROLLED_BACK:
            # Snapshot the KSQ_DONE payload that existed at this exact rollback moment
            rejected_snapshot = dict(latest_done.get(evt.ksq_id, {}))
            rollback_records.setdefault(evt.ksq_id, []).append(
                (rejected_snapshot, dict(evt.payload))
            )
        elif evt.event_type == EventType.KSQ_APPROVED:
            approved_payloads[evt.ksq_id] = dict(evt.payload)

    ksq_level_pairs: List[DPOPair] = []

    for ksq_id, records in rollback_records.items():
        if ksq_id not in approved_payloads:
            # No final approval found; skip (partial trajectory)
            continue

        chosen = approved_payloads[ksq_id]

        # Build one DPOPair per rollback occurrence for this ksq_id
        for rejected_payload, rollback_context in records:
            pair = DPOPair(
                rejected=rejected_payload,
                chosen=chosen,
                context=rollback_context,  # harness content injected at rollback time
            )
            ksq_level_pairs.append(pair)

    # -----------------------------------------------------------------------
    # Path-level pairs
    # For each GRAPH_CORRECTED event, extract before/after graph_ops and the
    # graph snapshot as context.
    # -----------------------------------------------------------------------

    path_level_pairs: List[DPOPair] = []

    for evt in all_events:
        if evt.event_type != EventType.GRAPH_CORRECTED:
            continue

        payload = evt.payload
        rejected_ops = payload.get("before", {})
        chosen_ops = payload.get("after", {})
        graph_snapshot = payload.get("graph_snapshot") or payload.get("context") or {}

        pair = DPOPair(
            rejected=rejected_ops if isinstance(rejected_ops, dict) else {"graph_ops": rejected_ops},
            chosen=chosen_ops if isinstance(chosen_ops, dict) else {"graph_ops": chosen_ops},
            context=graph_snapshot if isinstance(graph_snapshot, dict) else {"snapshot": graph_snapshot},
        )
        path_level_pairs.append(pair)

    return {
        "ksq_level": ksq_level_pairs,
        "path_level": path_level_pairs,
    }


# ---------------------------------------------------------------------------
# save_gold_trajectory / load_gold_trajectory
# ---------------------------------------------------------------------------


def save_gold_trajectory(query_id: str, trajectory: GoldTrajectory) -> Path:
    """Serialise *trajectory* to JSON and write to the trajectories directory.

    Returns the Path of the written file.
    """
    out_dir = trajectories_dir(query_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "gold.json"

    data = trajectory.to_dict()
    out_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding=FILE_ENCODING,
    )
    logger.debug("save_gold_trajectory: wrote %s", out_path)
    return out_path


def load_gold_trajectory(query_id: str) -> Optional[GoldTrajectory]:
    """Load and deserialise a GoldTrajectory from gold.json.

    Returns None if the file does not exist or cannot be parsed.
    """
    gold_path = trajectories_dir(query_id) / "gold.json"
    if not gold_path.exists():
        logger.debug("load_gold_trajectory: file not found at %s", gold_path)
        return None

    try:
        data = json.loads(gold_path.read_text(encoding=FILE_ENCODING))
        return GoldTrajectory.from_dict(data)
    except Exception as exc:
        logger.warning("load_gold_trajectory: failed to load %s — %s", gold_path, exc)
        return None
