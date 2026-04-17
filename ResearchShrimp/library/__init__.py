"""
library/__init__.py — Unified public API for the local paper library.

The local library is the single source of truth for paper content.
It is separate from the memory/ module which handles cross-query knowledge
(ksq_answers, search_patterns).

Usage
-----
    from library import save_paper, search_papers, route_paper
    from library import PaperLevel, SourceType, SearchHit, RouterResult

Key responsibilities
--------------------
- Store paper content at three detail levels (L0 / L1 / L2)
- Index papers with BM25 for fast, high-quality local retrieval
- Route paper content to agents within a token budget
- Expand automatically when Search Agent finds new web papers

The library grows across queries; source_type marks provenance:
    seed        — initial seed papers from EU graph
    citation    — papers cited in seed paper EU graph
    accumulated — papers found during previous queries
    web         — papers discovered by Search Agent during web search
"""

from __future__ import annotations

from typing import List, Optional

from library.index import get_index
from library.router import get_context_papers, route_paper
from library.searcher import search_papers
from library.store import (
    has_paper_level,
    list_paper_ids,
    load_paper_metadata,
    load_paper_section,
    save_paper as _store_save_paper,
    touch_last_accessed,
)
from library.types import PaperLevel, RouterResult, SearchHit, SourceType

__all__ = [
    # Types
    "PaperLevel",
    "SourceType",
    "SearchHit",
    "RouterResult",
    # Write
    "save_paper",
    # Read / search
    "search_papers",
    "get_context_papers",
    "route_paper",
    "load_paper_section",
    "has_paper_level",
    "load_paper_metadata",
    "list_paper_ids",
    "touch_last_accessed",
]


def save_paper(
    paper_id: str,
    title: str,
    content: str,
    source_type: str,
    level: PaperLevel = PaperLevel.L0,
    metadata: Optional[dict] = None,
) -> bool:
    """
    Save paper content and update the BM25 index if a new L0 section was written.

    Returns True if a new section was written, False if it was already present.
    """
    wrote = _store_save_paper(
        paper_id=paper_id,
        title=title,
        content=content,
        source_type=source_type,
        level=level,
        metadata=metadata,
    )
    # Only update the search index when L0 content is new — that is what the
    # BM25 index is built from (title + abstract).
    if wrote and level == PaperLevel.L0:
        get_index().add_document(paper_id, title, content)
    return wrote
