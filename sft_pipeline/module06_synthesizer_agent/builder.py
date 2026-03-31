"""
ContextBuilder：将 judged_results 中的 seed 转换为结构化的搜索轮次上下文。

核心职责：
  - 遍历 seed 下所有 subtask，每个 subtask = 一个 SearchRound
  - 为 ref_judgments 分配 cite_key = ref_id（如 "ref_27"）
  - 为 extra_hits 分配 cite_key = "extra_N"（全局递增编号）
  - 从 eu_alignment 提取 eu_dimensions（维度前缀）
  - 构建 cite_key → ArticleEntry 的全局映射
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class ArticleEntry:
    """单篇文章条目，统一 ref_judgment 和 extra_hit 的视图。"""
    cite_key: str           # "ref_27" 或 "extra_1"（短格式）
    title: str
    abstract: str           # 可能为空，降级使用 citation_context 或 snippet
    citation_type: str      # "supportive" / "contrastive" / "derivative" / "unknown"
    citation_context: str   # 引用上下文（ref_judgment 专有，extra_hit 为空）
    source: str             # "ref_judgment" 或 "extra_hit"
    # 用于 citations_used 输出
    ref_id: Optional[str]   # ref_judgment 的 ref_id
    url: Optional[str]      # extra_hit 的 URL
    doi: Optional[str]      # ref_judgment 的 DOI


@dataclass
class SearchRound:
    """一个 subtask 对应一个搜索轮次。"""
    round_index: int          # 从 1 开始
    subtask_id: str
    description: str          # subtask 的描述，作为搜索方向提示
    eu_dimensions: list[str]  # 从 eu_alignment 提取的维度前缀，如 ["claim", "mechanism"]
    articles: list[ArticleEntry] = field(default_factory=list)


# ---------------------------------------------------------------------------
# ContextBuilder
# ---------------------------------------------------------------------------

class ContextBuilder:
    """将 seed 数据转换为结构化搜索轮次上下文。

    Usage::

        builder = ContextBuilder(max_articles_per_round=8)
        search_rounds, cite_map = builder.build(seed)
    """

    def __init__(
        self,
        max_articles_per_round: int = 8,
        max_abstract_chars: int = 400,
        max_context_chars: int = 200,
    ) -> None:
        self.max_articles_per_round = max_articles_per_round
        self.max_abstract_chars = max_abstract_chars
        self.max_context_chars = max_context_chars

    def build(
        self,
        seed: dict,
    ) -> tuple[list[SearchRound], dict[str, ArticleEntry]]:
        """构建搜索轮次上下文。

        Args:
            seed: judged_results 中的一个 seed 条目

        Returns:
            - search_rounds: 按 subtask 顺序排列的 SearchRound 列表（跳过空 subtask）
            - cite_map: cite_key → ArticleEntry 的全局映射
        """
        subtasks = seed.get("subtasks", [])
        search_rounds: list[SearchRound] = []
        cite_map: dict[str, ArticleEntry] = {}
        extra_counter = 0  # 全局递增 extra_hit 编号

        for subtask in subtasks:
            subtask_id = subtask.get("subtask_id", "")
            description = subtask.get("description", "")
            eu_alignment = subtask.get("eu_alignment", [])
            ref_judgments = subtask.get("ref_judgments", [])
            extra_hits = subtask.get("extra_hits", [])

            # 提取 eu_dimensions
            eu_dimensions = self._extract_eu_dimensions(eu_alignment)

            # 构建文章列表
            articles: list[ArticleEntry] = []

            # 处理 ref_judgments
            for ref_j in ref_judgments:
                entry = self._build_ref_entry(ref_j)
                if entry is not None:
                    articles.append(entry)
                    cite_map[entry.cite_key] = entry

            # 处理 extra_hits
            for extra_h in extra_hits:
                extra_counter += 1
                entry = self._build_extra_entry(extra_h, extra_counter)
                articles.append(entry)
                cite_map[entry.cite_key] = entry

            # 跳过无文章的 subtask
            if not articles:
                logger.debug(
                    "subtask %s 无任何文章，跳过该 SearchRound", subtask_id
                )
                continue

            # 裁剪：每轮最多展示 max_articles_per_round 篇
            if len(articles) > self.max_articles_per_round:
                logger.debug(
                    "subtask %s 文章数 %d 超过上限 %d，截断",
                    subtask_id, len(articles), self.max_articles_per_round,
                )
                articles = articles[: self.max_articles_per_round]

            round_index = len(search_rounds) + 1
            search_rounds.append(
                SearchRound(
                    round_index=round_index,
                    subtask_id=subtask_id,
                    description=description,
                    eu_dimensions=eu_dimensions,
                    articles=articles,
                )
            )

        return search_rounds, cite_map

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _extract_eu_dimensions(self, eu_alignment: list[str]) -> list[str]:
        """从 eu_alignment 提取维度前缀（去重）。

        例：["claim_1", "mechanism_1", "claim_2"] → ["claim", "mechanism"]
        """
        dims: list[str] = []
        seen: set[str] = set()
        for eu_id in eu_alignment:
            parts = eu_id.split("_")
            if parts:
                dim = parts[0]
                if dim not in seen:
                    dims.append(dim)
                    seen.add(dim)
        return dims

    def _build_ref_entry(self, ref_j: dict) -> Optional[ArticleEntry]:
        """从 ref_judgment 构建 ArticleEntry。

        abstract 降级规则：
          优先使用 abstract，为空时使用 citation_context，两者均为空时仍保留（标题作为弱证据）。
        """
        ref_id = ref_j.get("ref_id", "")
        if not ref_id:
            logger.warning("ref_judgment 缺少 ref_id，跳过：%s", ref_j)
            return None

        title = ref_j.get("title", "")
        raw_abstract = ref_j.get("abstract") or ""
        citation_context = ref_j.get("citation_context") or ""
        citation_type = ref_j.get("citation_type", "unknown")
        doi = ref_j.get("doi") or ref_j.get("ref_id")  # 有些 ref_id 本身就是 DOI

        # abstract 降级
        if raw_abstract:
            abstract = raw_abstract[: self.max_abstract_chars]
        elif citation_context:
            abstract = citation_context[: self.max_abstract_chars]
            logger.debug("ref %s abstract 为空，降级使用 citation_context", ref_id)
        else:
            abstract = ""
            logger.debug(
                "ref %s abstract 和 citation_context 均为空，仅保留标题", ref_id)

        # citation_context 截断
        ctx = citation_context[: self.max_context_chars] if citation_context else ""

        return ArticleEntry(
            cite_key=ref_id,
            title=title,
            abstract=abstract,
            citation_type=citation_type,
            citation_context=ctx,
            source="ref_judgment",
            ref_id=ref_id,
            url=None,
            doi=doi if doi != ref_id else None,
        )

    def _build_extra_entry(self, extra_h: dict, counter: int) -> ArticleEntry:
        """从 extra_hit 构建 ArticleEntry。

        abstract 降级规则：
          优先使用 abstract，为空时使用 snippet，两者均为空时仍保留（标题作为弱证据）。
        """
        cite_key = f"extra_{counter}"
        title = extra_h.get("title", "")
        raw_abstract = extra_h.get("abstract") or ""
        snippet = extra_h.get("snippet") or ""
        url = extra_h.get("url") or ""

        # abstract 降级
        if raw_abstract:
            abstract = raw_abstract[: self.max_abstract_chars]
        elif snippet:
            abstract = snippet[: self.max_abstract_chars]
            logger.debug("extra_hit %s abstract 为空，降级使用 snippet", cite_key)
        else:
            abstract = ""
            logger.debug("extra_hit %s abstract 和 snippet 均为空，仅保留标题", cite_key)

        return ArticleEntry(
            cite_key=cite_key,
            title=title,
            abstract=abstract,
            citation_type="unknown",
            citation_context="",
            source="extra_hit",
            ref_id=None,
            url=url or None,
            doi=None,
        )
