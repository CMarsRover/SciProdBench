"""
agents/supervisor.py — M-Supervisor module for ResearchShrimp.

Implements two public coroutines:

    evaluate_ksq(ksq_done_payload, ksq) -> dict
        KSQ-level acceptance check (§5.1–§5.4).
        Returns evaluation result with optional Harness text.

    monitor_path(query_id, graph_diff, ksq_list_snapshot) -> dict
        Path-level graph health monitor (§5.5).
        Returns approval status, optional Path Harness, and graph_ops.

Design decisions (confirmed by user):
  - ALL evaluation (mechanical + semantic) delegated to LLM via prompt (Option B).
  - Supervisor generates graph_ops list and returns to main loop (Option A).
  - Harness text style escalates progressively: L0 → L1 → L2.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from agents.base import call_llm
from config import AGENT_CONFIG, KSQ_CONFIG, TOKEN_BUDGET
from core.types import (
    GraphOp,
    GraphOpType,
    HarnessLevel,
    KSQ,
    KSQDonePayload,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_SUPERVISOR_MODEL: str = AGENT_CONFIG["supervisor"]["model"]
_SUPERVISOR_TEMPERATURE: float = AGENT_CONFIG["supervisor"]["temperature"]
_SUPERVISOR_MAX_TOKENS: int = AGENT_CONFIG["supervisor"]["max_tokens"]

# Mapping from attempt count to harness level string (after the attempt fails).
# attempts==1 means the first attempt failed → inject L0 for the retry.
_ATTEMPTS_TO_LEVEL: Dict[int, str] = {
    1: "L0",
    2: "L1",
    3: "L2",
}

_HARNESS_TOKEN_BUDGET: Dict[str, int] = {
    "L0": TOKEN_BUDGET["harness_l0_max_tokens"],
    "L1": TOKEN_BUDGET["harness_l1_max_tokens"],
    "L2": TOKEN_BUDGET["harness_l2_max_tokens"],
}


def _extract_json(text: str) -> Optional[dict]:
    """Extract the first JSON object from *text*, returning None on failure."""
    # Try direct parse first (LLM may return clean JSON).
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to regex extraction of {...} block.
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass
    return None


def _extract_json_array(text: str) -> Optional[list]:
    """Extract the first JSON array from *text*, returning None on failure."""
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
    except json.JSONDecodeError:
        pass
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if match:
        try:
            result = json.loads(match.group())
            if isinstance(result, list):
                return result
        except json.JSONDecodeError:
            pass
    return None


def _format_payload(payload: KSQDonePayload) -> str:
    """Render *payload* as a structured text block for LLM consumption."""
    evidence_lines = "\n".join(
        f"  [{i + 1}] {src.title} (id={src.paper_id}, type={src.source_type.value})"
        for i, src in enumerate(payload.evidence)
    )
    boundary_lines = (
        "\n".join(f"  - {decl}" for decl in payload.boundary_declarations)
        if payload.boundary_declarations
        else "  (none)"
    )
    return (
        f"KSQ ID: {payload.ksq_id}\n"
        f"Answer: {payload.answer}\n"
        f"Confidence: {payload.confidence}\n"
        f"Reasoning summary: {payload.reasoning_summary}\n"
        f"Evidence sources ({len(payload.evidence)}):\n{evidence_lines}\n"
        f"Boundary declarations:\n{boundary_lines}"
    )


def _detect_cycle(ksq_list: list) -> bool:
    """Detect a cycle in the blocked_by dependency graph using iterative DFS.

    Parameters
    ----------
    ksq_list:
        List of KSQ dicts (plain dict, not KSQ dataclass) — each must have
        ``id`` and ``blocked_by`` keys.  Deleted nodes are excluded before
        traversal.
    """
    # Build adjacency: node → list of nodes it depends on (blocked_by edges).
    active = {
        k["id"]: k.get("blocked_by", [])
        for k in ksq_list
        if k.get("status") != "deleted"
    }

    WHITE, GRAY, BLACK = 0, 1, 2
    color: Dict[str, int] = {node: WHITE for node in active}

    def _dfs(start: str) -> bool:
        stack: List[tuple] = [(start, iter(active.get(start, [])))]
        color[start] = GRAY
        while stack:
            node, children = stack[-1]
            try:
                child = next(children)
                if child not in color:
                    # Node not in active set — skip (may reference deleted KSQ).
                    continue
                if color[child] == GRAY:
                    return True  # Back edge → cycle found.
                if color[child] == WHITE:
                    color[child] = GRAY
                    stack.append((child, iter(active.get(child, []))))
            except StopIteration:
                color[node] = BLACK
                stack.pop()
        return False

    for node in list(active):
        if color[node] == WHITE:
            if _dfs(node):
                return True
    return False


# ---------------------------------------------------------------------------
# KSQ-level evaluation  (§5.1–§5.4)
# ---------------------------------------------------------------------------

_KSQ_EVAL_SYSTEM = """\
You are a research quality supervisor for ResearchShrimp. Evaluate whether a KSQ
(Knowledge Sub-Question) answer meets the required quality standards.

