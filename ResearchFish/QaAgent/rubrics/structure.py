"""
structure.py – 结构对齐 Rubric
================================
评估图合法性、路径合法性、问题文本自洽性。
- 子图是否为原图的合法子图
- 涉及的节点/边是否存在于原图
- DAG 路径是否合法（无非法边类型、无环、无断链）
- 问题文本不得包含未锚定指代
- 问题文本不得预设未给定事实（辅助检查）
"""
from __future__ import annotations

import re
from typing import Any

from ..schemas import (
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    SubgraphSlice,
)
from .base import CoreRubric, RubricItem

UNANCHORED_REFERENCE = re.compile(
    r"(?:这里|此处|本文|本研究|这篇(?:论文|文章|工作)|该文|该论文|该工作)"
    r"|(?:here|this\s+(?:paper|article|work))\b"
    r"|"
    r"(?:该|本|此|上述|前述|以上|如前所述的?)"
    r"(?:研究体系|研究|模型|方法|方案|实验|结果|数据|分析|假设|机制|结论|发现|系统|框架|技术|手段|流程|策略)"
    r"|(?:the|this|that|these|those|said|aforementioned|above(?:-mentioned)?)\s+"
    r"(?:study|model|method|approach|experiment|result|data|analysis|system|framework|technique|mechanism)",
    re.IGNORECASE,
)

GRAPH_INTERNAL_ID = re.compile(
    r"\b(?:experiment|evidence|claim|mechanism|assumption|"
    r"boundary|formulation|contrast|open|ref)_\d+\b"
)

PRESUPPOSITION_MARKERS = re.compile(
    r"(?:已[被经发]|已检测|已证[明实]|已确[认定]|已观察|已报[道告]|已知|已表明|已建立|已显示|已验证)"
    r"|(?:检测到的|观察到的|发现的|获得的|证[实明]的|确[认定]的|测[量定]的|分离的|纯化的|鉴定的)"
    r"(?:多[个种条项]|若干|一[系批]列)",
    re.IGNORECASE,
)

CONTEXT_DEPENDENCY_MARKERS = re.compile(
    r"(?:上文|下文|前文|后文|如上|如前所述|如下|见上|见下|前述内容|上述内容)"
    r"|(?:as (?:mentioned|described|shown) above|as noted earlier|see above|former|latter)",
    re.IGNORECASE,
)

EXAM_ESSAY_STYLE_MARKERS = re.compile(
    r"(直接证据|所引用的研究|支持了以下主张|该主张是否被支持|"
    r"direct\s+evidence|the\s+cited\s+study|supports\s+the\s+claim\s+that|"
    r"how\s+fully\s+is\s+the\s+claim\s+that|to\s+what\s+extent\s+is\s+the\s+claim\s+that)",
    re.IGNORECASE,
)

ASSERTIVE_PREMISE_MARKERS = re.compile(
    r"(已证[明实]|已确[认定]|已经证明|已被证实|"
    r"trigger(?:s|ed)?\b.{0,40}(adaptive\s+immune\s+response|immunity)"
    r"|prove(?:s|d)?\b|establish(?:es|ed)?\s+causal|direct\s+proof)",
    re.IGNORECASE,
)

TESTABLE_OR_HEDGE_MARKERS = re.compile(
    r"(能否|是否|可否|在何条件下|多大程度|是否可以|"
    r"whether|can\b|could\b|might\b|to\s+what\s+extent|under\s+what\s+condition)",
    re.IGNORECASE,
)

INFERENCE_CONNECTOR_MARKERS = re.compile(
    r"(因此|所以|由此|据此|从而|可见|"
    r"therefore|thus|hence|accordingly|which\s+(?:implies|means))",
    re.IGNORECASE,
)

ASSUMPTION_ROLE_MARKERS = re.compile(
    r"(假设|前提|条件|前提条件|在.*条件下|"
    r"assumption|premise|under\s+the\s+condition|if\b|given\s+that)",
    re.IGNORECASE,
)

EVIDENCE_GROUNDING_MARKERS = re.compile(
    r"(Fig\.?\s*\d+|table\s*\d+|dataset|assay|experiment|observ(?:ed|ation)|"
    r"evidence|data|results?|p\s*[<>=]\s*\d|fold|"
    r"实验|观测|数据|结果|证据|统计)",
    re.IGNORECASE,
)

