"""
paper_profiler.py – 论文类型感知与阶段分类器
=============================================
基于知识图谱的维度分布模式，识别论文的认知类型（archetype），
并为后续采样和问题生成提供先验指导。

核心设计：
  1. 从维度分布中提取特征向量（dimension signature）
  2. 用分类表匹配论文 archetype（支持多标签）
  3. 为每种 archetype 提供采样偏好 + 问题类型建议
  4. 通过 hook 记录 profiling 结果

论文 Archetype 分类表（基于维度分布主导模式）：
┌──────────────────────┬──────────────────────────────────┬─────────────────────────────────┐
│ Archetype            │ 主导维度                          │ 典型问题类型                     │
├──────────────────────┼──────────────────────────────────┼─────────────────────────────────┤
│ experimental         │ Experiment + Evidence ≥ 50%       │ 方法论 / 数据解读 / 可重复性      │
│ theoretical          │ Formulation + Mechanism + Claim   │ 推导逻辑 / 假设检验 / 形式化      │
│ exploratory          │ Contrast + Boundary + Open        │ 开放性问题 / 限制条件 / 跨域对比  │
│ mechanism_driven     │ Mechanism + Evidence              │ 因果推理 / 反事实 / 中间步骤       │
│ review_comparative   │ Contrast + Claim                  │ 方法对比 / 综合评价 / 争议聚焦    │
│ assumption_heavy     │ Assumption + Boundary             │ 前提质疑 / 鲁棒性 / 迁移边界      │
│ data_driven          │ Evidence + Experiment (无 Mech)   │ 统计/定量 / 可视化 / 效应量       │
│ balanced             │ 无明显主导                         │ 均匀采样 / 多角度探索            │
└──────────────────────┴──────────────────────────────────┴─────────────────────────────────┘
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .schemas import KnowledgeGraph


# ── Archetype 定义 ────────────────────────────────────────────────

@dataclass(frozen=True)
class ArchetypeSpec:
    """论文 archetype 的静态规格。"""
    name: str
    label: str
    dominant_dims: frozenset[str]
    threshold: float  # 主导维度占比需超过此值
    sampling_bias: dict[str, float]  # 维度 → 权重偏好（用于采样）
    question_style: str
    phase_affinity: list[str]  # 与哪些科研阶段关联度最高


ARCHETYPE_SPECS: list[ArchetypeSpec] = [
    ArchetypeSpec(
        name="experimental",
        label="实验驱动型",
        dominant_dims=frozenset({"experiment", "evidence"}),
        threshold=0.45,
        sampling_bias={"experiment": 1.2, "evidence": 1.1, "mechanism": 0.9, "claim": 0.8},
        question_style="方法论/数据解读/可重复性验证",
        phase_affinity=["experiment_design", "experiment_analysis"],
    ),
    ArchetypeSpec(
        name="theoretical",
        label="理论推导型",
        dominant_dims=frozenset({"formulation", "mechanism", "claim"}),
        threshold=0.45,
        sampling_bias={"formulation": 1.3, "mechanism": 1.2, "claim": 1.0, "experiment": 0.6},
        question_style="推导逻辑/假设检验/形式化表达",
        phase_affinity=["literature_review", "topic_design"],
    ),
    ArchetypeSpec(
        name="exploratory",
        label="开放探索型",
        dominant_dims=frozenset({"contrast", "boundary", "open"}),
        threshold=0.35,
        sampling_bias={"contrast": 1.3, "boundary": 1.2, "open": 1.2, "claim": 1.0},
        question_style="开放性问题/限制条件/跨域对比",
        phase_affinity=["paper_writing", "literature_review"],
    ),
    ArchetypeSpec(
        name="mechanism_driven",
        label="机制解释型",
        dominant_dims=frozenset({"mechanism", "evidence"}),
        threshold=0.40,
        sampling_bias={"mechanism": 1.3, "evidence": 1.1, "claim": 1.0, "experiment": 0.8},
        question_style="因果推理/反事实/中间步骤拆解",
        phase_affinity=["experiment_analysis", "topic_design"],
    ),
    ArchetypeSpec(
        name="review_comparative",
        label="综述对比型",
        dominant_dims=frozenset({"contrast", "claim"}),
        threshold=0.35,
        sampling_bias={"contrast": 1.4, "claim": 1.2, "boundary": 1.0, "formulation": 0.9},
        question_style="方法对比/综合评价/争议聚焦",
        phase_affinity=["literature_review", "paper_writing"],
    ),
    ArchetypeSpec(
        name="assumption_heavy",
        label="假设密集型",
        dominant_dims=frozenset({"assumption", "boundary"}),
        threshold=0.25,
        sampling_bias={"assumption": 1.4, "boundary": 1.3, "claim": 1.0, "mechanism": 0.9},
        question_style="前提质疑/鲁棒性测试/迁移边界",
        phase_affinity=["topic_design", "paper_writing"],
    ),
    ArchetypeSpec(
        name="data_driven",
        label="数据驱动型",
        dominant_dims=frozenset({"evidence", "experiment"}),
        threshold=0.50,
        sampling_bias={"evidence": 1.3, "experiment": 1.2, "formulation": 1.0, "claim": 0.8},
        question_style="统计/定量分析/可视化/效应量",
        phase_affinity=["experiment_analysis", "experiment_design"],
    ),
]


# ── Profiling 结果 ────────────────────────────────────────────────

@dataclass
class DimensionSignature:
    """维度分布特征向量。"""
    dim_ratios: dict[str, float] = field(default_factory=dict)
    dim_counts: dict[str, int] = field(default_factory=dict)
    total_nodes: int = 0
    edge_type_ratios: dict[str, float] = field(default_factory=dict)
    connectivity: float = 0.0  # edges / nodes

    @property
    def dominant_dims(self) -> list[str]:
        """按占比降序返回维度列表。"""
        return sorted(self.dim_ratios.keys(), key=lambda d: self.dim_ratios[d], reverse=True)

    @property
    def top_dim(self) -> str:
        return self.dominant_dims[0] if self.dominant_dims else ""


@dataclass
class ProfileResult:
    """PaperProfiler 的完整输出。"""
    paper_id: str
    signature: DimensionSignature
    matched_archetypes: list[tuple[str, float]]  # [(archetype_name, match_score)]
    primary_archetype: str
    primary_label: str
    sampling_bias: dict[str, float]
    question_style: str
    phase_affinity: list[str]
    warnings: list[str] = field(default_factory=list)

    def to_prompt_hint(self) -> str:
        """生成注入 prompt 的简洁指导。"""
        lines = [
            f"论文认知类型: {self.primary_label}",
            f"维度主导: {', '.join(self.signature.dominant_dims[:3])}",
            f"建议问题风格: {self.question_style}",
        ]
        if len(self.matched_archetypes) > 1:
            secondary = self.matched_archetypes[1]
            lines.append(f"次要类型: {secondary[0]} (score={secondary[1]:.2f})")
        if self.warnings:
            lines.append(f"注意: {'; '.join(self.warnings)}")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "primary_archetype": self.primary_archetype,
            "primary_label": self.primary_label,
            "matched_archetypes": [
                {"name": name, "score": round(score, 4)}
                for name, score in self.matched_archetypes
            ],
            "dimension_signature": {
                "dim_ratios": {k: round(v, 4) for k, v in self.signature.dim_ratios.items()},
                "dim_counts": self.signature.dim_counts,
                "total_nodes": self.signature.total_nodes,
                "connectivity": round(self.signature.connectivity, 4),
            },
            "sampling_bias": {k: round(v, 3) for k, v in self.sampling_bias.items()},
            "question_style": self.question_style,
            "phase_affinity": self.phase_affinity,
            "warnings": self.warnings,
        }


# ── PaperProfiler 核心 ────────────────────────────────────────────

class PaperProfiler:
    """分析图谱的维度分布，识别论文认知类型并输出采样/生成指导。"""

    def profile(self, graph: KnowledgeGraph) -> ProfileResult:
        """对图谱进行 profiling，返回类型分析结果。"""
        sig = self._compute_signature(graph)
        matches = self._match_archetypes(sig)
        warnings = self._detect_anomalies(sig)

        if matches:
            best_name, best_score = matches[0]
            best_spec = next(s for s in ARCHETYPE_SPECS if s.name == best_name)
            return ProfileResult(
                paper_id=graph.paper_id,
                signature=sig,
                matched_archetypes=matches,
                primary_archetype=best_name,
                primary_label=best_spec.label,
                sampling_bias=dict(best_spec.sampling_bias),
                question_style=best_spec.question_style,
                phase_affinity=list(best_spec.phase_affinity),
                warnings=warnings,
            )

        return ProfileResult(
            paper_id=graph.paper_id,
            signature=sig,
            matched_archetypes=matches,
            primary_archetype="balanced",
            primary_label="均衡型",
            sampling_bias={d: 1.0 for d in sig.dim_ratios},
            question_style="多角度均匀探索",
            phase_affinity=["experiment_analysis", "literature_review"],
            warnings=warnings,
        )

    def _compute_signature(self, graph: KnowledgeGraph) -> DimensionSignature:
        """计算图谱的维度分布特征。"""
        total = max(len(graph.nodes), 1)
        dim_counts: dict[str, int] = {}
        for node in graph.nodes.values():
            d = node.dimension.value
            dim_counts[d] = dim_counts.get(d, 0) + 1

        dim_ratios = {d: c / total for d, c in dim_counts.items()}

        edge_types: dict[str, int] = {}
        for edge in graph.edges:
            rt = edge.relation_type.lower()
            edge_types[rt] = edge_types.get(rt, 0) + 1
        total_edges = max(len(graph.edges), 1)
        edge_ratios = {et: c / total_edges for et, c in edge_types.items()}

        return DimensionSignature(
            dim_ratios=dim_ratios,
            dim_counts=dim_counts,
            total_nodes=total,
            edge_type_ratios=edge_ratios,
            connectivity=len(graph.edges) / total,
        )

    def _match_archetypes(
        self, sig: DimensionSignature,
    ) -> list[tuple[str, float]]:
        """计算与每个 archetype 的匹配分数。"""
        scores: list[tuple[str, float]] = []

        for spec in ARCHETYPE_SPECS:
            dominant_ratio = sum(
                sig.dim_ratios.get(d, 0.0) for d in spec.dominant_dims
            )
            if dominant_ratio >= spec.threshold:
                coverage = sum(
                    1 for d in spec.dominant_dims if d in sig.dim_ratios
                ) / len(spec.dominant_dims)
                score = dominant_ratio * (0.6 + 0.4 * coverage)
                scores.append((spec.name, score))

        scores.sort(key=lambda x: x[1], reverse=True)
        return scores

    def _detect_anomalies(self, sig: DimensionSignature) -> list[str]:
        """检测维度分布中的异常模式。"""
        warnings: list[str] = []

        if sig.total_nodes < 5:
            warnings.append(f"图谱节点过少({sig.total_nodes})，profiling 可信度低")

        if sig.connectivity < 0.5:
            warnings.append(f"连通性低({sig.connectivity:.2f})，可能有孤立节点")

        single_dim_ratio = max(sig.dim_ratios.values()) if sig.dim_ratios else 0
        if single_dim_ratio > 0.6:
            top = sig.top_dim
            warnings.append(f"维度分布极度不均（{top} 占 {single_dim_ratio:.0%}），采样可能受限")

        missing_critical = {"claim", "evidence"} - set(sig.dim_ratios.keys())
        if missing_critical:
            warnings.append(f"缺少关键维度: {missing_critical}")

        return warnings


# ── Hook 集成辅助 ────────────────────────────────────────────────

def profile_and_emit(
    graph: KnowledgeGraph,
    hook_manager: Any | None = None,
) -> ProfileResult:
    """便捷函数：profile + 通过 hook 记录。"""
    profiler = PaperProfiler()
    result = profiler.profile(graph)

    if hook_manager is not None and hasattr(hook_manager, "emit"):
        hook_manager.emit(
            "on_paper_profiled",
            profile=result,
            paper_id=graph.paper_id,
        )

    return result
