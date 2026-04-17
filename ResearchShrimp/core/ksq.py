"""
core/ksq.py — Pure-disk CRUD for the KSQ graph.

All functions are stateless: they read from / write to the filesystem defined
by config.ksq_dir(query_id).  No events are written here; call the Recorder
separately to append events.jsonl.

Naming convention for KSQ IDs: ksq_{N:03d} (auto-incremented per query).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from config import FILE_ENCODING, ksq_dir
from core.types import KSQ, KSQStatus


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ksq_path(query_id: str, ksq_id: str) -> Path:
    return ksq_dir(query_id) / f"{ksq_id}.json"


def _write_ksq(ksq: KSQ) -> None:
    path = _ksq_path(ksq.query_id, ksq.id)
    path.write_text(json.dumps(ksq.to_dict(), ensure_ascii=False, indent=2), encoding=FILE_ENCODING)


def _next_id(query_id: str) -> str:
    """Return the next available ksq_NNN id by scanning existing files."""
    d = ksq_dir(query_id)
    existing: list[int] = []
    for p in d.glob("ksq_*.json"):
        m = re.match(r"ksq_(\d+)\.json", p.name)
        if m:
            existing.append(int(m.group(1)))
    n = max(existing) + 1 if existing else 1
    return f"ksq_{n:03d}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def init_query_dir(query_id: str) -> Path:
    """Create .research/ksqs/{query_id}/ and return the Path.

    Idempotent: safe to call multiple times.
    """
    d = ksq_dir(query_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def ksq_create(
    query_id: str,
    question: str,
    blocked_by: Optional[List[str]] = None,
    spawned_by: Optional[str] = None,
) -> KSQ:
    """Create a new KSQ, persist it, and return the KSQ object.

    The directory is created automatically if it does not yet exist.
    """
    init_query_dir(query_id)
    now = _utcnow()
    ksq = KSQ(
        id=_next_id(query_id),
        query_id=query_id,
        question=question,
        status=KSQStatus.pending,
        blocked_by=list(blocked_by) if blocked_by else [],
        blocks=[],
        spawned_by=spawned_by,
        attempts=0,
        created_at=now,
        updated_at=now,
    )
    _write_ksq(ksq)

    # Register this KSQ in the blocks list of its dependencies.
    for dep_id in ksq.blocked_by:
        try:
            dep = ksq_read(query_id, dep_id)
            if ksq.id not in dep.blocks:
                dep_updated = ksq_update(query_id, dep_id, blocks=dep.blocks + [ksq.id])
                _ = dep_updated  # suppress unused warning
        except FileNotFoundError:
            pass  # dependency not found; caller responsible for consistency

    return ksq


def ksq_read(query_id: str, ksq_id: str) -> KSQ:
    """Load and return a KSQ from disk.

    Raises FileNotFoundError if the KSQ does not exist.
    """
    path = _ksq_path(query_id, ksq_id)
    data = json.loads(path.read_text(encoding=FILE_ENCODING))
    return KSQ.from_dict(data)


def ksq_update(query_id: str, ksq_id: str, **fields) -> KSQ:
    """Update arbitrary fields on a KSQ and persist it.

    updated_at is always refreshed.  Pass field names as keyword arguments,
    e.g. ksq_update(qid, kid, status=KSQStatus.in_progress, attempts=1).
    """
    ksq = ksq_read(query_id, ksq_id)
    allowed = {
        "question", "status", "blocked_by", "blocks",
        "spawned_by", "attempts", "harness_level", "summary",
        "retry_context",
    }
    for key, val in fields.items():
        if key not in allowed:
            raise ValueError(f"ksq_update: unknown field '{key}'")
        setattr(ksq, key, val)
    ksq.updated_at = _utcnow()
    _write_ksq(ksq)
    return ksq


def ksq_delete(query_id: str, ksq_id: str) -> KSQ:
    """Soft-delete a KSQ by marking its status as 'deleted'.

    The JSON file is kept on disk for DPO / audit provenance.
    """
    return ksq_update(query_id, ksq_id, status=KSQStatus.deleted)


def ksq_relink(
    query_id: str,
    ksq_id: str,
    blocked_by: List[str],
    blocks: List[str],
) -> KSQ:
    """Replace the dependency lists of a KSQ (used by Path Harness graph_ops)."""
    return ksq_update(query_id, ksq_id, blocked_by=list(blocked_by), blocks=list(blocks))


def ksq_list(query_id: str) -> str:
    """Return a compact human-readable summary of all KSQs for *query_id*.

    Format (given to Planning Agent as context):

        [x] ksq_001: <question>  (confidence: 0.9)
        [>] ksq_002: <question>  (blocked_by: [])
        [~] ksq_003: <question>  (blocked_by: [ksq_002])  [partial]
        [ ] ksq_004: <question>  (blocked_by: [ksq_001, ksq_003])
        [d] ksq_005: (deleted)

    Status symbols:
        [x]  completed
        [>]  in_progress
        [~]  partial
        [ ]  pending
        [d]  deleted
    """
    d = ksq_dir(query_id)
    if not d.exists():
        return f"(no KSQs found for query '{query_id}')"

    paths = sorted(d.glob("ksq_*.json"), key=lambda p: p.stem)
    if not paths:
        return f"(no KSQs found for query '{query_id}')"

    lines: list[str] = []
    for p in paths:
        data = json.loads(p.read_text(encoding=FILE_ENCODING))
        ksq = KSQ.from_dict(data)

        status_sym = {
            KSQStatus.completed: "x",
            KSQStatus.in_progress: ">",
            KSQStatus.partial: "~",
            KSQStatus.pending: " ",
            KSQStatus.deleted: "d",
        }.get(ksq.status, "?")

        if ksq.status == KSQStatus.deleted:
            lines.append(f"[{status_sym}] {ksq.id}: (deleted)")
            continue

        # Build detail suffix
        if ksq.status == KSQStatus.completed and ksq.summary:
            detail = f"(confidence: {ksq.summary.confidence})"
        else:
            deps = ", ".join(ksq.blocked_by) if ksq.blocked_by else ""
            detail = f"(blocked_by: [{deps}])"

        partial_tag = "  [partial]" if ksq.status == KSQStatus.partial else ""
        lines.append(f"[{status_sym}] {ksq.id}: {ksq.question}  {detail}{partial_tag}")

    return "\n".join(lines)


def _clear_dependency(query_id: str, completed_ksq_id: str) -> None:
    """Remove *completed_ksq_id* from the blocked_by list of all downstream KSQs.

    Called automatically after a KSQ transitions to completed or partial so that
    downstream nodes can become executable.
    """
    d = ksq_dir(query_id)
    if not d.exists():
        return
    for p in sorted(d.glob("ksq_*.json")):
        data = json.loads(p.read_text(encoding=FILE_ENCODING))
        ksq = KSQ.from_dict(data)
        if completed_ksq_id in ksq.blocked_by:
            new_blocked = [b for b in ksq.blocked_by if b != completed_ksq_id]
            ksq_update(query_id, ksq.id, blocked_by=new_blocked)
