"""
planner.py – 规划器
====================
把大目标拆成小步骤，不让 agent 乱撞。
根据图谱特征、维度分布、历史记忆（失败模式 + 跨论文知识）自动规划。

决策链:
  0. PhaseDistributionPlanner → 科研阶段权重 (planner 之前)
  1. _analyze_graph      → 图谱静态特征
  2. _gather_insights     → 从 Memory 获取失败模式 + 跨论文迁移
  3. _select_strategies   → 融合特征 + 记忆 + 阶段分布选策略
  4. _strategy_params     → 基于脆弱维度调参
  5. create_plan          → 组装完整执行计划（含阶段感知配额）
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .memory import Memory
from .phase_distribution import PhaseDistribution, PhaseDistributionPlanner
from .schemas import Dimension, KnowledgeGraph


@dataclass
class PlanStep:
    """规划中的一个步骤。"""
    step_id: int
    action: str  # "sample" | "generate" | "filter" | "evaluate" | "rewrite"
    params: dict[str, Any] = field(default_factory=dict)
    description: str = ""
    completed: bool = False
    result: Any = None


@dataclass
class Plan:
    """完整的执行计划。"""
    paper_id: str
    steps: list[PlanStep] = field(default_factory=list)
    target_question_count: int = 10
    metadata: dict[str, Any] = field(default_factory=dict)
    phase_distribution: PhaseDistribution | None = None

    @property
    def progress(self) -> float:
        if not self.steps:
            return 0.0
        return sum(1 for s in self.steps if s.completed) / len(self.steps)

    @property
    def current_step(self) -> PlanStep | None:
        for s in self.steps:
            if not s.completed:
                return s
        return None

    def mark_complete(self, step_id: int, result: Any = None) -> None:
        for s in self.steps:
            if s.step_id == step_id:
                s.completed = True
                s.result = result
                break


class Planner:
    """根据图谱特征自动规划执行步骤。"""

    def __init__(
        self,
        memory: Memory | None = None,
        phase_planner: PhaseDistributionPlanner | None = None,
    ):
        self.memory = memory
        self.phase_planner = phase_planner or PhaseDistributionPlanner()

    def create_plan(
        self,
        graph: KnowledgeGraph,
        target_questions: int = 10,
        strategies: list[str] | None = None,
    ) -> Plan:
        """分析图谱特征，创建执行计划。

        新增: 先运行阶段分布规划器，根据图结构反推科研阶段权重,
        再结合阶段分布进行策略选择和问题配额分配。
        """
        # ── 0. 阶段分布规划（Planner 之前的预处理）──
        phase_dist = self.phase_planner.plan(graph, target_questions)

        profile = self._analyze_graph(graph)
        insights = self._gather_insights(graph)

        plan = Plan(
            paper_id=graph.paper_id,
            target_question_count=target_questions,
            phase_distribution=phase_dist,
            metadata={
                "profile": profile,
                "insights": insights,
                "phase_distribution": phase_dist.to_dict(),
            },
        )

        selected_strategies = strategies or self._select_strategies(
            graph, profile, insights, phase_dist,
        )
        step_id = 0

        fragile_dims = insights.get("fragile_dims", [])
        has_citations = profile.get("has_citations", False)

        # 构建策略 → 阶段配额映射
        strategy_quotas = self._compute_strategy_quotas(
            selected_strategies, phase_dist, target_questions,
        )

        citation_toggle = True

        for strategy in selected_strategies:
            if strategy == "citation_anchored":
                ca = True
            else:
                ca = (citation_toggle and has_citations)
                citation_toggle = not citation_toggle

            strategy_params = self._strategy_params(
                strategy, graph, profile, fragile_dims, citation_aware=ca
            )

            # 从阶段分布获取该策略对应的阶段提示
            phase_hints = self._get_phase_hints_for_strategy(strategy, phase_dist)

            plan.steps.append(PlanStep(
                step_id=step_id,
                action="sample",
                params={
                    "strategy": strategy,
                    "phase_hints": phase_hints,
                    **strategy_params,
                },
                description=f"使用 {strategy} 策略采样子图",
            ))
            step_id += 1

            questions_for_this = strategy_quotas.get(strategy, max(
                1, target_questions // len(selected_strategies)
            ))
            questions_for_this = min(5, max(1, questions_for_this))
            plan.steps.append(PlanStep(
                step_id=step_id,
                action="generate",
                params={
                    "max_questions": questions_for_this,
                    "avoid_fragile_dims": fragile_dims[:3],
                    "phase_hints": phase_hints,
                },
                description=(
                    f"从子图生成 {questions_for_this} 个问题"
                    + (f"（注意脆弱维度: {fragile_dims[:3]}）" if fragile_dims else "")
                    + (f"（阶段偏好: {', '.join(h['label'] for h in phase_hints[:2])}）"
                       if phase_hints else "")
                ),
            ))
            step_id += 1

            plan.steps.append(PlanStep(
                step_id=step_id,
                action="filter",
                params={},
                description="规则过滤不合格问题",
            ))
            step_id += 1

            plan.steps.append(PlanStep(
                step_id=step_id,
                action="evaluate",
                params={},
                description="六维 rubric 评估",
            ))
            step_id += 1

            max_rw = 2
            plan.steps.append(PlanStep(
                step_id=step_id,
                action="rewrite",
                params={
                    "max_rewrites": max_rw,
                    "fragile_dims": fragile_dims,
                },
                description="anti-retrieval gate 已前置；rubric 失败仅记录，不触发持续改写",
            ))
            step_id += 1

        return plan

    # ── 阶段感知配额 ─────────────────────────────────────────

    @staticmethod
    def _compute_strategy_quotas(
        strategies: list[str],
        phase_dist: PhaseDistribution,
        target: int,
    ) -> dict[str, int]:
        """根据阶段分布为每个策略分配问题配额。

        思路: 每个策略对应某些阶段的偏好，将阶段配额按策略亲和度汇聚。
        """
        strategy_affinity: dict[str, float] = {s: 0.0 for s in strategies}
        for pp in phase_dist.phases.values():
            for pref_strat in pp.preferred_strategies:
                if pref_strat in strategy_affinity:
                    strategy_affinity[pref_strat] += pp.normalized_weight

        total_aff = sum(strategy_affinity.values()) or 1.0
        quotas: dict[str, int] = {}
        raw = {s: (a / total_aff) * target for s, a in strategy_affinity.items()}
        allocated = 0
        remainders: list[tuple[float, str]] = []
        for s in strategies:
            floor = int(raw.get(s, target / len(strategies)))
            floor = max(floor, 1)
            quotas[s] = floor
            allocated += floor
            remainders.append((raw.get(s, 0) - floor, s))

        remainders.sort(key=lambda x: x[0], reverse=True)
        deficit = target - allocated
        for _, s in remainders:
            if deficit <= 0:
                break
            quotas[s] += 1
            deficit -= 1

        return quotas

    @staticmethod
    def _get_phase_hints_for_strategy(
        strategy: str,
        phase_dist: PhaseDistribution,
    ) -> list[dict[str, Any]]:
        """返回与该策略最相关的阶段提示（按权重降序，取 top-2）。"""
        scored: list[tuple[float, dict[str, Any]]] = []
        for pp in phase_dist.phases.values():
            affinity = pp.normalized_weight
            if strategy in pp.preferred_strategies:
                affinity *= 2.0
            scored.append((affinity, {
                "phase": pp.phase.value,
                "label": pp.label,
                "weight": round(pp.normalized_weight, 3),
                "question_traits": pp.question_traits,
                "preferred_dims": pp.preferred_dims,
            }))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored[:2]]

    # ── 图谱分析 ──────────────────────────────────────────────

    # 认知层级划分（对应 DAG 的不同深度）
    _HIGH_LEVEL_DIMS  = frozenset({"claim", "formulation", "assumption"})
    _MID_LEVEL_DIMS   = frozenset({"mechanism", "boundary"})
    _LOW_LEVEL_DIMS   = frozenset({"evidence", "experiment", "contrast", "open"})

    def _analyze_graph(self, graph: KnowledgeGraph) -> dict[str, Any]:
        """分析图谱特征，增加层级分布分析。"""
        dim_counts: dict[str, int] = {}
        for node in graph.nodes.values():
            dim = node.dimension.value
            dim_counts[dim] = dim_counts.get(dim, 0) + 1

        avg_confidence = 0.0
        if graph.nodes:
            avg_confidence = sum(
                n.confidence for n in graph.nodes.values()
            ) / len(graph.nodes)

        nodes_with_citations = sum(
            1 for n in graph.nodes.values() if n.citations
        )

        # 统计各层级的节点数量
        high_level_count = sum(
            cnt for dim, cnt in dim_counts.items()
            if dim in self._HIGH_LEVEL_DIMS
        )
        mid_level_count = sum(
            cnt for dim, cnt in dim_counts.items()
            if dim in self._MID_LEVEL_DIMS
        )
        low_level_count = sum(
            cnt for dim, cnt in dim_counts.items()
            if dim in self._LOW_LEVEL_DIMS
        )

        # 估算图谱实际深度（通过各层级是否存在来判断）
        layers_present = sum([
            high_level_count > 0,
            mid_level_count > 0,
            low_level_count > 0,
        ])

        return {
            "total_nodes": len(graph.nodes),
            "total_edges": len(graph.edges),
            "citation_edge_count": len(graph.citation_edges),
            "dimension_counts": dim_counts,
            "dimensions_present": list(graph.dimensions_present),
            "avg_confidence": round(avg_confidence, 3),
            "has_citations": len(graph.cited_papers) > 0,
            "cited_paper_count": len(graph.cited_papers),
            "nodes_with_citations": nodes_with_citations,
            "high_level_count": high_level_count,
            "mid_level_count": mid_level_count,
            "low_level_count": low_level_count,
            "layers_present": layers_present,
        }

    # ── Memory 洞察收集 ───────────────────────────────────────

    def _gather_insights(self, graph: KnowledgeGraph) -> dict[str, Any]:
        """从 Memory 中收集失败模式分布 + 跨论文迁移知识。"""
        insights: dict[str, Any] = {
            "fragile_dims": [],
            "failure_distribution": {},
            "cross_paper": {},
            "best_strategy_from_memory": None,
        }

        if not self.memory:
            return insights

        insights["best_strategy_from_memory"] = self.memory.get_best_strategy(
            graph.paper_id
        )

        fail_dist = self.memory.get_failure_distribution(paper_id=graph.paper_id)
        if not fail_dist:
            fail_dist = self.memory.get_failure_distribution(paper_id=None)
        insights["failure_distribution"] = fail_dist
        insights["fragile_dims"] = self.memory.get_fragile_dims(
            paper_id=graph.paper_id, threshold=0.3
        )
        if not insights["fragile_dims"]:
            insights["fragile_dims"] = self.memory.get_fragile_dims(
                paper_id=None, threshold=0.3
            )

        cited_ids = list(graph.cited_papers.keys())
        if cited_ids:
            insights["cross_paper"] = self.memory.get_cross_paper_insights(
                current_paper_id=graph.paper_id,
                cited_paper_ids=cited_ids,
            )

        return insights

    # ── 策略选择 ──────────────────────────────────────────────

    def _select_strategies(
        self,
        graph: KnowledgeGraph,
        profile: dict[str, Any],
        insights: dict[str, Any] | None = None,
        phase_dist: PhaseDistribution | None = None,
    ) -> list[str]:
        """根据图谱特征 + Memory 洞察 + 阶段分布选择采样策略。

        决策逻辑:
          0. 图谱含高层节点(claim/assumption) → 优先插入 top_down 策略
          0.5 阶段分布 → 将主导阶段的偏好策略前置
          1. 优先用 Memory 中该论文的历史最优策略
          2. 跨论文迁移：被引论文的最优策略作为候选
          3. 基于图谱特征的默认规则（兼顾多层级覆盖）
          4. 失败模式驱动：避免对脆弱维度不利的策略
        """
        insights = insights or {}
        strategies: list[str] = []

        # ── 0. 高层节点存在时，优先插入 citation_anchored 策略 ──
        if profile.get("high_level_count", 0) > 0:
            if profile.get("has_citations") and "citation_anchored" not in strategies:
                strategies.append("citation_anchored")

        # ── 0.5 阶段分布驱动：将权重最高的阶段偏好策略前置 ──
        if phase_dist:
            for pp in phase_dist.get_sorted_phases():
                if pp.normalized_weight < 0.10:
                    break
                for strat in pp.preferred_strategies:
                    if strat not in strategies:
                        strategies.append(strat)

        best = insights.get("best_strategy_from_memory")
        if best and best not in strategies:
            strategies.append(best)

        cross = insights.get("cross_paper", {})
        for cp_strat in cross.get("best_strategies", []):
            s = cp_strat.get("strategy")
            if s and s not in strategies:
                strategies.append(s)

        dims = profile["dimensions_present"]

        if profile.get("has_citations") and "citation_anchored" not in strategies:
            strategies.append("citation_anchored")

        if profile["total_edges"] > 5 and "bfs" not in strategies:
            strategies.append("bfs")

        if len(dims) >= 3 and "dimension_cover" not in strategies:
            strategies.append("dimension_cover")

        if profile["avg_confidence"] < 0.5 and "entropy_driven" not in strategies:
            strategies.append("entropy_driven")

        fragile = set(insights.get("fragile_dims", []))
        if fragile:
            fail_dist = insights.get("failure_distribution", {})
            strategy_penalty: dict[str, int] = {}
            for dim in fragile:
                prone = fail_dist.get(dim, {}).get("strategies_most_prone", [])
                for s in prone:
                    strategy_penalty[s] = strategy_penalty.get(s, 0) + 1

            if strategy_penalty:
                worst = max(strategy_penalty, key=strategy_penalty.get)
                if worst in strategies and len(strategies) > 2:
                    strategies.remove(worst)
                    strategies.append(worst)

        if not strategies:
            strategies = ["citation_anchored", "bfs", "entropy_driven"]

        return list(dict.fromkeys(strategies))

    # ── 参数生成 ──────────────────────────────────────────────

    def _strategy_params(
        self,
        strategy: str,
        graph: KnowledgeGraph,
        profile: dict[str, Any],
        fragile_dims: list[str] | None = None,
        citation_aware: bool = False,
    ) -> dict[str, Any]:
        """为每种策略生成参数，并基于脆弱维度微调。

        深度设计原则:
          - top_down/citation_anchored: 图谱层级越多深度越大 (最高 5)
          - bfs:      默认 depth=3，存在高层节点时升至 4
          - path:     默认 length=5，含 mechanism 脆弱维度时升至 6

        citation_aware 会透传到采样器，控制是否对引用丰富的节点加权，
        并在后续 QuestionGenerator 中决定是否注入被引文献上下文。
        """
        # 控制子图规模在 6-8，避免问题承载信息过载
        max_nodes = min(8, max(6, profile["total_nodes"] // 3))
        fragile = set(fragile_dims or [])
        layers = profile.get("layers_present", 1)

        if strategy == "top_down":
            depth = min(5, max(3, layers + 1))
            if "mechanism_alignment" in fragile or "boundary_alignment" in fragile:
                depth = min(5, depth + 1)
            return {
                "max_depth": depth,
                "max_nodes": max_nodes,
                "citation_aware": citation_aware,
            }
        elif strategy == "citation_anchored":
            depth = min(4, max(2, layers))
            return {
                "max_depth": depth,
                "max_nodes": max_nodes,
                # citation_anchored 始终 citation_aware
                "citation_aware": True,
            }
        elif strategy == "bfs":
            depth = 4 if profile.get("high_level_count", 0) > 0 else 3
            return {
                "max_depth": depth,
                "max_nodes": max_nodes,
                "citation_aware": citation_aware,
            }
        elif strategy == "dimension_cover":
            dims = profile["dimensions_present"]
            core_dims = {"claim", "evidence"}
            required = core_dims & set(dims)
            if "boundary_alignment" in fragile and "boundary" in dims:
                required.add("boundary")
            if "mechanism_alignment" in fragile and "mechanism" in dims:
                required.add("mechanism")
            for extra in ["mechanism", "assumption", "experiment"]:
                if extra in dims and extra not in required and len(required) < 4:
                    required.add(extra)
            return {
                "required_dims": list(required),
                "max_nodes": max_nodes,
                "citation_aware": citation_aware,
            }
        elif strategy == "entropy_driven":
            return {
                "max_nodes": max_nodes,
                "citation_aware": citation_aware,
            }
        elif strategy == "path":
            length = 6 if "mechanism_alignment" in fragile else 5
            return {
                "max_length": length,
                "citation_aware": citation_aware,
            }
        return {"citation_aware": citation_aware}
