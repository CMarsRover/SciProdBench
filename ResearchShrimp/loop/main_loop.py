"""
loop/main_loop.py — Async M-Loop: drives the KSQ graph state machine.

Entry point: run_query(query_id, query, seed_paper_ids) -> dict

Design decisions (confirmed by user):
  - KSQ scheduling: topological sort (state_machine) + Planning Agent picks
    priority KSQ (plan B).
  - Search Agent self-drives deep reads internally; Read Agent only invoked
    when Planning Agent explicitly recommends it (plan B).
  - KSQ rollback: restore snapshot to discard dynamically-added sub-KSQs
    created during the failed attempt (plan B).

Follows §3.4 of plan.md.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import List, Optional

from config import KSQ_CONFIG, trajectories_dir, ksq_dir, FILE_ENCODING
from core.types import KSQ, KSQStatus, KSQDonePayload, SourceRef, SourceType, AttemptRecord
from core.events import Event, EventType
from core.ksq import (
    init_query_dir,
    ksq_list as ksq_list_compact,
    ksq_update,
    ksq_delete,
    ksq_create,
    ksq_read,
    _clear_dependency,
)
from library import get_context_papers, save_paper, PaperLevel
from eu_loader import store_eu_graph
from recorder.recorder import init_db, write_event
from recorder.trajectory import build_gold_trajectory, save_gold_trajectory
from agents import planning, search, read as read_agent, synthesis as synthesis_agent
from agents.supervisor import evaluate_ksq, monitor_path
from loop.state_machine import (
    get_executable_ksqs,
    get_next_ksq,
    is_all_done,
    snapshot_graph,
    restore_from_snapshot,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_ITERATIONS: int = 50


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _load_all_ksqs(query_id: str) -> List[KSQ]:
    """Load all KSQ JSON files for *query_id* from disk into KSQ objects."""
    d = ksq_dir(query_id)
    if not d.exists():
        return []
    ksqs: List[KSQ] = []
    for p in sorted(d.glob("ksq_*.json"), key=lambda x: x.stem):
        try:
            data = json.loads(p.read_text(encoding=FILE_ENCODING))
            ksqs.append(KSQ.from_dict(data))
        except Exception as exc:
            logger.warning("_load_all_ksqs: failed to parse %s — %s", p, exc)
    return ksqs


def _build_ksqdone_payload(signal_done_raw: dict) -> KSQDonePayload:
    """Convert the raw signal_done dict from Search Agent to a KSQDonePayload."""
    evidence: List[SourceRef] = []
    for raw in signal_done_raw.get("evidence", []):
        evidence.append(
            SourceRef(
                paper_id=raw.get("paper_id", ""),
                title=raw.get("title", ""),
                source_type=SourceType(raw.get("source_type", SourceType.web.value)),
                url=raw.get("url"),
            )
        )
    return KSQDonePayload(
        ksq_id=signal_done_raw["ksq_id"],
        answer=signal_done_raw.get("answer", ""),
        confidence=float(signal_done_raw.get("confidence", 0.0)),
        evidence=evidence,
        reasoning_summary=signal_done_raw.get("reasoning_summary", ""),
        boundary_declarations=list(signal_done_raw.get("boundary_declarations", [])),
    )


def _ksqs_as_dicts(ksqs: List[KSQ]) -> List[dict]:
    """Convert KSQ objects to plain dicts for Supervisor / path monitor."""
    return [k.to_dict() for k in ksqs]


async def _apply_graph_ops(query_id: str, graph_ops: List[dict]) -> None:
    """Execute graph_ops produced by Supervisor Path Harness.

    Supported operations (§4.3):
      - DELETE  → ksq_delete()
      - MODIFY  → ksq_update(question=...)
      - RELINK  → ksq_relink() via ksq_update(blocked_by=...)

    Writes a GRAPH_CORRECTED event after all ops are applied.
    """
    applied: List[dict] = []
    for op in graph_ops:
        op_type = str(op.get("op", "")).upper()
        ksq_id = op.get("ksq_id", "")
        if not ksq_id:
            logger.warning("_apply_graph_ops: op missing ksq_id, skipping: %s", op)
            continue
        try:
            if op_type == "DELETE":
                ksq_delete(query_id, ksq_id)
                applied.append({"op": "DELETE", "ksq_id": ksq_id})

            elif op_type == "MODIFY":
                new_question = op.get("question")
                if new_question:
                    ksq_update(query_id, ksq_id, question=new_question)
                    applied.append({"op": "MODIFY", "ksq_id": ksq_id, "question": new_question})
                else:
                    logger.warning("_apply_graph_ops: MODIFY op missing 'question' for %s", ksq_id)

            elif op_type == "RELINK":
                new_blocked_by = op.get("blocked_by", [])
                ksq_update(query_id, ksq_id, blocked_by=list(new_blocked_by))
                applied.append({"op": "RELINK", "ksq_id": ksq_id, "blocked_by": new_blocked_by})

            else:
                logger.warning("_apply_graph_ops: unknown op type '%s', skipping", op_type)

        except FileNotFoundError:
            logger.warning("_apply_graph_ops: ksq_id=%s not found, skipping op %s", ksq_id, op_type)
        except Exception as exc:
            logger.error("_apply_graph_ops: error applying op %s on %s — %s", op_type, ksq_id, exc)

    if applied:
        write_event(Event(
            event_type=EventType.GRAPH_CORRECTED,
            query_id=query_id,
            payload={"graph_ops": applied},
        ))


async def _rollback_ksq(query_id: str, ksq_id: str, snapshot: List[dict]) -> None:
    """KSQ-level rollback.

    1. Load current KSQs from disk.
    2. Find KSQs present now but absent from the snapshot (dynamically added
       during the failed attempt).
    3. Soft-delete those new KSQs.
    4. Reset the target KSQ back to pending status.

    The caller is responsible for incrementing attempts / harness_level
    before calling this function (evaluate_ksq already does so via the
    returned metadata; ksq_update is called in run_query).
    """
    snapshot_ids = {d["id"] for d in snapshot}
    current_ksqs = _load_all_ksqs(query_id)

    # Delete KSQs that did not exist before this attempt started.
    for ksq in current_ksqs:
        if ksq.id not in snapshot_ids and ksq.status != KSQStatus.deleted:
            logger.info("_rollback_ksq: deleting dynamically-added KSQ %s", ksq.id)
            ksq_delete(query_id, ksq.id)

    # Reset the target KSQ to pending so it will be re-scheduled.
    try:
        ksq_update(query_id, ksq_id, status=KSQStatus.pending)
    except FileNotFoundError:
        logger.error("_rollback_ksq: target KSQ %s not found on disk", ksq_id)


def _build_final_answer(ksqs: List[KSQ]) -> str:
    """Synthesise a simple final answer by concatenating approved KSQ summaries."""
    parts: List[str] = []
    for ksq in sorted(ksqs, key=lambda k: k.id):
        if ksq.status in (KSQStatus.completed, KSQStatus.partial) and ksq.summary:
            parts.append(f"[{ksq.id}] {ksq.question}\n→ {ksq.summary.answer}")
    if not parts:
        return "(No KSQ summaries available.)"
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


async def run_query(
    query_id: str,
    query: str,
    seed_paper_ids: List[str],
) -> dict:
    """Run the full M-Loop research pipeline for a single query.

    Parameters
    ----------
    query_id:
        Unique identifier for this research session (used for all file paths).
    query:
        The root research question.
    seed_paper_ids:
        List of paper_ids to load into memory as L0 seed papers before starting.

    Returns
    -------
    dict:
        {
            "success": bool,
            "gold_trajectory_path": Optional[str],
            "final_answer": str,
            "error": Optional[str],
        }
    """
    # ------------------------------------------------------------------
    # Step 1: Initialise filesystem and DB
    # ------------------------------------------------------------------
    try:
        init_query_dir(query_id)
        init_db(query_id)
        logger.info("run_query [%s]: initialised directories and DB.", query_id)
    except Exception as exc:
        logger.error("run_query [%s]: init failed — %s", query_id, exc)
        return {
            "success": False,
            "gold_trajectory_path": None,
            "final_answer": "",
            "error": f"Initialisation failed: {exc}",
        }

    # ------------------------------------------------------------------
    # Step 2: Load seed papers — EU graph (L2) + cited papers (L0)
    # ------------------------------------------------------------------
    eu_contexts: List[str] = []
    for pid in seed_paper_ids:
        try:
            ctx = store_eu_graph(pid)
            if ctx:
                eu_contexts.append(ctx)
                logger.info("run_query [%s]: loaded EU graph for '%s'.", query_id, pid)
            else:
                # output_new entry not found — fall back to placeholder
                logger.warning(
                    "run_query [%s]: no EU graph found for '%s', storing placeholder.", query_id, pid
                )
                save_paper(
                    paper_id=pid,
                    title=pid,
                    content=f"Seed paper (no EU graph available): {pid}",
                    source_type="seed",
                    level=PaperLevel.L0,
                )
        except Exception as exc:
            logger.warning(
                "run_query [%s]: EU graph load failed for '%s' — %s", query_id, pid, exc
            )

    # Combine EU contexts for Planning Agent INIT call
    eu_context_combined = "\n\n".join(eu_contexts) if eu_contexts else ""

    # ------------------------------------------------------------------
    # Step 3: Planning Agent — initial KSQ decomposition
    # ------------------------------------------------------------------
    logger.info("run_query [%s]: initial KSQ decomposition.", query_id)
    init_payload: dict = {"query": query}
    if eu_context_combined:
        init_payload["eu_context"] = eu_context_combined
    try:
        plan_result = await planning.run(
            query_id=query_id,
            trigger="INIT",
            trigger_payload=init_payload,
        )
    except Exception as exc:
        logger.error("run_query [%s]: initial planning failed — %s", query_id, exc)
        return {
            "success": False,
            "gold_trajectory_path": None,
            "final_answer": "",
            "error": f"Initial planning failed: {exc}",
        }

    if not plan_result.get("success"):
        logger.error("run_query [%s]: initial planning returned failure: %s",
                     query_id, plan_result.get("reasoning"))

    # Emit KSQ_CREATED events for every KSQ produced by initial decomposition.
    initial_ksqs = _load_all_ksqs(query_id)
    for ksq in initial_ksqs:
        write_event(Event(
            event_type=EventType.KSQ_CREATED,
            query_id=query_id,
            ksq_id=ksq.id,
            payload={"question": ksq.question, "blocked_by": ksq.blocked_by},
        ))

    initial_ksq_count = len([k for k in initial_ksqs if k.status != KSQStatus.deleted])
    logger.info("run_query [%s]: initial decomposition produced %d KSQs.",
                query_id, initial_ksq_count)

    # ------------------------------------------------------------------
    # Step 4: Supervisor — path-level validation of initial KSQ coverage
    # ------------------------------------------------------------------
    try:
        path_result = await monitor_path(
            query_id=query_id,
            graph_diff={
                "initial_ksq_count": initial_ksq_count,
                "original_query": query,
            },
            ksq_list_snapshot=_ksqs_as_dicts(initial_ksqs),
        )

        if not path_result.get("approved") and path_result.get("graph_ops"):
            logger.info("run_query [%s]: initial path harness triggered.", query_id)
            write_event(Event(
                event_type=EventType.PATH_HARNESS_TRIGGERED,
                query_id=query_id,
                payload={"trigger_reason": path_result.get("trigger_reason", "")},
            ))
            await _apply_graph_ops(query_id, path_result["graph_ops"])
            # Reload to reflect any mutations.
            initial_ksqs = _load_all_ksqs(query_id)
            initial_ksq_count = len([k for k in initial_ksqs if k.status != KSQStatus.deleted])

    except Exception as exc:
        logger.warning("run_query [%s]: initial path monitor failed (non-fatal) — %s",
                       query_id, exc)

    # ------------------------------------------------------------------
    # Step 5: KSQ refinement loop
    # ------------------------------------------------------------------
    iterations = 0
    planning_suggestion: Optional[str] = plan_result.get("next_ksq_id")

    while iterations < MAX_ITERATIONS:
        iterations += 1

        # ---- a. Topological scheduling -----------------------------------
        ksqs = _load_all_ksqs(query_id)

        # Guard: reset any stale in_progress KSQs to pending.
        # This can happen when the Planning Agent incorrectly sets a KSQ to
        # in_progress, or when a previous run crashed mid-execution.
        # At the top of each iteration no KSQ should legitimately be in_progress.
        for _ksq in ksqs:
            if _ksq.status == KSQStatus.in_progress:
                logger.warning(
                    "run_query [%s]: stale in_progress KSQ %s — resetting to pending.",
                    query_id, _ksq.id,
                )
                ksq_update(query_id, _ksq.id, status=KSQStatus.pending)
        # Reload to reflect any resets.
        ksqs = _load_all_ksqs(query_id)

        if is_all_done(ksqs):
            logger.info("run_query [%s]: all KSQs done after %d iterations.",
                        query_id, iterations - 1)
            break

        next_ksq = get_next_ksq(ksqs, planning_suggestion)
        planning_suggestion = None  # consume suggestion; will refresh after each approval

        if next_ksq is None:
            logger.warning(
                "run_query [%s]: deadlock — no executable KSQ found (iteration %d).",
                query_id, iterations,
            )
            break

        logger.info("run_query [%s]: iteration %d — executing KSQ %s.",
                    query_id, iterations, next_ksq.id)

        # ---- b. Save rollback snapshot ------------------------------------
        snapshot = snapshot_graph(ksqs)

        # ---- c. Mark KSQ as in_progress ----------------------------------
        try:
            ksq_update(query_id, next_ksq.id, status=KSQStatus.in_progress)
        except Exception as exc:
            logger.error("run_query [%s]: failed to mark %s in_progress — %s",
                         query_id, next_ksq.id, exc)
            continue

        write_event(Event(
            event_type=EventType.KSQ_STARTED,
            query_id=query_id,
            ksq_id=next_ksq.id,
            payload={"question": next_ksq.question, "attempts": next_ksq.attempts},
        ))

        # ---- d. Search Agent execution -----------------------------------
        signal_done_raw: Optional[dict] = None
        try:
            context_papers = get_context_papers(next_ksq.question)
            search_result = await search.run(
                ksq=next_ksq,
                context_papers=context_papers,
            )
            signal_done_raw = search_result.get("signal_done")

            if not signal_done_raw and search_result.get("success"):
                # Search produced results but no signal_done → ask Planning Agent
                # to update graph with SEARCH_DISCOVERY.
                try:
                    discovery_result = await planning.run(
                        query_id=query_id,
                        trigger="SEARCH_DISCOVERY",
                        trigger_payload={
                            "ksq_id": next_ksq.id,
                            "searched_papers": search_result.get("searched_papers", []),
                            "reasoning": search_result.get("reasoning", ""),
                        },
                    )
                    # Emit KSQ_SPAWNED for any newly created KSQs.
                    new_ksqs_after = _load_all_ksqs(query_id)
                    snapshot_ids = {d["id"] for d in snapshot}
                    for new_ksq in new_ksqs_after:
                        if new_ksq.id not in snapshot_ids:
                            write_event(Event(
                                event_type=EventType.KSQ_SPAWNED,
                                query_id=query_id,
                                ksq_id=new_ksq.id,
                                payload={
                                    "spawned_by": next_ksq.id,
                                    "question": new_ksq.question,
                                },
                            ))
                    # Check path health after dynamic additions.
                    current_ksqs = _load_all_ksqs(query_id)
                    current_count = len([k for k in current_ksqs if k.status != KSQStatus.deleted])
                    path_check = await monitor_path(
                        query_id=query_id,
                        graph_diff={
                            "initial_ksq_count": initial_ksq_count,
                            "original_query": query,
                        },
                        ksq_list_snapshot=_ksqs_as_dicts(current_ksqs),
                    )
                    if not path_check.get("approved") and path_check.get("graph_ops"):
                        write_event(Event(
                            event_type=EventType.PATH_HARNESS_TRIGGERED,
                            query_id=query_id,
                            payload={"trigger_reason": path_check.get("trigger_reason", "")},
                        ))
                        await _apply_graph_ops(query_id, path_check["graph_ops"])

                    # Block current KSQ on surviving spawned sub-questions so it
                    # waits for them to complete before retrying (prevents the KSQ
                    # from being re-scheduled immediately on the next iteration and
                    # spawning yet more duplicates).
                    surviving_spawned = [
                        k.id for k in _load_all_ksqs(query_id)
                        if k.id not in snapshot_ids and k.status != KSQStatus.deleted
                    ]
                    if surviving_spawned:
                        current = ksq_read(query_id, next_ksq.id)
                        new_blocked = list(current.blocked_by)
                        for nid in surviving_spawned:
                            if nid not in new_blocked:
                                new_blocked.append(nid)
                        ksq_update(query_id, next_ksq.id,
                                   blocked_by=new_blocked, status=KSQStatus.pending)
                        # Update reverse edges on spawned KSQs.
                        for nid in surviving_spawned:
                            sp = ksq_read(query_id, nid)
                            if next_ksq.id not in sp.blocks:
                                ksq_update(query_id, nid, blocks=sp.blocks + [next_ksq.id])
                        # Emit GRAPH_CORRECTED so the UI updates the dependency graph.
                        write_event(Event(
                            event_type=EventType.GRAPH_CORRECTED,
                            query_id=query_id,
                            payload={
                                "graph_ops": [
                                    {"op": "RELINK", "ksq_id": next_ksq.id,
                                     "blocked_by": new_blocked}
                                ]
                            },
                        ))
                    else:
                        ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
                    continue

                except Exception as exc:
                    logger.warning(
                        "run_query [%s]: SEARCH_DISCOVERY planning failed — %s", query_id, exc
                    )
                    ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
                    continue

        except Exception as exc:
            logger.error("run_query [%s]: Search Agent failed for %s — %s",
                         query_id, next_ksq.id, exc)
            ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
            continue

        # ---- e. Optional: Read Agent (only when Planning Agent explicitly says so) ---
        # signal_done_raw may have been set by Search Agent above.
        # If Planning Agent indicated a deep-read target during SEARCH_DISCOVERY,
        # it would have been handled in step d.  Read Agent is NOT auto-called here.

        # ---- f. Supervisor KSQ-level scoring (when signal_done present) ---
        if signal_done_raw is None:
            # Search completed no signal_done and no discovery branch — re-queue.
            logger.warning(
                "run_query [%s]: Search Agent returned no signal_done for %s; re-queuing.",
                query_id, next_ksq.id,
            )
            ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
            continue

        # Construct KSQDonePayload.
        try:
            ksq_done_payload = _build_ksqdone_payload(signal_done_raw)
        except Exception as exc:
            logger.error("run_query [%s]: failed to build KSQDonePayload for %s — %s",
                         query_id, next_ksq.id, exc)
            ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
            continue

        write_event(Event(
            event_type=EventType.KSQ_DONE,
            query_id=query_id,
            ksq_id=next_ksq.id,
            payload=ksq_done_payload.to_dict(),
        ))

        # Re-read KSQ from disk to have current attempts count.
        try:
            current_ksq = ksq_read(query_id, next_ksq.id)
        except FileNotFoundError:
            current_ksq = next_ksq

        try:
            eval_result = await evaluate_ksq(ksq_done_payload, current_ksq)
        except Exception as exc:
            logger.error("run_query [%s]: Supervisor evaluation failed for %s — %s",
                         query_id, next_ksq.id, exc)
            ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
            continue

        if not eval_result.get("success"):
            # LLM infrastructure failure → re-queue without incrementing attempts.
            logger.warning(
                "run_query [%s]: Supervisor infra error for %s — %s; re-queuing.",
                query_id, next_ksq.id, eval_result.get("error"),
            )
            ksq_update(query_id, next_ksq.id, status=KSQStatus.pending)
            continue

        if eval_result.get("approved"):
            # ---- KSQ APPROVED ----------------------------------------
            # Build a KSQSummary from the payload.
            from core.types import KSQSummary
            summary = KSQSummary(
                answer=ksq_done_payload.answer,
                confidence=ksq_done_payload.confidence,
                reasoning_summary=ksq_done_payload.reasoning_summary,
                key_sources=ksq_done_payload.evidence[:5],
            )
            ksq_update(query_id, next_ksq.id, status=KSQStatus.completed, summary=summary)
            _clear_dependency(query_id, next_ksq.id)

            write_event(Event(
                event_type=EventType.KSQ_APPROVED,
                query_id=query_id,
                ksq_id=next_ksq.id,
                payload={
                    "answer": ksq_done_payload.answer,
                    "confidence": ksq_done_payload.confidence,
                    "evidence": [e.to_dict() for e in ksq_done_payload.evidence],
                },
            ))

            # Planning Agent: KSQ_APPROVED trigger — update graph / pick next.
            try:
                plan_after = await planning.run(
                    query_id=query_id,
                    trigger="KSQ_APPROVED",
                    trigger_payload={
                        "ksq_id": next_ksq.id,
                        "answer_summary": ksq_done_payload.answer[:200],
                    },
                )
                planning_suggestion = plan_after.get("next_ksq_id")

                # Emit KSQ_SPAWNED for any new KSQs produced by post-approval planning.
                updated_ksqs = _load_all_ksqs(query_id)
                snapshot_ids_after = {d["id"] for d in snapshot}
                for new_ksq in updated_ksqs:
                    if new_ksq.id not in snapshot_ids_after:
                        write_event(Event(
                            event_type=EventType.KSQ_SPAWNED,
                            query_id=query_id,
                            ksq_id=new_ksq.id,
                            payload={
                                "spawned_by": next_ksq.id,
                                "question": new_ksq.question,
                            },
                        ))

                # Supervisor path-level check on updated graph.
                current_ksqs = _load_all_ksqs(query_id)
                path_check = await monitor_path(
                    query_id=query_id,
                    graph_diff={
                        "initial_ksq_count": initial_ksq_count,
                        "original_query": query,
                    },
                    ksq_list_snapshot=_ksqs_as_dicts(current_ksqs),
                )
                if not path_check.get("approved") and path_check.get("graph_ops"):
                    write_event(Event(
                        event_type=EventType.PATH_HARNESS_TRIGGERED,
                        query_id=query_id,
                        payload={"trigger_reason": path_check.get("trigger_reason", "")},
                    ))
                    await _apply_graph_ops(query_id, path_check["graph_ops"])

            except Exception as exc:
                logger.warning(
                    "run_query [%s]: post-approval planning/path-check failed — %s",
                    query_id, exc,
                )

        elif eval_result.get("accept_partial"):
            # ---- KSQ PARTIAL (max attempts exhausted) --------------------
            from core.types import KSQSummary
            summary = KSQSummary(
                answer=ksq_done_payload.answer,
                confidence=ksq_done_payload.confidence,
                reasoning_summary=ksq_done_payload.reasoning_summary,
                key_sources=ksq_done_payload.evidence[:5],
            )
            ksq_update(query_id, next_ksq.id, status=KSQStatus.partial, summary=summary)
            _clear_dependency(query_id, next_ksq.id)

            write_event(Event(
                event_type=EventType.KSQ_APPROVED,
                query_id=query_id,
                ksq_id=next_ksq.id,
                payload={
                    "answer": ksq_done_payload.answer,
                    "confidence": ksq_done_payload.confidence,
                    "partial": True,
                    "rejection_reason": eval_result.get("rejection_reason"),
                },
            ))

        else:
            # ---- KSQ ROLLED BACK -----------------------------------------
            new_attempts = current_ksq.attempts + 1
            new_harness_level = eval_result.get("harness_level")

            write_event(Event(
                event_type=EventType.KSQ_ROLLED_BACK,
                query_id=query_id,
                ksq_id=next_ksq.id,
                payload={
                    "attempts": new_attempts,
                    "harness_level": new_harness_level,
                    "harness": eval_result.get("harness"),
                    "rejection_reason": eval_result.get("rejection_reason"),
                    "search_advice": eval_result.get("search_advice"),
                },
            ))

            # ---- Accumulate RetryContext before rollback ------------------
            # Prefer queries/urls from signal_done payload (most complete);
            # fall back to top-level search_result fields when signal_done
            # was absent (agent hit MAX_ITERATIONS without finishing).
            if signal_done_raw:
                attempt_queries = signal_done_raw.get("searched_queries", [])
                attempt_urls    = signal_done_raw.get("browsed_urls", [])
            else:
                attempt_queries = search_result.get("searched_queries", [])
                attempt_urls    = search_result.get("browsed_urls", [])

            record = AttemptRecord(
                attempt_n=new_attempts,
                searched_queries=list(attempt_queries),
                browsed_urls=list(attempt_urls),
                rejection_reason=eval_result.get("rejection_reason") or "",
                search_advice=eval_result.get("search_advice") or "",
            )
            updated_rc = current_ksq.retry_context
            updated_rc.records.append(record)

            # Update attempts, harness_level, and retry_context BEFORE rollback
            # so the re-run sees the updated metadata.
            update_fields: dict = {
                "attempts": new_attempts,
                "retry_context": updated_rc,
            }
            if new_harness_level:
                from core.types import HarnessLevel
                try:
                    update_fields["harness_level"] = HarnessLevel(new_harness_level)
                except ValueError:
                    pass
            ksq_update(query_id, next_ksq.id, **update_fields)

            # Rollback: delete dynamically-added KSQs, reset to pending.
            await _rollback_ksq(query_id, next_ksq.id, snapshot)
            logger.info(
                "run_query [%s]: KSQ %s rolled back (attempt %d, harness=%s, "
                "queries_logged=%d, urls_logged=%d).",
                query_id, next_ksq.id, new_attempts, new_harness_level,
                len(attempt_queries), len(attempt_urls),
            )
            # The KSQ is now pending again; the loop will re-schedule it.

    # ------------------------------------------------------------------
    # Step 6: Finalise trajectory
    # ------------------------------------------------------------------
    final_ksqs = _load_all_ksqs(query_id)
    final_answer = _build_final_answer(final_ksqs)

    write_event(Event(
        event_type=EventType.TRAJECTORY_DONE,
        query_id=query_id,
        payload={"final_answer": final_answer, "total_iterations": iterations},
    ))

    gold_trajectory = build_gold_trajectory(query_id, query, final_ksqs)
    gold_path = save_gold_trajectory(query_id, gold_trajectory)

    logger.info(
        "run_query [%s]: trajectory complete. gold.json → %s",
        query_id, gold_path,
    )

    # ------------------------------------------------------------------
    # Step 7: Synthesis Agent — generate research report
    # ------------------------------------------------------------------
    report_path: Optional[str] = None
    report_text: str = ""
    try:
        synthesis_result = await synthesis_agent.run(
            query_id=query_id,
            query=query,
            ksqs=final_ksqs,
        )
        if synthesis_result.get("success"):
            report_path = synthesis_result.get("report_path")
            report_text = synthesis_result.get("report", "")
            write_event(Event(
                event_type=EventType.SYNTHESIS_DONE,
                query_id=query_id,
                payload={
                    "report_path": report_path,
                    "report_length_chars": len(report_text),
                },
            ))
            logger.info("run_query [%s]: synthesis report written to %s.", query_id, report_path)
        else:
            logger.warning(
                "run_query [%s]: Synthesis Agent failed — %s",
                query_id, synthesis_result.get("error"),
            )
    except Exception as exc:
        logger.warning("run_query [%s]: Synthesis Agent raised exception — %s", query_id, exc)

    return {
        "success": True,
        "gold_trajectory_path": str(gold_path),
        "report_path": report_path,
        "final_answer": final_answer,
        "error": None,
    }
