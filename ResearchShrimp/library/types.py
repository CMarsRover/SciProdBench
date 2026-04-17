"""
library/types.py — Shared types for the local paper library.

Canonical home for PaperLevel, SourceType, SearchHit, and RouterResult.
Previously PaperLevel / RouterResult lived in memory/router.py; they are
now decoupled from memory and live here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class PaperLevel(str, Enum):
    """Content detail tier for a cached paper."""
    L0 = "L0"   # title + abstract + metadata (always present)
    L1 = "L1"   # structured sections (fetched on demand)
    L2 = "L2"   # full EU graph (seed papers only, pre-loaded)


class SourceType(str, Enum):
    """How a paper entered the local library."""
    seed        = "seed"         # directly supplied seed paper
    citation    = "citation"     # referenced in a seed paper's EU graph
    accumulated = "accumulated"  # found while answering previous queries
    web         = "web"          # discovered by Search Agent during web search


@dataclass
class SearchHit:
    """One result from a library search query."""
    paper_id:    str
    title:       str
    score:       float   # BM25 score (higher = more relevant)
    snippet:     str     # truncated L0 content for display
    source_type: str


@dataclass
class RouterResult:
    """Paper content returned by the Router at a specific detail level."""
    paper_id:       str
    level:          PaperLevel
    content:        str
    token_estimate: int   # crude: len(content.split()) * 1.3
