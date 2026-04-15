"""
agents/search.py — Search Agent.

Executes a single KSQ's search loop: calls web search, browses URLs, and
fetches L1 paper content until it has enough evidence to call signal_done
or reaches the iteration limit.

Public API
----------
run(ksq, context_papers) -> dict
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import config
from agents.base import call_llm
from agents.search_tools import get_browse_provider, get_search_provider
from core.types import KSQ, SourceRef, SourceType
from library import PaperLevel, RouterResult, route_paper, save_paper

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Max tool-call iterations before force-stopping the loop
# (overridden at runtime by config.AGENT_CONFIG["search_agent"]["max_llm_calls"])
# ---------------------------------------------------------------------------
_MAX_ITERATIONS = 5

# ---------------------------------------------------------------------------
# OpenAI tool definitions for Search Agent
# ---------------------------------------------------------------------------

_SEARCH_TOOLS: List[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search",
            "description": (
                "Perform a web search for the given query.  "
                "Results are automatically saved to the local library (L0)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query string.",
                    },
                    "k": {
                        "type": "integer",
                        "description": "Maximum number of results to return (default 5).",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browse",
            "description": (
                "Fetch and extract the text content of a URL.  "
                "The content is saved to the local library as L1 if it looks like a paper."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The URL to fetch.",
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_l1",
            "description": (
                "Retrieve the full L1 content of a paper by its paper_id from the local library.  "
                "If not available locally, browses the paper URL to fetch it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "paper_id": {
                        "type": "string",
                        "description": "The paper_id (e.g. 'arxiv_2401_12345') to fetch.",
                    },
                    "url": {
                        "type": "string",
                        "description": "Fallback URL to browse if L1 is not in the local library.",
                    },
                },
                "required": ["paper_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "signal_done",
            "description": (
                "Signal that you have gathered enough evidence to answer this KSQ.  "
                "Provide the answer, confidence, evidence list, and a reasoning summary."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "answer": {
                        "type": "string",
                        "description": "Your answer to the KSQ.",
                    },
                    "confidence": {
                        "type": "number",
                        "description": "Confidence score between 0 and 1.",
                    },
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "paper_id": {"type": "string"},
                                "title": {"type": "string"},
                                "url": {"type": "string"},
                            },
                            "required": ["paper_id", "title"],
                        },
                        "description": "List of supporting papers (≤5).",
                    },
                    "reasoning_summary": {
                        "type": "string",
                        "description": "Brief explanation of the reasoning chain (≤300 tokens).",
                    },
                    "boundary_declarations": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of uncertainty or boundary statements.",
                        "default": [],
                    },
                },
                "required": ["answer", "confidence", "evidence", "reasoning_summary"],
            },
        },
    },
]

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a research search agent for ResearchShrimp, a multi-agent deep-research system.
Your job is to find, evaluate, and synthesise evidence that answers a specific
Knowledge Sub-Question (KSQ).

Tools available:
- search(query, k): Search for papers. Results check the local library first (BM25),
  then fall back to web search if local coverage is insufficient.
- browse(url): Fetch the full text of a web page or paper.
- fetch_l1(paper_id, url): Retrieve full paper content from the local library or web.
- signal_done(...): Submit your structured answer when evidence is sufficient.

<SOURCE_QUALITY_TIERS>
Evaluate every source you retrieve by tier — this directly determines your confidence:
- Tier 1 (High weight): Papers in the local library with L2 content (full EU graph),
  peer-reviewed papers, primary experimental data, official documentation.
- Tier 2 (Medium weight): Full-text papers from browse/fetch_l1, expert technical
  analyses, conference papers.
- Tier 3 (Lower weight): Web snippets (L0/search results), news coverage, blog posts,
  unverified secondary sources.

Your confidence score in signal_done MUST reflect your source tier composition:
- Predominantly Tier 1 sources → confidence 0.7–1.0
- Mix of Tier 1–2 → confidence 0.5–0.7
- Mostly Tier 3 or thin evidence → confidence 0.2–0.5
- No direct evidence found → confidence 0.1–0.3 + boundary declaration required
</SOURCE_QUALITY_TIERS>

<EVIDENCE_COLLECTION_STRATEGY>
1. Start with local library results (search() uses BM25 first) — these are your Tier 1/2
   foundation. Examine snippets carefully before expanding to web.
2. Prefer fetch_l1() over browse() for papers already in the library.
3. Use browse() for web pages and papers not yet in the library.
4. When ≥2 independent Tier 1–2 sources converge on the same claim, that is strong support.
5. For mechanistic claims (how/why), prioritise primary experimental papers over reviews.
6. Do not over-search: if local library provides strong Tier 1 coverage, that is sufficient.
</EVIDENCE_COLLECTION_STRATEGY>

<ANTI_HALLUCINATION_DIRECTIVE>
CRITICAL: Only include in your signal_done answer what you actually retrieved from sources.
- DO NOT synthesise claims that go beyond what the sources explicitly state.
- DO NOT cite a source you did not retrieve or whose content you did not read.
- If uncertain, lower your confidence score and say so in reasoning_summary.
- Use attribution phrases: "According to [paper title]..." or "Source [X] reports..."
- Distinguish evidence strength: "Evidence strongly suggests..." vs "One study indicates..."
</ANTI_HALLUCINATION_DIRECTIVE>

<CONTRADICTION_HANDLING>
When different sources present conflicting information:
- Record BOTH positions in your answer with their respective sources cited.
- Note the possible reason for the discrepancy (different methodology, scope, timeframe).
- DO NOT resolve the contradiction by choosing one side — present both views clearly.
- Adjust your confidence downward when significant unresolved contradictions exist.
</CONTRADICTION_HANDLING>

<BOUNDARY_DECLARATION>
If you genuinely cannot find direct evidence after diverse search strategies:
- Declare an explicit boundary in boundary_declarations:
  "No direct evidence found in the current literature for [specific claim]."
- Describe ≥2 distinct search strategies attempted in reasoning_summary.
- Set confidence to 0.2–0.5 to reflect genuine uncertainty.
- This is a valid and acceptable outcome — DO NOT fabricate evidence.
</BOUNDARY_DECLARATION>

<RETRY_CONTEXT>
If a RETRY CONTEXT section is present below the KSQ:
- Do NOT repeat any query listed under "Exhausted queries".
- Do NOT browse any URL listed under "Exhausted URLs".
- Read "Suggested direction" carefully and follow a genuinely different strategy.
- Try different terminology, different paper types, or different search angles.
</RETRY_CONTEXT>

Submit signal_done once you have gathered sufficient evidence. Aim to answer within
10 tool calls — be thorough but efficient.
"""