RELATION_CONSTRAINTS: dict[str, dict[str, set[str]]] = {
    "produces":    {"source": {"experiment"},    "target": {"evidence"}},
    "requires":    {"source": {"experiment", "mechanism"}, "target": {"assumption"}},
    "supports":    {"source": {"evidence"},      "target": {"claim", "mechanism"}},
    "updates":     {"source": {"evidence"},      "target": {"assumption"}},
    "replicates":  {"source": {"evidence"},      "target": {"evidence"}},
    "supersedes":  {"source": {"evidence"},      "target": {"evidence"}},
    "entails":     {"source": {"assumption"},    "target": {"claim"}},
    "constrains":  {"source": {"boundary"},      "target": {"assumption"}},
    "limits":      {"source": {"boundary"},      "target": {"experiment"}},
    "formalizes":  {"source": {"claim"},         "target": {"formulation"}},
    "refines":     {"source": {"claim"},         "target": {"claim"}},
    "contradicts": {"source": {"claim"},         "target": {"claim", "contrast"}},
    "rebuts":      {"source": {"claim"},         "target": {"claim", "contrast"}},
    "grounds":     {"source": {"claim"},         "target": {"assumption"}},
    "derives":     {"source": {"formulation"},   "target": {"claim"}},
    "guides":      {"source": {"formulation"},   "target": {"experiment"}},
    "explains":    {"source": {"mechanism"},     "target": {"claim"}},
    "composes":    {"source": {"mechanism"},     "target": {"mechanism"}},
}


