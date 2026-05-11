"""
citation.py – 引用对齐 Rubric
================================
评估 citation 是否真支撑而非背景噪声。
- 引用的文献是否与所支撑的 EU 节点语义相关
- citation_context 是否指向具体概念而非泛化背景
- 批量引用是否被过滤或降低置信度
"""
from __future__ import annotations

import re
from typing import Any

from ..schemas import (
    CitationEdge,
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    SubgraphSlice,
)
from .base import CoreRubric, RubricItem

BATCH_CITATION_PATTERN = re.compile(r"\[\d+[-–,]\s*\d+(?:[-–,]\s*\d+)*\]")
GENERIC_BG_PATTERN = re.compile(
    r"(is\s+(?:an?\s+)?important|has\s+(?:been\s+)?widely|"
    r"has\s+attracted|increasingly|growing\s+interest|"
    r"well[\s-]?known|extensively\s+studied|"
    r"has\s+emerged\s+as|fundamentally)",
    re.IGNORECASE,
)


class CitationAlignmentRubric(CoreRubric):
    dimension = RubricDimension.CITATION

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("cite_01", "引用文献与所支撑 EU 节点语义相关"),
            RubricItem("cite_02", "citation_context / anchor_text 指向具体概念而非泛化背景"),
            RubricItem("cite_03", "批量引用已适当处理（过滤或降低置信度）"),
            RubricItem("cite_04", "citation_type 与对齐目标 dimension 一致"),
            RubricItem("cite_05", "引用对齐边 anchor_text 与节点语义匹配"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []

        nodes_with_citations = [
            n for n in sub.nodes.values() if n.citations
        ]
        sub_cite_edges = sub.citation_edges
        has_any = nodes_with_citations or sub_cite_edges or full_graph.citation_edges
        if not has_any and not full_graph.cited_papers:
            return self._make_score(
                1.0, "子图中无引用信息，引用对齐不适用", [],
                applicable=False,
            )

        all_cite_edges = sub_cite_edges or [
            ce for ce in full_graph.citation_edges
            if ce.source_node in sub.nodes
        ]

        # 01: 语义相关性 (citation_edges + node.citations)
        relevant_count = 0
        total_citation_pairs = 0
        for ce in all_cite_edges:
            cited = full_graph.cited_papers.get(ce.target_paper)
            node = sub.nodes.get(ce.source_node)
            if not cited or not node:
                continue
            total_citation_pairs += 1
            context = ce.anchor_text or cited.citation_context or cited.abstract
            if self._is_semantically_related(node.text, context):
                relevant_count += 1
        for node in nodes_with_citations:
            for cit_ref in node.citations:
                ref_key = f"ref_{cit_ref}" if not str(cit_ref).startswith("ref_") else str(cit_ref)
                if any(ce.source_node == node.local_id and ce.target_paper == ref_key
                       for ce in all_cite_edges):
                    continue
                cited = full_graph.cited_papers.get(ref_key)
                if not cited:
                    continue
                total_citation_pairs += 1
                context = cited.citation_context or cited.abstract
                if self._is_semantically_related(node.text, context):
                    relevant_count += 1
        rel_ratio = (
            relevant_count / total_citation_pairs
            if total_citation_pairs else 1.0
        )
        items.append({
            "item": "cite_01",
            "passed": rel_ratio >= 0.5,
            "detail": f"{relevant_count}/{total_citation_pairs} 引用-节点对语义相关",
        })

        # 02: 非泛化背景 (anchor_text + citation_context)
        non_generic = 0
        total_contexts = 0
        for ce in all_cite_edges:
            text = ce.anchor_text
            if text:
                total_contexts += 1
                if not GENERIC_BG_PATTERN.search(text):
                    non_generic += 1
        relevant_refs = {ce.target_paper for ce in all_cite_edges}
        for ref_id in relevant_refs:
            cp = full_graph.cited_papers.get(ref_id)
            if cp and cp.citation_context:
                total_contexts += 1
                if not GENERIC_BG_PATTERN.search(cp.citation_context):
                    non_generic += 1
        non_generic_ratio = (
            non_generic / total_contexts if total_contexts else 1.0
        )
        items.append({
            "item": "cite_02",
            "passed": non_generic_ratio >= 0.5,
            "detail": f"{non_generic}/{total_contexts} anchor/context 非泛化背景",
        })

        # 03: 批量引用处理
        batch_found = 0
        batch_handled = 0
        for node in nodes_with_citations:
            if len(node.citations) > 3:
                batch_found += 1
                if node.confidence <= 0.65:
                    batch_handled += 1
        batch_ratio = (
            batch_handled / batch_found if batch_found else 1.0
        )
        items.append({
            "item": "cite_03",
            "passed": batch_ratio >= 0.5 or batch_found == 0,
            "detail": (
                f"{batch_handled}/{batch_found} 批量引用已处理"
                if batch_found else "无批量引用"
            ),
        })

        # 04: citation_type 与 dimension 一致性 (利用 citation_edges 的 relation_type)
        relation_dim_map = {
            "CITED_SUPPORTING":   {"claim", "evidence", "assumption", "open", "mechanism"},
            "CITED_DERIVATIVE":   {"experiment", "formulation", "evidence"},
            "CITED_CONTRASTING":  {"contrast", "boundary", "claim"},
        }
        consistent = 0
        total_typed = 0
        for ce in all_cite_edges:
            node = sub.nodes.get(ce.source_node)
            if not node:
                continue
            total_typed += 1
            expected_dims = relation_dim_map.get(ce.relation_type, set())
            if node.dimension.value in expected_dims:
                consistent += 1
        consist_ratio = consistent / total_typed if total_typed else 1.0
        items.append({
            "item": "cite_04",
            "passed": consist_ratio >= 0.5,
            "detail": f"{consistent}/{total_typed} citation edge type 与 node dimension 一致",
        })

        # 05: anchor_text 与节点语义匹配度
        anchor_match = 0
        anchor_total = 0
        for ce in all_cite_edges:
            if not ce.anchor_text:
                continue
            node = sub.nodes.get(ce.source_node)
            if not node:
                continue
            anchor_total += 1
            if self._is_semantically_related(node.text, ce.anchor_text):
                anchor_match += 1
        anchor_ratio = anchor_match / anchor_total if anchor_total else 1.0
        items.append({
            "item": "cite_05",
            "passed": anchor_ratio >= 0.4,
            "detail": f"{anchor_match}/{anchor_total} anchor_text 与节点语义匹配",
        })

        weights = [0.25, 0.20, 0.15, 0.20, 0.20]
        ratios = [rel_ratio, non_generic_ratio, batch_ratio, consist_ratio, anchor_ratio]
        score = sum(w * r for w, r in zip(weights, ratios))

        return self._make_score(
            score,
            f"引用对齐评估: {sum(1 for i in items if i['passed'])}/{len(items)} 通过 "
            f"(cite_edges={len(all_cite_edges)}, papers={len(sub.cited_papers)})",
            items,
        )

    @staticmethod
    def _is_semantically_related(node_text: str, context: str) -> bool:
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "of", "in", "to",
            "and", "or", "that", "this", "for", "with", "on", "at", "by",
            "it", "we", "our", "their", "has", "have", "been", "can",
        }
        w1 = set(node_text.lower().split()) - stop_words
        w2 = set(context.lower().split()) - stop_words
        if not w1 or not w2:
            return False
        return len(w1 & w2) >= 3
