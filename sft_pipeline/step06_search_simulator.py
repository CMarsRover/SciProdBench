# step06_search_simulator.py
"""
Simulated Search Environment for SFT Pipeline.

Core function: given a search query and paper pool,
use LLM (or keyword matching) to simulate which papers
a real search engine would return.

This is the key component that enables multi-round search simulation
without requiring actual search API access.
"""

import json
import logging
import re
from typing import Dict, List, Set, Tuple, Optional
from collections import defaultdict

from llm_client import call_llm_json
from prompts import SEARCH_SIMULATION_SYSTEM, SEARCH_SIMULATION_USER

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────
# Paper Pool Representation
# ─────────────────────────────────────────

class SearchablePaper:
    """A paper in the search pool with pre-computed features."""

    def __init__(self, ref_id: str, title: str, abstract: str,
                 is_gt: bool, true_dimension: str, noise_tier: str,
                 citation_type: str = ""):
        self.ref_id       = ref_id
        self.title        = title.strip()
        self.abstract     = abstract.strip()[:300]
        self.is_gt        = is_gt
        self.dimension    = true_dimension
        self.noise_tier   = noise_tier
        self.citation_type = citation_type

        # Pre-compute word set for fast keyword matching
        combined = (title + " " + abstract).lower()
        self.word_set = set(
            re.sub(r'[^\w\s]', ' ', combined).split()
        )

    def to_snippet(self) -> str:
        """Format for display in search results."""
        snippet = self.abstract[:150] + "..." if len(self.abstract) > 150 else self.abstract
        return f"[{self.ref_id}] {self.title}\n  Snippet: {snippet}"


# ─────────────────────────────────────────
# Keyword-based Search Simulator (fast, no LLM)
# ─────────────────────────────────────────

def _tokenize_query(query: str) -> Set[str]:
    """Extract meaningful keywords from query string."""
    # Remove common stop words
    STOP_WORDS = {
        'a', 'an', 'the', 'in', 'of', 'and', 'or', 'for', 'to', 'is',
        'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had',
        'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may',
        'might', 'can', 'with', 'by', 'from', 'at', 'on', 'as', 'this',
        'that', 'which', 'what', 'how', 'when', 'where', 'who', 'between',
        'among', 'during', 'including', 'until', 'against', 'across',
        'without', 'within', 'through', 'about', 'following', 'over',
        'into', 'while',
    }
    tokens = set(
        re.sub(r'[^\w\s]', ' ', query.lower()).split()
    )
    return tokens - STOP_WORDS


def keyword_search(
    query: str,
    papers: List[SearchablePaper],
    top_k: int = 8,
    min_overlap: int = 2,
) -> List[Tuple[SearchablePaper, float]]:
    """
    Fast keyword-based search simulation.
    Returns (paper, relevance_score) pairs sorted by score.
    """
    query_words = _tokenize_query(query)
    if not query_words:
        return []

    results = []
    for paper in papers:
        overlap = len(query_words & paper.word_set)
        if overlap >= min_overlap:
            # Score: overlap ratio + title bonus
            title_words = set(re.sub(r'[^\w\s]', ' ', paper.title.lower()).split())
            title_overlap = len(query_words & title_words)
            score = overlap / len(query_words) + 0.3 * (title_overlap / max(1, len(query_words)))
            results.append((paper, min(score, 1.0)))

    results.sort(key=lambda x: -x[1])
    return results[:top_k]


# ─────────────────────────────────────────
# LLM-based Search Simulator (accurate, slower)
# ─────────────────────────────────────────

def llm_search(
    query: str,
    target_dimension: str,
    papers: List[SearchablePaper],
    top_k: int = 8,
    use_cache: bool = True,
) -> List[Tuple[SearchablePaper, float]]:
    """
    LLM-based search simulation.
    Uses LLM to judge which papers genuinely match the query.
    Only called when keyword search results are uncertain.
    """
    # Build pool text (truncated for LLM context)
    pool_lines = []
    for p in papers[:60]:  # cap at 60 for LLM context
        pool_lines.append(p.to_snippet())
    pool_text = "\n\n".join(pool_lines)

    paper_id_map = {p.ref_id: p for p in papers}

    result = call_llm_json(
        system_prompt=SEARCH_SIMULATION_SYSTEM,
        user_prompt=SEARCH_SIMULATION_USER.format(
            query=query,
            target_dimension=target_dimension,
            pool_size=len(papers),
            pool_text=pool_text[:6000],
        ),
        default={
            "retrieved_ref_ids": [],
            "relevance_scores": {},
            "retrieval_rationale": "LLM simulation failed",
        },
        use_cache=use_cache,
    )

    retrieved = []
    for ref_id in result.get("retrieved_ref_ids", [])[:top_k]:
        if ref_id in paper_id_map:
            score = result.get("relevance_scores", {}).get(ref_id, 0.7)
            retrieved.append((paper_id_map[ref_id], float(score)))

    retrieved.sort(key=lambda x: -x[1])
    return retrieved


# ─────────────────────────────────────────
# Hybrid Search Simulator
# ─────────────────────────────────────────