class StructureAlignmentRubric(CoreRubric):
    dimension = RubricDimension.STRUCTURE

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("struct_01", "子图节点均存在于原图"),
            RubricItem("struct_02", "子图边均存在于原图"),
            RubricItem("struct_03", "每条边的 relation_type 符合维度约束表"),
            RubricItem("struct_04", "子图无环（DAG 性质保持）"),
            RubricItem("struct_05", "不存在悬挂节点（度为0且非seed）"),
            RubricItem("struct_06", "问题不含未锚定指代（这里/本文/这篇工作/该研究体系/上述方法等）"),
            RubricItem("struct_07", "问题不预设未给定事实（辅助检查）"),
            RubricItem("struct_08", "问题应自足，不依赖“上文/上述”等外部上下文"),
            RubricItem("struct_09", "问题不应有“命题作文”式引导表达（如 direct evidence / cited study / supports the claim that）"),
            RubricItem("struct_10", "问题中的假设角色与一跳推导关系应明确（避免错误前提与跳步推断）"),
            RubricItem("struct_11", "问题不得泄漏图谱内部 ID（ref_N / claim_N / evidence_N 等读者无法理解的标识符）"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []
        penalties = 0.0

        # 01: 节点存在性
        invalid_nodes = [
            nid for nid in sub.nodes if nid not in full_graph.nodes
        ]
        node_ok = len(invalid_nodes) == 0
        items.append({
            "item": "struct_01",
            "passed": node_ok,
            "detail": f"无效节点: {invalid_nodes}" if not node_ok else "OK",
        })
        if not node_ok:
            penalties += 0.3

        # 02: 边存在性
        full_edge_set = {
            (e.source, e.target, e.relation_type) for e in full_graph.edges
        }
        invalid_edges = [
            (e.source, e.target, e.relation_type)
            for e in sub.edges
            if (e.source, e.target, e.relation_type) not in full_edge_set
        ]
        edge_ok = len(invalid_edges) == 0
        items.append({
            "item": "struct_02",
            "passed": edge_ok,
            "detail": f"无效边: {len(invalid_edges)}" if not edge_ok else "OK",
        })
        if not edge_ok:
            penalties += 0.2

        # 03: 关系类型约束
        constraint_violations = []
        for e in sub.edges:
            c = RELATION_CONSTRAINTS.get(e.relation_type)
            if c is None:
                constraint_violations.append(
                    f"{e.source}->{e.target}: unknown type '{e.relation_type}'"
                )
                continue
            src_dim = sub.nodes.get(e.source)
            tgt_dim = sub.nodes.get(e.target)
            if src_dim and src_dim.dimension.value not in c["source"]:
                constraint_violations.append(
                    f"{e.source}({src_dim.dimension.value})->{e.target}: "
                    f"source dim invalid for '{e.relation_type}'"
                )
            if tgt_dim and tgt_dim.dimension.value not in c["target"]:
                constraint_violations.append(
                    f"{e.source}->{e.target}({tgt_dim.dimension.value}): "
                    f"target dim invalid for '{e.relation_type}'"
                )
        type_ok = len(constraint_violations) == 0
        items.append({
            "item": "struct_03",
            "passed": type_ok,
            "detail": "; ".join(constraint_violations[:3]) if not type_ok else "OK",
        })
        if not type_ok:
            penalties += 0.25

        # 04: DAG 无环
        has_cycle = self._has_cycle(sub)
        items.append({
            "item": "struct_04",
            "passed": not has_cycle,
            "detail": "存在环" if has_cycle else "OK",
        })
        if has_cycle:
            penalties += 0.2

        # 05: 悬挂节点
        degree: dict[str, int] = {nid: 0 for nid in sub.nodes}
        for e in sub.edges:
            degree[e.source] = degree.get(e.source, 0) + 1
            degree[e.target] = degree.get(e.target, 0) + 1
        dangling = [
            nid for nid, d in degree.items()
            if d == 0 and nid != subgraph.seed_node
        ]
        dangle_ok = len(dangling) == 0
        items.append({
            "item": "struct_05",
            "passed": dangle_ok,
            "detail": f"悬挂节点: {dangling}" if not dangle_ok else "OK",
        })
        if not dangle_ok:
            penalties += 0.05 * len(dangling)

        # 06: 指代锚定 — 问题文本不得出现未锚定指代
        q_text = question.text
        unanchored = UNANCHORED_REFERENCE.findall(q_text)
        anchor_ok = len(unanchored) == 0
        items.append({
            "item": "struct_06",
            "passed": anchor_ok,
            "detail": (
                f"未锚定指代: {unanchored}" if not anchor_ok
                else "OK"
            ),
        })
        if not anchor_ok:
            penalties += 0.15

        # 07: 前提泄漏（辅助检查）— 问题不得预设未给定事实
        presup = PRESUPPOSITION_MARKERS.findall(q_text)
        presup_ok = len(presup) == 0
        items.append({
            "item": "struct_07",
            "passed": presup_ok,
            "detail": (
                f"前提泄漏: {presup}" if not presup_ok
                else "OK"
            ),
        })
        if not presup_ok:
            penalties += 0.10

        # 08: 自足性检查 — 禁止依赖外部上下文指代
        context_dep = CONTEXT_DEPENDENCY_MARKERS.findall(q_text)
        self_contained_ok = len(context_dep) == 0
        items.append({
            "item": "struct_08",
            "passed": self_contained_ok,
            "detail": (
                f"上下文依赖表达: {context_dep}" if not self_contained_ok else "OK"
            ),
        })
        if not self_contained_ok:
            penalties += 0.12

        # 09: 命题作文痕迹检查 — 禁止引导性模板表达
        exam_style_hits = EXAM_ESSAY_STYLE_MARKERS.findall(q_text)
        exam_style_ok = len(exam_style_hits) == 0
        items.append({
            "item": "struct_09",
            "passed": exam_style_ok,
            "detail": (
                "OK"
                if exam_style_ok
                else f"命题作文式表达: {exam_style_hits}"
            ),
        })
        if not exam_style_ok:
            penalties += 0.12

        # 10: 错误前提/一跳推导检查
        premise_hits = ASSERTIVE_PREMISE_MARKERS.findall(q_text)
        has_testable_form = bool(TESTABLE_OR_HEDGE_MARKERS.search(q_text))
        infer_hits = INFERENCE_CONNECTOR_MARKERS.findall(q_text)
        has_assumption_role = bool(ASSUMPTION_ROLE_MARKERS.search(q_text))
        has_evidence_grounding = bool(EVIDENCE_GROUNDING_MARKERS.search(q_text))

        premise_ok = True
        premise_reasons: list[str] = []
        if premise_hits and not has_testable_form:
            premise_ok = False
            premise_reasons.append("存在强断言前提但缺少可检验/不确定性表达")
        if infer_hits and not (has_assumption_role and has_evidence_grounding):
            premise_ok = False
            premise_reasons.append("出现推导连接词但未交代假设作用或证据落点")

        items.append({
            "item": "struct_10",
            "passed": premise_ok,
            "detail": (
                "OK"
                if premise_ok
                else (
                    f"{'; '.join(premise_reasons)}; "
                    f"premise={premise_hits}, infer={infer_hits}"
                )
            ),
        })
        if not premise_ok:
            penalties += 0.14

        # 11: 内部 ID 泄漏 — 问题中不应出现 ref_N / claim_N 等读者无法理解的标识
        leaked_ids = GRAPH_INTERNAL_ID.findall(q_text)
        id_leak_ok = len(leaked_ids) == 0
        items.append({
            "item": "struct_11",
            "passed": id_leak_ok,
            "detail": (
                f"泄漏的图谱内部 ID: {leaked_ids}" if not id_leak_ok
                else "OK"
            ),
        })
        if not id_leak_ok:
            penalties += 0.20

        score = max(0.0, 1.0 - penalties)
        return self._make_score(
            score,
            f"结构对齐评估: {sum(1 for i in items if i['passed'])}/{len(items)} 通过",
            items,
        )

    @staticmethod
    def _has_cycle(graph: KnowledgeGraph) -> bool:
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {nid: WHITE for nid in graph.nodes}
        adj: dict[str, list[str]] = {nid: [] for nid in graph.nodes}
        for e in graph.edges:
            if e.source in adj:
                adj[e.source].append(e.target)

        def dfs(node: str) -> bool:
            color[node] = GRAY
            for nb in adj.get(node, []):
                if color.get(nb) == GRAY:
                    return True
                if color.get(nb) == WHITE and dfs(nb):
                    return True
            color[node] = BLACK
            return False

        return any(
            dfs(nid) for nid, c in color.items() if c == WHITE
        )
