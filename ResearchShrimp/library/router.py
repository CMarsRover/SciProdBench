"""
library/router.py — Token-budget-aware paper content routing.

Reads from the local paper library (.research/library/papers/) and returns
paper content at the requested detail level, truncated to a token budget.

Replaces memory/router.py.  The only functional change is the storage path:
  OLD: .research/memory/papers/
  NEW: .research/library/papers/

Public API
----------
route_paper(paper_id, requested_level, budget) -> RouterResult
"""

from __future__ import annotations

import logging
from typing import List, Optional

from config import TOKEN_BUDGET
from library.store import load_paper_section
from library.types import PaperLevel, RouterResult

logger = logging.getLogger(__name__)

_LEVEL_ORDER: List[PaperLevel] = [PaperLevel.L0, PaperLevel.L1, PaperLevel.L2]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _token_estimate(text: str) -> int:
    return int(len(text.split()) * 1.3)


def _truncate_to_budget(text: str, budget: int) -> str:
    words = text.split()
    word_limit = int(budget / 1.3)
    if len(words) <= word_limit:
        return text
    return " ".join(words[:word_limit])


def _best_available_level(
    paper_id: str, requested: PaperLevel
) -> Optional[tuple[PaperLevel, str]]:
    """
    Return ``(actual_level, content)`` at or below *requested*.
    Falls back to lower levels if the requested one is unavailable.
    """
    requested_idx = _LEVEL_ORDER.index(requested)
    for level in reversed(_LEVEL_ORDER[: requested_idx + 1]):
        content = load_paper_section(paper_id, level)
        if content is not None:
            return level, content
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def route_paper(
    paper_id: str,
    requested_level: PaperLevel,
    budget: int,
) -> RouterResult:
    """
    Return a :class:`RouterResult` for *paper_id* at *requested_level*,
    truncated to *budget* tokens.

    Falls back to the highest available level below *requested_level* if the
    requested level has not been fetched yet.

    Raises
    ------
    FileNotFoundError
        If the paper is not in the library at all.
    ValueError
        If the paper file exists but contains no section content.
    """
    from library.store import _paper_path  # avoid circular import at module level

    path = _paper_path(paper_id)
    if not path.exists():
        raise FileNotFoundError(
            f"Paper not found in local library: paper_id={paper_id!r}"
        )

    result = _best_available_level(paper_id, requested_level)
    if result is None:
        raise ValueError(f"No content found for paper_id={paper_id!r}")

    actual_level, content = result
    truncated = _truncate_to_budget(content, budget)
    return RouterResult(
        paper_id=paper_id,
        level=actual_level,
        content=truncated,
        token_estimate=_token_estimate(truncated),
    )


def get_context_papers(query: str, k: int = 5) -> List[RouterResult]:
    """
    Return up to *k* RouterResult objects (at L0) for papers most relevant
    to *query*, using BM25 search.

    This is a convenience wrapper combining search + route for agents that
    need pre-fetched context without a separate search step.
    """
    from library.searcher import search_papers

    budget = TOKEN_BUDGET.get("router_l0_per_paper", 200)
    hits = search_papers(query, k=k)
    results: List[RouterResult] = []
    for hit in hits:
        try:
            rr = route_paper(hit.paper_id, PaperLevel.L0, budget)
            results.append(rr)
        except (FileNotFoundError, ValueError):
            logger.warning("route_paper: skipping missing paper %s", hit.paper_id)
    return results
