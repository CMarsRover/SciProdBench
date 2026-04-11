"""
graph_reader.py – 读取知识图谱
================================
从 ResearchFish 管线输出的 JSON 文件构建 KnowledgeGraph。
支持:
  - epistemic_units.json / _corrected.json
  - hierarchy.json
  - citation_graph.json
  - paper_graph.json (全量合并格式)
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..schemas import CitationEdge, CitedPaper, Dimension, EpistemicNode, HierarchyEdge, KnowledgeGraph


class GraphReader:
    """从文件系统加载知识图谱。"""

    @staticmethod
    def load_from_paper_graph(path: str | Path) -> KnowledgeGraph:
        """从 paper_graph.json（全量合并格式）加载。"""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        paper_id = raw.get("paper_id", Path(path).stem)

        nodes: dict[str, EpistemicNode] = {}
        cited_papers: dict[str, CitedPaper] = {}

        for n in raw.get("nodes", []):
            labels = n.get("labels", [])
            props = n.get("properties", {})

            if "EpistemicUnit" in labels:
                lid = props.get("local_id", "")
                if lid:
                    try:
                        dim = Dimension(props.get("dimension", "experiment"))
                    except ValueError:
                        dim = Dimension.EXPERIMENT
                    nodes[lid] = EpistemicNode(
                        local_id=lid,
                        dimension=dim,
                        text=props.get("text", ""),
                        source_section=props.get("source_section", ""),
                        trigger_phrase=props.get("trigger_phrase", ""),
                        citations=[str(c) for c in props.get("citations", [])],
                        confidence=float(props.get("confidence", 0.0)),
                        source_sent_ids=props.get("source_sent_ids", []),
                    )
            elif "CitedPaper" in labels:
                ref_id = props.get("paper_id", "")
                if ref_id:
                    cited_papers[ref_id] = CitedPaper(
                        ref_id=ref_id,
                        ref_num=props.get("ref_num", 0),
                        title=props.get("title", ""),
                        abstract=props.get("abstract", ""),
                    )

        edges: list[HierarchyEdge] = []
        citation_edges: list[CitationEdge] = []
        hierarchy_types = {
            "PRODUCES", "REQUIRES", "SUPPORTS", "UPDATES",
            "REPLICATES", "SUPERSEDES", "ENTAILS", "CONSTRAINS",
            "LIMITS", "FORMALIZES", "REFINES", "CONTRADICTS",
            "REBUTS", "GROUNDS", "DERIVES", "GUIDES",
            "EXPLAINS", "COMPOSES",
        }
        citation_types = {"CITED_SUPPORTING", "CITED_DERIVATIVE", "CITED_CONTRASTING"}
        for r in raw.get("relationships", []):
            rtype = r.get("type", "")
            if rtype in hierarchy_types:
                props = r.get("properties", {})
                start_lid = r.get("start", "").split(":")[-1]
                end_lid = r.get("end", "").split(":")[-1]
                edges.append(HierarchyEdge(
                    source=start_lid,
                    target=end_lid,
                    relation_type=rtype.lower(),
                    confidence=float(props.get("confidence", 0.75)),
                    evidence_text=props.get("evidence_text", ""),
                    rationale=props.get("rationale", ""),
                ))
            elif rtype in citation_types:
                citation_edges.append(CitationEdge.from_raw(r))

        anchor: dict[str, Any] = {}
        for n in raw.get("nodes", []):
            if "Paper" in n.get("labels", []) and "CitedPaper" not in n.get("labels", []):
                anchor = n.get("properties", {})
                break

        return KnowledgeGraph(
            paper_id=paper_id,
            nodes=nodes,
            edges=edges,
            cited_papers=cited_papers,
            citation_edges=citation_edges,
            anchor=anchor,
        )

    @staticmethod
    def load_from_hierarchy(
        hierarchy_path: str | Path,
        citation_graph_path: str | Path | None = None,
        paper_graph_path: str | Path | None = None,
    ) -> KnowledgeGraph:
        """从 hierarchy.json + 可选 citation_graph / paper_graph 加载。

        paper_graph_path 用于补充引用对齐边 (CITED_SUPPORTING 等) 和
        被引文献信息，当 citation_graph_path 未提供时自动从中提取。
        """
        raw = json.loads(Path(hierarchy_path).read_text(encoding="utf-8"))
        paper_id = raw.get("paper_id", Path(hierarchy_path).stem)

        nodes: dict[str, EpistemicNode] = {}
        for u in raw.get("units", []):
            props = u.get("properties", u)
            lid = props.get("local_id", "")
            if lid:
                nodes[lid] = EpistemicNode.from_raw(u)

        edges: list[HierarchyEdge] = []
        hierarchy = raw.get("hierarchy", {})
        for e in hierarchy.get("edges", []):
            edges.append(HierarchyEdge.from_raw(e))

        cited_papers: dict[str, CitedPaper] = {}
        citation_edges: list[CitationEdge] = []
        anchor: dict[str, Any] = {}

        if citation_graph_path and Path(citation_graph_path).exists():
            cg_raw = json.loads(
                Path(citation_graph_path).read_text(encoding="utf-8")
            )
            anchor = cg_raw.get("anchor", {})
            for r in cg_raw.get("references", []):
                cp = CitedPaper.from_raw(r)
                cited_papers[cp.ref_id] = cp

        if paper_graph_path and Path(paper_graph_path).exists():
            pg = GraphReader.load_from_paper_graph(paper_graph_path)
            if not cited_papers:
                cited_papers = pg.cited_papers
            if not anchor:
                anchor = pg.anchor
            citation_edges = pg.citation_edges

        return KnowledgeGraph(
            paper_id=paper_id,
            nodes=nodes,
            edges=edges,
            cited_papers=cited_papers,
            citation_edges=citation_edges,
            anchor=anchor,
        )

    @staticmethod
    def load_from_units(path: str | Path) -> KnowledgeGraph:
        """仅从 epistemic_units.json 加载节点（无边）。"""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        paper_id = raw.get("paper_id", Path(path).stem)

        nodes: dict[str, EpistemicNode] = {}
        for u in raw.get("units", []):
            n = EpistemicNode.from_raw(u)
            nodes[n.local_id] = n

        return KnowledgeGraph(paper_id=paper_id, nodes=nodes)