class SearchSimulator:
    """
    Simulates a real search environment.

    Strategy:
      1. Keyword search for fast candidate selection
      2. Optionally refine with LLM for borderline cases
      3. Track which papers have been "seen" to avoid exact duplicates
         across rounds (new rounds can still find them via different queries)
    """

    def __init__(
        self,
        papers: List[SearchablePaper],
        use_llm: bool = True,
        llm_threshold: float = 0.3,  # only use LLM if keyword score in (0.15, 0.5)
        noise_injection_rate: float = 0.25,  # fraction of results that are noise
    ):
        self.papers = papers
        self.use_llm = use_llm
        self.llm_threshold = llm_threshold
        self.noise_injection_rate = noise_injection_rate

        # Separate GT and noise papers for controlled injection
        self.gt_papers    = [p for p in papers if p.is_gt]
        self.noise_papers = [p for p in papers if not p.is_gt]

        # Track retrieved papers per query (for dedup within round)
        self.seen_in_session: Set[str] = set()

    def reset_session(self):
        """Reset between different sample assemblies."""
        self.seen_in_session.clear()

    def search(
        self,
        query: str,
        target_dimension: str,
        top_k: int = 8,
        allow_seen: bool = True,
    ) -> List[SearchablePaper]:
        """
        Simulate one search query execution.

        Returns list of SearchablePaper results (mix of GT and noise).
        The model only sees title + snippet, not is_gt/_dimension fields.
        """
        # Step 1: Keyword search on full pool
        kw_results = keyword_search(query, self.papers, top_k=top_k * 2)

        # Separate into confident (high score) and uncertain (borderline)
        confident  = [(p, s) for p, s in kw_results if s >= 0.4]
        borderline = [(p, s) for p, s in kw_results if 0.15 <= s < 0.4]

        # Step 2: LLM for borderline cases (if enabled and there are borderline)
        if self.use_llm and borderline:
            borderline_papers = [p for p, _ in borderline]
            llm_results = llm_search(
                query, target_dimension, borderline_papers,
                top_k=top_k, use_cache=True,
            )
            # Merge: LLM results that weren't already in confident
            confident_ids = {p.ref_id for p, _ in confident}
            for p, s in llm_results:
                if p.ref_id not in confident_ids:
                    confident.append((p, s * 0.9))

        # Step 3: Sort and select top_k GT results
        confident.sort(key=lambda x: -x[1])
        selected_gt = [p for p, s in confident if p.is_gt][:int(top_k * 0.75)]

        # Step 4: Inject controlled noise
        n_noise = max(1, int(len(selected_gt) * self.noise_injection_rate))
        # Pick noise papers that are topically close (keyword overlap)
        noise_candidates = keyword_search(query, self.noise_papers, top_k=n_noise * 3)
        injected_noise = [p for p, _ in noise_candidates[:n_noise]]

        # Step 5: Combine and shuffle
        all_results = selected_gt + injected_noise

        # Filter already-seen in session (but allow if allow_seen=True)
        if not allow_seen:
            all_results = [p for p in all_results if p.ref_id not in self.seen_in_session]

        # Mark as seen
        for p in all_results:
            self.seen_in_session.add(p.ref_id)

        return all_results

    def search_round(
        self,
        queries: List[Dict],  # List of SearchQuery dicts
        top_k_per_query: int = 8,
    ) -> List[SearchablePaper]:
        """
        Execute a full search round with multiple queries.
        Deduplicates results across queries within the round.
        """
        seen_this_round: Set[str] = set()
        round_results: List[SearchablePaper] = []

        for query_dict in queries:
            query_text = query_dict["query_text"]
            target_dim = query_dict.get("target_dimension", "")

            results = self.search(query_text, target_dim, top_k=top_k_per_query)
            for paper in results:
                if paper.ref_id not in seen_this_round:
                    seen_this_round.add(paper.ref_id)
                    round_results.append(paper)

        logger.debug(
            f"  Round search: {len(queries)} queries → "
            f"{len(round_results)} unique results "
            f"({sum(1 for p in round_results if p.is_gt)} GT, "
            f"{sum(1 for p in round_results if not p.is_gt)} noise)"
        )
        return round_results


# ─────────────────────────────────────────
# Result Formatter (for prompts)
# ─────────────────────────────────────────

def format_results_for_prompt(papers: List[SearchablePaper]) -> str:
    """Format search results as seen by the model (no GT labels)."""
    lines = []
    for i, paper in enumerate(papers):
        snippet = paper.abstract[:180] + "..." if len(paper.abstract) > 180 else paper.abstract
        lines.append(
            f"[R{i+1:02d}] {paper.ref_id}\n"
            f"  Title:   {paper.title}\n"
            f"  Snippet: {snippet}"
        )
    return "\n\n".join(lines)


def format_coverage_for_prompt(
    coverage: Dict[str, Dict],
    dimension_plan: List[Dict],
) -> str:
    """Format current coverage state for prompts."""
    lines = []
    status_icon = {"covered": "✓", "partial": "⚠", "uncovered": "✗"}
    for dim_item in dimension_plan:
        dim = dim_item["name"]
        cov = coverage.get(dim, {})
        status = cov.get("status", "uncovered")
        icon   = status_icon.get(status, "?")
        found  = cov.get("refs_found", 0)
        total  = cov.get("estimated_total", dim_item.get("expected_ref_count", 0))
        lines.append(
            f"  {icon} {dim}: {found}/{total} refs found ({status})"
        )
    return "\n".join(lines)


def compute_global_entropy(coverage: Dict[str, Dict]) -> float:
    """Compute information entropy across all dimensions."""
    if not coverage:
        return 1.0
    score_map = {"covered": 0.0, "partial": 0.5, "uncovered": 1.0}
    total = sum(
        score_map.get(v.get("status", "uncovered"), 1.0)
        for v in coverage.values()
    )
    return round(total / len(coverage), 3)
