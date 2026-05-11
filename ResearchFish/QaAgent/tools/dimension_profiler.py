"""
dimension_profiler.py – 维度分布感知工具
=========================================
客观描述知识图谱的认知维度分布、边类型分布、连通性等结构特征。
**不做任何主观判断**——数据交给 LLM，由模型自主推理论文类型、
科研阶段分布和采样偏好。

设计原则:
  - 只呈现事实（counts, ratios, patterns），不输出标签或建议
  - 输出格式为可直接注入 prompt 的 Markdown 表格
  - 同时提供结构化 dict，供程序化消费
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..schemas import KnowledgeGraph


@dataclass
class DimensionProfile:
    """维度分布 profiling 的纯客观输出。"""
    paper_id: str
    total_nodes: int
    total_edges: int

    dim_counts: dict[str, int] = field(default_factory=dict)
    dim_ratios: dict[str, float] = field(default_factory=dict)

    edge_type_counts: dict[str, int] = field(default_factory=dict)
    edge_type_ratios: dict[str, float] = field(default_factory=dict)

    # 边的维度端点对统计: (src_dim, tgt_dim) → count
    dim_pair_counts: dict[str, int] = field(default_factory=dict)

    connectivity: float = 0.0  # edges / nodes
    avg_confidence: float = 0.0
    missing_dims: list[str] = field(default_factory=list)

    def to_prompt_text(self) -> str:
        """生成可直接注入 LLM prompt 的 Markdown 格式描述。"""
        lines = [
            f"## 当前论文维度分布 (`profile_paper_dimensions`)",
            f"",
            f"论文: {self.paper_id}  |  节点: {self.total_nodes}  |  边: {self.total_edges}  "
            f"|  连通性: {self.connectivity:.2f}  |  平均置信度: {self.avg_confidence:.2f}",
            f"",
        ]

        # 维度分布表（按占比降序）
        lines.append("### 节点维度分布\n")
        lines.append("| 维度 | 数量 | 占比 | 分布 |")
        lines.append("|------|------|------|------|")
        for dim in sorted(self.dim_ratios, key=lambda d: self.dim_ratios[d], reverse=True):
            cnt = self.dim_counts[dim]
            ratio = self.dim_ratios[dim]
            bar = "█" * int(ratio * 20) + "░" * (20 - int(ratio * 20))
            lines.append(f"| {dim} | {cnt} | {ratio:.1%} | {bar} |")

        if self.missing_dims:
            lines.append(f"\n**缺失维度**: {', '.join(self.missing_dims)}")

        # 边类型分布表
        if self.edge_type_counts:
            lines.append("\n### 边关系类型分布\n")
            lines.append("| 关系类型 | 数量 | 占比 |")
            lines.append("|---------|------|------|")
            for et in sorted(self.edge_type_ratios, key=lambda e: self.edge_type_ratios[e], reverse=True):
                cnt = self.edge_type_counts[et]
                ratio = self.edge_type_ratios[et]
                lines.append(f"| {et} | {cnt} | {ratio:.1%} |")

        # 维度对连接模式（top 5）
        if self.dim_pair_counts:
            lines.append("\n### 维度间连接模式 (Top 5)\n")
            lines.append("| 源维度 → 目标维度 | 频次 |")
            lines.append("|------------------|------|")
            sorted_pairs = sorted(self.dim_pair_counts.items(), key=lambda x: x[1], reverse=True)
            for pair, cnt in sorted_pairs[:5]:
                lines.append(f"| {pair} | {cnt} |")

        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "total_nodes": self.total_nodes,
            "total_edges": self.total_edges,
            "connectivity": round(self.connectivity, 3),
            "avg_confidence": round(self.avg_confidence, 3),
            "dim_counts": self.dim_counts,
            "dim_ratios": {k: round(v, 4) for k, v in self.dim_ratios.items()},
            "edge_type_counts": self.edge_type_counts,
            "edge_type_ratios": {k: round(v, 4) for k, v in self.edge_type_ratios.items()},
            "dim_pair_counts": self.dim_pair_counts,
            "missing_dims": self.missing_dims,
        }


# 九维度全集，用于检测缺失
_ALL_DIMS = {
    "experiment", "evidence", "claim", "mechanism",
    "assumption", "boundary", "formulation", "contrast", "open",
}


class DimensionProfiler:
    """维度分布感知工具。

    Tool Description (注入 prompt):
      `profile_paper_dimensions(graph)` — 分析论文知识图谱的维度分布结构。
      返回: 各维度节点数量与占比、边关系类型分布、维度间连接模式、缺失维度。
      **用途**: 在生成问题前调用，了解论文的认知结构特征，据此决定:
        1. 论文偏向哪类科研阶段（参照"科研阶段感知"表格）
        2. 哪些维度的问题值得重点生成
        3. 哪些维度缺失，可能是盲区或开放机会
    """

    TOOL_DESCRIPTION = """\
- `profile_paper_dimensions(graph)`: 分析论文认知图谱的维度分布结构
  返回各维度节点数量/占比、边关系类型分布、维度间连接模式、缺失维度。
  在生成问题前调用，据此判断论文偏向哪类科研阶段、哪些维度值得重点提问。"""

    def profile(self, graph: KnowledgeGraph) -> DimensionProfile:
        """分析图谱并返回纯客观的维度分布数据。"""
        total_nodes = max(len(graph.nodes), 1)
        total_edges = max(len(graph.edges), 1)

        # 维度统计
        dim_counts: dict[str, int] = {}
        conf_sum = 0.0
        for node in graph.nodes.values():
            d = node.dimension.value
            dim_counts[d] = dim_counts.get(d, 0) + 1
            conf_sum += node.confidence
        dim_ratios = {d: c / total_nodes for d, c in dim_counts.items()}

        # 边类型统计
        edge_type_counts: dict[str, int] = {}
        for edge in graph.edges:
            rt = edge.relation_type.lower()
            edge_type_counts[rt] = edge_type_counts.get(rt, 0) + 1
        edge_type_ratios = {
            et: c / total_edges for et, c in edge_type_counts.items()
        }

        # 维度对连接统计
        dim_pair_counts: dict[str, int] = {}
        for edge in graph.edges:
            src = graph.nodes.get(edge.source)
            tgt = graph.nodes.get(edge.target)
            if src and tgt:
                pair_key = f"{src.dimension.value} → {tgt.dimension.value}"
                dim_pair_counts[pair_key] = dim_pair_counts.get(pair_key, 0) + 1

        missing = sorted(_ALL_DIMS - set(dim_counts.keys()))

        return DimensionProfile(
            paper_id=graph.paper_id,
            total_nodes=len(graph.nodes),
            total_edges=len(graph.edges),
            dim_counts=dim_counts,
            dim_ratios=dim_ratios,
            edge_type_counts=edge_type_counts,
            edge_type_ratios=edge_type_ratios,
            dim_pair_counts=dim_pair_counts,
            connectivity=len(graph.edges) / total_nodes,
            avg_confidence=round(conf_sum / total_nodes, 3),
            missing_dims=missing,
        )
