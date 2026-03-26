"""关键词上下文提供器（纯算法）。

从簇内引用的 TF-IDF 特征中提取关键词，为 LLM prompt 提供上下文。
关键词查询本身由 LLM 生成，本模块不再直接生成查询字符串。

已废弃：`KeywordQueryBuilder.build()` 方法（原词袋拼接逻辑）。
"""

from __future__ import annotations

import re
import logging
from collections import Counter

import numpy as np

from .config import PlannerConfig

logger = logging.getLogger(__name__)

# 学术停用词（在 sklearn 英文停用词基础上额外过滤的领域通用词）
_ACADEMIC_STOPWORDS = {
    # 通用学术词
    "study", "analysis", "result", "results", "method", "methods",
    "approach", "using", "based", "effect", "effects", "role",
    "new", "novel", "recent", "review", "research", "paper",
    "showed", "shown", "found", "suggest", "suggests", "suggested",
    "important", "significant", "significantly", "however", "therefore",
    "conclusion", "conclusions", "introduction", "discussion",
    "figure", "table", "supplementary", "data", "model",
    # 领域通用词（无检索区分度）
    "cells", "cell", "specific", "induced", "dependent",
    "treatment", "expression", "activity", "function", "response",
    "associated", "increased", "decreased", "compared", "observed",
    "levels", "demonstrated", "investigated", "examined",
    "patients", "samples", "group", "groups", "control",
    "protein", "proteins", "gene", "genes",
    "human", "mouse", "vitro", "vivo",
}


def _extract_eu_keywords(eu_text: str, top_k: int = 5) -> list[str]:
    """从 EU 节点文本中提取关键词（简单 TF 方法）。"""
    words = re.findall(r"[a-zA-Z]{3,}", eu_text.lower())
    words = [w for w in words if w not in _ACADEMIC_STOPWORDS]
    counter = Counter(words)
    return [w for w, _ in counter.most_common(top_k)]


class KeywordQueryBuilder:
    """关键词上下文提供器。

    不再直接生成查询字符串，而是为 LLM prompt 提供 TF-IDF 关键词上下文。
    """

    def __init__(self, config: PlannerConfig | None = None):
        self._config = config or PlannerConfig()

    def get_cluster_top_keywords(
        self,
        cluster_ref_ids: list[str],
        ref_id_order: list[str],
        tfidf_matrix,
        feature_names: list[str],
        top_k: int | None = None,
    ) -> list[str]:
        """获取簇的 top-k 关键词（用于 LLM prompt 构建）。

        优先返回 bigram 短语（含空格的特征），再补充 unigram。
        """
        if top_k is None:
            top_k = self._config.keyword_top_k

        if not cluster_ref_ids or tfidf_matrix is None or not feature_names:
            return []

        id_to_idx = {rid: i for i, rid in enumerate(ref_id_order)}
        indices = [id_to_idx[rid]
                   for rid in cluster_ref_ids if rid in id_to_idx]
        if not indices:
            return []

        dense = (
            tfidf_matrix.toarray()
            if hasattr(tfidf_matrix, "toarray")
            else np.array(tfidf_matrix)
        )
        cluster_vecs = dense[indices]
        centroid = cluster_vecs.mean(axis=0)

        # 按 TF-IDF 权重降序排列所有特征
        sorted_indices = np.argsort(centroid)[::-1]

        # 分别收集 bigram 和 unigram，优先选 bigram
        bigrams: list[str] = []
        unigrams: list[str] = []
        for i in sorted_indices:
            if centroid[i] <= 0:
                break
            kw = feature_names[i]
            if kw.lower() in _ACADEMIC_STOPWORDS:
                continue
            if " " in kw:  # bigram
                bigrams.append(kw)
            else:
                unigrams.append(kw)

        # 合并：bigram 优先，补充 unigram，总数不超过 top_k
        result = bigrams[:top_k]
        remaining = top_k - len(result)
        if remaining > 0:
            result.extend(unigrams[:remaining])

        return result[:top_k]

    def build(
        self,
        cluster_ref_ids: list[str],
        ref_id_order: list[str],
        tfidf_matrix,
        feature_names: list[str],
        eu_text: str,
    ) -> list[str]:
        """[已废弃] 原词袋拼接查询生成方法。

        保留仅供向后兼容，不应在新代码中调用。
        请改用 get_cluster_top_keywords() 获取关键词上下文，
        再通过 LLM 生成实际查询。
        """
        logger.warning(
            "KeywordQueryBuilder.build() is deprecated. "
            "Use get_cluster_top_keywords() to provide context to LLM instead."
        )
        keywords = self.get_cluster_top_keywords(
            cluster_ref_ids, ref_id_order, tfidf_matrix, feature_names,
            top_k=self._config.keyword_top_k,
        )
        if not keywords:
            eu_kw = _extract_eu_keywords(eu_text, top_k=5)
            return [" ".join(eu_kw)] if eu_kw else []
        return [" ".join(keywords[:5])]
