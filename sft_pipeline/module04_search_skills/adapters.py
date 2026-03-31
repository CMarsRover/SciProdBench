"""
搜索 API 适配器：BaseSearchAdapter / SerperAdapter / TavilyAdapter / MockAdapter
"""

from __future__ import annotations

import hashlib
import time
from abc import ABC, abstractmethod
from urllib.parse import urlparse

import requests

from .config import SearchConfig


# ---------------------------------------------------------------------------
# 基类
# ---------------------------------------------------------------------------

class BaseSearchAdapter(ABC):
    """所有搜索适配器的基类。"""

    def __init__(self, config: SearchConfig) -> None:
        self.config = config

    @abstractmethod
    def search(self, query: str, top_k: int) -> list[dict]:
        """执行搜索，返回标准化的 Hit 列表。

        Args:
            query: 查询文本
            top_k: 返回结果数量

        Returns:
            list of Hit dicts，每个包含 title, url, snippet, source
        """

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_source(url: str) -> str:
        """从 URL 提取域名作为 source。"""
        try:
            return urlparse(url).netloc or url
        except Exception:
            return url

    @staticmethod
    def _normalize_hit(rank: int, title: str, url: str, snippet: str) -> dict:
        """构造标准化的 Hit 字典。"""
        return {
            "rank": rank,
            "title": title or "",
            "url": url or "",
            "snippet": snippet or "",
            "source": BaseSearchAdapter._extract_source(url or ""),
        }


# ---------------------------------------------------------------------------
# Serper 适配器
# ---------------------------------------------------------------------------

class SerperAdapter(BaseSearchAdapter):
    """调用 Google Serper API 执行搜索。

    API 文档：https://serper.dev/
    环境变量：SERPER_API_KEY
    """

    API_URL = "https://google.serper.dev/search"

    def search(self, query: str, top_k: int) -> list[dict]:
        api_key = self.config.serper_api_key
        if not api_key:
            raise ValueError(
                "Serper API Key 未配置，请设置环境变量 SERPER_API_KEY 或在 SearchConfig 中传入 serper_api_key"
            )

        headers = {
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
        }
        payload = {"q": query, "num": top_k}

        last_error: Exception | None = None
        for attempt in range(self.config.max_retries):
            try:
                resp = requests.post(
                    self.API_URL,
                    headers=headers,
                    json=payload,
                    timeout=self.config.timeout_seconds,
                )
                resp.raise_for_status()
                data = resp.json()
                return self._parse_response(data, top_k)
            except Exception as exc:
                last_error = exc
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay_ms / 1000.0)

        raise RuntimeError(
            f"Serper 搜索失败（{self.config.max_retries} 次重试后）：{last_error}") from last_error

    @staticmethod
    def _parse_response(data: dict, top_k: int) -> list[dict]:
        hits = []
        organic = data.get("organic", [])
        for i, item in enumerate(organic[:top_k], start=1):
            hits.append(
                BaseSearchAdapter._normalize_hit(
                    rank=i,
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                )
            )
        return hits


# ---------------------------------------------------------------------------
# Tavily 适配器
# ---------------------------------------------------------------------------

class TavilyAdapter(BaseSearchAdapter):
    """调用 Tavily Search API 执行搜索。

    API 文档：https://docs.tavily.com/
    环境变量：TAVILY_API_KEY
    """

    API_URL = "https://api.tavily.com/search"

    def search(self, query: str, top_k: int) -> list[dict]:
        api_key = self.config.tavily_api_key
        if not api_key:
            raise ValueError(
                "Tavily API Key 未配置，请设置环境变量 TAVILY_API_KEY 或在 SearchConfig 中传入 tavily_api_key"
            )

        payload = {
            "api_key": api_key,
            "query": query,
            "max_results": top_k,
            "search_depth": "basic",
        }

        last_error: Exception | None = None
        for attempt in range(self.config.max_retries):
            try:
                resp = requests.post(
                    self.API_URL,
                    json=payload,
                    timeout=self.config.timeout_seconds,
                )
                resp.raise_for_status()
                data = resp.json()
                return self._parse_response(data, top_k)
            except Exception as exc:
                last_error = exc
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_delay_ms / 1000.0)

        raise RuntimeError(
            f"Tavily 搜索失败（{self.config.max_retries} 次重试后）：{last_error}") from last_error

    @staticmethod
    def _parse_response(data: dict, top_k: int) -> list[dict]:
        hits = []
        results = data.get("results", [])
        for i, item in enumerate(results[:top_k], start=1):
            hits.append(
                BaseSearchAdapter._normalize_hit(
                    rank=i,
                    title=item.get("title", ""),
                    url=item.get("url", ""),
                    snippet=item.get("content", ""),
                )
            )
        return hits


# ---------------------------------------------------------------------------
# Mock 适配器
# ---------------------------------------------------------------------------

class MockAdapter(BaseSearchAdapter):
    """Mock 适配器，不调用任何外部 API，用于测试和开发。

    特性：
    - 根据 query_text 的哈希值生成确定性的假结果
    - 支持配置 mock_failure_rate 模拟失败场景
    """

    # 模拟的学术域名池
    _DOMAINS = [
        "pubmed.ncbi.nlm.nih.gov",
        "biorxiv.org",
        "nature.com",
        "science.org",
        "cell.com",
        "plos.org",
        "frontiersin.org",
        "ncbi.nlm.nih.gov",
        "journals.plos.org",
        "academic.oup.com",
    ]

    def search(self, query: str, top_k: int) -> list[dict]:
        # 模拟失败场景
        if self.config.mock_failure_rate > 0.0:
            import random
            seed = int(hashlib.md5(query.encode()).hexdigest(), 16)
            rng = random.Random(seed + 9999)
            if rng.random() < self.config.mock_failure_rate:
                raise RuntimeError(
                    f"Mock 模拟失败（failure_rate={self.config.mock_failure_rate}）")

        return self._generate_hits(query, top_k)

    def _generate_hits(self, query: str, top_k: int) -> list[dict]:
        """根据 query 哈希值生成确定性的假结果。"""
        query_hash = hashlib.md5(query.encode("utf-8")).hexdigest()
        hits = []
        for i in range(top_k):
            # 用不同偏移量生成不同结果，但对同一 query 保持确定性
            item_hash = hashlib.md5(f"{query_hash}_{i}".encode()).hexdigest()
            domain_idx = int(item_hash[:2], 16) % len(self._DOMAINS)
            domain = self._DOMAINS[domain_idx]
            article_id = item_hash[:12]

            hits.append(
                self._normalize_hit(
                    rank=i + 1,
                    title=f"[Mock] {query[:60]}... (result {i + 1})",
                    url=f"https://{domain}/article/{article_id}",
                    snippet=(
                        f"[Mock snippet {i + 1}] This is a simulated search result for the query: "
                        f"{query[:80]}. Hash: {item_hash[:8]}."
                    ),
                )
            )
        return hits
