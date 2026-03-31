"""
RefMatcher：引用命中判断。

匹配策略（按优先级）：
  A. DOI 精确匹配（从 hit URL 中提取 DOI，与 ref.doi 精确比对）
  B. Token Jaccard 标题相似度（阈值可配置，默认 0.75）
"""

from __future__ import annotations

import re
from typing import Optional


class RefMatcher:
    """引用命中判断器。

    Usage::

        matcher = RefMatcher(title_sim_threshold=0.75)
        matched_hit = matcher.match(ref, hits)
        if matched_hit:
            print(matched_hit["title"], matched_hit["rank"])
    """

    def __init__(self, title_sim_threshold: float = 0.75) -> None:
        self.title_sim_threshold = title_sim_threshold

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def match(self, ref: dict, hits: list[dict]) -> Optional[dict]:
        """判断 ref 是否在 hits 中命中。

        优先 DOI 精确匹配，次之标题相似度匹配。
        命中时返回最高排名（rank 最小）的 hit dict，未命中返回 None。

        Args:
            ref:  enriched_bundle 中的 reference 字典，含 doi / title 字段
            hits: 搜索结果列表，每条含 rank / title / url / snippet / query_id 字段

        Returns:
            命中的 hit dict，或 None
        """
        if not hits:
            return None

        ref_doi = self.normalize_doi(ref.get("doi") or "")
        ref_title = ref.get("title") or ""

        best_hit: Optional[dict] = None
        best_rank: int = 999999

        for hit in hits:
            rank = hit.get("rank", 999999)

            # 策略 A：DOI 精确匹配
            hit_url = hit.get("url") or ""
            hit_doi = self.extract_doi_from_url(hit_url)
            if hit_doi and ref_doi and hit_doi == ref_doi:
                if rank < best_rank:
                    best_rank = rank
                    best_hit = hit
                continue  # DOI 命中，不再做标题匹配

            # 策略 B：标题相似度匹配
            hit_title = hit.get("title") or ""
            if ref_title and hit_title:
                sim = self.title_sim(ref_title, hit_title)
                if sim >= self.title_sim_threshold:
                    if rank < best_rank:
                        best_rank = rank
                        best_hit = hit

        return best_hit

    # ------------------------------------------------------------------
    # 静态工具方法
    # ------------------------------------------------------------------

    @staticmethod
    def extract_doi_from_url(url: str) -> Optional[str]:
        """从 URL 中提取 DOI（正则匹配 10.xxxx/xxx 模式）。

        Examples::

            >>> RefMatcher.extract_doi_from_url("https://doi.org/10.1038/387183a0")
            '10.1038/387183a0'
            >>> RefMatcher.extract_doi_from_url("https://example.com/no-doi")
            None
        """
        if not url:
            return None
        m = re.search(r"\b(10\.\d{4,9}/[-._;()/:A-Z0-9]+)", url, re.IGNORECASE)
        if not m:
            return None
        return RefMatcher.normalize_doi(m.group(1))

    @staticmethod
    def normalize_doi(doi: str) -> str:
        """规范化 DOI：小写、去除前缀 URL、去除末尾标点。

        Examples::

            >>> RefMatcher.normalize_doi("https://doi.org/10.1038/387183a0")
            '10.1038/387183a0'
            >>> RefMatcher.normalize_doi("DOI: 10.1038/387183a0.")
            '10.1038/387183a0'
        """
        if not doi:
            return ""
        doi = doi.strip()
        # 去除常见前缀
        for prefix in (
            "https://doi.org/",
            "http://doi.org/",
            "https://dx.doi.org/",
            "http://dx.doi.org/",
            "doi:",
            "DOI:",
            "doi: ",
            "DOI: ",
        ):
            if doi.lower().startswith(prefix.lower()):
                doi = doi[len(prefix):]
                break
        # 去除末尾标点
        doi = doi.rstrip(".,;")
        return doi.lower().strip()

    @staticmethod
    def title_sim(a: str, b: str) -> float:
        """Token Jaccard 相似度（与 step01 _title_sim 逻辑相同）。

        将两个字符串分词后计算 Jaccard 相似度：|A ∩ B| / |A ∪ B|。

        Examples::

            >>> RefMatcher.title_sim("HIV cure strategies", "HIV cure strategies")
            1.0
            >>> RefMatcher.title_sim("", "HIV cure")
            0.0
        """
        wa = set(re.findall(r"\w+", a.lower()))
        wb = set(re.findall(r"\w+", b.lower()))
        if not wa or not wb:
            return 0.0
        return len(wa & wb) / len(wa | wb)
