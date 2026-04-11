"""认知节点关联强度分析。

通过共享引用关系，计算 EU 节点之间的关联强度，
输出包含共享引用详情、跨维度标记等丰富信息。
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations


class EUAssociationAnalyzer:
    """分析 EU 节点间的关联强度。"""

    def analyze(
        self,
        alignments: list[dict],
        eu_nodes: list[dict],
        ref_weights: dict[str, float],
        ref_types: dict[str, str],
    ) -> list[dict]:
        """计算 EU 节点间的关联强度。

        Args:
            alignments: alignment 列表
            eu_nodes: EU 节点列表（用于获取维度信息）
            ref_weights: {ref_id: composite_weight} 映射
            ref_types: {ref_id: citation_type} 映射

        Returns:
            eu_associations 列表，按 strength 降序排列
        """
        # 构建 eu_id → dimension 映射
        eu_dim_map: dict[str, str] = {
            eu["node_id"]: eu.get("dimension", "unknown")
            for eu in eu_nodes
        }

        # 构建 eu_id → set[ref_id] 映射（哪些引用关联了该 EU）
        eu_to_refs: dict[str, set[str]] = defaultdict(set)
        for alignment in alignments:
            rid = alignment["ref_id"]
            cognitive_nodes = alignment.get("cognitive_nodes", {})
            for _dim, entries in cognitive_nodes.items():
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    eu_id = entry.get("local_id", "")
                    if eu_id:
                        eu_to_refs[eu_id].add(rid)

        # 收集所有有引用关联的 EU 节点
        active_eus = sorted(eu_to_refs.keys())

        # 计算所有 EU 对之间的关联
        associations: list[dict] = []
        max_possible_weight = max(ref_weights.values()) if ref_weights else 1.0
        if max_possible_weight == 0:
            max_possible_weight = 1.0

        for eu_a, eu_b in combinations(active_eus, 2):
            shared_ref_ids = eu_to_refs[eu_a] & eu_to_refs[eu_b]
            if not shared_ref_ids:
                continue

            # 构建共享引用详情
            shared_refs = []
            for rid in sorted(shared_ref_ids):
                shared_refs.append({
                    "ref_id": rid,
                    "citation_type": ref_types.get(rid, "unknown"),
                    "composite_weight": round(ref_weights.get(rid, 0.0), 4),
                })

            # 计算关联强度：共享引用的权重之和 / (max_weight × 共享数)
            weight_sum = sum(ref_weights.get(rid, 0.0)
                             for rid in shared_ref_ids)
            strength = weight_sum / (max_possible_weight * len(shared_ref_ids))
            strength = min(strength, 1.0)

            # 找出主导引用类型（权重最高的引用的类型）
            dominant_ref = max(
                shared_ref_ids,
                key=lambda r: ref_weights.get(r, 0.0),
            )
            dominant_type = ref_types.get(dominant_ref, "unknown")

            # 判断是否跨维度
            dim_a = eu_dim_map.get(eu_a, "unknown")
            dim_b = eu_dim_map.get(eu_b, "unknown")

            associations.append({
                "source": eu_a,
                "source_dimension": dim_a,
                "target": eu_b,
                "target_dimension": dim_b,
                "shared_ref_count": len(shared_ref_ids),
                "shared_refs": shared_refs,
                "strength": round(strength, 4),
                "cross_dimension": dim_a != dim_b,
                "dominant_citation_type": dominant_type,
            })

        # 按 strength 降序排列
        associations.sort(key=lambda a: a["strength"], reverse=True)
        return associations
