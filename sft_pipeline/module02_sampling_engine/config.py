"""采样引擎配置与阈值常量。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SamplingConfig:
    """Module 02 全局采样配置。

    所有阈值均可通过 CLI 或构造函数覆盖。
    """

    # ── 全图覆盖 FullCoverageSampler ──────────────────────────
    optional_include_threshold: float = 0.35
    """Optional_Enhance 引用纳入全图种子的最低 composite_weight"""

    # ── 核心节点优先 CoreNodeSampler ──────────────────────────
    core_indegree_threshold: int = 10
    """EU 节点被视为"核心"的最低 indegree"""

    association_strength_threshold: float = 0.5
    """核心节点扩展邻居时的最低 eu_association strength"""

    # ── 论证链采样 ArgumentChainSampler ───────────────────────
    min_chain_length: int = 3
    """最短链路长度（维度数）"""

    max_chain_length: int = 5
    """最长链路长度（维度数）"""

    max_data_driven_seeds: int = 5
    """数据驱动链（DFS 发现）的最大产出数量，按链路 strength 排序取 top-N"""

    argument_chains: list[list[str]] = field(default_factory=lambda: [
        ["assumption", "claim", "mechanism", "evidence"],
        ["assumption", "claim", "boundary"],
        ["mechanism", "evidence", "contrast"],
        ["claim", "evidence", "open"],
    ])
    """预定义的论证链路模板"""

    dfs_excluded_start_dimensions: list[str] = field(default_factory=lambda: [
        "open", "boundary",
    ])
    """DFS 数据驱动链不允许以这些维度作为起始节点（这些维度作为链尾更合逻辑）"""

    # ── 跨维度组合 CrossDimensionSampler ──────────────────────
    cross_dim_min_strength: float = 0.5
    """跨维度关联的最低 strength"""

    cross_dim_merge_threshold: float = 0.7
    """跨维度种子合并的 Jaccard 阈值"""

    cross_dim_max_expansion: int = 2
    """跨维度种子最大扩展 EU 数量"""

    # ── 单维度深入 SingleDimensionSampler ─────────────────────
    min_nodes_per_dimension: int = 2
    """维度至少需要的 EU 节点数才会产出种子（设为 2 避免大量单 EU 种子）"""

    # ── 知识边界探测 KnowledgeBoundarySampler ─────────────────
    low_confidence_threshold: float = 0.4
    """低置信度 EU 门槛"""

    low_weight_threshold: float = 0.3
    """低权重引用门槛"""

    # ── 去重 ─────────────────────────────────────────────────
    dedup_threshold: float = 0.8
    """种子去重的 Jaccard 相似度阈值"""

    # ── 全局裁剪 ─────────────────────────────────────────────
    max_total_seeds: int | None = 10
    """去重后保留的最大种子数量。None 表示不限制。
    裁剪策略：每个策略至少保留 1 条 → 按种子质量分降序选满。"""

    # ── 策略选择 ─────────────────────────────────────────────
    enabled_strategies: list[str] | None = None
    """启用的策略列表；None 表示全部启用。
    可选值: full_coverage, core_node, argument_chain,
            cross_dimension, single_dimension, knowledge_boundary
    """

    # ── 版本 ─────────────────────────────────────────────────
    engine_version: str = "0.2.0"


# ── 粒度判定常量 ────────────────────────────────────────────
GRANULARITY_COARSE_MIN = 5
"""EU 节点数 >= 此值判定为 coarse"""

GRANULARITY_MEDIUM_MIN = 3
"""EU 节点数 >= 此值判定为 medium（< COARSE_MIN）"""


def determine_granularity(eu_count: int) -> str:
    """根据 EU 节点数判定种子粒度。"""
    if eu_count >= GRANULARITY_COARSE_MIN:
        return "coarse"
    elif eu_count >= GRANULARITY_MEDIUM_MIN:
        return "medium"
    return "fine"
