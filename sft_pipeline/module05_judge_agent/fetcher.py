"""
AbstractFetcher：extra_hits 的 abstract 召回。

召回优先级：PubMed E-utilities → OpenAlex API → CrossRef API → 失败（保留 snippet）

缓存机制：
  - 缓存目录：config.cache_dir（默认 .abstract_cache/）
  - 缓存键：sha256(doi or title.lower())[:24]
  - 支持 negative cache（避免重复查询已知无结果的文章）
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# 用于标记"已查询但无结果"的 sentinel
_NEGATIVE_SENTINEL = "__NEGATIVE__"


class AbstractFetcher:
    """通过 PubMed / OpenAlex / CrossRef API 召回 abstract。

    Usage::

        config = JudgeConfig()
        fetcher = AbstractFetcher(config)
        abstract, source = fetcher.fetch(title="HIV cure strategies", doi="10.1038/xxx")
    """

    def __init__(self, config) -> None:
        self.config = config
        self._cache: dict[str, tuple[Optional[str], str]] = {}  # 内存缓存
        self._cache_dir: Optional[Path] = None
        if config.use_cache:
            self._cache_dir = Path(config.cache_dir)
            self._cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def fetch(
        self,
        title: str = "",
        url: str = "",
        doi: str = "",
    ) -> tuple[Optional[str], str]:
        """按优先级尝试召回 abstract。

        Args:
            title: 文章标题
            url:   文章 URL（用于提取 DOI）
            doi:   DOI（可选，优先使用）

        Returns:
            (abstract_text, source)，source 为 pubmed/openalex/crossref/failed
        """
        # 从 URL 中补充 DOI
        if not doi and url:
            from .matcher import RefMatcher
            doi = RefMatcher.extract_doi_from_url(url) or ""

        # 生成缓存键
        cache_key = self._make_cache_key(doi=doi, title=title)

        # 检查缓存
        cached = self._load_cache(cache_key)
        if cached is not None:
            abstract_text, source = cached
            if abstract_text == _NEGATIVE_SENTINEL:
                return None, "failed"
            return abstract_text, source

        # 按优先级尝试各方法
        result: tuple[Optional[str], str] = (None, "failed")

        for method in self.config.abstract_fetch_methods:
            try:
                if method == "pubmed":
                    abstract, conf = self._fetch_pubmed(doi=doi, title=title)
                elif method == "openalex":
                    abstract, conf = self._fetch_openalex(doi=doi, title=title)
                elif method == "crossref":
                    abstract, conf = self._fetch_crossref(title=title)
                else:
                    continue

                if abstract:
                    result = (abstract, method)
                    break

                # 请求间隔
                time.sleep(self.config.request_interval_ms / 1000.0)

            except Exception as exc:
                logger.warning("abstract 召回失败 [%s]: %s", method, exc)

        # 写入缓存
        abstract_text, source = result
        if abstract_text:
            self._save_cache(cache_key, abstract_text, source)
        else:
            self._save_cache(cache_key, _NEGATIVE_SENTINEL, "failed")

        return result

    # ------------------------------------------------------------------
    # PubMed 召回
    # ------------------------------------------------------------------

    def _fetch_pubmed(
        self, doi: str, title: str
    ) -> tuple[Optional[str], float]:
        """PubMed E-utilities 召回。

        先用 DOI 查 PMID，再用标题查 PMID，然后用 efetch 获取 abstract。
        """
        try:
            import requests
        except ImportError:
            logger.warning("requests 库未安装，跳过 PubMed 召回")
            return None, 0.0

        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        params_base: dict = {"db": "pubmed", "retmode": "json", "retmax": "1"}
        if self.config.pubmed_api_key:
            params_base["api_key"] = self.config.pubmed_api_key

        pmid: Optional[str] = None
        confidence: float = 0.0

        # 先用 DOI 查
        if doi:
            try:
                params = {**params_base, "term": f"{doi}[DOI]"}
                resp = requests.get(
                    f"{base}/esearch.fcgi",
                    params=params,
                    timeout=self.config.fetch_timeout_seconds,
                )
                resp.raise_for_status()
                ids = resp.json().get("esearchresult", {}).get("idlist", [])
                if ids:
                    pmid = ids[0]
                    confidence = 0.97
            except Exception as exc:
                logger.debug("PubMed DOI 查询失败: %s", exc)

        # 再用标题查
        if not pmid and title:
            try:
                params = {**params_base, "term": title}
                resp = requests.get(
                    f"{base}/esearch.fcgi",
                    params=params,
                    timeout=self.config.fetch_timeout_seconds,
                )
                resp.raise_for_status()
                ids = resp.json().get("esearchresult", {}).get("idlist", [])
                if ids:
                    pmid = ids[0]
                    confidence = 0.90
            except Exception as exc:
                logger.debug("PubMed 标题查询失败: %s", exc)

        if not pmid:
            return None, 0.0

        # 用 efetch 获取 abstract
        try:
            params = {
                "db": "pubmed",
                "id": pmid,
                "rettype": "abstract",
                "retmode": "xml",
            }
            if self.config.pubmed_api_key:
                params["api_key"] = self.config.pubmed_api_key

            resp = requests.get(
                f"{base}/efetch.fcgi",
                params=params,
                timeout=self.config.fetch_timeout_seconds,
            )
            resp.raise_for_status()
            abstract = self._parse_pubmed_xml(resp.text)
            return abstract, confidence
        except Exception as exc:
            logger.debug("PubMed efetch 失败: %s", exc)
            return None, 0.0

    @staticmethod
    def _parse_pubmed_xml(xml_text: str) -> Optional[str]:
        """从 PubMed XML 中提取 AbstractText。"""
        try:
            root = ET.fromstring(xml_text)
            parts = []
            for node in root.iter("AbstractText"):
                label = node.get("Label")
                text = "".join(node.itertext()).strip()
                if text:
                    if label:
                        parts.append(f"{label}: {text}")
                    else:
                        parts.append(text)
            return " ".join(parts) if parts else None
        except ET.ParseError:
            return None

    # ------------------------------------------------------------------
    # OpenAlex 召回
    # ------------------------------------------------------------------

    def _fetch_openalex(
        self, doi: str, title: str
    ) -> tuple[Optional[str], float]:
        """OpenAlex API 召回。"""
        try:
            import requests
        except ImportError:
            logger.warning("requests 库未安装，跳过 OpenAlex 召回")
            return None, 0.0

        headers = {}
        if self.config.openalex_mailto:
            headers["User-Agent"] = f"mailto:{self.config.openalex_mailto}"

        # 先用 DOI 查
        if doi:
            try:
                url = f"https://api.openalex.org/works/https://doi.org/{doi}"
                resp = requests.get(
                    url,
                    headers=headers,
                    timeout=self.config.fetch_timeout_seconds,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    abstract = self._openalex_abstract(data)
                    if abstract:
                        return abstract, 0.98
            except Exception as exc:
                logger.debug("OpenAlex DOI 查询失败: %s", exc)

        # 再用标题查
        if title:
            try:
                resp = requests.get(
                    "https://api.openalex.org/works",
                    params={"search": title, "per-page": "1"},
                    headers=headers,
                    timeout=self.config.fetch_timeout_seconds,
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                if results:
                    data = results[0]
                    abstract = self._openalex_abstract(data)
                    if abstract:
                        # 置信度 = 标题相似度
                        from .matcher import RefMatcher
                        hit_title = data.get("title") or ""
                        conf = RefMatcher.title_sim(title, hit_title)
                        return abstract, conf
            except Exception as exc:
                logger.debug("OpenAlex 标题查询失败: %s", exc)

        return None, 0.0

    @staticmethod
    def _openalex_abstract(data: dict) -> Optional[str]:
        """从 OpenAlex 响应中重建 abstract（inverted index → 文本）。"""
        inv = data.get("abstract_inverted_index")
        if not inv:
            return None
        # 重建：{word: [pos, ...]} → 按位置排列
        max_pos = 0
        for positions in inv.values():
            if positions:
                max_pos = max(max_pos, max(positions))
        tokens: list[str] = [""] * (max_pos + 1)
        for word, positions in inv.items():
            for pos in positions:
                if 0 <= pos <= max_pos:
                    tokens[pos] = word
        return " ".join(t for t in tokens if t).strip() or None

    # ------------------------------------------------------------------
    # CrossRef 召回
    # ------------------------------------------------------------------

    def _fetch_crossref(self, title: str) -> tuple[Optional[str], float]:
        """CrossRef API 召回。"""
        if not title:
            return None, 0.0

        try:
            import requests
        except ImportError:
            logger.warning("requests 库未安装，跳过 CrossRef 召回")
            return None, 0.0

        params: dict = {
            "query.bibliographic": title,
            "select": "DOI,title,abstract",
            "rows": "1",
        }
        if self.config.crossref_mailto:
            params["mailto"] = self.config.crossref_mailto

        try:
            resp = requests.get(
                "https://api.crossref.org/works",
                params=params,
                timeout=self.config.fetch_timeout_seconds,
            )
            resp.raise_for_status()
            items = resp.json().get("message", {}).get("items", [])
            if not items:
                return None, 0.0

            item = items[0]
            abstract = item.get("abstract") or ""
            # 去除 JATS XML 标签
            abstract = re.sub(r"<[^>]+>", "", abstract).strip()
            if not abstract:
                return None, 0.0

            # 置信度 = 标题相似度
            from .matcher import RefMatcher
            hit_titles = item.get("title") or []
            hit_title = hit_titles[0] if hit_titles else ""
            conf = RefMatcher.title_sim(title, hit_title) * 0.7
            return abstract, conf

        except Exception as exc:
            logger.debug("CrossRef 查询失败: %s", exc)
            return None, 0.0

    # ------------------------------------------------------------------
    # 缓存工具
    # ------------------------------------------------------------------

    @staticmethod
    def _make_cache_key(doi: str = "", title: str = "") -> str:
        """生成缓存键：sha256(doi or title.lower())[:24]。"""
        raw = (doi.lower().strip() if doi else title.lower().strip())
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def _load_cache(
        self, key: str
    ) -> Optional[tuple[Optional[str], str]]:
        """从内存或磁盘加载缓存。"""
        if key in self._cache:
            return self._cache[key]

        if self._cache_dir is not None:
            cache_file = self._cache_dir / f"{key}.json"
            if cache_file.exists():
                try:
                    data = json.loads(cache_file.read_text(encoding="utf-8"))
                    result = (data.get("abstract"),
                              data.get("source", "failed"))
                    self._cache[key] = result
                    return result
                except Exception:
                    pass

        return None

    def _save_cache(self, key: str, abstract: Optional[str], source: str) -> None:
        """保存到内存和磁盘缓存。"""
        self._cache[key] = (abstract, source)

        if self._cache_dir is not None:
            cache_file = self._cache_dir / f"{key}.json"
            try:
                cache_file.write_text(
                    json.dumps(
                        {"abstract": abstract, "source": source},
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
            except Exception as exc:
                logger.debug("缓存写入失败: %s", exc)


class MockAbstractFetcher(AbstractFetcher):
    """不调用任何外部 API，根据 title 哈希返回确定性假 abstract（测试用）。"""

    def fetch(
        self,
        title: str = "",
        url: str = "",
        doi: str = "",
    ) -> tuple[Optional[str], str]:
        if not title and not doi:
            return None, "failed"
        text = title or doi
        return f"Mock abstract for: {text[:60]}", "mock"
