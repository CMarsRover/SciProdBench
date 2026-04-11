"""
schema.py – AnchorBundle 及其子结构的数据类定义。

所有下游模块只需 ``AnchorBundle.load(path)`` 即可获取统一格式。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = "0.1.0"


# ────────────────────────────────────────────────────────────────
# 子结构
# ────────────────────────────────────────────────────────────────

@dataclass
class AnchorMeta:
    """锚点论文元信息（来自 graph_file.anchor）"""
    paper_id: str = ""
    title: str = ""
    authors: List[str] = field(default_factory=list)
    doi: Optional[str] = None
    abstract: Optional[str] = None


@dataclass
class EUNode:
    """认知单元（来自 epistemic_units_corrected.json → units[]）"""
    node_id: str = ""                       # local_id, e.g. "assumption_2"
    labels: List[str] = field(default_factory=list)  # e.g. ["EpistemicUnit", "assumption"]
    dimension: str = ""                     # e.g. "assumption"
    text: str = ""
    source_section: str = ""
    search_queries: Dict[str, Optional[str]] = field(default_factory=dict)
    status: str = ""
    confidence: float = 0.0
    indegree: int = 0


@dataclass
class Reference:
    """引用文献（来自 v2_graph_Final.json → references[]）"""
    ref_id: str = ""                        # e.g. "ref_1"
    ref_num: int = 0
    raw_text: str = ""
    doi: Optional[str] = None
    title: str = ""
    authors: List[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: Optional[str] = None
    abstract: Optional[str] = None
    citation_type: Optional[str] = None
    citation_type_confidence: Optional[float] = None
    citation_type_reasoning: Optional[str] = None
    citation_context: Optional[str] = None


@dataclass
class CognitiveNodeAlignment:
    """单条认知节点对齐项（alignment.cognitive_nodes.{dim}[]）"""
    local_id: str = ""
    anchor_text: str = ""
    confidence: float = 0.0


@dataclass
class Alignment:
    """引用↔认知节点对齐记录（来自 cognitive_nodes_aligned_llm.json → alignments[]）"""
    ref_id: str = ""
    citation_type: str = ""
    cognitive_nodes: Dict[str, List[CognitiveNodeAlignment]] = field(default_factory=dict)
    alignment_reasoning: str = ""
    alignment_source: str = ""

    # ── 便利方法 ──────────────────────────────────────────────
    def all_node_ids(self) -> List[str]:
        """返回本条对齐涉及的所有认知节点 local_id"""
        ids: List[str] = []
        for items in self.cognitive_nodes.values():
            for item in items:
                ids.append(item.local_id)
        return ids


# ────────────────────────────────────────────────────────────────
# 顶层结构
# ────────────────────────────────────────────────────────────────

@dataclass
class AnchorBundle:
    """统一内部格式：三个源文件合并后的完整数据集。"""

    schema_version: str = SCHEMA_VERSION
    paper_id: str = ""
    created_at: str = ""

    source_files: Dict[str, str] = field(default_factory=dict)

    anchor: AnchorMeta = field(default_factory=AnchorMeta)
    eu_nodes: List[EUNode] = field(default_factory=list)
    references: List[Reference] = field(default_factory=list)
    alignments: List[Alignment] = field(default_factory=list)

    convert_status: str = "OK"  # OK | WARNING | SKIPPED | ERROR

    # ── 序列化 / 反序列化 ────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: Path) -> Path:
        """序列化为 JSON 文件，返回写入路径。"""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return path

    @classmethod
    def load(cls, path: Path) -> "AnchorBundle":
        """从 anchor_bundle.json 反序列化。"""
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return cls._from_dict(raw)

    @classmethod
    def _from_dict(cls, d: Dict[str, Any]) -> "AnchorBundle":
        anchor = AnchorMeta(**d.get("anchor", {}))

        eu_nodes = [EUNode(**u) for u in d.get("eu_nodes", [])]

        references = [Reference(**r) for r in d.get("references", [])]

        alignments = []
        for a in d.get("alignments", []):
            cn_raw = a.get("cognitive_nodes", {})
            cn_parsed: Dict[str, List[CognitiveNodeAlignment]] = {}
            for dim, items in cn_raw.items():
                cn_parsed[dim] = [CognitiveNodeAlignment(**it) for it in items]
            alignments.append(Alignment(
                ref_id=a.get("ref_id", ""),
                citation_type=a.get("citation_type", ""),
                cognitive_nodes=cn_parsed,
                alignment_reasoning=a.get("alignment_reasoning", ""),
                alignment_source=a.get("alignment_source", ""),
            ))

        return cls(
            schema_version=d.get("schema_version", SCHEMA_VERSION),
            paper_id=d.get("paper_id", ""),
            created_at=d.get("created_at", ""),
            source_files=d.get("source_files", {}),
            anchor=anchor,
            eu_nodes=eu_nodes,
            references=references,
            alignments=alignments,
            convert_status=d.get("convert_status", "OK"),
        )

    # ── 便利索引 ─────────────────────────────────────────────

    def eu_node_ids(self) -> set:
        """所有认知单元 node_id 集合。"""
        return {n.node_id for n in self.eu_nodes}

    def ref_ids(self) -> set:
        """所有引用 ref_id 集合。"""
        return {r.ref_id for r in self.references}


@dataclass
class ConvertReport:
    """单篇转换报告。"""
    paper_id: str = ""
    status: str = "OK"
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    stats: Dict[str, int] = field(default_factory=dict)
    converted_at: str = ""

    def save(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        return path
