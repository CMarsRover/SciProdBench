"""
agents/planning.py — Planning Agent (stateless).

Reads the KSQ graph from disk on every invocation and uses LLM Function
Calling (with JSON-output fallback) to decide which graph operations to
perform.  Never accumulates conversation history.

Public API
----------
run(query_id, trigger, trigger_payload) -> dict
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import config
from agents.base import call_llm
from core.ksq import (
    ksq_create,
    ksq_delete,
    ksq_list,
    ksq_relink,
    ksq_update,
)
from core.types import KSQStatus

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# OpenAI tool definitions for KSQ graph operations
# ---------------------------------------------------------------------------

_KSQ_TOOLS: List[dict] = [
    {
        "type": "function",
        "function": {
            "name": "ksq_create",
            "description": (
                "Create a new KSQ (Knowledge Sub-Question) in the research graph. "
                "Use this to add new sub-questions discovered during research."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "The research sub-question to investigate.",
                    },
                    "blocked_by": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of KSQ ids that must be completed before this one.",
                        "default": [],
                    },
                    "spawned_by": {
                        "type": "string",
                        "description": "Parent KSQ id if this was dynamically spawned.",
                        "default": None,
                    },
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ksq_update",
            "description": (
                "Update the status of a KSQ. "
                "Use 'pending' to unblock a KSQ, 'deleted' to remove it. "
                "Do NOT set 'in_progress' — the main loop manages execution state."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ksq_id": {
                        "type": "string",
                        "description": "The id of the KSQ to update (e.g. 'ksq_001').",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["pending", "deleted"],
                        "description": "New status value. Only 'pending' or 'deleted' are allowed here.",
                    },
                    "summary_answer": {
                        "type": "string",
                        "description": "Brief answer summary (only when completing).",
                    },
                    "summary_confidence": {
                        "type": "number",
                        "description": "Confidence score 0–1 (only when completing).",
                    },
                },
                "required": ["ksq_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ksq_delete",
            "description": "Soft-delete a KSQ from the graph (marks it as deleted, file kept).",
            "parameters": {
                "type": "object",
                "properties": {
                    "ksq_id": {
                        "type": "string",
                        "description": "The id of the KSQ to delete.",
                    },
                },
                "required": ["ksq_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ksq_relink",
            "description": "Replace the dependency lists (blocked_by, blocks) of a KSQ.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ksq_id": {
                        "type": "string",
                        "description": "The id of the KSQ to relink.",
                    },
                    "blocked_by": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "New blocked_by list.",
                    },
                    "blocks": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "New blocks list.",
                    },
                },
                "required": ["ksq_id", "blocked_by", "blocks"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "signal_planning_done",
            "description": (
                "Signal that the planning round is complete. "
                "Provide the next KSQ to execute and a reasoning summary."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "next_ksq_id": {
                        "type": "string",
                        "description": "Recommended KSQ id to execute next (may be null).",
                    },
                    "reasoning": {
                        "type": "string",
                        "description": "Brief summary of planning decisions made this round.",
                    },
                },
                "required": ["reasoning"],
            },
        },
    },
]

# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a research planning agent for ResearchShrimp, a multi-agent deep-research system.
Your job is to decompose a root research query into Knowledge Sub-Questions (KSQs) and
maintain the KSQ dependency graph throughout the research session.

You are STATELESS: each invocation you see only the current graph snapshot — no history.
You have access to tools that let you create, update, delete, and relink KSQs.

<EU_GRAPH_AS_FOUNDATION>
When an Epistemic Unit (EU) graph from a seed paper is provided, treat it as the
authoritative knowledge baseline — the most reliable information currently available.
- Identify what is ALREADY KNOWN: claims, mechanisms, evidence chains in the EU graph.
- Generate KSQs that COMPLEMENT the EU graph: fill gaps, validate open questions,
  resolve contrasts, and extend beyond the paper's scope.
- DO NOT create KSQs for questions already conclusively answered in the EU graph.
- DO prioritise EU "open questions" and "contrasts" as direct KSQ candidates.
- Use EU "boundaries" to scope each KSQ — do not ask a KSQ to exceed its stated scope.
</EU_GRAPH_AS_FOUNDATION>

<DECOMPOSITION_STRATEGY>
When decomposing a research query, identify its essential DIMENSIONS:
- Theoretical / conceptual foundation
- Empirical evidence and experimental results
- Mechanistic explanations (how / why)
- Boundary conditions and limitations
- Comparative / contrastive aspects (vs. alternative mechanisms or theories)
- Practical implications or applications (if relevant)

Create one KSQ per distinct dimension that is NOT already answered by the EU graph.
Prefer DEPTH over BREADTH: 3–8 well-scoped KSQs ensure thorough coverage of a complex query.
Fewer than 3 KSQs usually indicates under-decomposition; more than 8 usually indicates redundancy.
Establish blocking dependencies when one KSQ's answer is prerequisite to another.
</DECOMPOSITION_STRATEGY>

<ANTI_ASSUMPTION_DIRECTIVE>
CRITICAL: DO NOT make assumptions about what KSQ answers will be.
- Do not create follow-up KSQs that presuppose a specific outcome of a pending KSQ.
- If a KSQ has not been completed, treat its answer as entirely unknown.
- Create KSQs that are genuinely open questions, not rhetorical ones whose answers
  you have already assumed.
</ANTI_ASSUMPTION_DIRECTIVE>

<SCOPE_DISCIPLINE>
- NEVER exceed 2× the initial KSQ count without explicit justification in reasoning.
- Each new KSQ must directly serve the root research query.
- If a new angle is interesting but tangential, do NOT create a KSQ for it.
- When a KSQ must be removed, prefer DELETE over leaving a misscoped KSQ in the graph.
</SCOPE_DISCIPLINE>

When finished with each planning round, call signal_planning_done with a brief reasoning
summary and the recommended next KSQ id (or null if the graph already has a clear next).
"""

