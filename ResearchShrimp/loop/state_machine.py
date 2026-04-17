"""
loop/state_machine.py — Pure KSQ state-transition helpers for the M-Loop.

All functions are stateless pure transformations over List[KSQ].
No LLM calls, no disk writes.

Design decisions (confirmed):
  - KSQ scheduling: topological sort → executable set → Planning Agent picks
    the priority KSQ (planning_suggestion); fall back to first sorted by id.
  - Snapshot / rollback: deep-copy to plain dicts; restore creates new KSQ
    objects without side effects.
"""

from __future__ import annotations

import copy
from typing import List, Optional

from core.types import KSQ, KSQStatus


# ---------------------------------------------------------------------------
# Predicates
# ---------------------------------------------------------------------------


def _is_terminal(status: KSQStatus) -> bool:
    """A KSQ is 'done enough' to unblock downstream nodes."""
    return status in (KSQStatus.completed, KSQStatus.partial)


def _is_active(ksq: KSQ) -> bool:
    """A KSQ is active (participates in scheduling) if it is not deleted."""
    return ksq.status != KSQStatus.deleted


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def get_executable_ksqs(ksqs: List[KSQ]) -> List[KSQ]:
    """Return all KSQs that are ready to be executed right now.

    A KSQ is executable when:
      - status == pending   (not yet started, not done, not deleted)
      - every id in blocked_by refers to a KSQ whose status is
        completed or partial (or no longer exists in the active set)

    Parameters
    ----------
    ksqs:
        Full list of KSQ objects for a query (may include deleted nodes).

    Returns
    -------
    List[KSQ] sorted by id (ascending).
    """
    # Build a lookup of terminal (completed/partial) KSQ ids.
    terminal_ids: set[str] = {
        k.id for k in ksqs if _is_terminal(k.status)
    }

    executable: List[KSQ] = []
    for ksq in ksqs:
        if ksq.status != KSQStatus.pending:
            continue
        # All blocking dependencies must be terminal (or absent).
        if all(dep in terminal_ids for dep in ksq.blocked_by):
            executable.append(ksq)

    return sorted(executable, key=lambda k: k.id)


def get_next_ksq(
    ksqs: List[KSQ],
    planning_suggestion: Optional[str] = None,
) -> Optional[KSQ]:
    """Select the next KSQ to execute from the executable set.

    Priority:
      1. If *planning_suggestion* (a ksq_id) is in the executable set,
         return it.
      2. Otherwise return the first element of the executable set
         (sorted ascending by id).
      3. If the executable set is empty, return None (deadlock / all done).

    Parameters
    ----------
    ksqs:
        Full list of KSQ objects for a query.
    planning_suggestion:
        Optional ksq_id recommended by the Planning Agent.

    Returns
    -------
    KSQ or None.
    """
    candidates = get_executable_ksqs(ksqs)
    if not candidates:
        return None

    if planning_suggestion:
        for ksq in candidates:
            if ksq.id == planning_suggestion:
                return ksq

    return candidates[0]


def is_all_done(ksqs: List[KSQ]) -> bool:
    """Return True when every non-deleted KSQ is completed or partial.

    An empty active set (all deleted) is also considered done so that the
    main loop does not spin indefinitely on a degenerate graph.

    Parameters
    ----------
    ksqs:
        Full list of KSQ objects for a query.

    Returns
    -------
    bool
    """
    active = [k for k in ksqs if _is_active(k)]
    if not active:
        return True
    return all(_is_terminal(k.status) for k in active)


def snapshot_graph(ksqs: List[KSQ]) -> List[dict]:
    """Serialise the KSQ list to a plain-dict snapshot for rollback.

    Uses ``KSQ.to_dict()`` so the snapshot is JSON-serialisable and does not
    hold references to the original objects.

    Parameters
    ----------
    ksqs:
        Full list of KSQ objects for a query.

    Returns
    -------
    List[dict] — deep copy of the current graph state.
    """
    return [copy.deepcopy(k.to_dict()) for k in ksqs]


def restore_from_snapshot(snapshot: List[dict]) -> List[KSQ]:
    """Deserialise a snapshot back into a list of KSQ objects.

    Parameters
    ----------
    snapshot:
        Previously captured via :func:`snapshot_graph`.

    Returns
    -------
    List[KSQ] — new KSQ objects reconstructed from the snapshot dicts.
    """
    return [KSQ.from_dict(copy.deepcopy(d)) for d in snapshot]
