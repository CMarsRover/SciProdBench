"""采样器基类与六大策略实现。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from typing import Any

from .config import SamplingConfig


# ═══════════════════════════════════════════════════════════════
# 辅助函数
# ═══════════════════════════════════════════════════════════════

def _build_ref_to_eu_map(references: list[dict]) -> dict[str, list[str]]:
    """构建 ref_id → aligned_eu_ids 映射。"""
    return {
        ref["ref_id"]: ref.get("aligned_eu_ids", [])
        for ref in references
    }


def _build_eu_to_ref_map(references: list[dict]) -> dict[str, list[dict]]:
    """构建 eu_id → [ref_dict, ...] 映射。"""
    mapping: dict[str, list[dict]] = defaultdict(list)
    for ref in references:
        for eu_id in ref.get("aligned_eu_ids", []):
            mapping[eu_id].append(ref)
    return dict(mapping)


def _eu_index(eu_nodes: list[dict]) -> dict[str, dict]:
    """构建 node_id → eu_node dict 索引。"""
    return {eu["node_id"]: eu for eu in eu_nodes}


def _ref_index(references: list[dict]) -> dict[str, dict]:
    """构建 ref_id → ref dict 索引。"""
    return {ref["ref_id"]: ref for ref in references}


def _collect_refs_for_eus(
    eu_ids: set[str],
    eu_to_refs: dict[str, list[dict]],
    *,
    core_only: bool = False,
    include_optional_above: float | None = None,
) -> list[str]:
    """收集一组 EU 节点关联的引用 ID。

    Args:
        eu_ids: EU 节点 ID 集合
        eu_to_refs: eu_id → [ref_dict] 映射
        core_only: 是否只收集 Core_Must_Find
        include_optional_above: 若非 None，则也纳入 composite_weight >= 此值的 Optional
    """
    seen: set[str] = set()
    result: list[str] = []
    for eu_id in eu_ids:
        for ref in eu_to_refs.get(eu_id, []):
            rid = ref["ref_id"]
            if rid in seen:
                continue
            label = ref.get("label", "")
            weight = ref.get("composite_weight", 0.0)
            if core_only:
                if label == "Core_Must_Find":
                    seen.add(rid)
                    result.append(rid)
                elif include_optional_above is not None and weight >= include_optional_above:
                    seen.add(rid)
                    result.append(rid)
            else:
                seen.add(rid)
                result.append(rid)
    return result


def _make_raw_seed(
    strategy_id: str,
    eu_ids: list[str],
    ref_ids: list[str],
    *,
    roles: dict[str, str] | None = None,
    chain_path: list[str] | None = None,
    focus_dimension: str | None = None,
    boundary_signals: list[str] | None = None,
) -> dict:
    """构建原始种子 dict（未组装完整 EU/ref 信息，仅含 ID）。

    engine.py 负责最终填充完整字段。
    """
    return {
        "strategy_tags": [strategy_id],
        "eu_node_ids": list(dict.fromkeys(eu_ids)),      # 保序去重
        "ref_ids": list(dict.fromkeys(ref_ids)),          # 保序去重
        "roles": roles or {},
        "chain_path": chain_path,
        "focus_dimension": focus_dimension,
        "boundary_signals": boundary_signals or [],
    }


# ═══════════════════════════════════════════════════════════════
# 基类
# ═══════════════════════════════════════════════════════════════

class BaseSampler(ABC):
    """采样器基类。每个子类实现一种采样策略。"""

    @property
    @abstractmethod
    def strategy_id(self) -> str:
        """策略唯一标识符。"""

    @abstractmethod
    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        """执行采样，返回原始种子列表。"""


# ═══════════════════════════════════════════════════════════════
# 策略 A — 全图覆盖
# ═══════════════════════════════════════════════════════════════

class FullCoverageSampler(BaseSampler):
    """选取所有 EU 节点 + 全量 Core 引用 + 高权重 Optional 引用。"""

    @property
    def strategy_id(self) -> str:
        return "full_coverage"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        if not eu_nodes:
            return []

        eu_ids = [eu["node_id"] for eu in eu_nodes]
        roles = {eid: "anchor" for eid in eu_ids}

        ref_ids: list[str] = []
        for ref in references:
            label = ref.get("label", "")
            weight = ref.get("composite_weight", 0.0)
            if label == "Core_Must_Find":
                ref_ids.append(ref["ref_id"])
            elif weight >= config.optional_include_threshold:
                ref_ids.append(ref["ref_id"])

        if not ref_ids:
            ref_ids = [r["ref_id"] for r in references]

        return [_make_raw_seed(
            self.strategy_id, eu_ids, ref_ids, roles=roles,
        )]


# ═══════════════════════════════════════════════════════════════
# 策略 B — 核心节点优先
# ═══════════════════════════════════════════════════════════════

class CoreNodeSampler(BaseSampler):
    """围绕高 indegree EU 节点生成种子。"""

    @property
    def strategy_id(self) -> str:
        return "core_node"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        if not eu_nodes:
            return []

        eu_to_refs = _build_eu_to_ref_map(references)
        eu_idx = _eu_index(eu_nodes)

        # 筛选核心 EU
        core_eus = [
            eu for eu in eu_nodes
            if eu.get("indegree", 0) >= config.core_indegree_threshold
        ]
        # 降级：选 indegree 最高的 top-2
        if not core_eus:
            sorted_eus = sorted(eu_nodes, key=lambda e: e.get(
                "indegree", 0), reverse=True)
            core_eus = sorted_eus[:2]

        # 构建 association 邻接表
        assoc_neighbors: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for assoc in eu_associations:
            src, tgt = assoc["source"], assoc["target"]
            strength = assoc.get("strength", 0.0)
            assoc_neighbors[src].append((tgt, strength))
            assoc_neighbors[tgt].append((src, strength))

        seeds: list[dict] = []
        for anchor_eu in core_eus:
            anchor_id = anchor_eu["node_id"]
            eu_ids = [anchor_id]
            roles: dict[str, str] = {anchor_id: "anchor"}

            # 扩展邻居
            for neighbor_id, strength in assoc_neighbors.get(anchor_id, []):
                if strength >= config.association_strength_threshold and neighbor_id in eu_idx:
                    eu_ids.append(neighbor_id)
                    roles[neighbor_id] = "neighbor"

            # 收集引用
            ref_ids = _collect_refs_for_eus(
                set(eu_ids), eu_to_refs, core_only=True,
            )
            # 若无 Core 引用，降级为全部引用
            if not ref_ids:
                ref_ids = _collect_refs_for_eus(set(eu_ids), eu_to_refs)

            if ref_ids:
                seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids, ref_ids, roles=roles,
                ))

        return seeds


# ═══════════════════════════════════════════════════════════════
# 策略 C — 论证链采样
# ═══════════════════════════════════════════════════════════════

class ArgumentChainSampler(BaseSampler):
    """沿认知维度链路采样，支持模板链 + 数据驱动链。"""

    @property
    def strategy_id(self) -> str:
        return "argument_chain"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        if not eu_nodes:
            return []

        eu_to_refs = _build_eu_to_ref_map(references)

        # 按维度分组，每维度选 confidence 最高的 EU
        dim_to_best: dict[str, dict] = {}
        dim_to_all: dict[str, list[dict]] = defaultdict(list)
        for eu in eu_nodes:
            dim = eu.get("dimension", "")
            dim_to_all[dim].append(eu)
            if dim not in dim_to_best or eu.get("confidence", 0) > dim_to_best[dim].get("confidence", 0):
                dim_to_best[dim] = eu

        seeds: list[dict] = []

        # --- 模板链 ---
        for chain_template in config.argument_chains:
            if len(chain_template) < config.min_chain_length:
                continue
            # 检查每个维度是否有 EU
            chain_eus: list[dict] = []
            valid = True
            for dim in chain_template:
                if dim in dim_to_best:
                    chain_eus.append(dim_to_best[dim])
                else:
                    valid = False
                    break
            if not valid:
                continue

            eu_ids = [eu["node_id"] for eu in chain_eus]
            roles = {eid: "chain_node" for eid in eu_ids}
            chain_path = [eu.get("dimension", "") for eu in chain_eus]

            ref_ids = _collect_refs_for_eus(
                set(eu_ids), eu_to_refs, core_only=True,
            )
            if not ref_ids:
                ref_ids = _collect_refs_for_eus(set(eu_ids), eu_to_refs)

            if ref_ids:
                seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids, ref_ids,
                    roles=roles, chain_path=chain_path,
                ))

        # --- 数据驱动链（基于 eu_associations 的 DFS）---
        if eu_associations:
            seeds.extend(self._discover_data_driven_chains(
                eu_nodes, eu_associations, eu_to_refs, config,
            ))

        return seeds

    def _discover_data_driven_chains(
        self,
        eu_nodes: list[dict],
        eu_associations: list[dict],
        eu_to_refs: dict[str, list[dict]],
        config: SamplingConfig,
    ) -> list[dict]:
        """通过 DFS 在跨维度 association 图上搜索链路。

        产出数量受 config.max_data_driven_seeds 限制，
        按路径上 association strength 总和降序取 top-N。
        """
        eu_idx = _eu_index(eu_nodes)

        # 只用 cross_dimension 边构建邻接表（带 strength）
        adj: dict[str, list[str]] = defaultdict(list)
        edge_strength: dict[frozenset[str], float] = {}
        for assoc in eu_associations:
            if assoc.get("cross_dimension", False):
                src, tgt = assoc["source"], assoc["target"]
                adj[src].append(tgt)
                adj[tgt].append(src)
                edge_strength[frozenset((src, tgt))] = assoc.get(
                    "strength", 0.0)

        # DFS 搜索所有长度 >= min_chain_length 的简单路径
        all_paths: list[list[str]] = []
        node_ids = list(adj.keys())

        # 过滤不合逻辑的起始维度（如 open, boundary 不应作为链头）
        excluded_starts = set(config.dfs_excluded_start_dimensions)

        for start in node_ids:
            # 跳过被排除的起始维度
            start_dim = eu_idx.get(start, {}).get("dimension", "")
            if start_dim in excluded_starts:
                continue
            stack: list[tuple[str, list[str]]] = [(start, [start])]
            while stack:
                current, path = stack.pop()
                if len(path) >= config.min_chain_length:
                    # 检查路径上维度是否各不相同
                    dims = [eu_idx[nid].get("dimension", "")
                            for nid in path if nid in eu_idx]
                    if len(set(dims)) == len(dims):
                        all_paths.append(list(path))
                if len(path) >= config.max_chain_length:
                    continue
                for neighbor in adj.get(current, []):
                    if neighbor not in path and neighbor in eu_idx:
                        stack.append((neighbor, path + [neighbor]))

        # 去重
        seen_paths: set[frozenset[str]] = set()
        unique_paths: list[list[str]] = []
        for path in all_paths:
            key = frozenset(path)
            if key not in seen_paths:
                seen_paths.add(key)
                unique_paths.append(path)

        # 按路径 strength 总和降序排序，取 top-N
        def _path_strength(path: list[str]) -> float:
            total = 0.0
            for i in range(len(path) - 1):
                total += edge_strength.get(
                    frozenset((path[i], path[i + 1])), 0.0)
            return total

        unique_paths.sort(key=_path_strength, reverse=True)
        unique_paths = unique_paths[:config.max_data_driven_seeds]

        seeds: list[dict] = []
        for path in unique_paths:
            roles = {nid: "chain_node" for nid in path}
            chain_path = [eu_idx[nid].get("dimension", "")
                          for nid in path if nid in eu_idx]
            ref_ids = _collect_refs_for_eus(
                set(path), eu_to_refs, core_only=True,
            )
            if not ref_ids:
                ref_ids = _collect_refs_for_eus(set(path), eu_to_refs)

            if ref_ids:
                seeds.append(_make_raw_seed(
                    self.strategy_id, list(path), ref_ids,
                    roles=roles, chain_path=chain_path,
                ))

        return seeds


# ═══════════════════════════════════════════════════════════════
# 策略 D — 跨维度组合
# ═══════════════════════════════════════════════════════════════

class CrossDimensionSampler(BaseSampler):
    """基于 eu_associations 的跨维度节点簇采样。"""

    @property
    def strategy_id(self) -> str:
        return "cross_dimension"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        if not eu_associations:
            return []

        eu_idx = _eu_index(eu_nodes)
        ref_idx = _ref_index(references)
        eu_to_refs = _build_eu_to_ref_map(references)

        # 筛选跨维度 + 高强度关联
        cross_assocs = [
            a for a in eu_associations
            if a.get("cross_dimension", False)
            and a.get("strength", 0) >= config.cross_dim_min_strength
        ]
        cross_assocs.sort(key=lambda a: a.get("strength", 0), reverse=True)

        raw_seeds: list[dict] = []
        for assoc in cross_assocs:
            src, tgt = assoc["source"], assoc["target"]
            if src not in eu_idx or tgt not in eu_idx:
                continue

            eu_ids = [src, tgt]
            roles: dict[str, str] = {src: "anchor", tgt: "anchor"}

            # 收集 shared_refs
            ref_ids: list[str] = []
            for sr in assoc.get("shared_refs", []):
                rid = sr.get("ref_id", "")
                if rid in ref_idx:
                    ref_ids.append(rid)

            # 扩展：找与 shared_refs 关联的其他 EU（限制数量）
            expansion_count = 0
            for rid in list(ref_ids):
                if expansion_count >= config.cross_dim_max_expansion:
                    break
                ref = ref_idx.get(rid)
                if not ref:
                    continue
                for aligned_eu in ref.get("aligned_eu_ids", []):
                    if aligned_eu not in eu_ids and aligned_eu in eu_idx:
                        eu_ids.append(aligned_eu)
                        roles[aligned_eu] = "neighbor"
                        expansion_count += 1
                        if expansion_count >= config.cross_dim_max_expansion:
                            break

            # 补充关联引用
            extra_refs = _collect_refs_for_eus(
                set(eu_ids), eu_to_refs, core_only=True,
            )
            for rid in extra_refs:
                if rid not in ref_ids:
                    ref_ids.append(rid)

            if ref_ids:
                raw_seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids, ref_ids, roles=roles,
                ))

        # 合并高度重叠的种子
        return self._merge_overlapping(raw_seeds, config.cross_dim_merge_threshold)

    @staticmethod
    def _merge_overlapping(seeds: list[dict], threshold: float) -> list[dict]:
        """合并 EU 集合 Jaccard >= threshold 的种子。"""
        if len(seeds) <= 1:
            return seeds

        # 简单贪心合并
        merged: list[dict] = []
        used: set[int] = set()

        for i, seed_a in enumerate(seeds):
            if i in used:
                continue
            current_eus = set(seed_a["eu_node_ids"])
            current_refs = list(seed_a["ref_ids"])
            current_roles = dict(seed_a.get("roles", {}))

            for j in range(i + 1, len(seeds)):
                if j in used:
                    continue
                other_eus = set(seeds[j]["eu_node_ids"])
                intersection = current_eus & other_eus
                union = current_eus | other_eus
                jaccard = len(intersection) / len(union) if union else 0
                if jaccard >= threshold:
                    # 合并
                    current_eus = union
                    for rid in seeds[j]["ref_ids"]:
                        if rid not in current_refs:
                            current_refs.append(rid)
                    current_roles.update(seeds[j].get("roles", {}))
                    used.add(j)

            merged.append(_make_raw_seed(
                "cross_dimension",
                list(current_eus),
                current_refs,
                roles=current_roles,
            ))
            used.add(i)

        return merged


# ═══════════════════════════════════════════════════════════════
# 策略 E — 单维度深入
# ═══════════════════════════════════════════════════════════════

class SingleDimensionSampler(BaseSampler):
    """对每个有效维度产出一个聚焦种子。"""

    @property
    def strategy_id(self) -> str:
        return "single_dimension"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        if not eu_nodes:
            return []

        eu_to_refs = _build_eu_to_ref_map(references)

        # 按维度分组
        dim_groups: dict[str, list[dict]] = defaultdict(list)
        for eu in eu_nodes:
            dim_groups[eu.get("dimension", "unknown")].append(eu)

        seeds: list[dict] = []
        for dim, eus in dim_groups.items():
            if len(eus) < config.min_nodes_per_dimension:
                continue

            eu_ids = [eu["node_id"] for eu in eus]
            roles = {eid: "anchor" for eid in eu_ids}
            ref_ids = _collect_refs_for_eus(set(eu_ids), eu_to_refs)

            if ref_ids:
                seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids, ref_ids,
                    roles=roles, focus_dimension=dim,
                ))

        return seeds


# ═══════════════════════════════════════════════════════════════
# 策略 F — 知识边界探测
# ═══════════════════════════════════════════════════════════════

class KnowledgeBoundarySampler(BaseSampler):
    """主动选择包含不确定性信号的子图。"""

    @property
    def strategy_id(self) -> str:
        return "knowledge_boundary"

    def sample(
        self,
        eu_nodes: list[dict],
        references: list[dict],
        eu_associations: list[dict],
        config: SamplingConfig,
    ) -> list[dict]:
        eu_idx = _eu_index(eu_nodes)
        eu_to_refs = _build_eu_to_ref_map(references)
        ref_to_eus = _build_ref_to_eu_map(references)

        # 收集不确定性 EU
        uncertain_eus: list[dict] = []
        for eu in eu_nodes:
            signals = self._get_eu_signals(eu, config)
            if signals:
                uncertain_eus.append(eu)

        # 收集不确定性引用
        uncertain_refs: list[dict] = []
        for ref in references:
            signals = self._get_ref_signals(ref, config)
            if signals:
                uncertain_refs.append(ref)

        if not uncertain_eus and not uncertain_refs:
            return []

        # 构建 association 邻接表（用于找对比锚点）
        assoc_neighbors: dict[str, list[str]] = defaultdict(list)
        for assoc in eu_associations:
            assoc_neighbors[assoc["source"]].append(assoc["target"])
            assoc_neighbors[assoc["target"]].append(assoc["source"])

        seeds: list[dict] = []

        # 对每个不确定性 EU 构建种子
        used_uncertain_refs: set[str] = set()
        for eu in uncertain_eus:
            eu_id = eu["node_id"]
            eu_signals = self._get_eu_signals(eu, config)
            eu_ids = [eu_id]
            roles: dict[str, str] = {eu_id: "boundary_probe"}

            # 找对比锚点（关联的确定性 EU）
            for neighbor_id in assoc_neighbors.get(eu_id, []):
                if neighbor_id in eu_idx:
                    neighbor = eu_idx[neighbor_id]
                    if not self._get_eu_signals(neighbor, config):
                        eu_ids.append(neighbor_id)
                        roles[neighbor_id] = "anchor"
                        break  # 只取一个对比锚点

            # 收集引用（优先不确定性引用）
            ref_ids: list[str] = []
            all_ref_ids = _collect_refs_for_eus(set(eu_ids), eu_to_refs)

            # 先加不确定性引用
            uncertain_ref_ids = {r["ref_id"] for r in uncertain_refs}
            for rid in all_ref_ids:
                if rid in uncertain_ref_ids:
                    ref_ids.append(rid)
                    used_uncertain_refs.add(rid)
            # 再加确定性引用
            for rid in all_ref_ids:
                if rid not in ref_ids:
                    ref_ids.append(rid)

            # 收集所有信号
            boundary_signals = list(eu_signals)
            for rid in ref_ids:
                ref = next((r for r in references if r["ref_id"] == rid), None)
                if ref:
                    boundary_signals.extend(self._get_ref_signals(ref, config))

            if ref_ids:
                seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids, ref_ids,
                    roles=roles, boundary_signals=list(
                        dict.fromkeys(boundary_signals)),
                ))

        # 处理孤立的不确定性引用（未被任何不确定性 EU 覆盖）
        orphan_refs = [
            r for r in uncertain_refs
            if r["ref_id"] not in used_uncertain_refs
        ]
        if orphan_refs:
            eu_ids_for_orphans: list[str] = []
            roles_orphans: dict[str, str] = {}
            ref_ids_orphans: list[str] = []
            signals_orphans: list[str] = []

            for ref in orphan_refs:
                ref_ids_orphans.append(ref["ref_id"])
                signals_orphans.extend(self._get_ref_signals(ref, config))
                for eu_id in ref.get("aligned_eu_ids", []):
                    if eu_id not in eu_ids_for_orphans and eu_id in eu_idx:
                        eu_ids_for_orphans.append(eu_id)
                        roles_orphans[eu_id] = "anchor"

            if eu_ids_for_orphans and ref_ids_orphans:
                seeds.append(_make_raw_seed(
                    self.strategy_id, eu_ids_for_orphans, ref_ids_orphans,
                    roles=roles_orphans,
                    boundary_signals=list(dict.fromkeys(signals_orphans)),
                ))

        return seeds

    @staticmethod
    def _get_eu_signals(eu: dict, config: SamplingConfig) -> list[str]:
        """获取 EU 节点的不确定性信号列表。"""
        signals: list[str] = []
        if eu.get("dimension") == "open":
            signals.append("open_dimension")
        if eu.get("status") == "partial":
            signals.append("partial_status")
        if eu.get("confidence", 1.0) < config.low_confidence_threshold:
            signals.append("low_confidence")
        return signals

    @staticmethod
    def _get_ref_signals(ref: dict, config: SamplingConfig) -> list[str]:
        """获取引用节点的不确定性信号列表。"""
        signals: list[str] = []
        if ref.get("doi") is None:
            signals.append("missing_doi")
        if ref.get("composite_weight", 1.0) < config.low_weight_threshold:
            signals.append("low_weight")
        return signals


# ═══════════════════════════════════════════════════════════════
# 所有采样器注册表
# ═══════════════════════════════════════════════════════════════

ALL_SAMPLERS: list[type[BaseSampler]] = [
    FullCoverageSampler,
    CoreNodeSampler,
    ArgumentChainSampler,
    CrossDimensionSampler,
    SingleDimensionSampler,
    KnowledgeBoundarySampler,
]
