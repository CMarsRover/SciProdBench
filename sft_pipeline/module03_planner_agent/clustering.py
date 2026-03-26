"""引用分簇逻辑。

使用 TF-IDF + 层次聚类（AgglomerativeClustering）对种子中的引用进行分簇，
并计算每个引用的分簇确定性分数，驱动 L1/L2 层级分配。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Sequence

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import PlannerConfig

logger = logging.getLogger(__name__)


@dataclass
class Cluster:
    """单个引用簇。"""

    cluster_id: int
    ref_ids: list[str]
    eu_alignment: list[str]  # 对齐的 EU node_id 列表
    certainty_scores: dict[str, float]  # {ref_id: certainty_score}

    @property
    def mean_certainty(self) -> float:
        if not self.certainty_scores:
            return 0.0
        return float(np.mean(list(self.certainty_scores.values())))

    @property
    def min_certainty(self) -> float:
        if not self.certainty_scores:
            return 0.0
        return float(min(self.certainty_scores.values()))


@dataclass
class ClusterResult:
    """分簇结果。"""

    clusters: list[Cluster]
    outlier_ref_ids: list[str]  # 低确定性引用 ref_id 列表
    tfidf_matrix: object = None  # scipy sparse matrix
    feature_names: list[str] = field(default_factory=list)
    ref_id_order: list[str] = field(default_factory=list)  # TF-IDF 矩阵行顺序

    @property
    def total_refs(self) -> int:
        return sum(len(c.ref_ids) for c in self.clusters)


def _build_feature_text(ref: dict, ref_context: str) -> str:
    """合并引用标题和上下文作为分簇特征文本。

    ref_context 现在是 title + abstract（来自 engine._build_ref_contexts），
    信息量远大于原来的 citation_context，分簇质量因此提升。
    为避免 title 重复，若 ref_context 已以 title 开头则直接使用。
    """
    title = ref.get("title", "")
    if not ref_context:
        return title
    # 若 ref_context 已包含 title（以 title 开头），直接使用避免重复
    if title and ref_context.startswith(title):
        return ref_context
    return f"{title} {ref_context}".strip()


def _align_cluster_to_eu(
    cluster_ref_ids: list[str],
    refs_by_id: dict[str, dict],
) -> list[str]:
    """将一个簇与 EU 节点对齐。

    策略：统计簇内引用的 aligned_eu_ids_in_seed 分布，
    返回出现频率最高的 EU 节点列表。
    """
    eu_counts: dict[str, int] = {}
    for rid in cluster_ref_ids:
        ref = refs_by_id.get(rid, {})
        for eu_id in ref.get("aligned_eu_ids_in_seed", []):
            eu_counts[eu_id] = eu_counts.get(eu_id, 0) + 1

    if not eu_counts:
        return []

    max_count = max(eu_counts.values())
    # 返回出现次数 >= max_count/2 的 EU（允许跨维度簇）
    threshold = max(1, max_count // 2)
    return [eu_id for eu_id, cnt in eu_counts.items() if cnt >= threshold]


class ReferenceClustering:
    """引用分簇器。"""

    def __init__(self, config: PlannerConfig | None = None):
        self._config = config or PlannerConfig()

    def cluster(
        self,
        refs: list[dict],
        ref_contexts: dict[str, str],
        eu_nodes: list[dict],
    ) -> ClusterResult:
        """对引用列表执行分簇。

        Parameters
        ----------
        refs : list[dict]
            种子中的引用列表（含 ref_id, title, aligned_eu_ids_in_seed 等）。
        ref_contexts : dict[str, str]
            {ref_id: citation_context} 映射（来自 enriched_bundle）。
        eu_nodes : list[dict]
            种子中的 EU 节点列表。

        Returns
        -------
        ClusterResult
        """
        if not refs:
            return ClusterResult(clusters=[], outlier_ref_ids=[], feature_names=[])

        # 单引用特殊处理
        if len(refs) == 1:
            ref = refs[0]
            rid = ref["ref_id"]
            eu_align = [
                eu_id
                for eu_id in ref.get("aligned_eu_ids_in_seed", [])
            ]
            cluster = Cluster(
                cluster_id=0,
                ref_ids=[rid],
                eu_alignment=eu_align,
                certainty_scores={rid: 1.0},
            )
            return ClusterResult(
                clusters=[cluster],
                outlier_ref_ids=[],
                feature_names=[],
                ref_id_order=[rid],
            )

        # 构建特征文本
        ref_id_order = [r["ref_id"] for r in refs]
        refs_by_id = {r["ref_id"]: r for r in refs}
        feature_texts = [
            _build_feature_text(r, ref_contexts.get(r["ref_id"], ""))
            for r in refs
        ]

        # TF-IDF 向量化
        vectorizer = TfidfVectorizer(
            max_features=self._config.tfidf_max_features,
            stop_words="english",
            ngram_range=self._config.tfidf_ngram_range,
        )
        tfidf_matrix = vectorizer.fit_transform(feature_texts)
        feature_names = vectorizer.get_feature_names_out().tolist()

        # 计算余弦相似度 → 距离矩阵
        sim_matrix = cosine_similarity(tfidf_matrix)
        dist_matrix = 1.0 - sim_matrix
        # 修正数值误差
        dist_matrix = np.clip(dist_matrix, 0.0, 2.0)

        # 层次聚类
        n_samples = len(refs)
        if n_samples <= 2:
            # 2 个引用直接看距离决定是否同簇
            if dist_matrix[0, 1] <= self._config.distance_threshold:
                labels = [0, 0]
            else:
                labels = [0, 1]
        else:
            # EU 驱动模式：用 EU 节点数决定目标簇数，避免每篇引用独占一个簇
            if self._config.eu_driven_clustering and eu_nodes:
                n_target = min(
                    max(1, len(eu_nodes) * self._config.max_subtasks_per_eu),
                    self._config.max_l1_subtasks,
                    n_samples,
                )
                model = AgglomerativeClustering(
                    n_clusters=n_target,
                    metric="precomputed",
                    linkage="average",
                )
            else:
                model = AgglomerativeClustering(
                    n_clusters=None,
                    distance_threshold=self._config.distance_threshold,
                    metric="precomputed",
                    linkage="average",
                )
            labels = model.fit_predict(dist_matrix).tolist()

        # 计算确定性分数
        certainty_map = self._compute_all_certainties(
            tfidf_matrix, labels, ref_id_order
        )

        # 组装 Cluster 对象
        cluster_map: dict[int, list[str]] = {}
        for rid, label in zip(ref_id_order, labels):
            cluster_map.setdefault(label, []).append(rid)

        clusters: list[Cluster] = []
        outlier_ref_ids: list[str] = []

        for cid, c_ref_ids in sorted(cluster_map.items()):
            eu_align = _align_cluster_to_eu(c_ref_ids, refs_by_id)
            c_certainties = {rid: certainty_map[rid] for rid in c_ref_ids}
            clusters.append(
                Cluster(
                    cluster_id=cid,
                    ref_ids=c_ref_ids,
                    eu_alignment=eu_align,
                    certainty_scores=c_certainties,
                )
            )
            # 标记低确定性引用
            for rid in c_ref_ids:
                if certainty_map[rid] < self._config.certainty_threshold:
                    outlier_ref_ids.append(rid)

        return ClusterResult(
            clusters=clusters,
            outlier_ref_ids=outlier_ref_ids,
            tfidf_matrix=tfidf_matrix,
            feature_names=feature_names,
            ref_id_order=ref_id_order,
        )

    def _compute_all_certainties(
        self,
        tfidf_matrix,
        labels: Sequence[int],
        ref_id_order: list[str],
    ) -> dict[str, float]:
        """计算所有引用的分簇确定性分数。"""
        labels_arr = np.array(labels)
        unique_labels = set(labels)
        n_clusters = len(unique_labels)

        # 如果只有 1 个簇，所有引用确定性为 1.0
        if n_clusters <= 1:
            return {rid: 1.0 for rid in ref_id_order}

        # 计算每个簇的中心
        dense = (
            tfidf_matrix.toarray()
            if hasattr(tfidf_matrix, "toarray")
            else np.array(tfidf_matrix)
        )
        centroids: dict[int, np.ndarray] = {}
        for lbl in unique_labels:
            mask = labels_arr == lbl
            centroids[lbl] = dense[mask].mean(axis=0)

        result: dict[str, float] = {}
        for i, rid in enumerate(ref_id_order):
            lbl = labels[i]
            vec = dense[i: i + 1]

            # 与自身簇中心的相似度
            intra_sim = float(
                cosine_similarity(vec, centroids[lbl].reshape(1, -1))[0, 0]
            )

            # 与最近的其他簇中心的相似度
            inter_sim = 0.0
            for other_lbl, centroid in centroids.items():
                if other_lbl == lbl:
                    continue
                sim = float(
                    cosine_similarity(vec, centroid.reshape(1, -1))[0, 0]
                )
                inter_sim = max(inter_sim, sim)

            certainty = intra_sim - inter_sim
            result[rid] = certainty

        return result
