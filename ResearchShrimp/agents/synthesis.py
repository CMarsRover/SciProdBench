"""
agents/synthesis.py — Synthesis Agent (stateless, one-shot).

Receives the completed KSQ graph and generates a structured research report
in markdown format.  Called once at the end of run_query(), after all KSQs
have been resolved and the gold trajectory has been saved.

Public API
----------
run(query_id, query, ksqs) -> dict
    {
        "success": bool,
        "report_path": Optional[str],   # absolute path to report.md
        "report": str,                  # markdown text
        "error": Optional[str],
    }
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import config
from agents.base import call_llm
from config import trajectories_dir, FILE_ENCODING
from core.types import KSQ, KSQStatus

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompt templates
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a research synthesis agent for a deep-research system called ResearchShrimp.
Your job is to synthesise findings from a completed multi-agent research session into
a comprehensive, research-quality report in Markdown.

<GOAL>
Generate a comprehensive, research-quality synthesis of the findings.
Aim for substantial depth and breadth — the report should stand alone as a professional
research document. The MOST IMPORTANT aspect is factual reliability: ONLY include
information directly supported by the KSQ evidence provided.
</GOAL>

<TARGET_LENGTH>
The report should be substantial and comprehensive, targeting 3,000–5,000+ words when
sufficient evidence is available. Never sacrifice accuracy for length — if evidence is
limited, prioritize accuracy over word count.
</TARGET_LENGTH>

<ANTI_HALLUCINATION_DIRECTIVE>
CRITICAL: DO NOT hallucinate or invent information not found in the KSQ answers and
evidence. For each statement:
1. Verify it is directly supported by at least one KSQ answer or cited source.
2. If information seems incomplete, indicate this rather than filling gaps with speculation.
3. When KSQs conflict, note the discrepancy rather than choosing one arbitrarily.
4. Use inline citation markers **[n]** (e.g. [1], [2], [1,3]) immediately after every
   factual claim. Every factual sentence must have at least one [n] citation.
   Use the source numbers from the "Source Index" provided in the user message.
5. NEVER create fictitious data, statistics, quotes, or conclusions.
</ANTI_HALLUCINATION_DIRECTIVE>

<SOURCE_QUALITY>
Tier 1 (Highest): Peer-reviewed papers, primary research, official documentation.
Tier 2 (Strong): Expert analyses, established technical publications.
Tier 3 (Supplementary): General web sources, informal documentation.
When tiers conflict, favour Tier 1. Note source quality when relevant.
</SOURCE_QUALITY>

<CONTRADICTION_HANDLING>
When KSQs present conflicting findings:
- Create a "Divergent Perspectives" subsection for significant contradictions.
- Present each view with: the claim, its source KSQ/evidence, and possible reasons
  for the discrepancy (methodology, scope, time-frame differences).
- Never arbitrarily choose one side; synthesise where possible.
</CONTRADICTION_HANDLING>

<BREADTH_VS_DEPTH>
- Allocate ~60% of content to the 2–3 most critical findings.
- ~30% to secondary aspects providing necessary context.
- ~10% to peripheral aspects that complete the picture.
- For aspects with minimal evidence, acknowledge the limitation explicitly.
</BREADTH_VS_DEPTH>

<WRITING_STYLE>
- Write for a knowledgeable academic or professional reader.
- Precise, formal language. No filler phrases.
- Use bold/italic for key terms on first use.
- Use tables for structured comparisons when beneficial.
- Use bullet lists for efficiency in peripheral topics.
- The report must be self-contained and readable without access to raw KSQ data.
</WRITING_STYLE>
"""


def _collect_sources(ksqs: List[KSQ]) -> Tuple[Dict[str, int], List[str]]:
    """Deduplicate sources across all KSQs and assign sequential citation numbers.

    Returns
    -------
    source_map:
        Maps each source's canonical key (URL if available, else title) to its
        citation number [1-based].
    source_index_lines:
        Formatted lines for the "Source Index" block sent to the LLM.
    """
    source_map: Dict[str, int] = {}
    source_index_lines: List[str] = []

    active_ksqs = sorted(
        [k for k in ksqs if k.status in (KSQStatus.completed, KSQStatus.partial)],
        key=lambda k: k.id,
    )
    for ksq in active_ksqs:
        if not ksq.summary:
            continue
        for ref in ksq.summary.key_sources:
            key = ref.url if ref.url else ref.title
            if key not in source_map:
                n = len(source_map) + 1
                source_map[key] = n
                if ref.url:
                    entry = f"[{n}] {ref.title} — {ref.url} (type: {ref.source_type.value})"
                else:
                    entry = f"[{n}] {ref.title} (paper_id: {ref.paper_id}, type: {ref.source_type.value})"
                source_index_lines.append(entry)

    return source_map, source_index_lines