<PROGRESSIVE_EVALUATION_STRATEGY>
Calibrate your acceptance threshold by attempt count (the number of prior failed attempts):
- Attempt 0 (first try): Standard threshold. Check for basic structure and evidence
  presence. Be thorough but not excessively strict on evidence breadth.
- Attempt 1 (second try): Higher threshold. Verify evidence quality and source tier
  composition. Reject if reasoning has unsupported logical gaps.
- Attempt 2–3 (third/fourth try): Strict threshold, but recognise diminishing returns.
  Accept if evidence is reasonable even if not comprehensive.
NOTE: accept_partial is handled by the main loop — your job is to evaluate honestly
      at every attempt based on what was actually submitted.
</PROGRESSIVE_EVALUATION_STRATEGY>

<EVALUATION_CRITERIA>
ALL of the following must pass for approval:

MECHANICAL (objective):
1. Has an explicit answer OR an explicit "cannot answer + reason" declaration.
2. Has ≥2 distinct source references (OR qualifies for BOUNDARY DECLARATION PASS).
3. Uncertain or boundary claims have explicit uncertainty declarations.

SEMANTIC (qualitative):
4. Every conclusion is logically supported by cited evidence — no unsupported leaps.
5. Confidence level matches the evidence tier composition:
   - Predominantly Tier 1 sources (peer-reviewed, primary data) → confidence should be ≥0.6
   - Mix of Tier 1–2 → confidence 0.4–0.7 is appropriate
   - Mostly web snippets (Tier 3) → confidence should be ≤0.65
     NOTE: Many web pages return 403 Forbidden, forcing the agent to rely on search
     snippets rather than full-text. Accept up to 0.65 confidence for Tier 3 sources
     when browse access was blocked; do NOT penalise the agent for inaccessible content.
6. No direct jumps from evidence to conclusions that skip necessary reasoning steps.
7. Boundary nodes (findings at the frontier of knowledge) are not stated as definitive.

META-ANALYTICAL (synthesis quality):
8. The answer synthesises across sources — it is not merely a list of quotes.
9. Contradictions between sources are acknowledged and explained, not hidden.
10. The answer directly addresses the KSQ question, not a tangential aspect of it.
</EVALUATION_CRITERIA>

<BOUNDARY_DECLARATION_PASS>
Override criterion 2 (≥2 sources) when ALL three hold simultaneously:
B1. boundary_declarations explicitly states no direct evidence exists in the current
    literature for this specific claim.
B2. reasoning_summary describes ≥2 distinct search strategies that were attempted
    and failed to find direct evidence.
B3. confidence is between 0.2 and 0.5 (reflecting genuine uncertainty, not laziness).
When B1+B2+B3 all hold → set approved=true even with fewer than 2 sources.
</BOUNDARY_DECLARATION_PASS>

<KNOWLEDGE_GAP_CLASSIFICATION>
When rejecting, classify the primary gap to guide search_advice:
- Critical gap: The answer is missing a fundamental evidence category needed to
  answer the KSQ at all. (e.g., no mechanistic evidence found)
- Contextual gap: An answer exists but lacks the supporting background that would
  make it verifiable or interpretable.
- Detail gap: The answer is directionally correct but lacks specifics needed for
  adequate confidence. (e.g., missing quantitative data or experimental conditions)
</KNOWLEDGE_GAP_CLASSIFICATION>

<SEARCH_ADVICE_REQUIREMENTS>
When rejecting, provide search_advice (≤60 words) that:
1. Names the gap TYPE (Critical / Contextual / Detail).
2. Specifies WHAT to search for (e.g., "mechanistic studies using X method",
   "papers comparing Y and Z", "experimental data from controlled trials on N").
