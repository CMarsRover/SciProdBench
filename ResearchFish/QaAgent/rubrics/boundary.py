"""
boundary.py – 边界对齐 Rubric
================================
双层评估:
  规则层 (bound_01~02): 子图中 boundary 节点质量检查，快速、确定性
  语义层 (bound_03):    LLM 判断问题文本是否涉及研究局限或适用范围约束

语义层核心判断:
  bound_03: 问题是否涉及研究局限性、适用条件或结论不成立的情形，
            而非只询问正面结论（原来的纯文本长度检查已不具备区分力）。
"""
from __future__ import annotations

import re
from typing import Any

from ..config import LLMConfig
from ..schemas import (
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    SubgraphSlice,
)
from .base import (
    CRITERION_JUDGE_SYSTEM_PROMPT,
    CoreRubric,
    LLMJudgeMixin,
    RubricItem,
)

BOUNDARY_MARKERS = re.compile(
    r"(limitation|cannot|fails?\s+when|may\s+not\s+generaliz|"
    r"restricted\s+to|challenging|caveat|only\s+applicable|"
    r"does\s+not\s+account|beyond\s+the\s+scope|"
    r"constrain|not\s+suitable|insufficient|"
    r"limited\s+by|subject\s+to|unable\s+to)",
    re.IGNORECASE,
)

# 关键词回退：判断问题是否涉及研究局限性
BOUND_QUESTION_PATTERN = re.compile(
    r"limitation|constrain|restrict|caveat|not\s+applicable|cannot|fails?\s+when"
    r"|only\s+(?:valid|applicable|work)|beyond\s+(?:the\s+)?scope"
    r"|what\s+are\s+the\s+(?:limitations?|constraints?|caveats?)"
    r"|局限|不足|缺陷|局限性|适用(?:范围|条件)|不适[用于]|不能|无法"
    r"|在(?:什么|哪些)条件下(?:不|无法)|研究局限|局限在于"
    r"|(?:何时|什么情况下)(?:不再|不能|无法|失效|不适用)",
    re.IGNORECASE,
)

# ── LLM Prompt ─────────────────────────────────────────────

BOUND_JUDGE_SYSTEM_PROMPT = """\
你是科学问题质量评审专家，专门评估问题与"边界/局限性维度"的对齐程度。

一个好的"边界对齐"问题应该涉及研究局限性、适用条件、失效情形或推广范围约束，
而不是单纯询问正面结论。

请对给定问题进行评判，严格输出 JSON。"""

BOUND_JUDGE_USER_TEMPLATE = """\
## 问题
{question_text}

## 来源子图上下文
{subgraph_context}

## 评判标准

### bound_03: 研究局限涉及
问题是否涉及研究局限性或适用范围约束？
- pass: 问题询问该研究结论的局限性、适用条件、失效情况、推广范围、研究不足之处，
         或在什么条件下结论不成立/无法推广
- fail: 问题只描述或询问正面结论、机制或结果，完全未涉及任何局限性、
         约束条件或研究边界

请输出:
```json
{{
  "bound_03": {{"passed": true/false, "reason": "..."}}
}}
```"""


class BoundaryAlignmentRubric(LLMJudgeMixin, CoreRubric):
    dimension = RubricDimension.BOUNDARY

    def __init__(
        self,
        pass_threshold: float = 0.6,
        llm_config: LLMConfig | None = None,
    ):
        self._init_llm(llm_config)
        super().__init__(pass_threshold)

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("bound_01", "boundary 节点含有局限/失效条件描述"),
            RubricItem("bound_02", "boundary 通过 constrains/limits 边连接相关节点"),
            RubricItem("bound_03", "问题涉及研究局限或适用范围约束（LLM/规则语义判断）"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []

        boundary_nodes = [
            n for n in sub.nodes.values()
            if n.dimension.value == "boundary"
        ]
        boundary_edges = [
            e for e in sub.edges
            if e.relation_type in ("constrains", "limits")
        ]

        if not boundary_nodes:
            return self._make_score(
                1.0, "子图中无 boundary 节点，边界对齐不适用", [],
                applicable=False,
            )

        # 01: 含局限性描述（图质量）
        has_boundary_lang = sum(
            1 for n in boundary_nodes if BOUNDARY_MARKERS.search(n.text)
        )
        lang_ratio = has_boundary_lang / len(boundary_nodes)
        items.append({
            "item": "bound_01",
            "passed": lang_ratio >= 0.5,
            "detail": f"{has_boundary_lang}/{len(boundary_nodes)} boundary 含局限性描述",
        })

        # 02: 连接到相关节点（图质量）
        boundary_ids = {n.local_id for n in boundary_nodes}
        connected_boundaries = {
            e.source for e in boundary_edges if e.source in boundary_ids
        }
        connect_ratio = (
            len(connected_boundaries) / len(boundary_nodes)
            if boundary_nodes else 1.0
        )
        items.append({
            "item": "bound_02",
            "passed": connect_ratio >= 0.5,
            "detail": f"{len(connected_boundaries)}/{len(boundary_nodes)} boundary 有合法连边",
        })

        # 03: 问题是否涉及研究局限或适用范围约束
        if self.use_llm:
            llm_r = self._llm_judge(question, subgraph)
        else:
            llm_r = self._keyword_fallback(question)
        r3 = llm_r.get("bound_03", {"passed": False, "reason": "未知"})
        bound_q_score = 1.0 if r3["passed"] else 0.0
        items.append({
            "item": "bound_03",
            "passed": r3["passed"],
            "detail": r3["reason"],
            "confidence": r3.get("confidence"),
            "evidence_quotes": r3.get("evidence_quotes", []),
            "missing_elements": r3.get("missing_elements", []),
        })

        weights = [0.35, 0.35, 0.30]
        ratios  = [lang_ratio, connect_ratio, bound_q_score]
        score = sum(w * r for w, r in zip(weights, ratios))

        mode = "LLM" if self.use_llm else "关键词"
        return self._make_score(
            score,
            f"边界对齐评估 ({mode}): {sum(1 for i in items if i['passed'])}/{len(items)} 通过",
            items,
        )

    def _llm_judge(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> dict[str, dict[str, Any]]:
        """用 LLM 判断问题是否涉及研究局限性。"""
        ctx = self._build_subgraph_context(subgraph)
        user_prompt = self._build_criterion_judge_user_prompt(
            question_text=question.text,
            subgraph_context=ctx,
            criteria=[{
                "criterion_id": "bound_03",
                "title": "Boundary or Limitation Question",
                "category": "Explicit Criteria",
                "weight": 0.30,
                "criterion": (
                    "The question asks about limitations, applicability "
                    "conditions, failure cases, scope of generalization, "
                    "constraints, or conditions under which the conclusion "
                    "would not hold, rather than only asking about a positive "
                    "result, mechanism, or conclusion."
                ),
            }],
        )
        return self._call_llm_judge(
            CRITERION_JUDGE_SYSTEM_PROMPT,
            user_prompt,
            ["bound_03"],
        )

    @staticmethod
    def _keyword_fallback(question: GeneratedQuestion) -> dict[str, dict[str, Any]]:
        """无 LLM 时的关键词回退。"""
        has_limit_q = bool(BOUND_QUESTION_PATTERN.search(question.text))
        return {
            "bound_03": {
                "passed": has_limit_q,
                "reason": (
                    "问题含研究局限/适用范围标记" if has_limit_q
                    else "未检测到研究局限性相关标记（关键词回退）"
                ),
            }
        }
