"""
scorer.py – 多维度评分器
=========================
整合六维核心 Rubric + 动态层条目，产出 RubricResult。
支持：
  - 核心层（固定）: 六维不变，保证跨论文可比性
  - 动态层（可变）: 每篇文章、每个子问题动态选条目
"""
from __future__ import annotations

import re
from typing import Any

from ..config import RubricConfig
from ..schemas import (
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    RubricResult,
    SubgraphSlice,
)
from .base import DynamicRubric, RubricRegistry
from .specific import QuestionSpecificRubricGenerator


_CITATION_DISCUSSION_PATTERN = re.compile(
    r"(citation|cited|reference|referenced|bibliograph|literature support|"
    r"cited study|cited paper|引用|引文|被引|参考文献|文献支撑|所引文献|"
    r"引用关系|背景引用|支撑性引用)",
    re.IGNORECASE,
)


class MultiDimensionScorer:
    """将核心层与动态层评估结果合并，产出最终 RubricResult。"""

    def __init__(
        self,
        registry: RubricRegistry,
        config: RubricConfig | None = None,
    ):
        self.registry = registry
        self.config = config or RubricConfig()
        self.question_specific_generator = QuestionSpecificRubricGenerator()

    def score(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> RubricResult:
        result = RubricResult(question_id=question.question_id)

        # ── 核心层评估 ────────────────────────────────────────
        for dim, rubric in self.registry.core_rubrics.items():
            dim_score = rubric.evaluate(question, subgraph, full_graph)
            result.scores[dim] = dim_score

        # ── 动态层评估 ────────────────────────────────────────
        dynamic_items: list[dict[str, Any]] = []
        for dyn_rubric in self.registry.dynamic_rubrics:
            items = dyn_rubric.generate_items(subgraph, full_graph)
            for item in items[: self.config.max_dynamic_items]:
                eval_result = dyn_rubric.evaluate_item(
                    item, question, subgraph, full_graph
                )
                dynamic_items.append({
                    "item_id": item.item_id,
                    "description": item.description,
                    "weight": item.weight,
                    **eval_result,
                })
        result.dynamic_items = dynamic_items

        # ── 问题专属 Rubric 评估 ───────────────────────────────
        result.question_specific = self.question_specific_generator.evaluate(
            question, subgraph
        )
        result.anti_retrieval = dict(question.metadata.get("anti_retrieval") or {})

        # ── 计算综合分 ────────────────────────────────────────
        weights = {
            RubricDimension(k): v
            for k, v in self.config.weights.items()
            if k in {d.value for d in RubricDimension}
        }
        citation_is_hard = self._citation_is_hard_constraint(question, subgraph)
        hard_dims = self._hard_dimensions(result, citation_is_hard)
        warning_dims = self._warning_dimensions(result, citation_is_hard)
        dim_order = list(result.scores)
        result.hard_dimensions = [d.value for d in dim_order if d in hard_dims]
        result.warning_dimensions = [d.value for d in dim_order if d in warning_dims]

        score_weights = dict(weights)
        if not citation_is_hard:
            score_weights[RubricDimension.CITATION] = 0.0
        result.compute_overall(score_weights)

        # 如果有动态层分数，加权融合
        if dynamic_items:
            dyn_total_w = sum(d.get("weight", 1.0) for d in dynamic_items)
            dyn_score_sum = sum(
                d.get("score", 0.0) * d.get("weight", 1.0)
                for d in dynamic_items
            )
            if dyn_total_w > 0:
                dyn_avg = dyn_score_sum / dyn_total_w
                core_weight = 0.8
                result.overall_score = (
                    core_weight * result.overall_score
                    + (1 - core_weight) * dyn_avg
                )

        if result.anti_retrieval.get("retrieval_exploitable"):
            multiplier = float(result.anti_retrieval.get("score_multiplier", 0.5))
            multiplier = max(0.0, min(1.0, multiplier))
            result.overall_score = round(result.overall_score * multiplier, 4)

        hard_passed = all(
            result.scores[d].passed
            for d in hard_dims
            if d in result.scores and getattr(result.scores[d], "applicable", True)
        )
        qspec_blocks_pass = (
            result.question_specific.status != "evaluated"
            or result.question_specific.passed
        )
        pass_blockers: list[dict[str, Any]] = []
        if result.overall_score < self.config.pass_threshold:
            pass_blockers.append({
                "type": "pass_threshold",
                "score": round(result.overall_score, 4),
                "threshold": self.config.pass_threshold,
            })
        if not hard_passed:
            failed_hard_dims = [
                d.value
                for d in hard_dims
                if (
                    d in result.scores
                    and getattr(result.scores[d], "applicable", True)
                    and not result.scores[d].passed
                )
            ]
            pass_blockers.append({
                "type": "core_hard_dimensions",
                "failed_dimensions": failed_hard_dims,
            })
        if not qspec_blocks_pass:
            pass_blockers.append({
                "type": "question_specific",
                "status": result.question_specific.status,
                "score": result.question_specific.score,
                "failure_tags": result.question_specific.failure_tags(),
            })
        if result.anti_retrieval.get("retrieval_exploitable", False):
            pass_blockers.append({
                "type": "anti_retrieval",
                "reason": result.anti_retrieval.get("reason", ""),
                "judged_by": result.anti_retrieval.get("judged_by", ""),
            })
        result.pass_blockers = pass_blockers
        result.passed = (
            result.overall_score >= self.config.pass_threshold
            and hard_passed
            and qspec_blocks_pass
            and not result.anti_retrieval.get("retrieval_exploitable", False)
        )

        return result

    @staticmethod
    def _citation_is_hard_constraint(
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> bool:
        """Citation 只有在题目真正考察引用关系时才作为 hard pass 维度。"""
        target_dims = {d.lower() for d in (question.target_dimensions or [])}
        targets_citation = bool(
            target_dims & {"citation", "citation_alignment"}
        )
        if targets_citation:
            return True

        is_citation_anchored = subgraph.sampling_strategy == "citation_anchored"
        discusses_citation = bool(_CITATION_DISCUSSION_PATTERN.search(question.text))
        return is_citation_anchored and discusses_citation

    @staticmethod
    def _hard_dimensions(
        result: RubricResult,
        citation_is_hard: bool,
    ) -> set[RubricDimension]:
        hard_dims = {
            dim for dim, score in result.scores.items()
            if getattr(score, "applicable", True)
        }
        if not citation_is_hard:
            hard_dims.discard(RubricDimension.CITATION)
        return hard_dims

    @staticmethod
    def _warning_dimensions(
        result: RubricResult,
        citation_is_hard: bool,
    ) -> set[RubricDimension]:
        citation_score = result.scores.get(RubricDimension.CITATION)
        if (
            citation_is_hard
            or citation_score is None
            or not getattr(citation_score, "applicable", True)
        ):
            return set()
        return {RubricDimension.CITATION}

    def format_report(self, result: RubricResult) -> str:
        lines = [
            f"=== Rubric Report: {result.question_id} ===",
            f"Overall: {result.overall_score:.3f} {'PASS' if result.passed else 'FAIL'}",
            "",
            "--- Core Dimensions ---",
        ]
        if result.pass_blockers:
            lines.insert(2, "Blockers: " + "; ".join(
                b.get("type", "unknown") for b in result.pass_blockers
            ))
        for dim, score in result.scores.items():
            is_warning = dim.value in result.warning_dimensions
            if not getattr(score, "applicable", True):
                status = "N/A"
            elif is_warning and not score.passed:
                status = "!"
            else:
                status = "✓" if score.passed else "✗"
            lines.append(
                f"  [{status}] {dim.value}: {score.score:.3f} — {score.details}"
            )
            for sub in score.sub_items:
                sub_status = "✓" if sub.get("passed") else "✗"
                lines.append(f"      [{sub_status}] {sub.get('item', '')}: {sub.get('detail', '')}")

        if result.dynamic_items:
            lines.append("")
            lines.append("--- Dynamic Items ---")
            for d in result.dynamic_items:
                status = "✓" if d.get("passed") else "✗"
                lines.append(
                    f"  [{status}] {d['item_id']}: {d.get('score', 0):.3f} — {d.get('details', '')}"
                )

        if result.anti_retrieval:
            status = "✗" if result.anti_retrieval.get("retrieval_exploitable") else "✓"
            lines.append("")
            lines.append("--- Anti-Retrieval Gate ---")
            lines.append(
                f"  [{status}] retrieval_exploitable="
                f"{result.anti_retrieval.get('retrieval_exploitable')} — "
                f"{result.anti_retrieval.get('reason', '')}"
            )

        qspec = result.question_specific
        if qspec.status != "not_generated":
            lines.append("")
            lines.append("--- Question-Specific Rubrics ---")
            if qspec.status == "insufficient_context":
                lines.append(
                    "  [N/A] insufficient_context: "
                    + "; ".join(qspec.missing_context)
                )
            else:
                lines.append(
                    f"  [{'✓' if qspec.passed else '✗'}] score: {qspec.score:.3f}"
                )
                if qspec.missing_context:
                    lines.append(
                        "  [N/A] skipped insufficient_context: "
                        + "; ".join(qspec.missing_context)
                    )
                for item in qspec.items:
                    status = "✓" if item.get("passed") else "✗"
                    lines.append(
                        f"      [{status}] {item.get('axis', '')}: {item.get('criterion', '')}"
                    )

        lines.append("")
        return "\n".join(lines)


# ── 默认动态层实现 ────────────────────────────────────────────

class SubgraphDynamicRubric(DynamicRubric):
    """根据子图中实际出现的维度，动态生成额外评估条目。"""

    def generate_items(
        self,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> list[Any]:
        from .base import RubricItem

        items = []
        dims = subgraph.graph.dimensions_present

        if "experiment" in dims and "evidence" in dims:
            items.append(RubricItem(
                "dyn_exp_evid",
                "实验(experiment)是否通过 produces 边连接到证据(evidence)",
                weight=0.8,
                is_dynamic=True,
            ))

        if "claim" in dims and "assumption" in dims:
            items.append(RubricItem(
                "dyn_claim_assumption",
                "结论(claim)依赖的前提(assumption)是否明确声明",
                weight=0.7,
                is_dynamic=True,
            ))

        if "formulation" in dims:
            items.append(RubricItem(
                "dyn_formulation_path",
                "形式化(formulation)的 PATH 方向是否正确（A: claim->formulation 或 B: formulation->claim）",
                weight=0.6,
                is_dynamic=True,
            ))

        if "contrast" in dims:
            items.append(RubricItem(
                "dyn_contrast_link",
                "对比观点(contrast)是否与本文 claim 有 contradicts/rebuts 关系",
                weight=0.7,
                is_dynamic=True,
            ))

        return items

    def evaluate_item(
        self,
        item: Any,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> dict[str, Any]:
        sub = subgraph.graph

        if item.item_id == "dyn_exp_evid":
            has_produces = any(
                e.relation_type == "produces" for e in sub.edges
            )
            return {
                "score": 1.0 if has_produces else 0.0,
                "passed": has_produces,
                "details": "存在 produces 边" if has_produces else "缺少 produces 边",
            }

        if item.item_id == "dyn_claim_assumption":
            has_entails_or_grounds = any(
                e.relation_type in ("entails", "grounds") for e in sub.edges
            )
            return {
                "score": 1.0 if has_entails_or_grounds else 0.0,
                "passed": has_entails_or_grounds,
                "details": "claim-assumption 连接存在" if has_entails_or_grounds else "缺少连接",
            }

        if item.item_id == "dyn_formulation_path":
            has_path = any(
                e.relation_type in ("formalizes", "derives") for e in sub.edges
            )
            return {
                "score": 1.0 if has_path else 0.3,
                "passed": has_path,
                "details": "PATH 连接存在" if has_path else "formulation 孤立",
            }

        if item.item_id == "dyn_contrast_link":
            has_conflict = any(
                e.relation_type in ("contradicts", "rebuts") for e in sub.edges
            )
            return {
                "score": 1.0 if has_conflict else 0.3,
                "passed": has_conflict,
                "details": "冲突边存在" if has_conflict else "contrast 孤立",
            }

        return {"score": 0.5, "passed": True, "details": "默认通过"}
