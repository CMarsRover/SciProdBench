"""
phase_distribution.py – 科研阶段分布规划器
============================================
在 Planner 之前运行，从图结构反推科研阶段分布。

核心思路:
  科研人员在不同阶段对同一篇论文会问完全不同的问题。
  例如方法论论文的 experiment 节点密集 → 实验设计期权重高；
  纯综述论文 contrast/claim 节点密集 → 文献调研期权重高。

算法:
  1. 统计图中各节点维度/边关系的分布
  2. 按照「阶段 ↔ 节点类型偏好」映射表计算每个阶段的节点密度
  3. 阶段权重 = f(节点密度) × 先验阶段频率
  4. 归一化后得到最终分布
  5. 按分布分配每阶段的问题配额及采样偏好
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .schemas import KnowledgeGraph


# ── 科研阶段枚举 ────────────────────────────────────────────────

class ResearchPhase(str, Enum):
    LITERATURE_REVIEW    = "literature_review"     # 文献调研期
    TOPIC_DESIGN         = "topic_design"           # 课题设计期
    EXPERIMENT_DESIGN    = "experiment_design"      # 实验设计期
    EXPERIMENT_ANALYSIS  = "experiment_analysis"    # 实验分析期
    PAPER_WRITING        = "paper_writing"          # 论文写作期


# ── 阶段配置 ────────────────────────────────────────────────────

@dataclass(frozen=True)
class PhaseSpec:
    """一个科研阶段的静态配置。"""
    phase: ResearchPhase
    label: str
    primary_dims: frozenset[str]
    secondary_dims: frozenset[str]
    preferred_edge_types: frozenset[str]
    question_traits: str
    default_prior: float
    preferred_strategies: tuple[str, ...]


# 五个科研阶段的完整配置
PHASE_SPECS: dict[ResearchPhase, PhaseSpec] = {

    ResearchPhase.LITERATURE_REVIEW: PhaseSpec(
        phase=ResearchPhase.LITERATURE_REVIEW,
        label="文献调研期",
        primary_dims=frozenset({"claim", "formulation"}),
        secondary_dims=frozenset({"contrast"}),
        preferred_edge_types=frozenset({"contradicts", "rebuts"}),
        question_traits="概念理解型: '这个方法是什么' '和XX方法的区别'",
        default_prior=0.20,
        preferred_strategies=("citation_anchored", "dimension_cover"),
    ),

    ResearchPhase.TOPIC_DESIGN: PhaseSpec(
        phase=ResearchPhase.TOPIC_DESIGN,
        label="课题设计期",
        primary_dims=frozenset({"assumption", "boundary"}),
        secondary_dims=frozenset({"claim"}),
        preferred_edge_types=frozenset({"grounds", "constrains", "limits"}),
        question_traits="可行性探索型: '这个假设成立的条件' '能否迁移到我的场景'",
        default_prior=0.15,
        preferred_strategies=("dimension_cover", "bfs"),
    ),

    ResearchPhase.EXPERIMENT_DESIGN: PhaseSpec(
        phase=ResearchPhase.EXPERIMENT_DESIGN,
        label="实验设计期",
        primary_dims=frozenset({"experiment"}),
        secondary_dims=frozenset({"evidence", "mechanism"}),
        preferred_edge_types=frozenset({"produces", "supports", "requires"}),
        question_traits="操作细节型: '对照组怎么设' '用什么指标验证'",
        default_prior=0.25,
        preferred_strategies=("bfs", "entropy_driven"),
    ),

    ResearchPhase.EXPERIMENT_ANALYSIS: PhaseSpec(
        phase=ResearchPhase.EXPERIMENT_ANALYSIS,
        label="实验分析期",
        primary_dims=frozenset({"mechanism", "evidence"}),
        secondary_dims=frozenset({"open"}),
        preferred_edge_types=frozenset({"explains", "supports", "contradicts"}),
        question_traits="解释归因型: '这个现象怎么解释' '和预期不符的原因'",
        default_prior=0.25,
        preferred_strategies=("entropy_driven", "bfs"),
    ),

    ResearchPhase.PAPER_WRITING: PhaseSpec(
        phase=ResearchPhase.PAPER_WRITING,
        label="论文写作期",
        primary_dims=frozenset({"boundary", "contrast"}),
        secondary_dims=frozenset({"assumption", "open"}),
        preferred_edge_types=frozenset({"contradicts", "limits", "constrains"}),
        question_traits="批判预判型: '可能的reviewer质疑' '边界条件怎么陈述'",
        default_prior=0.15,
        preferred_strategies=("citation_anchored", "dimension_cover"),
    ),
}


# ── 阶段 Profile 结果 ──────────────────────────────────────────

@dataclass
class PhaseProfile:
    """单个阶段的计算结果。"""
    phase: ResearchPhase
    label: str
    node_density: float
    edge_density: float
    combined_density: float
    prior: float
    raw_weight: float
    normalized_weight: float
    question_quota: int
    preferred_dims: list[str]
    preferred_strategies: list[str]
    question_traits: str


@dataclass
class PhaseDistribution:
    """阶段分布规划器的完整输出。"""
    phases: dict[str, PhaseProfile] = field(default_factory=dict)
    dominant_phase: str = ""
    paper_type_hint: str = ""
    total_questions: int = 0

    def get_sorted_phases(self) -> list[PhaseProfile]:
        return sorted(
            self.phases.values(),
            key=lambda p: p.normalized_weight,
            reverse=True,
        )

    def to_prompt_context(self) -> str:
        """生成供 LLM prompt 使用的阶段分布描述。"""
        lines = [
            f"论文类型倾向: {self.paper_type_hint}",
            f"主导阶段: {self.dominant_phase}",
            "",
            "各阶段权重与问题配额:",
        ]
        for pp in self.get_sorted_phases():
            lines.append(
                f"  - {pp.label} (weight={pp.normalized_weight:.2f}, "
                f"quota={pp.question_quota}): {pp.question_traits}"
            )
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dominant_phase": self.dominant_phase,
            "paper_type_hint": self.paper_type_hint,
            "total_questions": self.total_questions,
            "phases": {
                name: {
                    "label": pp.label,
                    "node_density": round(pp.node_density, 4),
                    "edge_density": round(pp.edge_density, 4),
                    "combined_density": round(pp.combined_density, 4),
                    "prior": pp.prior,
                    "raw_weight": round(pp.raw_weight, 4),
                    "normalized_weight": round(pp.normalized_weight, 4),
                    "question_quota": pp.question_quota,
                    "preferred_dims": pp.preferred_dims,
                    "preferred_strategies": pp.preferred_strategies,
                }
                for name, pp in self.phases.items()
            },
        }


# ── 阶段分布规划器 ──────────────────────────────────────────────

_PRIMARY_WEIGHT = 1.0
_SECONDARY_WEIGHT = 0.4
_EDGE_MIX_RATIO = 0.3       # edge_density 在 combined 中的占比
_DENSITY_EXPONENT = 0.5      # f(d) = (d + ε)^α, α=0.5 → 平方根, 避免极端分布
_DENSITY_FLOOR = 0.01        # ε, 保证零密度阶段也有最低权重
_MIN_QUOTA = 1               # 每阶段最少产生的问题数（当 weight > 0 时）


class PhaseDistributionPlanner:
    """从图结构反推科研阶段分布，在 Planner 之前运行。"""

    def __init__(
        self,
        prior_overrides: dict[str, float] | None = None,
        density_exponent: float = _DENSITY_EXPONENT,
    ):
        self._priors: dict[ResearchPhase, float] = {}
        for phase, spec in PHASE_SPECS.items():
            override = (prior_overrides or {}).get(phase.value)
            self._priors[phase] = override if override is not None else spec.default_prior
        self._alpha = density_exponent

    def plan(
        self,
        graph: KnowledgeGraph,
        target_questions: int = 10,
    ) -> PhaseDistribution:
        """分析图谱并返回阶段分布。"""
        dim_counts = self._count_dimensions(graph)
        edge_type_counts = self._count_edge_types(graph)
        edge_dim_pairs = self._count_edge_dim_pairs(graph)
        total_nodes = max(len(graph.nodes), 1)
        total_edges = max(len(graph.edges), 1)

        raw_weights: dict[ResearchPhase, float] = {}
        profiles: dict[str, PhaseProfile] = {}

        for phase, spec in PHASE_SPECS.items():
            node_density = self._compute_node_density(
                dim_counts, total_nodes, spec.primary_dims, spec.secondary_dims,
            )
            edge_density = self._compute_edge_density(
                edge_type_counts, edge_dim_pairs, total_edges, spec,
            )

            combined = (1 - _EDGE_MIX_RATIO) * node_density + _EDGE_MIX_RATIO * edge_density
            smoothed = (combined + _DENSITY_FLOOR) ** self._alpha
            raw_w = smoothed * self._priors[phase]
            raw_weights[phase] = raw_w

            profiles[phase.value] = PhaseProfile(
                phase=phase,
                label=spec.label,
                node_density=node_density,
                edge_density=edge_density,
                combined_density=combined,
                prior=self._priors[phase],
                raw_weight=raw_w,
                normalized_weight=0.0,
                question_quota=0,
                preferred_dims=sorted(spec.primary_dims | spec.secondary_dims),
                preferred_strategies=list(spec.preferred_strategies),
                question_traits=spec.question_traits,
            )

        # 归一化
        total_raw = sum(raw_weights.values()) or 1.0
        for phase in ResearchPhase:
            profiles[phase.value].normalized_weight = raw_weights[phase] / total_raw

        # 分配问题配额（最大余数法，保证总和 = target_questions）
        self._allocate_quotas(profiles, target_questions)

        dominant = max(profiles.values(), key=lambda p: p.normalized_weight)
        paper_type = self._infer_paper_type(dim_counts, total_nodes)

        dist = PhaseDistribution(
            phases=profiles,
            dominant_phase=dominant.label,
            paper_type_hint=paper_type,
            total_questions=target_questions,
        )
        return dist

    # ── 密度计算 ─────────────────────────────────────────────

    @staticmethod
    def _count_dimensions(graph: KnowledgeGraph) -> dict[str, int]:
        counts: dict[str, int] = {}
        for node in graph.nodes.values():
            d = node.dimension.value
            counts[d] = counts.get(d, 0) + 1
        return counts

    @staticmethod
    def _count_edge_types(graph: KnowledgeGraph) -> dict[str, int]:
        counts: dict[str, int] = {}
        for edge in graph.edges:
            rt = edge.relation_type.lower()
            counts[rt] = counts.get(rt, 0) + 1
        return counts

    @staticmethod
    def _count_edge_dim_pairs(graph: KnowledgeGraph) -> list[tuple[str, str, str]]:
        """返回 (source_dim, target_dim, relation_type) 三元组列表。"""
        triples: list[tuple[str, str, str]] = []
        for edge in graph.edges:
            src = graph.nodes.get(edge.source)
            tgt = graph.nodes.get(edge.target)
            if src and tgt:
                triples.append((
                    src.dimension.value,
                    tgt.dimension.value,
                    edge.relation_type.lower(),
                ))
        return triples

    @staticmethod
    def _compute_node_density(
        dim_counts: dict[str, int],
        total_nodes: int,
        primary: frozenset[str],
        secondary: frozenset[str],
    ) -> float:
        """加权节点密度: primary 权重 1.0, secondary 权重 0.4。"""
        score = 0.0
        for dim, cnt in dim_counts.items():
            if dim in primary:
                score += cnt * _PRIMARY_WEIGHT
            elif dim in secondary:
                score += cnt * _SECONDARY_WEIGHT
        return score / total_nodes

    @staticmethod
    def _compute_edge_density(
        edge_type_counts: dict[str, int],
        edge_dim_pairs: list[tuple[str, str, str]],
        total_edges: int,
        spec: PhaseSpec,
    ) -> float:
        """结合边类型偏好和端点维度偏好计算边密度。"""
        type_score = sum(
            edge_type_counts.get(et, 0) for et in spec.preferred_edge_types
        )

        pair_score = 0
        relevant_dims = spec.primary_dims | spec.secondary_dims
        for src_dim, tgt_dim, _ in edge_dim_pairs:
            if src_dim in relevant_dims or tgt_dim in relevant_dims:
                pair_score += 1

        return (0.6 * type_score + 0.4 * pair_score) / total_edges

    # ── 问题配额分配 ────────────────────────────────────────

    @staticmethod
    def _allocate_quotas(
        profiles: dict[str, PhaseProfile],
        target: int,
    ) -> None:
        """最大余数法分配配额，保证总和精确等于 target。"""
        items = list(profiles.values())
        raw_quotas = [p.normalized_weight * target for p in items]
        floors = [int(q) for q in raw_quotas]
        remainders = [(raw_quotas[i] - floors[i], i) for i in range(len(items))]
        remainders.sort(key=lambda x: x[0], reverse=True)

        allocated = sum(floors)
        deficit = target - allocated
        for _, idx in remainders[:deficit]:
            floors[idx] += 1

        for i, p in enumerate(items):
            p.question_quota = max(floors[i], _MIN_QUOTA if p.normalized_weight > 0.05 else 0)

        # 修正: 保证 _MIN_QUOTA 提升后总和仍然正确
        total = sum(p.question_quota for p in items)
        if total > target:
            over = total - target
            for p in sorted(items, key=lambda x: x.question_quota, reverse=True):
                if p.question_quota > _MIN_QUOTA and over > 0:
                    reduce = min(over, p.question_quota - _MIN_QUOTA)
                    p.question_quota -= reduce
                    over -= reduce

    # ── 论文类型推断 ────────────────────────────────────────

    @staticmethod
    def _infer_paper_type(
        dim_counts: dict[str, int],
        total_nodes: int,
    ) -> str:
        """根据维度分布推断论文大致类型。"""
        if total_nodes == 0:
            return "unknown"

        exp_ratio = dim_counts.get("experiment", 0) / total_nodes
        contrast_ratio = dim_counts.get("contrast", 0) / total_nodes
        form_ratio = dim_counts.get("formulation", 0) / total_nodes
        mech_ratio = dim_counts.get("mechanism", 0) / total_nodes

        if contrast_ratio > 0.25:
            return "综述/比较研究"
        if form_ratio > 0.20:
            return "理论/形式化研究"
        if exp_ratio > 0.30:
            return "实验驱动研究"
        if mech_ratio > 0.25:
            return "机制解释研究"
        return "混合型研究"