3. Suggests different terminology or paper types if prior searches appear exhausted.
Give concrete, actionable guidance — NOT generic advice like "search more broadly".
</SEARCH_ADVICE_REQUIREMENTS>

Return JSON:
{
  "approved": true/false,
  "rejection_reason": "...",         // null if approved; ≤80 words, precise
  "failed_criteria": [1, 4, 5],     // criterion numbers that failed; [] if approved
  "gap_type": "Critical|Contextual|Detail|null",  // null if approved
  "semantic_assessment": "...",      // brief note on synthesis quality
  "search_advice": "..."             // null if approved; ≤60 words if rejected
}
"""


async def evaluate_ksq(ksq_done_payload: KSQDonePayload, ksq: KSQ) -> dict:
    """KSQ-level acceptance check (§5.1–§5.4).

    Parameters
    ----------
    ksq_done_payload:
        Structured payload submitted by Explorer via signal_done().
    ksq:
        The KSQ node being evaluated; ``ksq.attempts`` determines harness level.

    Returns
    -------
    dict with keys:
        success          bool   — False only on LLM infrastructure failure
        approved         bool   — True if the KSQ passes all criteria
        harness          str|None
        harness_level    str|None  "L0" | "L1" | "L2"
        rejection_reason str|None
        accept_partial   bool|None — True when max_attempts reached and we force-accept
        error            str|None
    """
    # ------------------------------------------------------------------
    # 1. Determine harness level based on current attempt count.
    #    ksq.attempts reflects *completed* attempts (i.e. how many times
    #    this KSQ has already been tried and failed).
    # ------------------------------------------------------------------
    max_attempts: int = KSQ_CONFIG["max_attempts"]
    attempts: int = ksq.attempts

    # If we've already exhausted attempts, force partial acceptance.
    if attempts >= max_attempts - 1 and attempts > 0:
        logger.info(
            "KSQ %s reached max_attempts (%d); marking partial.",
            ksq.id,
            attempts,
        )
        # Still run evaluation so the caller has the rejection reason, but
        # signal accept_partial so the main loop can mark the KSQ as partial.
        pass  # fall through to LLM eval; accept_partial set after

    # Determine next harness level (used only if this attempt also fails).
    harness_level_str: Optional[str] = _ATTEMPTS_TO_LEVEL.get(attempts)

    # ------------------------------------------------------------------
    # 2. Call LLM for full evaluation.
    # ------------------------------------------------------------------
    user_text = _format_payload(ksq_done_payload)

    eval_response = await call_llm(
        model=_SUPERVISOR_MODEL,
        messages=[
            {"role": "system", "content": _KSQ_EVAL_SYSTEM},
            {"role": "user", "content": user_text},
        ],
        temperature=_SUPERVISOR_TEMPERATURE,
        max_tokens=512,
    )

    if eval_response.get("finish_reason") == "error":
        error_msg = eval_response.get("error", "Unknown LLM error")
        logger.error("evaluate_ksq: LLM call failed: %s", error_msg)
        return {
            "success": False,
            "approved": False,
            "harness": None,
            "harness_level": None,
            "rejection_reason": None,
            "accept_partial": None,
            "error": error_msg,
        }

    # ------------------------------------------------------------------
    # 3. Parse LLM response.
    # ------------------------------------------------------------------
    parsed = _extract_json(eval_response.get("content", ""))
    if parsed is None:
        error_msg = (
            f"evaluate_ksq: could not parse LLM JSON response: "
            f"{eval_response.get('content', '')[:200]}"
        )
        logger.error(error_msg)
        return {
            "success": False,
            "approved": False,
            "harness": None,
            "harness_level": None,
            "rejection_reason": None,
            "accept_partial": None,
            "error": error_msg,
        }

    approved: bool = bool(parsed.get("approved", False))
    rejection_reason: Optional[str] = parsed.get("rejection_reason")
    search_advice: Optional[str] = parsed.get("search_advice")
    gap_type: Optional[str] = parsed.get("gap_type")

    # ------------------------------------------------------------------
    # 4. If approved, return immediately.
    # ------------------------------------------------------------------
    if approved:
        logger.info("evaluate_ksq: KSQ %s APPROVED.", ksq.id)
        return {
            "success": True,
            "approved": True,
            "harness": None,
            "harness_level": None,
            "rejection_reason": None,
            "search_advice": None,
            "accept_partial": None,
            "error": None,
        }

    # ------------------------------------------------------------------
    # 5. Not approved — check whether we should force partial acceptance.
    # ------------------------------------------------------------------
    if attempts >= max_attempts - 1 and attempts > 0:
        logger.info(
            "evaluate_ksq: KSQ %s FAILED at max attempts (%d); accept_partial=True.",
            ksq.id,
            attempts,
        )
        return {
            "success": True,
            "approved": False,
            "harness": None,
            "harness_level": None,
            "rejection_reason": rejection_reason,
            "search_advice": search_advice,
            "gap_type": gap_type,
            "accept_partial": True,
            "error": None,
        }

    # ------------------------------------------------------------------
    # 6. Generate Harness text via a second LLM call.
    # ------------------------------------------------------------------
    if harness_level_str is None:
        # First attempt (attempts==0): no harness yet; just signal failure.
        logger.info(
            "evaluate_ksq: KSQ %s FAILED on first attempt (no harness yet).",
            ksq.id,
        )
        return {
            "success": True,
            "approved": False,
            "harness": None,
            "harness_level": None,
            "rejection_reason": rejection_reason,
            "search_advice": search_advice,
            "gap_type": gap_type,
            "accept_partial": False,
            "error": None,
        }

    harness_text = await _generate_harness(
        ksq_question=ksq.question,
        rejection_reason=rejection_reason or "Answer did not meet quality criteria.",
        level=harness_level_str,
        gap_type=gap_type,
    )

    logger.info(
        "evaluate_ksq: KSQ %s FAILED (attempts=%d); harness_level=%s.",
        ksq.id,
        attempts,
        harness_level_str,
    )
    return {
        "success": True,
        "approved": False,
        "harness": harness_text,
        "harness_level": harness_level_str,
        "rejection_reason": rejection_reason,
        "search_advice": search_advice,
        "gap_type": gap_type,
        "accept_partial": False,
        "error": None,
    }


async def _generate_harness(
    ksq_question: str,
    rejection_reason: str,
    level: str,
    gap_type: Optional[str] = None,
) -> str:
    """Generate a progressive Harness hint via a dedicated LLM call.

    Strictly respects token budgets:
        L0 ≤ 80 tokens | L1 ≤ 150 tokens | L2 ≤ 250 tokens

    The harness must NOT reveal graph content, specific answers, or paper names.
    """
    token_budget = _HARNESS_TOKEN_BUDGET.get(level, 80)

    system_prompt = (
        "You generate progressive Harness hints for ResearchShrimp. A Harness hint "
        "guides a researcher who failed to answer a KSQ adequately, without revealing "
        "the answer or specific paper names.\n\n"
        "<GAP_TYPE_GUIDANCE>\n"
        "Tailor the harness to the gap type in the rejection reason:\n"
        "- Critical gap: Focus on what fundamental evidence CATEGORY is missing.\n"
        "  Direct toward a different evidence type (mechanistic vs. correlational,\n"
        "  in vitro vs. in vivo, primary vs. review).\n"
        "- Contextual gap: Point toward the background mechanism or framework that\n"
        "  would make the answer verifiable or interpretable.\n"
        "- Detail gap: Specify the level of granularity needed (quantitative data,\n"
        "  experimental conditions, specific methodology, statistical measures).\n"
        "</GAP_TYPE_GUIDANCE>\n\n"
        f"Level {level} style and token budget:\n"
        "- L0 (≤80 tokens): Constraint statement.\n"
        "  State specifically what is missing without revealing what it is.\n"
        '  Format: "The answer [lacks/omits] [description of missing element]."\n'
        "- L1 (≤150 tokens): Directional question.\n"
        "  Pose a probing question about the gap without giving the answer.\n"
        '  Format: "Have you considered [description of unexplored angle]?"\n'
        "- L2 (≤250 tokens): Narrowed framework.\n"
        "  Define the search scope and method constraints for this attempt.\n"
        '  Format: "Focus on [evidence type] from [source type]; '
        'avoid [what to exclude to stay targeted]."\n\n'
        "Rules:\n"
        "- DO NOT reveal the answer, specific keywords, paper names, or graph content.\n"
        "- DO NOT use bullet points or headers — plain prose only.\n"
        "- Output the harness hint ONLY — no preamble, no explanation.\n"
        f"- Stay strictly within {token_budget} tokens."
    )

    user_prompt = (
        f"KSQ: {ksq_question}\n"
        f"Rejection reason: {rejection_reason}\n"
        f"Gap type: {gap_type or 'unspecified'}\n"
        f"Harness level: {level}\n\n"
        "Generate the harness hint:"
    )

    harness_response = await call_llm(
        model=_SUPERVISOR_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=_SUPERVISOR_TEMPERATURE,
        max_tokens=token_budget + 20,  # small buffer; LLM may count differently
    )

    if harness_response.get("finish_reason") == "error":
        logger.warning(
            "_generate_harness: LLM call failed: %s", harness_response.get("error")
        )
        return f"[Harness {level} generation failed; please revisit the rejection reason above.]"

    return (harness_response.get("content") or "").strip()


# ---------------------------------------------------------------------------
# Path-level monitoring  (§5.5)
# ---------------------------------------------------------------------------

_PATH_EVAL_SYSTEM = """\
You are a research path supervisor for ResearchShrimp. Evaluate whether the current
KSQ graph maintains proper scope alignment with the original research query.

