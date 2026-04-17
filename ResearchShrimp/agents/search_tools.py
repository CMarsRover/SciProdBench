"""
agents/search_tools.py — Swappable search and browse provider implementations.

Provider interfaces are defined as typing.Protocol so concrete implementations
can be swapped without changing call sites.

Default implementations
-----------------------
SerpApiSearchProvider   — calls SerpApi; falls back gracefully when no key.
HttpxBrowseProvider     — fetches URLs with httpx, extracts body text without
                          introducing BeautifulSoup as a dependency.

Factory functions
-----------------
get_search_provider()   — returns the best available WebSearchProvider.
get_browse_provider()   — returns an HttpxBrowseProvider instance.
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Optional, Protocol, runtime_checkable

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass
class SearchResult:
    """A single web-search hit."""

    title: str
    url: str
    snippet: str
    paper_id: Optional[str] = None  # DOI / arxiv id if extractable


# ---------------------------------------------------------------------------
# Provider protocols
# ---------------------------------------------------------------------------


@runtime_checkable
class WebSearchProvider(Protocol):
    """Contract for web-search backends."""

    async def search(self, query: str, k: int = 5) -> List[SearchResult]: ...


@runtime_checkable
class BrowseProvider(Protocol):
    """Contract for URL-content fetchers."""

    async def browse(self, url: str) -> str: ...  # returns markdown-ish body


# ---------------------------------------------------------------------------
# SerpApi implementation
# ---------------------------------------------------------------------------


class SerpApiSearchProvider:
    """Calls SerpApi's JSON API.

    If *api_key* is not provided or empty, the provider returns an empty list
    and emits a warning so the system degrades gracefully.
    """

    _ENDPOINT = "https://serpapi.com/search"

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    async def search(self, query: str, k: int = 5) -> List[SearchResult]:
        if not self._api_key:
            logger.warning(
                "SerpApiSearchProvider: SERPAPI_KEY is not set — returning empty results."
            )
            return []

        try:
            import httpx

            params = {
                "q": query,
                "num": k,
                "api_key": self._api_key,
                "engine": "google",
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(self._ENDPOINT, params=params)
                resp.raise_for_status()
                data = resp.json()

            organic = data.get("organic_results", [])
            results: List[SearchResult] = []
            for item in organic[:k]:
                paper_id = _extract_paper_id(item.get("link", ""))
                results.append(
                    SearchResult(
                        title=item.get("title", ""),
                        url=item.get("link", ""),
                        snippet=item.get("snippet", ""),
                        paper_id=paper_id,
                    )
                )
            return results

        except Exception as exc:  # noqa: BLE001
            logger.error("SerpApiSearchProvider.search failed: %s", exc)
            return []


# ---------------------------------------------------------------------------
# Stub search provider (no API key available)
# ---------------------------------------------------------------------------


class _StubSearchProvider:
    """Returns empty results and logs a warning.  Used when no key is set."""

    async def search(self, query: str, k: int = 5) -> List[SearchResult]:  # noqa: ARG002
        logger.warning(
            "StubSearchProvider: no SERPAPI_KEY found — search('%s') returns [].", query
        )
        return []


# ---------------------------------------------------------------------------
# HttpxBrowseProvider
# ---------------------------------------------------------------------------


def _normalize_browse_url(url: str) -> str:
    """Fix known publisher URL quirks before fetching.

    Frontiers changed URL structure circa 2023:
      Old (404): .../articles/{doi}/full
      New (OK):  .../journals/{journal}/articles/{doi}
    The trailing /full is now invalid in both old and new path formats.

    bioRxiv/medRxiv block PDF downloads from non-browser clients (403).
    Redirect PDF URLs to their HTML equivalents:
      .../content/10.1101/XYZv1.full.pdf  →  .../content/10.1101/XYZv1.full
    """
    if "frontiersin.org" in url and url.endswith("/full"):
        url = url[:-5]
    if ("biorxiv.org" in url or "medrxiv.org" in url) and url.endswith(".full.pdf"):
        url = url[:-4]  # strip .pdf → keep .full (HTML)
    return url


class HttpxBrowseProvider:
    """Fetches a URL with httpx and returns a simplified plain-text / markdown body.

    No external parsing libraries are required: HTML is reduced to readable
    text via simple regex and stdlib html.unescape().
    """

    async def browse(self, url: str) -> str:
        url = _normalize_browse_url(url)
        try:
            import httpx

            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                )
            }
            async with httpx.AsyncClient(
                timeout=20.0,
                follow_redirects=True,
                headers=headers,
            ) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                raw_html = resp.text

            return _html_to_text(raw_html)

        except Exception as exc:  # noqa: BLE001
            logger.error("HttpxBrowseProvider.browse('%s') failed: %s", url, exc)
            return f"[browse error: {exc}]"


# ---------------------------------------------------------------------------
# HTML → text helper (no BeautifulSoup)
# ---------------------------------------------------------------------------


def _html_to_text(raw: str) -> str:
    """Convert raw HTML to a readable plain-text / minimal markdown string.

    Steps:
    1. Strip <script> and <style> blocks entirely.
    2. Replace block-level tags with newlines.
    3. Strip remaining HTML tags.
    4. Unescape HTML entities.
    5. Collapse whitespace.
    """
    # Remove <script …>…</script> and <style …>…</style>
    cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", raw, flags=re.DOTALL | re.IGNORECASE)

    # Block-level elements → double newline
    block_tags = r"</?(?:div|p|section|article|header|footer|h[1-6]|li|tr|blockquote)[^>]*>"
    cleaned = re.sub(block_tags, "\n", cleaned, flags=re.IGNORECASE)

    # <br> / <hr> → single newline
    cleaned = re.sub(r"<br\s*/?>|<hr\s*/?>", "\n", cleaned, flags=re.IGNORECASE)

    # Strip all remaining tags
    cleaned = re.sub(r"<[^>]+>", "", cleaned)

    # Unescape HTML entities
    cleaned = html.unescape(cleaned)

    # Normalise whitespace: collapse runs of spaces/tabs but keep newlines
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.splitlines())
    cleaned = "\n".join(line for line in lines if line)

    # Collapse more than two consecutive blank lines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


# ---------------------------------------------------------------------------
# Paper-ID extraction helper
# ---------------------------------------------------------------------------


_ARXIV_RE = re.compile(r"arxiv\.org/abs/(\d{4}\.\d{4,5}(?:v\d+)?)", re.IGNORECASE)
_DOI_RE = re.compile(r"(?:doi\.org/|DOI:|doi:)\s*(10\.\d{4,}/[^\s\"'>]+)", re.IGNORECASE)


def _extract_paper_id(url: str) -> Optional[str]:
    """Return an arXiv id or DOI extracted from *url*, or None."""
    m = _ARXIV_RE.search(url)
    if m:
        return f"arxiv_{m.group(1).replace('.', '_')}"
    m = _DOI_RE.search(url)
    if m:
        return f"doi_{m.group(1).replace('/', '_').replace('.', '_')}"
    return None


# ---------------------------------------------------------------------------
# Factory functions
# ---------------------------------------------------------------------------


class LibraryFirstSearchProvider:
    """Two-layer cache wrapper around any :class:`WebSearchProvider`.

    Layer 1 — Exact query cache
        Normalized ``query`` string → ``[SearchResult]`` persisted at
        ``.research/library/.query_cache.json``.  Zero cost on hit.

    Layer 2 — BM25 library coverage check
        If the local library returns ≥ ``local_min_hits`` results whose
        BM25 score ≥ ``local_min_score`` the web API is skipped entirely.
        Results are written to the exact cache for subsequent calls.

    Layer 3 — Web fallback
        Falls through to the wrapped *backend*.  Results are saved to
        both the local paper library (via the caller's ``save_paper``)
        and the query cache.
    """

    _CACHE_FILE = ".query_cache.json"

    def __init__(self, backend: WebSearchProvider) -> None:
        self._backend = backend
        self._cache: dict = self._load_cache()

    # ---- persistence -------------------------------------------------------

    @property
    def _cache_path(self) -> Path:
        from config import library_dir
        return library_dir() / self._CACHE_FILE

    def _load_cache(self) -> dict:
        try:
            p = self._cache_path
            if p.exists():
                return json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.debug("LibraryFirstSearchProvider: cache load failed: %s", exc)
        return {}

    def _save_cache(self) -> None:
        try:
            p = self._cache_path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            logger.warning("LibraryFirstSearchProvider: cache save failed: %s", exc)

    # ---- helpers -----------------------------------------------------------

    @staticmethod
    def _normalize(query: str) -> str:
        """Lowercase + collapse whitespace for cache key."""
        return " ".join(query.lower().split())

    # ---- main API ----------------------------------------------------------

    async def search(self, query: str, k: int = 5) -> List[SearchResult]:
        from config import SEARCH_CACHE

        min_hits: int  = int(SEARCH_CACHE.get("local_min_hits",  3))
        min_score: float = float(SEARCH_CACHE.get("local_min_score", 0.05))

        key = self._normalize(query)

        # ── Layer 1: exact query cache ────────────────────────────────────
        if key in self._cache:
            cached = self._cache[key]
            logger.info(
                "search L1-HIT (exact cache, %d results): %r", len(cached), query
            )
            return [SearchResult(**r) for r in cached[:k]]

        # ── Layer 2: BM25 local library ───────────────────────────────────
        try:
            from library.searcher import search_papers

            hits = search_papers(query, k=k)
            good = [h for h in hits if h.score >= min_score]
            if len(good) >= min_hits:
                logger.info(
                    "search L2-HIT (BM25 %d hits, top=%.3f): %r",
                    len(good), good[0].score, query,
                )
                results = [
                    SearchResult(
                        title=h.title,
                        url="",
                        snippet=h.snippet,
                        paper_id=h.paper_id,
                    )
                    for h in good[:k]
                ]
                self._cache[key] = [asdict(r) for r in results]
                self._save_cache()
                return results
        except Exception as exc:
            logger.debug("search L2 BM25 check failed: %s", exc)

        # ── Layer 3: web API fallback ─────────────────────────────────────
        logger.info("search L3-MISS (web API): %r", query)
        results = await self._backend.search(query, k=k)
        if results:
            self._cache[key] = [asdict(r) for r in results]
            self._save_cache()
        return results


def get_search_provider() -> WebSearchProvider:
    """Return the best available WebSearchProvider.

    Wraps the backend with :class:`LibraryFirstSearchProvider` so every
    ``search(query, k)`` call checks:
      1. Exact query cache  (.research/library/.query_cache.json)
      2. BM25 local library coverage
      3. SerpApi web search (fallback)
    """
    from config import SERPAPI_KEY as _config_key

    key = _config_key or os.environ.get("SERPAPI_KEY", "")
    backend: WebSearchProvider
    if key:
        backend = SerpApiSearchProvider(api_key=key)
    else:
        backend = _StubSearchProvider()  # type: ignore[assignment]
    return LibraryFirstSearchProvider(backend=backend)  # type: ignore[return-value]


def get_browse_provider() -> BrowseProvider:
    """Return an :class:`HttpxBrowseProvider` instance."""
    return HttpxBrowseProvider()  # type: ignore[return-value]