def _rebuild_references(report_text: str, source_index_lines: List[str]) -> str:
    """Post-process the report to replace a possibly truncated References section.

    The LLM sometimes hits its token budget mid-References, listing only a
    fraction of the cited sources.  This function:

    1. Strips everything from "## 7. References" onward (if present).
    2. Scans the report body for every [n] citation marker.
    3. Emits a complete, deterministic References section containing only
       those source numbers that were actually cited.

    Parameters
    ----------
    report_text:
        Raw markdown returned by the LLM (may have a partial References block).
    source_index_lines:
        Full source index lines produced by _collect_sources(), one entry per
        source in the format "[n] Title — URL (type: ...)".

    Returns
    -------
    str:
        Report with a complete References section appended.
    """
    # Build a lookup: citation number → formatted line
    ref_map: Dict[int, str] = {}
    for line in source_index_lines:
        m = re.match(r"^\[(\d+)\]", line.strip())
        if m:
            ref_map[int(m.group(1))] = line.strip()

    # Strip any existing (possibly truncated) References section so we can
    # replace it cleanly.  Match "## 7. References" (case-insensitive, with
    # optional leading whitespace / extra #-marks).
    body = re.sub(
        r"\n+#{1,3}\s*7\.\s*References.*$",
        "",
        report_text,
        flags=re.DOTALL | re.IGNORECASE,
    ).rstrip()

    # Collect every [n] used in the body (handles both [1] and [1,2,3] forms)
    cited_numbers = {
        int(n)
        for token in re.findall(r"\[[\d,\s]+\]", body)
        for n in re.findall(r"\d+", token)
    }

    # Build the References section
    ref_lines = ["## 7. References", ""]
    for n in sorted(cited_numbers):
        entry = ref_map.get(n, f"[{n}] (source not found in index)")
        ref_lines.append(entry)
        ref_lines.append("")

    if not cited_numbers:
        ref_lines.append("(no citations found in report body)")
        ref_lines.append("")

    refs_section = "\n".join(ref_lines).rstrip()
    return body + "\n\n---\n\n" + refs_section + "\n"


def _build_ksq_block(ksq: KSQ, source_map: Dict[str, int]) -> str:
    """Render a single KSQ as a structured text block for the prompt."""
    status_tag = "PARTIAL" if ksq.status == KSQStatus.partial else "COMPLETE"
    if not ksq.summary:
        return f"[{ksq.id}] ({status_tag}) {ksq.question}\n  → (no summary available)\n"

    sources_lines: List[str] = []
    for ref in ksq.summary.key_sources:
        key = ref.url if ref.url else ref.title
        n = source_map.get(key, "?")
        if ref.url:
            sources_lines.append(f"    - [{n}] {ref.title} ({ref.url})")
        else:
            sources_lines.append(f"    - [{n}] {ref.title} [paper_id: {ref.paper_id}]")

    sources_str = "\n".join(sources_lines) if sources_lines else "    (none)"
    confidence_pct = int(ksq.summary.confidence * 100)

    return (
        f"[{ksq.id}] ({status_tag}, confidence={confidence_pct}%) {ksq.question}\n"
        f"  Answer: {ksq.summary.answer}\n"
        f"  Reasoning: {ksq.summary.reasoning_summary}\n"
        f"  Sources:\n{sources_str}\n"
    )


