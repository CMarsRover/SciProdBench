"""各维度评分器实现。

每个 Scorer 独立计算一个维度的分数，返回 {ref_id: score} 映射。
score 为 float ∈ [0.0, 1.0] 或 None（表示该维度不可用）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict

from .config import EngineConfig


# ════════════════════════════════════════════════════════════
#  基类
# ════════════════════════════════════════════════════════════

class BaseScorer(ABC):
    """评分器抽象基类。"""

    @abstractmethod
    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        """返回 {ref_id: score} 映射。

        score 为 None 表示该维度对此引用不可用。
        """


# ════════════════════════════════════════════════════════════
#  维度 A — 入度评分
# ════════════════════════════════════════════════════════════

class IndegreeScorer(BaseScorer):
    """基于引用被多少个 EU 节点关联来评分。

    aligned_eu_count(ref) = 非空 cognitive_nodes 条目数
    indegree_score(ref) = aligned_eu_count / max(aligned_eu_count)
    """

    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        # 构建 ref_id → 关联 EU 数量
        aligned_counts: dict[str, int] = {}
        alignment_map = {a["ref_id"]: a for a in alignments}

        for ref in refs:
            rid = ref["ref_id"]
            alignment = alignment_map.get(rid)
            if alignment is None:
                aligned_counts[rid] = 0
                continue
            count = self._count_aligned_eus(
                alignment.get("cognitive_nodes", {}))
            aligned_counts[rid] = count

        max_count = max(aligned_counts.values()) if aligned_counts else 1
        if max_count == 0:
            max_count = 1  # 避免除零

        return {
            rid: count / max_count
            for rid, count in aligned_counts.items()
        }

    @staticmethod
    def _count_aligned_eus(cognitive_nodes: dict) -> int:
        """统计 cognitive_nodes 中非空维度的 EU 条目总数。"""
        total = 0
        for _dim, entries in cognitive_nodes.items():
            if isinstance(entries, list):
                total += len(entries)
        return total


# ════════════════════════════════════════════════════════════
#  维度 B — 共现频率评分
# ════════════════════════════════════════════════════════════

class CooccurrenceScorer(BaseScorer):
    """基于 citation_context 精确匹配分组，计算共现伙伴数量。

    同一 citation_context → 同组；同组引用两两共现。
    cooccurrence_score(ref) = cooccur_partners / max(cooccur_partners)
    """

    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        # 按 citation_context 分组
        context_groups: dict[str, list[str]] = defaultdict(list)
        for ref in refs:
            ctx = ref.get("citation_context", "")
            if ctx:
                context_groups[ctx].append(ref["ref_id"])

        # 计算每个引用的共现伙伴数（同组其他引用数）
        cooccur_counts: dict[str, int] = {ref["ref_id"]: 0 for ref in refs}
        for _ctx, group_refs in context_groups.items():
            partner_count = len(group_refs) - 1
            for rid in group_refs:
                # 一个引用可能出现在多个上下文中，取累加值
                cooccur_counts[rid] = max(cooccur_counts[rid], partner_count)

        max_count = max(cooccur_counts.values()) if cooccur_counts else 1
        if max_count == 0:
            max_count = 1

        return {
            rid: count / max_count
            for rid, count in cooccur_counts.items()
        }


# ════════════════════════════════════════════════════════════
#  维度 C — 引用类型评分
# ════════════════════════════════════════════════════════════

class CitationTypeScorer(BaseScorer):
    """基于引用类型和 LLM 置信度评分。

    citation_type_score = type_base_weight[type] × citation_type_confidence
    """

    def __init__(self, config: EngineConfig | None = None):
        self._type_weights = (config or EngineConfig()).type_base_weights

    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        scores: dict[str, float | None] = {}
        for ref in refs:
            ctype = ref.get("citation_type", "supportive")
            confidence = ref.get("citation_type_confidence", 0.5)
            base = self._type_weights.get(ctype, 0.4)
            scores[ref["ref_id"]] = base * confidence
        return scores


# ════════════════════════════════════════════════════════════
#  维度 D — EU 置信度继承评分
# ════════════════════════════════════════════════════════════

class EUConfidenceScorer(BaseScorer):
    """基于关联 EU 节点的置信度和对齐置信度评分。

    对每个引用，收集其 alignment 中所有关联的 EU 节点：
      pairs = [(eu.confidence, alignment_entry.confidence)]
    eu_confidence_score = mean(eu_conf × align_conf)
    无对齐时返回 0.0
    """

    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        # 构建 eu_id → confidence 映射
        eu_conf_map: dict[str, float] = {
            eu["node_id"]: eu.get("confidence", 0.5)
            for eu in eu_nodes
        }

        alignment_map = {a["ref_id"]: a for a in alignments}
        scores: dict[str, float | None] = {}

        for ref in refs:
            rid = ref["ref_id"]
            alignment = alignment_map.get(rid)
            if alignment is None:
                scores[rid] = 0.0
                continue

            pairs = self._collect_pairs(
                alignment.get("cognitive_nodes", {}),
                eu_conf_map,
            )

            if not pairs:
                scores[rid] = 0.0
            else:
                scores[rid] = sum(
                    eu_c * align_c for eu_c, align_c in pairs
                ) / len(pairs)

        return scores

    @staticmethod
    def _collect_pairs(
        cognitive_nodes: dict,
        eu_conf_map: dict[str, float],
    ) -> list[tuple[float, float]]:
        """从 cognitive_nodes 中收集 (eu_confidence, alignment_confidence) 对。"""
        pairs: list[tuple[float, float]] = []
        for _dim, entries in cognitive_nodes.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                local_id = entry.get("local_id", "")
                align_conf = entry.get("confidence", 0.5)
                eu_conf = eu_conf_map.get(local_id, 0.5)
                pairs.append((eu_conf, align_conf))
        return pairs


# ════════════════════════════════════════════════════════════
#  维度 E — 外部权威度评分（预留接口）
# ════════════════════════════════════════════════════════════

class AuthorityScorer(BaseScorer):
    """基于外部数据的权威度评分。

    当前默认返回 None（不参与加权计算）。
    未来可接入 citation_count / h-index / impact_factor 等数据。
    """

    def __init__(self, external_data: dict[str, float] | None = None):
        self._data = external_data

    def score_all(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, float | None]:
        if self._data is None:
            return {ref["ref_id"]: None for ref in refs}

        # 有外部数据时，归一化到 [0, 1]
        raw: dict[str, float] = {}
        for ref in refs:
            rid = ref["ref_id"]
            raw[rid] = self._data.get(rid, 0.0)

        max_val = max(raw.values()) if raw else 1.0
        if max_val == 0:
            max_val = 1.0

        return {rid: val / max_val for rid, val in raw.items()}
