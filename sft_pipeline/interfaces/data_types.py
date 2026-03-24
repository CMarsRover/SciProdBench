# interfaces/data_types.py
"""
所有模块共享的数据结构定义
使用TypedDict + 普通dict，兼容Python 3.8+
"""

from typing import TypedDict, List, Dict, Optional, Any


# ─────────────────────────────────────────
# 基础原子类型
# ─────────────────────────────────────────

class EUNode(TypedDict):
    local_id: str
    dimension: str          # claim/mechanism/evidence/assumption/boundary/contrast/open/formulation
    text: str
    status: str             # resolved/partial/unresolved/missing
    confidence: float
    trigger_phrase: str
    search_queries: Dict[str, str]   # local_db / web_search
    source_section: str


class CognitiveLinkItem(TypedDict):
    local_id: str
    anchor_text: str
    confidence: float


class RefRecord(TypedDict):
    ref_id: str
    title: str
    abstract: str           # 可能为空字符串
    year: Optional[int]
    citation_type: str      # supportive/contrastive/derivative
    citation_context: str   # 可能为空字符串
    citation_type_reasoning: str
    cognitive_nodes: Dict[str, List[CognitiveLinkItem]]
    # 每个维度名 -> 命中的EU节点列表


# ─────────────────────────────────────────
# AnchorRecord：单篇anchor的完整数据
# ─────────────────────────────────────────

class AnchorRecord(TypedDict):
    anchor_id: str
    anchor_title: str
    anchor_abstract: str
    anchor_intro: str           # 用于提取research_question（可能为空）

    eu_nodes: Dict[str, EUNode]         # local_id -> EUNode
    gt_refs: Dict[str, RefRecord]       # ref_id -> RefRecord

    # 预计算索引（加速采样）
    dimension_index: Dict[str, List[str]]   # 维度名 -> ref_id列表
    status_index: Dict[str, List[str]]      # status -> eu_id列表


# ─────────────────────────────────────────
# NoiseRegistry：全局噪声库
# ─────────────────────────────────────────

class NoisePaperEntry(TypedDict):
    ref_id: str             # 全局唯一ID：{source_anchor_id}_{original_ref_id}
    title: str
    abstract: str
    year: Optional[int]
    source_anchor_id: str
    source_citation_type: str


class Tier1Entry(TypedDict):
    ref_id: str
    source_anchor_id: str
    difficulty: str         # high/medium/low
    difficulty_reason: str


class Tier2Entry(TypedDict):
    ref_id: str             # 来自本anchor自己的GT引用
    true_dimension: str
    displaced_to: str       # 被错放的维度（其他6个维度之一）
    is_own_anchor_ref: bool


class Tier3Entry(TypedDict):
    ref_id: str
    source_anchor_id: str
    original_ct: str        # 在source_anchor里的citation_type
    confuses_with_ct: str   # 混淆的目标类型
    dimension: str


class AnchorNoisePool(TypedDict):
    tier1: Dict[str, List[Tier1Entry]]  # difficulty -> entries
    tier2: List[Tier2Entry]
    tier3: List[Tier3Entry]


class NoiseRegistry(TypedDict):
    version: str
    built_at: str
    total_anchors: int
    global_paper_index: Dict[str, NoisePaperEntry]  # global_ref_id -> entry
    anchor_noise_candidates: Dict[str, AnchorNoisePool]  # anchor_id -> pool
    anchor_similarity: Dict[str, Dict[str, str]]     # anchor_a -> {anchor_b -> tier}


# ─────────────────────────────────────────
# GTTrajectory：单篇anchor的GT轨迹
# ─────────────────────────────────────────

class DimensionPlanItem(TypedDict):
    name: str
    eu_node_ids: List[str]
    eu_node_texts: List[str]
    expected_ref_count: int
    has_contrastive: bool
    has_partial: bool
    has_unresolved: bool
    preview_queries: List[str]


class ClassificationItem(TypedDict):
    ref_id: str
    title: str
    is_relevant: bool
    primary_dimension: str
    eu_nodes_hit: List[str]
    citation_type: str
    anchor_text: str
    confidence: float
    reasoning: str


class DimensionStatusItem(TypedDict):
    status: str             # resolved/partial/unresolved
    ref_count: int
    contrastive_count: int
    supportive_count: int
    gap_description: str    # partial时说明缺什么（LLM生成）
    tension_description: str  # 有contrastive时说明矛盾


class ReportSection(TypedDict):
    dimension: str
    content: str
    cited_refs: List[str]
    status_marker: str      # ✓ / ⚠ / ✗
    tension_note: str


class GTTrajectory(TypedDict):
    anchor_id: str
    research_question: str  # LLM从intro提取

    turn1_raw: Dict[str, Any]       # 结构化维度规划
    turn1_nl: str                   # 自然语言版

    turn2_raw: Dict[str, Any]       # 结构化分类结果
    turn2_nl: str

    turn3_raw: Dict[str, Any]       # 结构化完整性评估
    turn3_nl: str

    turn4_raw: Dict[str, Any]       # 结构化report
    turn4_nl: str

    generation_meta: Dict[str, Any]  # 生成元信息（token用量、时间等）


# ─────────────────────────────────────────
# SFTSample：最终训练样本
# ─────────────────────────────────────────

class CandidatePoolItem(TypedDict):
    pool_id: str            # 在检索池中的位置ID（pool_001...）
    ref_id: str
    title: str
    abstract: str
    _is_gt: bool            # 下划线=训练时不可见，仅验证用
    _true_dimension: str
    _noise_tier: str        # "" / "tier1_high" / "tier2" 等


class LossWeights(TypedDict):
    turn1: float
    turn2: float
    turn3: float
    turn4: float


class SFTSample(TypedDict):
    sample_id: str          # {anchor_id}_{type}_{idx}
    sample_type: str        # full_coverage/focal_dim/knowledge_gap/entity_blur
    anchor_id: str

    input_research_question: str
    input_candidate_pool: List[CandidatePoolItem]
    pool_stats: Dict[str, Any]

    output_turn1: str
    output_turn2: str
    output_turn3: str
    output_turn4: str

    loss_weights: LossWeights
    focus_dimension: str        # 焦点维度样本专用，其他为""
    blur_entities: List[str]    # 实体混淆样本专用

    quality_score: float        # 04验证后填入
    validation_passed: bool
    validation_issues: List[str]