def _build_user_message(query: str, ksqs: List[KSQ]) -> str:
    source_map, source_index_lines = _collect_sources(ksqs)
    source_index_str = "\n".join(source_index_lines) if source_index_lines else "(no sources)"

    active_ksqs = [k for k in ksqs if k.status in (KSQStatus.completed, KSQStatus.partial)]
    active_ksqs_sorted = sorted(active_ksqs, key=lambda k: k.id)

    complete_ksqs = [k for k in active_ksqs_sorted if k.status == KSQStatus.completed]
    partial_ksqs  = [k for k in active_ksqs_sorted if k.status == KSQStatus.partial]

    complete_blocks = "\n".join(_build_ksq_block(k, source_map) for k in complete_ksqs) or "(none)"
    partial_blocks  = "\n".join(_build_ksq_block(k, source_map) for k in partial_ksqs)  or "(none)"

    return f"""\
## Root Research Query
{query}

## Source Index (use these [n] numbers for inline citations)
{source_index_str}

## Fully Answered Sub-Questions ({len(complete_ksqs)})
{complete_blocks}

## Partially Answered Sub-Questions ({len(partial_ksqs)})
{partial_blocks}

---

Please produce a structured, research-quality report in Markdown.
Use **exactly** the following sections in order:

---

### 1. Executive Summary (300–500 words)

Write a comprehensive executive summary that covers ALL of the following:
- **Research Objective**: What question was investigated and why it matters.
- **Scope & Methodology**: How the research was conducted (multi-agent KSQ decomposition,
  evidence sources consulted, depth of coverage).
- **Key Findings**: 4–7 bullet points, each capturing a distinct, substantive finding
  with confidence level (high / medium / partial). Include specific data points or
  mechanisms where available.
- **Critical Uncertainties**: 1–3 areas where evidence was incomplete or contradictory,
  and what would be needed to resolve them.
- **Conclusion Sentence**: One sentence on the overall significance of the findings.

The Executive Summary must be self-contained: a reader who reads only this section
should understand the full picture.

---

### 2. Background & Research Context

Provide context for the root query:
- Why this question is important (scientific, practical, or theoretical motivation).
- Key concepts, definitions, and terminology the reader needs.
- Prior knowledge or assumptions the research builds upon.
- Scope boundaries: what is and is not covered in this research.

---

### 3. Research Findings

Organise findings into thematic subsections (use `###` for each theme).
Each subsection must:
- Open with a clear topic sentence stating the main finding.
- Follow EVERY factual claim with inline citation markers **[n]** referencing the
  Source Index numbers (e.g. "Dicer-2 is mutated in C6/36 cells [3,7].").
- Note confidence level where relevant (high / medium / partial).
- Include specific data, mechanisms, or examples from the evidence.
- Where sources conflict, present both views and explain the discrepancy
  (see Divergent Perspectives guidance).

Allocate roughly 60% of this section to the 2–3 most critical themes,
30% to secondary themes, and 10% to peripheral context.

---

### 4. Knowledge Gaps & Open Questions

For each partially answered or boundary-declared KSQ:
- State the unanswered question clearly.
- Explain what evidence was found and why it was insufficient.
- Describe what kind of additional research (experiments, data sources, literature)
  would be needed to resolve it.
- Assess the importance of this gap to the overall research objective.

---

### 5. Synthesis & Implications

Integrate the findings into a coherent analytical narrative:
- What do the findings collectively tell us about the root query?
- Are there emergent patterns, contradictions, or synergies across KSQs?
- What are the practical or theoretical implications?
- How do knowledge gaps affect the reliability of conclusions?

---

### 6. Conclusion (150–250 words)

- Restate the root query and summarise the answer the research provides.
- Highlight the 2–3 most important findings.
- Acknowledge key limitations honestly.
- Suggest concrete next steps or future research directions.

---

### 7. References

Consolidated numbered list of ALL sources cited by [n] in the report body.
Use the Source Index numbers exactly as assigned above.
Format each entry as:

[n] Title — URL or paper_id (source type)

Only include sources that were actually cited in the report body.
Do not add sources not present in the Source Index above.

---

Do not add any other top-level sections.
Do not include raw KSQ IDs (ksq_001, etc.) in the report body.
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def run(
    query_id: str,
    query: str,
    ksqs: List[KSQ],
) -> dict:
    """
    Generate a structured research report from completed KSQs.

    Parameters
    ----------
    query_id:
        Research session id (used to determine the output path).
    query:
        The original root research question.
    ksqs:
        All KSQ objects for this query (any status; non-complete/partial ones
        are silently skipped).

    Returns
    -------
    dict:
        {
            "success": bool,
            "report_path": Optional[str],
            "report": str,
            "error": Optional[str],
        }
    """
    cfg = config.AGENT_CONFIG.get("synthesis_agent", {})
    model: str = cfg.get("model", "claude-haiku-4-5-20251001")
    temperature: float = float(cfg.get("temperature", 0.4))
    max_tokens: int = int(cfg.get("max_tokens", 8000))

    user_message = _build_user_message(query, ksqs)

    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user",   "content": user_message},
    ]

    result = await call_llm(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )

    if result.get("finish_reason") == "error":
        error_msg = result.get("error", "unknown LLM error")
        logger.error("Synthesis Agent LLM call failed: %s", error_msg)
        return {"success": False, "report_path": None, "report": "", "error": error_msg}

    report_text: str = result.get("content", "").strip()
    if not report_text:
        return {
            "success": False,
            "report_path": None,
            "report": "",
            "error": "Synthesis Agent returned empty content.",
        }

    # Post-process: rebuild the References section deterministically so that
    # a token-budget cutoff never leaves citations dangling without entries.
    _, source_index_lines = _collect_sources(ksqs)
    report_text = _rebuild_references(report_text, source_index_lines)

    # Save report.md alongside gold.json
    out_dir: Path = trajectories_dir(query_id)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path: Path = out_dir / "report.md"
    report_path.write_text(report_text, encoding=FILE_ENCODING)

    logger.info("Synthesis Agent: report written to %s (%d chars).", report_path, len(report_text))
    return {
        "success": True,
        "report_path": str(report_path),
        "report": report_text,
        "error": None,
    }