_TRIGGER_DESCRIPTIONS: Dict[str, str] = {
    "INIT": (
        "The research session has just started. "
        "Decompose the root query into a comprehensive initial set of KSQs. "
        "Use the EU graph (if provided) as your knowledge baseline: "
        "prioritise EU open questions and unresolved contrasts as KSQ candidates. "
        "Aim for 5–8 KSQs covering distinct research dimensions — "
        "fewer than 5 likely means important angles are missed. "
        "Set blocking dependencies based on logical prerequisite order."
    ),
    "KSQ_APPROVED": (
        "A KSQ was just approved by the Supervisor. "
        "Evaluate whether the approved answer opens new sub-questions that need KSQs. "
        "Check if any PENDING KSQs can now be narrowed or clarified given the new answer. "
        "Recommend the next most valuable KSQ to execute (highest impact, unblocked). "
        "Avoid spawning new KSQs unless genuinely necessary — prefer deepening existing ones."
    ),
    "SEARCH_DISCOVERY": (
        "The Search Agent found new information without completing a KSQ. "
        "New findings may reveal sub-problems that need dedicated KSQs, "
        "OR may make existing KSQs redundant or answerable without further search. "
        "Spawn sub-KSQs only when necessary to answer the parent KSQ. "
        "Delete KSQs made redundant by the discovery. Keep the graph lean."
    ),
}


def _build_user_message(
    trigger: str,
    trigger_payload: Optional[dict],
    ksq_snapshot: str,
) -> str:
    description = _TRIGGER_DESCRIPTIONS.get(trigger, trigger)

    # EU context is only present on INIT; extract and render separately
    eu_context = ""
    clean_payload: Optional[dict] = None
    if trigger_payload:
        if "eu_context" in trigger_payload:
            eu_context = trigger_payload["eu_context"]
            # Pass remaining keys (e.g. "query") as payload
            rest = {k: v for k, v in trigger_payload.items() if k !=
                    "eu_context"}
            clean_payload = rest if rest else None
        else:
            clean_payload = trigger_payload

    payload_str = ""
    if clean_payload:
        payload_str = f"\nTrigger payload:\n```json\n{json.dumps(clean_payload, indent=2)}\n```"

    eu_section = ""
    if eu_context:
        eu_section = (
            f"\n## Epistemic Unit Graph (seed paper knowledge)\n"
            f"The following EU graph was extracted from the seed paper(s). "
            f"Use it to:\n"
            f"  1. Decompose the root query into KSQs that map to real claims/mechanisms/open-questions.\n"
            f"  2. Prioritise open questions and unresolved contrasts as KSQs.\n"
            f"  3. Use boundaries to scope each KSQ appropriately.\n\n"
            f"```\n{eu_context}\n```\n"
        )

    return (
        f"## Trigger: {trigger}\n"
        f"{description}{payload_str}"
        f"{eu_section}\n"
        f"## Current KSQ Graph\n"
        f"```\n{ksq_snapshot}\n```\n\n"
        "Please review the graph, make any necessary operations, "
        "and call signal_planning_done when finished."
    )


# ---------------------------------------------------------------------------
# Tool execution
# ---------------------------------------------------------------------------


