"""
library/searcher.py — High-level search interface over the local paper library.

Combines LibraryIndex (BM25 ranking) with store.py (content loading) to
return SearchHit objects ready for use by agents.

Public API
----------
search_papers(query, k) -> List[SearchHit]
"""

from __future__ import annotations

import logging
from typing import List

from library.index import get_index
from library.store import load_paper_metadata, load_paper_section
from library.types import PaperLevel, SearchHit

logger = logging.getLogger(__name__)


def search_papers(query: str, k: int = 5) -> List[SearchHit]:
    """
    Search the local library for papers relevant to *query*.

    Returns up to *k* :class:`SearchHit` objects ordered by BM25 score
    (descending).  Papers with score 0 are excluded.

    The snippet is taken from the L0 section of each paper (first 300 chars).
    """
    index = get_index()
    ranked = index.search(query, k=k)

    hits: List[SearchHit] = []
    for paper_id, score in ranked:
        meta = load_paper_metadata(paper_id) or {}
        title = meta.get("title", paper_id)
        source_type = meta.get("source_type", "unknown")

        l0 = load_paper_section(paper_id, PaperLevel.L0) or ""
        snippet = l0[:300].rstrip()
        if len(l0) > 300:
            snippet += "…"

        hits.append(
            SearchHit(
                paper_id=paper_id,
                title=title,
                score=score,
                snippet=snippet,
                source_type=source_type,
            )
        )

    logger.debug(
        "search_papers(%r, k=%d): %d hits (index size=%d)",
        query, k, len(hits), index.corpus_size(),
    )
    return hits