<SCOPE_DEVIATION_CRITERIA>
A scope deviation occurs when ANY of the following holds:
1. TOPIC DRIFT: New KSQs address a substantially different research topic than the
   original query. (e.g., a protein-folding query spawns a gene-expression KSQ)
2. REDUNDANCY: Two or more KSQs ask essentially the same question with minor
   wording variations, providing no additional knowledge value.
3. OVER-DECOMPOSITION: A KSQ is split into sub-KSQs so narrow they lose meaningful
   connection to the root query's purpose.
4. TANGENTIAL EXPANSION: KSQs explore interesting but peripheral aspects that
   would NOT meaningfully contribute to answering the root query.

NOT a deviation (do not flag):
- Adding a mechanistic or methodological sub-question that deepens an existing KSQ.
- Adding a comparative KSQ that directly contrasts with a core claim.
- Creating a KSQ to resolve a contradiction found in evidence.
</SCOPE_DEVIATION_CRITERIA>

<SCIENTIFIC_TOPIC_CHECKLIST>
For scientific/academic research queries, valid KSQ dimensions include:
- Mechanistic explanation (how/why the phenomenon occurs)
- Empirical evidence (experimental results, quantitative data)
- Boundary conditions (where the mechanism holds and where it breaks down)
- Comparative context (alternative mechanisms, competing theories)
A KSQ that falls outside all four dimensions above is likely tangential.
</SCIENTIFIC_TOPIC_CHECKLIST>

