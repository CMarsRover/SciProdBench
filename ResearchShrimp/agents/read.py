"""
agents/read.py — Read Agent.

Performs a deep read of a specific paper and extracts evidence relevant to
a given KSQ.  Uses a single LLM call (no tool loop) for structured output.

Public API
----------
run(ksq, target_paper_id) -> dict
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

import config
from agents.base import call_llm
from core.types import KSQ
from config import TOKEN_BUDGET
from library import PaperLevel, load_paper_section

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a research reading agent for a deep-research system called ResearchShrimp.
Your job is to extract structured evidence from a paper that is relevant to a KSQ.

Output a JSON object with the following structure (no markdown fences):
{
    "extracted_evidence": [
        {
            "claim": "<specific claim from the paper>",
            "source_section": "<section or page of the paper>",
            "confidence": <0.0–1.0>
        }
    ],
    "summary": "<1–3 sentence summary of the paper's contribution to the KSQ>",
    "signal_done": null | {
        "answer": "<answer to the KSQ if evidence is now sufficient>",
        "confidence": <0.0–1.0>,
        "reasoning_summary": "<brief reasoning chain>"
    }
}

Rules:
- Include only claims directly relevant to the KSQ.
- Keep each claim concise (1–2 sentences).
- Set signal_done only if the evidence is sufficient to answer the KSQ with confidence ≥ 0.7.
- If signal_done is not applicable, set it to null.
"""

# ---------------------------------------------------------------------------
# Token budget for paper content
# ---------------------------------------------------------------------------

_PAPER_BUDGET: int = TOKEN_BUDGET.get("router_l1_per_section", 500) * 10  # ~5000 tokens


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_paper_content(paper_id: str) -> Optional[str]:
    """Load L1 content first; fall back to L0."""
    for level in (PaperLevel.L1, PaperLevel.L0):
        content = load_paper_section(paper_id, level)
        if content:
            return content
    return None


def _truncate_to_budget(text: str, budget: int) -> str:
    """Crude word-based truncation to stay within token budget."""
    words = text.split()
    word_limit = int(budget / 1.3)
    if len(words) <= word_limit:
        return text
    return " ".join(words[:word_limit])


def _parse_json_response(content: str) -> Optional[dict]:
    """Attempt to parse JSON from LLM text output."""
    # Strip markdown fences if present
    stripped = re.sub(r"```(?:json)?", "", content).strip().rstrip("`").strip()
    # Try direct parse
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    # Try to extract first {...} block
    match = re.search(r"\{.*\}", stripped, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run(
    ksq: KSQ,
    target_paper_id: str,
) -> dict:
    """
    Perform a deep read of *target_paper_id* to extract KSQ-relevant evidence.

    If the paper's L1 content is not in local memory, attempts to browse the
    paper URL (not available here without a URL argument, so returns a clear
    error in that case).

    Parameters
    ----------
    ksq:
        The KSQ whose question guides evidence extraction.
    target_paper_id:
        The paper_id of the paper to deep-read (must already be in memory,
        at least at L0 level).

    Returns
    -------
    dict:
        .. code-block:: python

            {
                "success": bool,
                "paper_id": str,
                "extracted_evidence": [
                    {"claim": str, "source_section": str, "confidence": float}
                ],
                "summary": str,
                "signal_done": Optional[dict],
            }
    """
    cfg = config.AGENT_CONFIG["read_agent"]
    model: str = cfg["model"]
    temperature: float = float(cfg.get("temperature", 0.3))
    max_tokens: int = int(cfg.get("max_tokens", 2048))

    # --- Load paper content ---
    paper_content = _load_paper_content(target_paper_id)
    if not paper_content:
        logger.warning(
            "Read Agent: no content in memory for paper_id=%s.  "
            "Run browse/fetch_l1 first.",
            target_paper_id,
        )
        return {
            "success": False,
            "paper_id": target_paper_id,
            "extracted_evidence": [],
            "summary": f"Paper {target_paper_id!r} not found in local memory.",
            "signal_done": None,
        }

    # --- Truncate to budget ---
    paper_content = _truncate_to_budget(paper_content, _PAPER_BUDGET)

    user_message = (
        f"## KSQ\n"
        f"id: {ksq.id}\n"
        f"question: {ksq.question}\n\n"
        f"## Paper content (paper_id: {target_paper_id})\n"
        f"{paper_content}\n\n"
        f"Extract evidence relevant to the KSQ and output the JSON as instructed."
    )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    result = await call_llm(
        model=model,
        messages=messages,
        tools=None,  # Direct JSON output; no tool loop needed
        temperature=temperature,
        max_tokens=max_tokens,
    )

    if result["finish_reason"] == "error":
        logger.error("Read Agent LLM call failed: %s", result["error"])
        return {
            "success": False,
            "paper_id": target_paper_id,
            "extracted_evidence": [],
            "summary": f"LLM call failed: {result['error']}",
            "signal_done": None,
        }

    parsed = _parse_json_response(result.get("content", ""))
    if not parsed:
        logger.warning(
            "Read Agent could not parse JSON response for paper_id=%s.  "
            "Raw content: %.200s",
            target_paper_id,
            result.get("content", ""),
        )
        return {
            "success": False,
            "paper_id": target_paper_id,
            "extracted_evidence": [],
            "summary": result.get("content", "")[:500],
            "signal_done": None,
        }

    extracted_evidence: List[dict] = parsed.get("extracted_evidence") or []
    summary: str = parsed.get("summary") or ""
    signal_done: Optional[dict] = parsed.get("signal_done")

    # Attach paper_id and ksq_id to signal_done if present
    if isinstance(signal_done, dict):
        signal_done.setdefault("ksq_id", ksq.id)
        signal_done.setdefault("evidence", [{"paper_id": target_paper_id, "title": target_paper_id}])

    return {
        "success": True,
        "paper_id": target_paper_id,
        "extracted_evidence": extracted_evidence,
        "summary": summary,
        "signal_done": signal_done,
    }
