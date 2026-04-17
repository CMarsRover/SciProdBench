"""
Science Retriever: Serper API (Google Search) + Semantic Scholar API
Handles the "retrieve" step of the pipeline.

检索层架构:
- Serper API (google.serper.dev): Google Web/Scholar 搜索, POST 接口, 速度快
- Semantic Scholar API (免费): 结构化学术元数据, citation count, DOI
- 两者结果 merge + dedup by title, 按 citation count 排序
"""

import asyncio
import http.client
import json
import re
import httpx
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class RetrievedSource:
    url: str
    title: str
    snippet: str
    authors: list[str] = field(default_factory=list)
    year: Optional[int] = None
    cited_by: Optional[int] = None
    source_engine: str = "serper"
    full_text: Optional[str] = None
    trust_level: str = "unknown"         # peer_reviewed | preprint | secondary | unknown


class ScienceRetriever:

    SERPER_HOST = "google.serper.dev"
    SERPER_PATH = "/search"
    SEMANTIC_SCHOLAR_BASE = "https://api.semanticscholar.org/graph/v1/paper/search"

    def __init__(self, config):
        # 支持 SERPER_API_KEY (新) 和 SERPAPI_KEY (旧) 两种命名
        self.serper_key = getattr(config, "SERPER_API_KEY", "") or getattr(config, "SERPAPI_KEY", "")
        self.async_client = httpx.AsyncClient(timeout=30.0)

    async def search(
        self,
        query: str,
        engines: list[str] = None,
        max_results: int = 15,
        seed_context: Optional[str] = None,
        exclude_urls: Optional[list[str]] = None,
    ) -> list[RetrievedSource]:
        """
        Multi-engine science retrieval.

        engines 参数兼容旧接口:
          "google_scholar" → 走 Serper Google Search (学术关键词查询)
          "serper"         → 走 Serper Google Search
          "semantic_scholar" → Semantic Scholar API (免费)
        """
        engines = engines or ["serper", "semantic_scholar"]
        exclude_urls = set(exclude_urls or [])

        tasks = []
        if any(e in engines for e in ("google_scholar", "serper")):
            tasks.append(self._search_serper(query, max_results))
        if "semantic_scholar" in engines:
            tasks.append(self._search_semantic_scholar(query, max_results))

        results_nested = await asyncio.gather(*tasks, return_exceptions=True)

        all_sources = []
        seen_titles: set[str] = set()
        for result in results_nested:
            if isinstance(result, Exception):
                continue
            for src in result:
                if src.url in exclude_urls:
                    continue
                title_key = src.title.lower().strip()[:80]
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    all_sources.append(src)

        # 优先引用量高的文献
        all_sources.sort(key=lambda s: s.cited_by or 0, reverse=True)
        return all_sources[:max_results]

    # ─── Serper API ──────────────────────────────────────────────

    async def _search_serper(self, query: str, max_results: int) -> list[RetrievedSource]:
        """
        Serper Google Search API (google.serper.dev).
        使用同步 http.client 包装为 asyncio 任务，兼容无 httpx 环境.
        """
        if not self.serper_key:
            return []

        payload = json.dumps({
            "q": query,
            "num": min(max_results, 10),
        })
        headers = {
            "X-API-KEY": self.serper_key,
            "Content-Type": "application/json",
        }

        loop = asyncio.get_event_loop()
        try:
            data = await loop.run_in_executor(
                None,
                lambda: self._serper_sync_call(payload, headers),
            )
        except Exception:
            return []

        sources = []
        for item in data.get("organic", []):
            url = item.get("link", "")
            title = item.get("title", "")
            if not url or not title:
                continue
            src = RetrievedSource(
                url=url,
                title=title,
                snippet=item.get("snippet", ""),
                authors=[],
                year=self._extract_year_from_snippet(item.get("snippet", "")),
                cited_by=None,
                source_engine="serper",
                trust_level=self._infer_trust(url),
            )
            sources.append(src)
        return sources

    def _serper_sync_call(self, payload: str, headers: dict) -> dict:
        """同步执行 Serper POST 请求."""
        conn = http.client.HTTPSConnection(self.SERPER_HOST)
        conn.request("POST", self.SERPER_PATH, payload, headers)
        res = conn.getresponse()
        return json.loads(res.read().decode("utf-8"))

    # ─── Semantic Scholar API ─────────────────────────────────────

    async def _search_semantic_scholar(self, query: str, max_results: int) -> list[RetrievedSource]:
        """Semantic Scholar API — 免费, 提供 citation count 和 DOI."""
        params = {
            "query": query,
            "limit": min(max_results, 20),
            "fields": "title,abstract,url,year,authors,citationCount,isOpenAccess,externalIds",
        }
        try:
            resp = await self.async_client.get(self.SEMANTIC_SCHOLAR_BASE, params=params)
            resp.raise_for_status()
            data = resp.json()
        except Exception:
            return []

        sources = []
        for item in data.get("data", []):
            url = item.get("url", "")
            ext_ids = item.get("externalIds") or {}
            if ext_ids.get("DOI"):
                url = f"https://doi.org/{ext_ids['DOI']}"

            title = item.get("title", "")
            if not url or not title:
                continue

            src = RetrievedSource(
                url=url,
                title=title,
                snippet=(item.get("abstract") or "")[:500],
                authors=[a.get("name", "") for a in (item.get("authors") or [])[:5]],
                year=item.get("year"),
                cited_by=item.get("citationCount"),
                source_engine="semantic_scholar",
                trust_level="peer_reviewed" if not item.get("isOpenAccess") else "preprint",
            )
            sources.append(src)
        return sources

    # ─── Full text fetch ──────────────────────────────────────────

    async def fetch_full_text(self, source: RetrievedSource) -> str:
        """尝试抓取公开可访问的论文全文或摘要."""
        try:
            resp = await self.async_client.get(source.url, follow_redirects=True)
            if resp.status_code == 200:
                text = re.sub(r"<[^>]+>", " ", resp.text)
                text = re.sub(r"\s+", " ", text).strip()
                return text[:10000]
        except Exception:
            pass
        return source.snippet

    # ─── Helpers ─────────────────────────────────────────────────

    def _extract_year_from_snippet(self, text: str) -> Optional[int]:
        match = re.search(r"20[0-2]\d", text)
        return int(match.group()) if match else None

    def _infer_trust(self, url: str) -> str:
        url_lower = url.lower()
        if any(d in url_lower for d in [
            "pubmed", "pmc.ncbi", "doi.org", "nature.com",
            "science.org", "cell.com", "pnas.org", "asm.org",
        ]):
            return "peer_reviewed"
        if any(d in url_lower for d in ["arxiv.org", "biorxiv.org", "medrxiv.org"]):
            return "preprint"
        if any(d in url_lower for d in ["wikipedia", "blog", "medium.com"]):
            return "secondary"
        return "unknown"