def _execute_tool_call(query_id: str, name: str, args: dict) -> dict:
    """Execute a single KSQ tool call and return an operation record."""
    try:
        if name == "ksq_create":
            ksq = ksq_create(
                query_id=query_id,
                question=args["question"],
                blocked_by=args.get("blocked_by") or [],
                spawned_by=args.get("spawned_by"),
            )
            return {"op": "CREATE", "ksq_id": ksq.id, "question": args["question"]}

        if name == "ksq_update":
            kwargs: Dict[str, Any] = {}
            if "status" in args:
                raw_status = args["status"]
                # Planning Agent must never set in_progress, completed, or partial —
                # those transitions belong exclusively to the main loop / Supervisor.
                if raw_status in ("in_progress", "completed", "partial"):
                    logger.warning(
                        "Planning Agent tried to set %s → %s; ignoring (forbidden status).",
                        args["ksq_id"], raw_status,
                    )
                    return {"op": "UPDATE_BLOCKED", "ksq_id": args["ksq_id"],
                            "reason": f"status '{raw_status}' is not allowed from Planning Agent"}
                kwargs["status"] = KSQStatus(raw_status)
            # summary_answer / summary_confidence are informational; the full
            # KSQSummary is written by the Supervisor — skip here.
            ksq_update(query_id, args["ksq_id"], **kwargs)
            return {"op": "UPDATE", "ksq_id": args["ksq_id"], **kwargs}

        if name == "ksq_delete":
            ksq_delete(query_id, args["ksq_id"])
            return {"op": "DELETE", "ksq_id": args["ksq_id"]}

        if name == "ksq_relink":
            ksq_relink(
                query_id,
                args["ksq_id"],
                blocked_by=args.get("blocked_by", []),
                blocks=args.get("blocks", []),
            )
            return {"op": "RELINK", "ksq_id": args["ksq_id"]}

        if name == "signal_planning_done":
            # Not a graph operation — handled by the caller.
            return {"op": "SIGNAL_DONE", "args": args}

        logger.warning("Unknown tool call from Planning Agent: %s", name)
        return {"op": "UNKNOWN", "name": name}

    except Exception as exc:  # noqa: BLE001
        logger.error("Tool execution error (%s %s): %s", name, args, exc)
        return {"op": "ERROR", "name": name, "error": str(exc)}


def _try_parse_json_operations(content: str) -> Optional[List[dict]]:
    """Fallback: try to extract a JSON operations list from plain text."""
    # Look for a JSON array in the text (LLM may wrap it in ```json ... ```)
    match = re.search(r"```(?:json)?\s*(\[.*?])\s*```", content, re.DOTALL)
    if not match:
        # Try bare JSON array
        match = re.search(r"(\[.*?])", content, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    return None


# Import re lazily to keep module-level imports minimal
import re  # noqa: E402  (after class definitions for readability)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run(
    query_id: str,
    trigger: str,
    trigger_payload: Optional[dict] = None,
) -> dict:
    """
    Execute one planning round for *query_id*.

    Parameters
    ----------
    query_id:
        The research session id (used to locate KSQ files on disk).
    trigger:
        One of ``"INIT"``, ``"KSQ_APPROVED"``, ``"SEARCH_DISCOVERY"``.
    trigger_payload:
        Optional structured context passed with the trigger.

    Returns
    -------
    dict:
        .. code-block:: python

            {
                "success": bool,
                "operations": [   # graph operations executed
                    {"op": "CREATE", "question": "...", "blocked_by": []},
                    {"op": "UPDATE", "ksq_id": "...", "status": "in_progress"},
                    ...
                ],
                "next_ksq_id": Optional[str],
                "reasoning": str,
            }
    """
    cfg = config.AGENT_CONFIG["planning_agent"]
    model: str = cfg["model"]
    temperature: float = float(cfg.get("temperature", 0.5))
    max_tokens: int = int(cfg.get("max_tokens", 2048))

    ksq_snapshot = ksq_list(query_id)
    user_message = _build_user_message(trigger, trigger_payload, ksq_snapshot)

    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    operations: List[dict] = []
    next_ksq_id: Optional[str] = None
    reasoning: str = ""

    # ---- Attempt 1: Function Calling ----
    result = await call_llm(
        model=model,
        messages=messages,
        tools=_KSQ_TOOLS,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    if result["finish_reason"] == "error":
        logger.error("Planning Agent LLM call failed: %s", result["error"])
        return {
            "success": False,
            "operations": [],
            "next_ksq_id": None,
            "reasoning": f"LLM call failed: {result['error']}",
        }

    # Process tool_calls if present
    tool_calls = result.get("tool_calls", [])
    if tool_calls:
        for tc in tool_calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                args = {}

            op_record = _execute_tool_call(query_id, name, args)
            if name == "signal_planning_done":
                next_ksq_id = args.get("next_ksq_id")
                reasoning = args.get("reasoning", "")
            else:
                operations.append(op_record)
    else:
        # ---- Fallback: parse JSON from text content ----
        content = result.get("content", "")
        logger.info(
            "Planning Agent returned no tool_calls; attempting JSON fallback.")
        parsed_ops = _try_parse_json_operations(content)
        if parsed_ops:
            for op in parsed_ops:
                name = op.get("name") or op.get("op", "")
                args = {k: v for k, v in op.items() if k not in ("name", "op")}
                op_record = _execute_tool_call(query_id, name, args)
                if name == "signal_planning_done":
                    next_ksq_id = args.get("next_ksq_id")
                    reasoning = args.get("reasoning", "")
                else:
                    operations.append(op_record)
        else:
            # No parseable operations — treat the text as reasoning only.
            reasoning = content or "Planning Agent produced no actionable output."

    return {
        "success": True,
        "operations": operations,
        "next_ksq_id": next_ksq_id,
        "reasoning": reasoning,
    }
