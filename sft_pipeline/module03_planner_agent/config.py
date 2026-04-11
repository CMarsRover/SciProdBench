"""Module 03 配置类与阈值常量。"""

from __future__ import annotations

from dataclasses import dataclass, field

# LLMConfig 统一从 model_llm 导入
from sft_pipeline.model_llm.config import LLMConfig

__all__ = ["LLMConfig", "PlannerConfig"]


@dataclass
class PlannerConfig:
    """Module 03 规划引擎配置。"""

    # ── 分簇参数 ──
    distance_threshold: float = 0.35  # 层次聚类距离阈值（fallback，eu_driven=True 时不使用）
    certainty_threshold: float = 0.15  # L1/L2 分层的确定性阈值
    tfidf_max_features: int = 500  # TF-IDF 最大特征数
    tfidf_ngram_range: tuple[int, int] = (1, 2)  # TF-IDF n-gram 范围
    min_cluster_size: int = 1  # 最小簇大小
    # ── EU 驱动分簇 ──
    eu_driven_clustering: bool = True   # 用 EU 节点数决定目标簇数
    max_subtasks_per_eu: int = 2        # 每个 EU 节点最多对应的子任务数
    max_l1_subtasks: int = 12           # 每棵树 L1 子任务硬上限

    # ── 查询生成参数 ──
    max_depth: int = 2  # 最大查询树深度
    keyword_top_k: int = 8  # 提供给 LLM prompt 的上下文关键词数
    max_keyword_queries: int = 0  # 每个子任务最大关键词查询数（0=不生成）
    max_semantic_queries: int = 1  # 每个子任务最大语义查询数（LLM 生成）

    # ── LLM 配置 ──
    llm_config: LLMConfig = field(default_factory=LLMConfig)

    # ── query_style 映射 ──
    style_mapping: dict[str, str] = field(default_factory=lambda: {
        "full_coverage": "comprehensive_review",
        "core_node": "focused_deep_dive",
        "argument_chain": "multi_hop_reasoning",
        "cross_dimension": "cross_domain_synthesis",
        "single_dimension": "dimension_focused",
        "knowledge_boundary": "exploratory_boundary",
    })
