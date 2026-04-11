"""
rule_filter.py – 规则过滤器
==============================
在 LLM 改写前/后对生成的问题做规则级过滤，
剔除明显不合格的问题。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..schemas import GeneratedQuestion, KnowledgeGraph, SubgraphSlice


@dataclass
class FilterResult:
    question_id: str
    passed: bool
    reasons: list[str] = field(default_factory=list)


class RuleFilter:
    """规则过滤器：按预设规则筛选问题。"""

    MIN_LENGTH = 15
    MAX_LENGTH = 500
    MIN_WORDS = 5

    def filter(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> FilterResult:
        reasons: list[str] = []

        self._check_length(question, reasons)
        self._check_is_question(question, reasons)
        self._check_grounding(question, subgraph, reasons)
        self._check_no_hallucinated_entities(question, subgraph, reasons)
        self._check_not_trivial(question, reasons)
        self._check_no_answer_leak(question, subgraph, reasons)

        return FilterResult(
            question_id=question.question_id,
            passed=len(reasons) == 0,
            reasons=reasons,
        )

    def filter_batch(
        self,
        questions: list[GeneratedQuestion],
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> list[tuple[GeneratedQuestion, FilterResult]]:
        return [
            (q, self.filter(q, subgraph, full_graph))
            for q in questions
        ]

    def _check_length(self, q: GeneratedQuestion, reasons: list[str]) -> None:
        text = q.text.strip()
        if len(text) < self.MIN_LENGTH:
            reasons.append(f"问题太短 ({len(text)} < {self.MIN_LENGTH})")
        if len(text) > self.MAX_LENGTH:
            reasons.append(f"问题太长 ({len(text)} > {self.MAX_LENGTH})")
        word_count = len(text.split())
        has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in text)
        if not has_cjk and word_count < self.MIN_WORDS:
            reasons.append(f"词数不足 ({word_count} < {self.MIN_WORDS})")

    def _check_is_question(self, q: GeneratedQuestion, reasons: list[str]) -> None:
        text = q.text.strip()
        question_patterns = re.compile(
            r"(\?|？"
            r"|^(what|how|why|which|where|when|who|does|do|is|are|can|could|would)\b"
            r"|如何|怎[样么]|为[何什]|哪[些个里]|是否|能否|多[大少]|何[种时处]|什么|吗[？?]?$"
            r")",
            re.IGNORECASE,
        )
        if not question_patterns.search(text):
            reasons.append("文本不像一个问题（无疑问词或问号）")

    def _check_grounding(
        self,
        q: GeneratedQuestion,
        subgraph: SubgraphSlice,
        reasons: list[str],
    ) -> None:
        """至少有一个 target_dimension 在子图中有对应节点。"""
        if not q.target_dimensions:
            return
        sub_dims = subgraph.graph.dimensions_present
        overlap = set(q.target_dimensions) & sub_dims
        if not overlap:
            reasons.append(
                f"目标维度 {q.target_dimensions} 在子图中无对应节点"
            )

    def _check_no_hallucinated_entities(
        self,
        q: GeneratedQuestion,
        subgraph: SubgraphSlice,
        reasons: list[str],
    ) -> None:
        """检查问题中是否引用了子图中不存在的 local_id。"""
        id_pattern = re.compile(
            r"\b(experiment|evidence|claim|mechanism|assumption|"
            r"boundary|formulation|contrast|open)_\d+\b"
        )
        mentioned_ids = set(id_pattern.findall(q.text))
        if not mentioned_ids:
            return
        node_ids = set(subgraph.graph.nodes.keys())
        for mid in mentioned_ids:
            if mid not in node_ids:
                reasons.append(f"问题引用了不存在的节点 ID: {mid}")

    def _check_not_trivial(self, q: GeneratedQuestion, reasons: list[str]) -> None:
        """检查问题是否过于简单。"""
        trivial_patterns = re.compile(
            r"^(what is|define|list)\s+",
            re.IGNORECASE,
        )
        if trivial_patterns.match(q.text.strip()):
            if len(q.text.split()) < 8:
                reasons.append("问题过于简单/定义式")

    def _check_no_answer_leak(
        self,
        q: GeneratedQuestion,
        subgraph: SubgraphSlice,
        reasons: list[str],
    ) -> None:
        """问题文本不应包含完整的节点文本（答案泄漏）。"""
        for node in subgraph.graph.nodes.values():
            if len(node.text) > 30 and node.text.lower() in q.text.lower():
                reasons.append(
                    f"问题包含节点 {node.local_id} 的完整文本（答案泄漏）"
                )
                break
