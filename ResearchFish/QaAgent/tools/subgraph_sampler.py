"""
subgraph_sampler.py – 多策略子图采样
======================================
从完整 KnowledgeGraph 中按不同策略采样子图，供问题生成使用。

策略:
  A. BFS 扩展: 以 seed 节点为中心，按层展开
  B. 维度覆盖: 保证采样包含指定维度组合
  C. 路径采样: 沿特定关系链条采样
  D. 熵驱动: 优先采样高不确定性区域
"""
from __future__ import annotations

import random
from collections import deque
from typing import Any

from ..schemas import KnowledgeGraph, SubgraphSlice


class SubgraphSampler:
    """子图采样器。"""

    def __init__(self, graph: KnowledgeGraph, seed: int = 42):
        self.graph = graph
        self.rng = random.Random(seed)

    def sample_bfs(
        self,
        seed_node: str,
        max_depth: int = 2,
        max_nodes: int = 10,
        citation_aware: bool = False,
    ) -> SubgraphSlice:
        """策略 A: BFS 扩展，从 seed 出发逐层扩展。"""
        if seed_node not in self.graph.nodes:
            raise ValueError(f"Seed node '{seed_node}' not in graph")

        visited: set[str] = {seed_node}
        queue: deque[tuple[str, int]] = deque([(seed_node, 0)])

        while queue and len(visited) < max_nodes:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for nb in self.graph.get_neighbors(current):
                if nb not in visited and len(visited) < max_nodes:
                    visited.add(nb)
                    queue.append((nb, depth + 1))

        sub = self.graph.subgraph(visited)
        return SubgraphSlice(
            graph=sub,
            seed_node=seed_node,
            sampling_strategy="bfs",
            depth=max_depth,
            metadata={"max_nodes": max_nodes, "citation_aware": citation_aware},
        )

    def sample_dimension_cover(
        self,
        required_dims: set[str],
        max_nodes: int = 10,
        citation_aware: bool = False,
    ) -> SubgraphSlice:
        """策略 B: 保证覆盖指定维度组合。"""
        by_dim: dict[str, list[str]] = {}
        for nid, node in self.graph.nodes.items():
            dim = node.dimension.value
            by_dim.setdefault(dim, []).append(nid)

        selected: set[str] = set()
        seed_node = ""

        for dim in required_dims:
            candidates = by_dim.get(dim, [])
            if candidates:
                pick = self.rng.choice(candidates)
                selected.add(pick)
                if not seed_node:
                    seed_node = pick

        if not seed_node:
            fallback = list(self.graph.nodes.keys())
            seed_node = self.rng.choice(fallback) if fallback else ""

        budget = max_nodes - len(selected)
        if budget > 0:
            remaining = [
                nid for nid in self.graph.nodes if nid not in selected
            ]
            self.rng.shuffle(remaining)
            for nid in remaining[:budget]:
                selected.add(nid)
                for nb in self.graph.get_neighbors(nid):
                    if nb in self.graph.nodes:
                        selected.add(nb)
                    if len(selected) >= max_nodes:
                        break
                if len(selected) >= max_nodes:
                    break

        sub = self.graph.subgraph(selected)
        return SubgraphSlice(
            graph=sub,
            seed_node=seed_node,
            sampling_strategy="dimension_cover",
            metadata={"required_dims": list(required_dims), "citation_aware": citation_aware},
        )

    def sample_path(
        self,
        start_node: str,
        relation_chain: list[str] | None = None,
        max_length: int = 5,
        citation_aware: bool = False,
    ) -> SubgraphSlice:
        """策略 C: 沿特定关系链条采样路径。"""
        if start_node not in self.graph.nodes:
            raise ValueError(f"Start node '{start_node}' not in graph")

        path_nodes: set[str] = {start_node}
        current = start_node
        chain = relation_chain or []
        step = 0

        while step < max_length:
            outgoing = self.graph.get_outgoing(current)
            if chain and step < len(chain):
                outgoing = [e for e in outgoing if e.relation_type == chain[step]]

            if not outgoing:
                break
            edge = self.rng.choice(outgoing)
            path_nodes.add(edge.target)
            current = edge.target
            step += 1

        sub = self.graph.subgraph(path_nodes)
        return SubgraphSlice(
            graph=sub,
            seed_node=start_node,
            sampling_strategy="path",
            depth=step,
            metadata={"relation_chain": chain, "citation_aware": citation_aware},
        )

    def sample_entropy_driven(
        self,
        max_nodes: int = 10,
        citation_aware: bool = False,
    ) -> SubgraphSlice:
        """策略 D: 优先采样高不确定性节点。

        citation_aware=True 时额外对有引用边的节点加分：
        引用外部文献本身就是不确定性的来源（依赖外部支撑）。
        """
        scored: list[tuple[str, float]] = []
        for nid, node in self.graph.nodes.items():
            entropy = 1.0 - node.confidence
            in_degree = len(self.graph.get_incoming(nid))
            if node.status in ("unresolved", "missing"):
                entropy += 0.3
            elif node.status == "partial":
                entropy += 0.15
            if in_degree == 0:
                entropy += 0.1
            if citation_aware:
                cit_count = len(self.graph.get_citation_edges(nid))
                entropy += 0.15 * min(cit_count, 3)
            scored.append((nid, entropy))

        scored.sort(key=lambda x: -x[1])
        seeds = [nid for nid, _ in scored[:max(1, max_nodes // 3)]]

        selected: set[str] = set(seeds)
        for s in seeds:
            for nb in self.graph.get_neighbors(s):
                selected.add(nb)
                if len(selected) >= max_nodes:
                    break
            if len(selected) >= max_nodes:
                break

        seed_node = seeds[0] if seeds else list(self.graph.nodes.keys())[0]
        sub = self.graph.subgraph(selected)
        return SubgraphSlice(
            graph=sub,
            seed_node=seed_node,
            sampling_strategy="entropy_driven",
            metadata={"top_entropy_nodes": seeds, "citation_aware": citation_aware},
        )

    def sample_top_down(
        self,
        max_depth: int = 4,
        max_nodes: int = 12,
        citation_aware: bool = False,
    ) -> SubgraphSlice:
        """策略 E: 从高层 claim/assumption/formulation 节点向下深度遍历。

        认知层级（高 → 低）:
          claim / formulation / assumption  →  mechanism / boundary
            →  evidence / contrast / open  →  experiment

        以入度最高的高层维度节点为种子，做深度优先 BFS，
        生成跨越多个认知层级的复杂子图，适合生成需要研究才能回答的抽象问题。
        """
        HIGH_LEVEL_DIMS = {"claim", "formulation", "assumption"}
        MID_LEVEL_DIMS = {"mechanism", "boundary", "contrast"}

        scored: list[tuple[str, float]] = []
        for nid, node in self.graph.nodes.items():
            dim = node.dimension.value
            in_deg = len(self.graph.get_incoming(nid))
            score = float(in_deg)
            if dim in HIGH_LEVEL_DIMS:
                score += 10.0
            elif dim in MID_LEVEL_DIMS:
                score += 4.0
            if citation_aware:
                score += 0.5 * min(len(self.graph.get_citation_edges(nid)), 4)
            scored.append((nid, score))

        scored.sort(key=lambda x: -x[1])
        # 从得分最高的节点中随机挑一个，避免每次都固定到同一 claim
        top_k = max(1, min(3, len(scored)))
        seed_node = self.rng.choice([nid for nid, _ in scored[:top_k]])

        visited: set[str] = {seed_node}
        queue: deque[tuple[str, int]] = deque([(seed_node, 0)])

        while queue and len(visited) < max_nodes:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            # 优先沿出边（向下/向外扩展），兼顾入边
            neighbors = self.graph.get_neighbors(current)
            # 对邻居按层级打分，越底层的排在前（优先展开）
            def _neighbor_priority(nb: str) -> float:
                if nb not in self.graph.nodes:
                    return 0.0
                d = self.graph.nodes[nb].dimension.value
                if d in HIGH_LEVEL_DIMS:
                    return 0.0
                elif d in MID_LEVEL_DIMS:
                    return 1.0
                else:
                    return 2.0  # evidence / experiment / open 最优先展开
            neighbors_sorted = sorted(neighbors, key=_neighbor_priority, reverse=True)
            for nb in neighbors_sorted:
                if nb not in visited and len(visited) < max_nodes:
                    visited.add(nb)
                    queue.append((nb, depth + 1))

        seed_dim = self.graph.nodes[seed_node].dimension.value if seed_node in self.graph.nodes else "unknown"
        sub = self.graph.subgraph(visited)
        return SubgraphSlice(
            graph=sub,
            seed_node=seed_node,
            sampling_strategy="top_down",
            depth=max_depth,
            metadata={
                "max_nodes": max_nodes,
                "seed_dim": seed_dim,
                "citation_aware": citation_aware,
                "top_scored": [(nid, round(s, 2)) for nid, s in scored[:5]],
            },
        )

    def sample_citation_anchored(
        self,
        max_depth: int = 3,
        max_nodes: int = 12,
    ) -> SubgraphSlice:
        """策略 F: 以引用最密集的节点为锚点扩展子图（始终 citation_aware）。

        适用于生成"引用关系是否充分支撑 claim"类问题：
          - 优先选取 citation_edges 最多的节点为种子
          - 若无引用边，退化为普通高层种子
          - 子图始终携带 citation_aware=True 标记
        """
        scored: list[tuple[str, float]] = []
        for nid in self.graph.nodes:
            cit_count = len(self.graph.get_citation_edges(nid))
            in_deg = len(self.graph.get_incoming(nid))
            scored.append((nid, cit_count * 3.0 + in_deg * 0.5))

        scored.sort(key=lambda x: -x[1])
        # 至少有一个引用边的节点才算有效锚点
        anchors = [nid for nid, s in scored if s > 0]
        if not anchors:
            anchors = [nid for nid, _ in scored]

        # 优先选有层级邻居的节点（避免孤立节点作种子导致子图退化为单节点）
        anchors_with_neighbors = [
            nid for nid in anchors
            if len(self.graph.get_neighbors(nid)) > 0
        ]
        candidate_pool = anchors_with_neighbors or anchors
        top_k = max(1, min(3, len(candidate_pool)))
        seed_node = self.rng.choice(candidate_pool[:top_k])

        visited: set[str] = {seed_node}
        queue: deque[tuple[str, int]] = deque([(seed_node, 0)])
        while queue and len(visited) < max_nodes:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for nb in self.graph.get_neighbors(current):
                if nb not in visited and len(visited) < max_nodes:
                    visited.add(nb)
                    queue.append((nb, depth + 1))

        sub = self.graph.subgraph(visited)
        seed_dim = self.graph.nodes[seed_node].dimension.value if seed_node in self.graph.nodes else "unknown"
        return SubgraphSlice(
            graph=sub,
            seed_node=seed_node,
            sampling_strategy="citation_anchored",
            depth=max_depth,
            metadata={
                "citation_aware": True,
                "seed_dim": seed_dim,
                "top_anchors": [(nid, round(s, 2)) for nid, s in scored[:5]],
            },
        )

    def sample_all_strategies(
        self,
        max_nodes: int = 10,
        max_depth: int = 2,
    ) -> list[SubgraphSlice]:
        """运行所有策略，返回多个子图切片。"""
        results: list[SubgraphSlice] = []

        node_ids = list(self.graph.nodes.keys())
        if not node_ids:
            return results

        seed = self.rng.choice(node_ids)
        results.append(self.sample_bfs(seed, max_depth, max_nodes))

        dims = self.graph.dimensions_present
        if len(dims) >= 2:
            required = set(self.rng.sample(list(dims), min(3, len(dims))))
            results.append(self.sample_dimension_cover(required, max_nodes))

        results.append(self.sample_path(seed, max_length=max_depth + 1))
        results.append(self.sample_entropy_driven(max_nodes))
        results.append(self.sample_top_down(max_depth=max_depth + 2, max_nodes=max_nodes))

        return results