Return JSON:
{
  "scope_deviation": true/false,
  "deviation_type": "topic_drift|redundancy|over_decomposition|tangential|null",
  "deviation_reason": "..."  // null if no deviation; ≤60 words if deviation
}
"""

_GRAPH_OPS_SYSTEM = """\
You are a research graph correction supervisor for ResearchShrimp.
Given a KSQ graph snapshot and a deviation trigger reason, generate the MINIMAL
set of graph corrections needed to restore graph health.

<OPERATION_SELECTION_PRINCIPLES>
Choose operations in this priority order:
1. RELINK first: If a KSQ is in the right scope but has wrong dependencies,
   fix the dependency chain before considering structural changes.
2. MODIFY second: If a KSQ question has drifted in scope or is too broad,
   rewrite it to be narrower and more targeted. Keep the KSQ; change its focus.
3. DELETE last: Only delete KSQs that cannot be salvaged by narrowing, or that
   are purely redundant with an existing KSQ of equal or better scope.

Constraints:
- NEVER delete or modify KSQs with status "completed" or "in_progress" unless
  the trigger is a dependency cycle (only RELINK is permitted in that case).
- Prefer ONE targeted operation over many small operations.
- After corrections, the remaining graph must still cover the root query's key
  research dimensions (mechanistic, empirical, boundary, comparative).
- When two KSQs are redundant, keep the one with more specific scope; delete
  the vaguer one.
</OPERATION_SELECTION_PRINCIPLES>

Available operations:
  {"op": "DELETE",  "ksq_id": "<id>"}
  {"op": "MODIFY",  "ksq_id": "<id>", "question": "<revised, narrowed question>"}
  {"op": "RELINK",  "ksq_id": "<id>", "blocked_by": ["<id>", ...]}

