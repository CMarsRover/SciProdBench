"""
schemas.py – 数据模型定义
=========================
所有 QaAgent 内部流转的数据结构。
与上游 ResearchFish 的 epistemic_units / hierarchy / paper_graph 格式对齐。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── 维度枚举 ──────────────────────────────────────────────────

class Dimension(str, Enum):
    EXPERIMENT  = "experiment"
    EVIDENCE    = "evidence"
    CLAIM       = "claim"
    MECHANISM   = "mechanism"
    ASSUMPTION  = "assumption"
    BOUNDARY    = "boundary"
    FORMULATION = "formulation"
    CONTRAST    = "contrast"
    OPEN        = "open"


# ── 认知节点 ──────────────────────────────────────────────────

@dataclass
class DatasetRef:
    """公共数据集引用信息，用于支持定量分析。"""
    has_public_data: bool = False
    repository: str = ""               # e.g., "PDB", "GEO", "UniProt", "NCBI"
    accession_id: str = ""             # e.g., "6C7H, 4Z08" 或 "GSE12345"
    url_hint: str = ""                 # e.g., "https://www.rcsb.org"
    computable_type: str = ""          # "structural", "sequence", "expression", "genomic"

    @classmethod
    def from_raw(cls, raw: dict | None) -> "DatasetRef":
        if not raw or not isinstance(raw, dict):
            return cls()
        return cls(
            has_public_data=str(raw.get("has_public_data", "")).lower() in ("true", "1", "yes"),
            repository=str(raw.get("repository") or "").strip(),
            accession_id=str(raw.get("accession_id") or "").strip(),
            url_hint=str(raw.get("url_hint") or "").strip(),
            computable_type=str(raw.get("computable_type") or "").strip(),
        )

    def is_valid(self) -> bool:
        return self.has_public_data and bool(self.repository) and bool(self.accession_id)

    def get_accession_list(self) -> list[str]:
        """将逗号分隔的 accession_id 解析为列表。"""
        if not self.accession_id:
            return []
        return [a.strip() for a in self.accession_id.split(",") if a.strip()]


@dataclass
class EpistemicNode:
    local_id: str
    dimension: Dimension
    text: str
    source_section: str = ""
    trigger_phrase: str = ""
    citations: list[str] = field(default_factory=list)
    confidence: float = 0.0
    status: str = "unresolved"
    search_queries: dict[str, str | None] = field(default_factory=dict)
    source_sent_ids: list[str] = field(default_factory=list)
    dataset_ref: DatasetRef = field(default_factory=DatasetRef)

    @classmethod
    def from_raw(cls, raw: dict) -> EpistemicNode:
        props = raw.get("properties", raw)
        return cls(
            local_id=props["local_id"],
            dimension=Dimension(props["dimension"]),
            text=props["text"],
            source_section=props.get("source_section", ""),
            trigger_phrase=props.get("trigger_phrase", ""),
            citations=props.get("citations", []),
            confidence=float(props.get("confidence", 0.0)),
            status=props.get("status", "unresolved"),
            search_queries=props.get("search_queries", {}),
            source_sent_ids=props.get("source_sent_ids", []),
            dataset_ref=DatasetRef.from_raw(props.get("dataset_ref")),
        )


# ── 层级边 ────────────────────────────────────────────────────

@dataclass
class HierarchyEdge:
    source: str
    target: str
    relation_type: str
    confidence: float = 0.75
    evidence_text: str = ""
    rationale: str = ""
    attributes: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict) -> HierarchyEdge:
        return cls(
            source=raw["source"],
            target=raw["target"],
            relation_type=raw["relation_type"],
            confidence=float(raw.get("confidence", 0.75)),
            evidence_text=raw.get("evidence_text", ""),
            rationale=raw.get("rationale", ""),
            attributes=raw.get("attributes", {}),
        )


# ── 引用信息 ──────────────────────────────────────────────────

@dataclass
class CitedPaper:
    ref_id: str
    ref_num: int = 0
    title: str = ""
    citation_type: str = "supportive"
    citation_context: str = ""
    abstract: str = ""

    @classmethod
    def from_raw(cls, raw: dict) -> CitedPaper:
        p = raw.get("paper", raw)
        return cls(
            ref_id=p.get("paper_id", f"ref_{raw.get('ref_num', 0)}"),
            ref_num=raw.get("ref_num", 0),
            title=p.get("title", ""),
            citation_type=p.get("citation_type", "supportive"),
            citation_context=(p.get("citation_context") or "")[:500],
            abstract=(p.get("abstract") or "")[:300],
        )


# ── 引用对齐边 ────────────────────────────────────────────────

@dataclass
class CitationEdge:
    """EU 节点 → 被引文献 的引用对齐关系。

    与 HierarchyEdge (EU→EU) 分开存储，因为 target 指向的是
    CitedPaper (ref_id) 而非 EpistemicNode (local_id)。
    """
    source_node: str        # EU local_id, e.g. "mechanism_1"
    target_paper: str       # CitedPaper ref_id, e.g. "ref_9"
    relation_type: str      # CITED_SUPPORTING / CITED_DERIVATIVE / CITED_CONTRASTING
    anchor_text: str = ""
    confidence: float = 0.75

    @classmethod
    def from_raw(cls, raw: dict) -> CitationEdge:
        props = raw.get("properties", {})
        start_lid = raw.get("start", "").split(":")[-1]
        end_lid = raw.get("end", "").split(":")[-1]
        return cls(
            source_node=start_lid,
            target_paper=end_lid,
            relation_type=raw.get("type", "CITED_SUPPORTING"),
            anchor_text=(props.get("anchor_text") or "")[:500],
            confidence=float(props.get("confidence", 0.75)),
        )


# ── 完整知识图谱 ──────────────────────────────────────────────

@dataclass
class KnowledgeGraph:
    paper_id: str
    nodes: dict[str, EpistemicNode] = field(default_factory=dict)
    edges: list[HierarchyEdge] = field(default_factory=list)
    cited_papers: dict[str, CitedPaper] = field(default_factory=dict)
    citation_edges: list[CitationEdge] = field(default_factory=list)
    anchor: dict[str, Any] = field(default_factory=dict)

    def get_neighbors(self, node_id: str) -> list[str]:
        out: list[str] = []
        for e in self.edges:
            if e.source == node_id:
                out.append(e.target)
            elif e.target == node_id:
                out.append(e.source)
        return out

    def get_outgoing(self, node_id: str) -> list[HierarchyEdge]:
        return [e for e in self.edges if e.source == node_id]

    def get_incoming(self, node_id: str) -> list[HierarchyEdge]:
        return [e for e in self.edges if e.target == node_id]

    def get_citation_edges(self, node_id: str) -> list[CitationEdge]:
        return [ce for ce in self.citation_edges if ce.source_node == node_id]

    def get_cited_papers_for_node(self, node_id: str) -> list[CitedPaper]:
        refs = {ce.target_paper for ce in self.citation_edges if ce.source_node == node_id}
        return [self.cited_papers[r] for r in refs if r in self.cited_papers]

    def subgraph(self, node_ids: set[str]) -> KnowledgeGraph:
        sub_nodes = {k: v for k, v in self.nodes.items() if k in node_ids}
        sub_edges = [
            e for e in self.edges
            if e.source in node_ids and e.target in node_ids
        ]
        sub_citation_edges = [
            ce for ce in self.citation_edges if ce.source_node in node_ids
        ]
        relevant_refs = {ce.target_paper for ce in sub_citation_edges}
        for node in sub_nodes.values():
            for cit in node.citations:
                ref_key = f"ref_{cit}" if not str(cit).startswith("ref_") else str(cit)
                relevant_refs.add(ref_key)
        sub_cited = {k: v for k, v in self.cited_papers.items() if k in relevant_refs}
        return KnowledgeGraph(
            paper_id=self.paper_id,
            nodes=sub_nodes,
            edges=sub_edges,
            cited_papers=sub_cited,
            citation_edges=sub_citation_edges,
            anchor=self.anchor,
        )

    @property
    def dimensions_present(self) -> set[str]:
        return {n.dimension.value for n in self.nodes.values()}


# ── 子图切片 ──────────────────────────────────────────────────

@dataclass
class SubgraphSlice:
    """从完整图谱中采样的子图 + 元信息"""
    graph: KnowledgeGraph
    seed_node: str
    sampling_strategy: str
    depth: int = 2
    metadata: dict[str, Any] = field(default_factory=dict)


# ── 生成的问题 ────────────────────────────────────────────────

@dataclass
class GeneratedQuestion:
    question_id: str
    text: str
    source_subgraph: SubgraphSlice | None = None
    target_dimensions: list[str] = field(default_factory=list)
    expected_answer_elements: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


# ── Rubric 评分结果 ───────────────────────────────────────────

class RubricDimension(str, Enum):
    STRUCTURE   = "structure_alignment"
    EVIDENCE    = "evidence_alignment"
    MECHANISM   = "mechanism_alignment"
    BOUNDARY    = "boundary_alignment"
    COUNTERFACT = "counterfactual_robustness"
    CITATION    = "citation_alignment"


@dataclass
class DimensionScore:
    dimension: RubricDimension
    score: float  # 0.0 – 1.0
    passed: bool
    details: str = ""
    sub_items: list[dict[str, Any]] = field(default_factory=list)
    applicable: bool = True


@dataclass
class QuestionSpecificRubricResult:
    """从单个问题和子图派生出的专属 rubric 结果。"""
    status: str = "not_generated"  # evaluated | insufficient_context | not_generated
    score: float = 1.0
    passed: bool = True
    items: list[dict[str, Any]] = field(default_factory=list)
    missing_context: list[str] = field(default_factory=list)
    feedback_items: list[str] = field(default_factory=list)

    def failed_items(self) -> list[dict[str, Any]]:
        """返回需要 rewrite 处理的专属失败项。"""
        if self.status != "evaluated":
            return []
        return [item for item in self.items if not item.get("passed")]

    def failure_tags(self) -> list[str]:
        """用于 errorlog/memory 检索的紧凑失败标签。"""
        tags: list[str] = []
        for item in self.failed_items():
            axis = str(item.get("axis") or "unknown").strip() or "unknown"
            item_id = str(item.get("item_id") or "").strip()
            tags.append(f"question_specific:{axis}")
            if item_id:
                tags.append(f"question_specific:{axis}:{item_id}")
        if self.status == "insufficient_context":
            tags.append("question_specific:insufficient_context")
        return list(dict.fromkeys(tags))

    def compact_failures(self) -> list[dict[str, Any]]:
        """压缩保存到 Memory 的专属失败项，避免把整段 rubric 长期堆积。"""
        compact: list[dict[str, Any]] = []
        for item in self.failed_items():
            compact.append({
                "axis": item.get("axis", ""),
                "item_id": item.get("item_id", ""),
                "missing_elements": list(item.get("missing_elements") or [])[:4],
                "required_terms": list(item.get("required_terms") or [])[:4],
                "required_observables": list(item.get("required_observables") or [])[:4],
                "criterion": str(item.get("criterion", ""))[:180],
            })
        return compact


@dataclass
class RubricResult:
    """六维评分完整结果"""
    question_id: str
    scores: dict[RubricDimension, DimensionScore] = field(default_factory=dict)
    overall_score: float = 0.0
    passed: bool = False
    dynamic_items: list[dict[str, Any]] = field(default_factory=list)
    hard_dimensions: list[str] = field(default_factory=list)
    warning_dimensions: list[str] = field(default_factory=list)
    anti_retrieval: dict[str, Any] = field(default_factory=dict)
    pass_blockers: list[dict[str, Any]] = field(default_factory=list)
    question_specific: QuestionSpecificRubricResult = field(
        default_factory=QuestionSpecificRubricResult
    )

    def compute_overall(self, weights: dict[RubricDimension, float] | None = None):
        if not self.scores:
            return
        w = weights or {d: 1.0 for d in RubricDimension}
        applicable_scores = {
            d: s for d, s in self.scores.items()
            if getattr(s, "applicable", True)
        }
        total_w = sum(w.get(d, 1.0) for d in applicable_scores)
        if total_w == 0:
            self.overall_score = 1.0
            self.passed = True
            return
        self.overall_score = sum(
            s.score * w.get(d, 1.0) for d, s in applicable_scores.items()
        ) / total_w
        self.passed = all(s.passed for s in applicable_scores.values())
