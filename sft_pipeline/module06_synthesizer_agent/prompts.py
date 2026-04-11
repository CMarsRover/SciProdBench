"""
Prompt templates (English): guide the LLM to fill in analytical placeholders
in a structured Tree-of-Thought search trace.

New architecture:
  1. build_search_trace()   — deterministically generates the fixed skeleton with PLACEHOLDERs
  2. build_analysis_prompt() — asks the LLM to fill in each placeholder
  3. SYSTEM_PROMPT           — system-level instructions for the LLM
"""

from __future__ import annotations

from .builder import SearchRound, ArticleEntry


# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a rigorous scientific researcher conducting a deep literature review.
You have already executed a series of literature searches (the search trace is provided).
Your task is to fill in the analytical sections of the research trace.

CRITICAL RULES:
1. Fill in EACH placeholder marked as [REFLECTION_PLACEHOLDER_N], [DRILLDOWN_SUMMARY_PLACEHOLDER_N_M],
   [ROUND_SUMMARY_PLACEHOLDER_N], [SYNTHESIS_PLACEHOLDER], and [FINAL_ANSWER_PLACEHOLDER].
2. [REFLECTION_PLACEHOLDER_N]: Based on the search results above it, explain what is still unclear
   or insufficient, and why a deeper search is needed. Reference specific papers by cite key.
   Do NOT mention confidence scores or internal metrics — reason only from the content of the papers.
3. [DRILLDOWN_SUMMARY_PLACEHOLDER_N_M]: Summarize what the drill-down search revealed.
   Start with "From this drill-down: ..."
4. [ROUND_SUMMARY_PLACEHOLDER_N]: Summarize key findings from this search round.
   Start with "From this search: ..."
5. [SYNTHESIS_PLACEHOLDER]: Integrate findings from ALL search rounds into a coherent synthesis.
6. [FINAL_ANSWER_PLACEHOLDER]: Write the complete, well-cited final answer to the research question.
7. Every factual claim MUST be followed by citation keys in square brackets, e.g. [ref_27] or [extra_1].
8. Only cite papers that explicitly appear in the search results. Do NOT fabricate citations.
"""


# ---------------------------------------------------------------------------
# build_search_trace
# ---------------------------------------------------------------------------

def build_search_trace(
    main_query: str,
    search_rounds: list[SearchRound],
) -> str:
    """Generate the fixed skeleton text (deterministic, pipeline-generated).

    The skeleton contains all search results verbatim, plus PLACEHOLDER markers
    for the LLM to fill in.

    Args:
        main_query:    the main research question
        search_rounds: L1-only SearchRound list from ContextBuilder.build()
                       (each L1's drilldown_rounds contains its L2 children)

    Returns:
        Full skeleton string starting with <think> and ending after [FINAL_ANSWER_PLACEHOLDER]
    """
    lines: list[str] = []

    lines.append("<think>")
    lines.append(f"I need to answer: {main_query}")
    lines.append("")

    for l1_sr in search_rounds:
        n = l1_sr.l1_index  # L1 display index (1, 2, 3 ...)

        # --- L1 header ---
        dim_hint = " / ".join(l1_sr.eu_dimensions) if l1_sr.eu_dimensions else "general"
        lines.append(f"## Search Round {n} [{dim_hint}]")
        lines.append(f"Query focus: {l1_sr.query_text or l1_sr.description}")
        lines.append("Search results:")

        for article in l1_sr.articles:
            lines.extend(_format_article_lines(article, indent=""))

        lines.append("")

        if l1_sr.has_drilldown:
            # Insert [Reflection] placeholder before L2 content
            lines.append(f"[REFLECTION_PLACEHOLDER_{n}]")
            lines.append("")

            # --- L2 drilldown rounds ---
            for l2_sr in l1_sr.drilldown_rounds:
                m = l2_sr.l2_index  # L2 index within parent (1, 2 ...)
                l2_dim_hint = " / ".join(
                    l2_sr.eu_dimensions) if l2_sr.eu_dimensions else "general"
                lines.append(
                    f"  ### Search Round {n}.{m} (Drill-down) [{l2_dim_hint}]")
                lines.append(
                    f"  Query focus: {l2_sr.query_text or l2_sr.description}")
                lines.append("  Search results:")

                for article in l2_sr.articles:
                    lines.extend(_format_article_lines(article, indent="  "))

                lines.append("")
                lines.append(f"  [DRILLDOWN_SUMMARY_PLACEHOLDER_{n}_{m}]")
                lines.append("")

        else:
            # No drilldown: only a round summary placeholder
            lines.append(f"[ROUND_SUMMARY_PLACEHOLDER_{n}]")
            lines.append("")

    lines.append("## Synthesis")
    lines.append("[SYNTHESIS_PLACEHOLDER]")
    lines.append("</think>")
    lines.append("")
    lines.append("[FINAL_ANSWER_PLACEHOLDER]")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# build_analysis_prompt
# ---------------------------------------------------------------------------

def build_analysis_prompt(main_query: str, trace_skeleton: str) -> str:
    """Build the prompt that asks the LLM to fill in all placeholders.

    Args:
        main_query:      the main research question
        trace_skeleton:  output of build_search_trace()

    Returns:
        Full user prompt string (English)
    """
    return (
        f"Research Question: {main_query}\n\n"
        "Below is your literature search trace. "
        "Fill in each placeholder with the appropriate analytical content.\n\n"
        f"{trace_skeleton}\n\n"
        "Now fill in all placeholders above. "
        "Output the content for each placeholder in order, "
        "keeping the placeholder marker on its own line before the content."
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _format_article_lines(article: ArticleEntry, indent: str = "") -> list[str]:
    """Format a single article entry as a list of indented lines."""
    lines: list[str] = []

    # Title line with citation type
    if article.citation_type and article.citation_type != "unknown":
        lines.append(
            f'{indent}- [{article.cite_key}] "{article.title}" ({article.citation_type})'
        )
    else:
        lines.append(f'{indent}- [{article.cite_key}] "{article.title}"')

    # Citation context (ref_judgment only)
    if article.citation_context:
        lines.append(f'{indent}  Context: "{article.citation_context}"')

    # Abstract
    if article.abstract:
        lines.append(f"{indent}  Abstract: {article.abstract}")

    return lines