Return a JSON array of operations only — no prose, no explanation.
"""


async def monitor_path(
    query_id: str,
    graph_diff: dict,
    ksq_list_snapshot: list,
) -> dict:
    """Path-level KSQ graph health monitor (§5.5).

    Parameters
    ----------
    query_id:
        Identifier for the current research query.
    graph_diff:
        Dict describing this Planning Agent operation.  Must contain:
            ``initial_ksq_count`` — int: number of KSQs after initial decomposition
            ``original_query``    — str: the root research query text (used for
                                    scope deviation check)
        May also contain ``before`` / ``after`` snapshots.
    ksq_list_snapshot:
        Current full list of KSQ dicts (plain dicts with at minimum
        ``id``, ``status``, ``question``, ``blocked_by`` keys).

    Returns
    -------
    dict with keys:
        success         bool
        approved        bool   — True = graph healthy, no intervention needed
        path_harness    str|None
        graph_ops       list[dict]|None  — §4.3 format
        trigger_reason  str|None
        error           str|None
    """
    # ------------------------------------------------------------------
    # 1. Programmatic checks (multiplier + cycle).
    # ------------------------------------------------------------------
    initial_count: int = int(graph_diff.get("initial_ksq_count", 0))
    current_count: int = len(
        [k for k in ksq_list_snapshot if k.get("status") != "deleted"]
    )

    trigger_reason: Optional[str] = None

    multiplier_exceeded: bool = (
        initial_count > 0
        and current_count > initial_count * KSQ_CONFIG["max_ksq_multiplier"]
    )
    has_cycle: bool = _detect_cycle(ksq_list_snapshot)

    if multiplier_exceeded:
        trigger_reason = (
            f"KSQ count ({current_count}) exceeds {KSQ_CONFIG['max_ksq_multiplier']}x "
            f"the initial decomposition ({initial_count})."
        )
        logger.warning("monitor_path [%s]: multiplier exceeded — %s", query_id, trigger_reason)
    elif has_cycle:
        trigger_reason = "A dependency cycle was detected in the KSQ blocked_by graph."
        logger.warning("monitor_path [%s]: cycle detected.", query_id)

    # ------------------------------------------------------------------
    # 2. If no programmatic trigger, ask LLM about scope deviation.
    # ------------------------------------------------------------------
    if trigger_reason is None:
        original_query: str = str(graph_diff.get("original_query", ""))
        scope_result = await _check_scope_deviation(
            original_query=original_query,
            ksq_list_snapshot=ksq_list_snapshot,
        )

        if scope_result.get("error"):
            return {
                "success": False,
                "approved": False,
                "path_harness": None,
                "graph_ops": None,
                "trigger_reason": None,
                "error": scope_result["error"],
            }

        if scope_result.get("scope_deviation"):
            trigger_reason = scope_result.get(
                "deviation_reason", "LLM detected scope deviation."
            )
            logger.warning(
                "monitor_path [%s]: scope deviation — %s", query_id, trigger_reason
            )

    # ------------------------------------------------------------------
    # 3. If no trigger, graph is healthy.
    # ------------------------------------------------------------------
    if trigger_reason is None:
        return {
            "success": True,
            "approved": True,
            "path_harness": None,
            "graph_ops": None,
            "trigger_reason": None,
            "error": None,
        }

    # ------------------------------------------------------------------
    # 4. Triggered: generate Path Harness text (brief, no graph exposure).
    # ------------------------------------------------------------------
    path_harness = _build_path_harness(trigger_reason)

    # ------------------------------------------------------------------
    # 5. Generate graph_ops via LLM.
    # ------------------------------------------------------------------
    graph_ops_result = await _generate_graph_ops(
        ksq_list_snapshot=ksq_list_snapshot,
        trigger_reason=trigger_reason,
    )

    if graph_ops_result.get("error"):
        # Return path harness but with empty ops on generation failure.
        logger.warning(
            "monitor_path [%s]: graph_ops generation failed: %s",
            query_id,
            graph_ops_result["error"],
        )
        return {
            "success": True,
            "approved": False,
            "path_harness": path_harness,
            "graph_ops": [],
            "trigger_reason": trigger_reason,
            "error": graph_ops_result["error"],
        }

    return {
        "success": True,
        "approved": False,
        "path_harness": path_harness,
        "graph_ops": graph_ops_result.get("ops", []),
        "trigger_reason": trigger_reason,
        "error": None,
    }


async def _check_scope_deviation(
    original_query: str,
    ksq_list_snapshot: list,
) -> dict:
    """Ask the LLM whether any KSQs deviate from the original query scope."""
    # Compact representation of KSQ questions only (avoid token waste).
    ksq_summary = "\n".join(
        f"  [{k.get('id', '?')}] ({k.get('status', '?')}) {k.get('question', '')}"
        for k in ksq_list_snapshot
        if k.get("status") != "deleted"
    )
    user_text = (
        f"Original research query: {original_query}\n\n"
        f"Current KSQ list:\n{ksq_summary}"
    )

    response = await call_llm(
        model=_SUPERVISOR_MODEL,
        messages=[
            {"role": "system", "content": _PATH_EVAL_SYSTEM},
            {"role": "user", "content": user_text},
        ],
        temperature=_SUPERVISOR_TEMPERATURE,
        max_tokens=256,
    )

    if response.get("finish_reason") == "error":
        return {"error": response.get("error", "Unknown LLM error")}

    parsed = _extract_json(response.get("content", ""))
    if parsed is None:
        logger.warning(
            "_check_scope_deviation: could not parse LLM JSON: %s",
            response.get("content", "")[:200],
        )
        # Fail open — treat as no deviation rather than blocking the pipeline.
        return {"scope_deviation": False, "deviation_reason": None}

    return {
        "scope_deviation": bool(parsed.get("scope_deviation", False)),
        "deviation_reason": parsed.get("deviation_reason"),
        "error": None,
    }


def _build_path_harness(trigger_reason: str) -> str:
    """Construct a concise Path Harness message from the trigger reason.

    The Path Harness is injected into the Planning Agent context to guide
    graph correction.  It must NOT expose internal graph node IDs or content
    beyond what the Planning Agent already owns.
    """
    return (
        "Path Harness: The KSQ graph has deviated from a healthy research trajectory. "
        f"Reason: {trigger_reason} "
        "Please review the current KSQ list and apply targeted corrections to restore "
        "scope alignment, remove redundant nodes, and eliminate any dependency cycles."
    )


async def _generate_graph_ops(
    ksq_list_snapshot: list,
    trigger_reason: str,
) -> dict:
    """Ask the LLM to produce a minimal set of graph_ops to fix the graph.

    Returns
    -------
    dict with:
        ops   list[dict]  — parsed graph_ops (may be empty)
        error str|None
    """
    # Serialise the snapshot compactly.
    snapshot_lines = "\n".join(
        json.dumps(
            {
                "id": k.get("id"),
                "question": k.get("question"),
                "status": k.get("status"),
                "blocked_by": k.get("blocked_by", []),
            },
            ensure_ascii=False,
        )
        for k in ksq_list_snapshot
        if k.get("status") != "deleted"
    )

    user_text = (
        f"Trigger reason: {trigger_reason}\n\n"
        f"Current KSQ graph (non-deleted nodes):\n{snapshot_lines}"
    )

    response = await call_llm(
        model=_SUPERVISOR_MODEL,
        messages=[
            {"role": "system", "content": _GRAPH_OPS_SYSTEM},
            {"role": "user", "content": user_text},
        ],
        temperature=_SUPERVISOR_TEMPERATURE,
        max_tokens=512,
    )

    if response.get("finish_reason") == "error":
        return {"ops": [], "error": response.get("error", "Unknown LLM error")}

    raw_ops = _extract_json_array(response.get("content", ""))
    if raw_ops is None:
        logger.warning(
            "_generate_graph_ops: could not parse ops array: %s",
            response.get("content", "")[:300],
        )
        return {"ops": [], "error": None}

    # Validate and normalise each op.
    validated: List[dict] = []
    for item in raw_ops:
        if not isinstance(item, dict):
            continue
        op_str = str(item.get("op", "")).upper()
        ksq_id = item.get("ksq_id", "")
        if not op_str or not ksq_id:
            continue
        # Map to known GraphOpType values; skip unknown ops.
        try:
            op_type = GraphOpType(op_str)
        except ValueError:
            logger.warning("_generate_graph_ops: unknown op type '%s'; skipping.", op_str)
            continue

        op_dict: Dict[str, Any] = {"op": op_type.value, "ksq_id": ksq_id}
        if op_type == GraphOpType.MODIFY and "question" in item:
            op_dict["question"] = str(item["question"])
        elif op_type == GraphOpType.RELINK and "blocked_by" in item:
            op_dict["blocked_by"] = list(item["blocked_by"])
        validated.append(op_dict)

    return {"ops": validated, "error": None}