# ---------------------------------------------------------------------------
# Tool execution helpers
# ---------------------------------------------------------------------------


async def _exec_search(query: str, k: int, allow_web: bool = True) -> str:
    """Execute search and save results to the local library.  Returns JSON string.

    Parameters
    ----------
    allow_web:
        When True (default) the full LibraryFirstSearchProvider pipeline runs
        (L1 cache → L2 BM25 → L3 web fallback).  When False the web fallback
        is suppressed and only the local library (L2 BM25) is queried.  This is
        used once the per-attempt web-search budget is exhausted.
    """
    if allow_web:
        provider = get_search_provider()
        results = await provider.search(query, k=k)
        result_dicts = [
            {
                "paper_id": item.paper_id or _url_to_paper_id(item.url),
                "title": item.title,
                "url": item.url,
                "snippet": item.snippet,
            }
            for item in results
        ]
    else:
        # Local-only path: bypass web fallback entirely
        from library.searcher import search_papers
        hits = search_papers(query, k=k)
        result_dicts = [
            {
                "paper_id": h.paper_id,
                "title": h.title,
                "url": "",
                "snippet": h.snippet,
            }
            for h in hits
        ]

    for item in result_dicts:
        pid = item["paper_id"]
        if pid:
            save_paper(
                paper_id=pid,
                title=item["title"],
                content=item["snippet"],
                source_type=SourceType.web.value if allow_web else SourceType.citation.value,
                level=PaperLevel.L0,
            )
    return json.dumps(result_dicts)


async def _exec_browse(url: str) -> str:
    """Browse a URL and return its content.  Also persists to the local library as L1."""
    provider = get_browse_provider()
    content = await provider.browse(url)
    pid = _url_to_paper_id(url)
    # Save as L1 — full page text
    save_paper(
        paper_id=pid,
        title=url,
        content=content[:4000],  # cap to avoid bloated files
        source_type=SourceType.web.value,
        level=PaperLevel.L1,
    )
    return content


