"""
library/index.py — BM25 index management for the local paper library.

Maintains a BM25Okapi index over all L0 paper content.
The corpus is persisted as .research/library/.bm25_corpus.json so the index
can be rebuilt from disk without re-parsing every paper file on startup.

Index text per paper:
    title (repeated twice for weighting) + space + L0 abstract text

Dependency: rank-bm25  (pip install rank-bm25)
Falls back to Jaccard similarity if rank_bm25 is not installed.

Public API
----------
LibraryIndex         — class that wraps corpus + BM25 instance
get_index()          — module-level singleton accessor
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config import FILE_ENCODING, library_dir

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tokenisation
# ---------------------------------------------------------------------------


def _tokenize(text: str) -> List[str]:
    """Lowercase, strip punctuation (keep hyphens), split on whitespace."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", " ", text)
    return text.split()


# ---------------------------------------------------------------------------
# BM25 availability check
# ---------------------------------------------------------------------------

try:
    from rank_bm25 import BM25Okapi as _BM25Okapi
    _BM25_AVAILABLE = True
except ImportError:  # pragma: no cover
    _BM25_AVAILABLE = False
    logger.warning(
        "rank_bm25 not installed — falling back to Jaccard similarity.  "
        "Install with: pip install rank-bm25"
    )


def _jaccard(a: str, b: str) -> float:
    """Token-level Jaccard similarity (fallback when rank_bm25 absent)."""
    ta = set(a.lower().split())
    tb = set(b.lower().split())
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ---------------------------------------------------------------------------
# LibraryIndex
# ---------------------------------------------------------------------------


class LibraryIndex:
    """
    Wraps a BM25 corpus and provides incremental add + search.

    The corpus is stored as ``{paper_id: indexed_text}`` and persisted to
    ``.research/library/.bm25_corpus.json`` for fast restart.

    Thread-safety: not thread-safe (single-process use only).
    """

    def __init__(self) -> None:
        self._corpus: Dict[str, str] = {}      # paper_id → indexed text
        self._paper_ids: List[str] = []         # ordered list for BM25 lookup
        self._bm25: Optional[object] = None     # BM25Okapi instance
        self._dirty: bool = True                # True = needs rebuild
        self._loaded: bool = False              # True = corpus loaded from disk

    # ---- persistence ----

    @property
    def _corpus_path(self) -> Path:
        return library_dir() / ".bm25_corpus.json"

    def _ensure_loaded(self) -> None:
        """Lazy-load corpus from disk on first access."""
        if self._loaded:
            return
        self._loaded = True
        p = self._corpus_path
        if p.exists():
            try:
                self._corpus = json.loads(p.read_text(encoding=FILE_ENCODING))
                self._dirty = True
                logger.debug("LibraryIndex: loaded %d papers from corpus", len(self._corpus))
            except Exception as exc:
                logger.warning("LibraryIndex: failed to load corpus: %s", exc)
                self._corpus = {}

    def _persist_corpus(self) -> None:
        p = self._corpus_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self._corpus, ensure_ascii=False), encoding=FILE_ENCODING)

    # ---- index management ----

    def _rebuild(self) -> None:
        if not self._corpus:
            self._bm25 = None
            self._paper_ids = []
            self._dirty = False
            return
        self._paper_ids = list(self._corpus.keys())
        tokenized = [_tokenize(text) for text in self._corpus.values()]
        if _BM25_AVAILABLE:
            self._bm25 = _BM25Okapi(tokenized)
        else:
            # Fallback: store tokenized corpus for Jaccard
            self._bm25 = tokenized  # type: ignore[assignment]
        self._dirty = False
        logger.debug("LibraryIndex: rebuilt index for %d papers", len(self._paper_ids))

    def add_document(self, paper_id: str, title: str, text: str) -> None:
        """
        Add or update *paper_id* in the index.

        *title* is repeated twice to give it 2× term weight.
        Call this whenever a new L0 section is written.
        """
        self._ensure_loaded()
        indexed = f"{title} {title} {text}"
        if self._corpus.get(paper_id) == indexed:
            return  # no change
        self._corpus[paper_id] = indexed
        self._dirty = True
        self._persist_corpus()

    def remove_document(self, paper_id: str) -> None:
        """Remove *paper_id* from the index corpus."""
        self._ensure_loaded()
        if paper_id in self._corpus:
            del self._corpus[paper_id]
            self._dirty = True
            self._persist_corpus()

    # ---- search ----

    def search(self, query: str, k: int = 5) -> List[Tuple[str, float]]:
        """
        Return up to *k* ``(paper_id, score)`` tuples ranked by relevance.

        Uses BM25Okapi if available, otherwise Jaccard fallback.
        Returns an empty list if the index is empty or query yields no hits.
        """
        self._ensure_loaded()
        if self._dirty:
            self._rebuild()
        if not self._paper_ids:
            return []

        query_tokens = _tokenize(query)

        if _BM25_AVAILABLE and self._bm25 is not None:
            scores = self._bm25.get_scores(query_tokens)  # type: ignore[union-attr]
        else:
            # Jaccard fallback
            query_set = set(query_tokens)
            scores = []
            for indexed_text in self._corpus.values():
                doc_set = set(_tokenize(indexed_text))
                if query_set and doc_set:
                    score = len(query_set & doc_set) / len(query_set | doc_set)
                else:
                    score = 0.0
                scores.append(score)

        ranked = sorted(
            zip(self._paper_ids, scores),
            key=lambda x: x[1],
            reverse=True,
        )
        return [(pid, float(score)) for pid, score in ranked[:k] if score > 0]

    def corpus_size(self) -> int:
        """Return number of documents in the corpus."""
        self._ensure_loaded()
        return len(self._corpus)


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_INDEX: Optional[LibraryIndex] = None


def get_index() -> LibraryIndex:
    """Return (and lazily initialise) the shared LibraryIndex singleton."""
    global _INDEX
    if _INDEX is None:
        _INDEX = LibraryIndex()
    return _INDEX