async def _exec_fetch_l1(paper_id: str, url: Optional[str]) -> str:
    """Fetch L1 content from library; fall back to browsing if absent."""
    from library import load_paper_section

    content = load_paper_section(paper_id, PaperLevel.L1)
    if content:
        return content

    if url:
        logger.info("fetch_l1: L1 not in library for %s; browsing %s", paper_id, url)
        content = await _exec_browse(url)
        return content

    # Try L0 as a last resort
    l0 = load_paper_section(paper_id, PaperLevel.L0)
    if l0:
        return f"[L1 unavailable; L0 summary follows]\n{l0}"

    return f"[No content found for paper_id={paper_id!r}]"


def _url_to_paper_id(url: str) -> str:
    """Generate a stable paper_id from a URL (sanitise non-alphanumeric chars)."""
    import hashlib
    import re

    sanitised = re.sub(r"[^a-zA-Z0-9_]", "_", url)[:60]
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    return f"web_{sanitised}_{h}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run(
    ksq: KSQ,
    context_papers: Optional[List[RouterResult]] = None,
) -> dict:
    """
    Execute a full search loop for *ksq*.

    Parameters
    ----------
    ksq:
        The KSQ to answer.
    context_papers:
        Optional list of RouterResult objects (L0 summaries) to inject as
        initial context (≤5 papers).

    Returns
    -------
    dict:
        .. code-block:: python

            {
                "success": bool,
                "searched_papers": [{"paper_id": ..., "title": ..., "url": ...}],
                "reasoning": str,
                "should_deep_read": [paper_id, ...],
                "signal_done": Optional[dict],   # KSQDonePayload fields
            }
    """
    cfg = config.AGENT_CONFIG["search_agent"]
    model: str = cfg["model"]
    temperature: float = float(cfg.get("temperature", 0.5))
    max_tokens: int = int(cfg.get("max_tokens", 2048))
    max_llm_calls: int = int(cfg.get("max_llm_calls", _MAX_ITERATIONS))
    max_web_searches: int = int(cfg.get("max_web_searches_per_attempt", 2))

    # Build initial context from provided papers
    context_str = ""
    if context_papers:
        parts = []
        for rr in context_papers[:5]:
            parts.append(f"- paper_id: {rr.paper_id}\n  {rr.content[:300]}")
        context_str = "## Relevant papers from local library (L0 summaries)\n" + "\n".join(parts) + "\n\n"

    # Build retry context block (injected when this is a retry attempt)
    retry_ctx = ksq.retry_context
    retry_block = ""
    if retry_ctx.records:
        exhausted_q_lines = "\n".join(f"  - {q}" for q in retry_ctx.exhausted_queries) or "  (none)"
        exhausted_u_lines = "\n".join(f"  - {u}" for u in retry_ctx.exhausted_urls) or "  (none)"
        latest_rejection = retry_ctx.latest_rejection or "(not provided)"
        latest_advice = retry_ctx.latest_advice or "(not provided)"
        retry_block = (
            f"## RETRY CONTEXT — Attempt {len(retry_ctx.records) + 1}\n"
            f"This KSQ has been attempted {len(retry_ctx.records)} time(s) without approval.\n\n"
            f"**Exhausted queries (DO NOT repeat these):**\n{exhausted_q_lines}\n\n"
            f"**Exhausted URLs (DO NOT browse these again):**\n{exhausted_u_lines}\n\n"
            f"**Last rejection reason:** {latest_rejection}\n\n"
            f"**Suggested direction for this attempt:** {latest_advice}\n\n"
        )

    user_message = (
        f"## KSQ to answer\n"
        f"id: {ksq.id}\n"
        f"question: {ksq.question}\n\n"
        f"{context_str}"
        f"{retry_block}"
        f"Please search for evidence to answer the above KSQ.  "
        f"Call signal_done when you have sufficient evidence."
    )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    searched_papers: List[dict] = []
    should_deep_read: List[str] = []
    signal_done_payload: Optional[dict] = None
    reasoning_parts: List[str] = []
    # Track what this attempt actually searched/browsed (for RetryContext)
    this_attempt_queries: List[str] = []
    this_attempt_urls: List[str] = []
    # Web-search budget tracker (local/L2 searches are always free)
    web_search_count: int = 0

    for iteration in range(max_llm_calls):
        # ── Synthesis phase: last LLM call is signal_done-only ────────────
        is_synthesis = (iteration == max_llm_calls - 1)
        if is_synthesis:
            messages.append({
                "role": "user",
                "content": (
                    "Search budget exhausted. You MUST now call signal_done "
                    "using the evidence gathered above. "
                    "If direct evidence was insufficient, set confidence ≤ 0.4 "
                    "and add explicit boundary_declarations describing what "
                    "could not be found and why."
                ),
            })
            active_tools = [t for t in _SEARCH_TOOLS if t["function"]["name"] == "signal_done"]
        else:
            active_tools = _SEARCH_TOOLS

        result = await call_llm(
            model=model,
            messages=messages,
            tools=active_tools,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        if result["finish_reason"] == "error":
            logger.error("Search Agent LLM call failed: %s", result["error"])
            break

        # Append assistant message to conversation
        assistant_msg: Dict[str, Any] = {"role": "assistant", "content": result["content"] or ""}
        if result["tool_calls"]:
            assistant_msg["tool_calls"] = result["tool_calls"]
        messages.append(assistant_msg)

        if result["content"]:
            reasoning_parts.append(result["content"])

        tool_calls = result.get("tool_calls", [])
        if not tool_calls:
            # LLM gave a text response with no tools — treat as done
            break

        # Process each tool call
        for tc in tool_calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"]["arguments"])
            except json.JSONDecodeError:
                args = {}

            tool_result_str: str
            if name == "search":
                query_str = args.get("query", "")
                if query_str and query_str not in this_attempt_queries:
                    this_attempt_queries.append(query_str)
                # Web budget gate: once exhausted, fall back to local-only
                allow_web = web_search_count < max_web_searches
                tool_result_str = await _exec_search(
                    query=query_str,
                    k=int(args.get("k", 5)),
                    allow_web=allow_web,
                )
                if allow_web:
                    web_search_count += 1
                else:
                    # Prepend a note so the agent knows web was suppressed
                    tool_result_str = (
                        "[Web search budget exhausted — local library results only]\n"
                        + tool_result_str
                    )
                # Record what was found (strip any prepended note before parsing)
                try:
                    json_part = tool_result_str[tool_result_str.index("["):]
                    found = json.loads(json_part)
                    searched_papers.extend(found)
                    for p in found:
                        if p.get("paper_id"):
                            should_deep_read.append(p["paper_id"])
                except (json.JSONDecodeError, ValueError):
                    pass

            elif name == "browse":
                url_str = args.get("url", "")
                if url_str and url_str not in this_attempt_urls:
                    this_attempt_urls.append(url_str)
                tool_result_str = await _exec_browse(url=url_str)

            elif name == "fetch_l1":
                url_str = args.get("url")
                if url_str and url_str not in this_attempt_urls:
                    this_attempt_urls.append(url_str)
                tool_result_str = await _exec_fetch_l1(
                    paper_id=args.get("paper_id", ""),
                    url=url_str,
                )

            elif name == "signal_done":
                signal_done_payload = {
                    "ksq_id": ksq.id,
                    "answer": args.get("answer", ""),
                    "confidence": float(args.get("confidence", 0.0)),
                    "evidence": args.get("evidence", []),
                    "reasoning_summary": args.get("reasoning_summary", ""),
                    "boundary_declarations": args.get("boundary_declarations", []),
                    # Carry search footprint for RetryContext accumulation
                    "searched_queries": list(this_attempt_queries),
                    "browsed_urls": list(this_attempt_urls),
                }
                tool_result_str = "signal_done acknowledged."
            else:
                tool_result_str = f"Unknown tool: {name}"
                logger.warning("Search Agent called unknown tool: %s", name)

            # Append tool result message
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": tool_result_str[:2000],  # cap per-message size
                }
            )

        if signal_done_payload is not None:
            break  # Search agent has finished

    return {
        "success": True,
        "searched_papers": searched_papers,
        "reasoning": "\n".join(reasoning_parts),
        "should_deep_read": list(dict.fromkeys(should_deep_read)),  # deduplicate, preserve order
        "signal_done": signal_done_payload,
        # Always carry footprint so main loop can build RetryContext even when
        # signal_done was not reached (agent hit MAX_ITERATIONS).
        "searched_queries": list(this_attempt_queries),
        "browsed_urls": list(this_attempt_urls),
    }
