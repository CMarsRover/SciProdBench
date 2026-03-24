"""
graph_sampler.py
----------------
从知识图谱（knowledge_graph.json + epistemic_units_corrected.json + v2_graph_Final.json）
构建异构图，并按三种采样策略生成 SFT 数据样本。

输入文件：
  - knowledge_graph.json             （EU节点 + Paper节点 + 边）
  - epistemic_units_corrected.json   （EU节点完整属性）
  - v2_graph_Final.json              （原始引用文献完整信息）
  - cognitive_nodes_aligned_final.json（Paper → EU 对齐结果）

输出：
  - sft_samples.jsonl                （每行一条 SFT 样本）
"""

import json
import math
import random
from collections import defaultdict, Counter
from pathlib import Path


# ─────────────────────────────────────────
# 1. 数据加载与图构建
# ─────────────────────────────────────────

def load_graph(
    kg_path: str,
    eu_path: str,
    graph_path: str,
    aligned_path: str,
) -> dict:
    """加载四份数据文件，构建统一的图结构。"""
    kg        = json.loads(Path(kg_path).read_text())
    eu_raw    = json.loads(Path(eu_path).read_text())
    graph_raw = json.loads(Path(graph_path).read_text())
    aligned   = json.loads(Path(aligned_path).read_text())

    # ── EU 节点 ──────────────────────────────
    eu_nodes = {}
    for u in eu_raw["units"]:
        p = u["properties"]
        eu_nodes[p["local_id"]] = {
            "id":              p["local_id"],
            "dimension":       p["dimension"],
            "text":            p["text"],
            "source_section":  p["source_section"],
            "trigger_phrase":  p["trigger_phrase"],
            "search_queries":  p.get("search_queries", {}),
            "status":          p.get("status", "unresolved"),
            "confidence":      float(p.get("confidence", 0.0)),
            "indegree":        0,
            "citing_papers":   defaultdict(list),  # ct → [paper_id]
        }
    # _missing 节点也加进来（status=missing）
    for m in eu_raw.get("_missing", []):
        mp = m.get("properties", m)
        lid = mp.get("local_id")
        if lid and lid not in eu_nodes:
            eu_nodes[lid] = {
                "id": lid, "dimension": mp.get("dimension",""),
                "text": mp.get("text",""), "source_section": mp.get("source_section",""),
                "trigger_phrase": mp.get("trigger_phrase",""),
                "search_queries": mp.get("search_queries",{}),
                "status": "missing", "confidence": 0.0,
                "indegree": 0, "citing_papers": defaultdict(list),
            }

    # ── Paper 节点 ───────────────────────────
    ref_map = {}
    for r in graph_raw["references"]:
        p = r["paper"]
        ref_map[p["paper_id"]] = {
            "id":              p["paper_id"],
            "title":           p.get("title", ""),
            "year":            p.get("year"),
            "abstract":        (p.get("abstract") or "")[:400],
            "citation_type":   p.get("citation_type", "supportive"),
            "citation_context": p.get("citation_context", ""),
            "citation_type_reasoning": p.get("citation_type_reasoning", ""),
        }

    # ── 对齐结果 → 边 ────────────────────────
    align_map = {a["ref_id"]: a for a in aligned["alignments"]}

    edges = []   # {from, to, citation_type, anchor_text, confidence, dimension}
    for ref_id, a in align_map.items():
        for dim, nodes in a["cognitive_nodes"].items():
            for n in nodes:
                eu_id = n["local_id"]
                if eu_id not in eu_nodes:
                    continue
                edge = {
                    "from":          ref_id,
                    "to":            eu_id,
                    "citation_type": a["citation_type"],
                    "anchor_text":   n.get("anchor_text", ""),
                    "confidence":    float(n.get("confidence", 0.7)),
                    "dimension":     dim,
                }
                edges.append(edge)
                eu_nodes[eu_id]["indegree"] += 1
                eu_nodes[eu_id]["citing_papers"][a["citation_type"]].append(ref_id)

    # ── 更新 EU 节点 status ──────────────────
    for eu in eu_nodes.values():
        if eu["status"] == "missing":
            continue
        if eu["indegree"] >= 3:
            eu["status"] = "resolved"
        elif eu["indegree"] >= 1:
            eu["status"] = "partial"
        else:
            eu["status"] = "unresolved"
        # 置信度：引用数归一化
        eu["confidence"] = round(min(1.0, eu["indegree"] / 10.0), 3)

    return {
        "paper_id": kg["paper_id"],
        "anchor":   graph_raw["anchor"],
        "eu_nodes": eu_nodes,
        "ref_map":  ref_map,
        "edges":    edges,
        "align_map": align_map,
    }


# ─────────────────────────────────────────
# 2. 熵计算
# ─────────────────────────────────────────

def node_entropy(eu: dict) -> float:
    """
    节点级熵代理：引用数越多、来源越多样，熵越低。
    entropy = 1 - confidence
    """
    return round(1.0 - eu["confidence"], 3)


def global_entropy(eu_nodes: dict) -> float:
    """
    全局熵：未解决节点数量归一化。
    partial 节点贡献 0.5，unresolved/missing 贡献 1.0。
    """
    total = len(eu_nodes)
    if total == 0:
        return 0.0
    score = sum(
        0.0 if eu["status"] == "resolved" else
        0.5 if eu["status"] == "partial" else
        1.0
        for eu in eu_nodes.values()
    )
    return round(score / total, 3)


# ─────────────────────────────────────────
# 3. 采样策略
# ─────────────────────────────────────────

class GraphSampler:
    def __init__(self, graph: dict, seed: int = 42):
        self.g = graph
        self.eu = graph["eu_nodes"]
        self.refs = graph["ref_map"]
        self.edges = graph["edges"]
        self.anchor = graph["anchor"]
        random.seed(seed)

    # ── 策略A：节点覆盖采样 ─────────────────
    def sample_node_coverage(self) -> dict:
        """
        策略A：从 unresolved/partial 节点出发，
        生成"应该发起什么 query 来覆盖这些节点"的 SFT 样本。

        输入：当前图状态（节点 status + confidence）
        输出：建议的 query（能同时覆盖多个 unresolved 节点）
        监督：query 覆盖的节点数 / 实际召回的 citation 准确率
        """
        unresolved = [
            eu for eu in self.eu.values()
            if eu["status"] in ("unresolved", "partial", "missing")
        ]
        if not unresolved:
            return None

        # 按熵降序排列，优先处理最不确定的节点
        unresolved.sort(key=lambda x: -node_entropy(x))
        target_nodes = unresolved[:4]  # 每次最多关注4个节点

        # 从目标节点的 search_queries 中生成母问题
        local_db_queries = [
            eu["search_queries"].get("local_db", "")
            for eu in target_nodes
            if eu["search_queries"].get("local_db")
        ]
        web_queries = [
            eu["search_queries"].get("web_search", "")
            for eu in target_nodes
            if eu["search_queries"].get("web_search")
        ]

        return {
            "sample_type": "node_coverage",
            "step": "query_generation",
            "input": {
                "question": self.anchor.get("abstract", "")[:200],
                "current_plan_state": {
                    eu["id"]: {
                        "status": eu["status"],
                        "confidence": eu["confidence"],
                        "entropy": node_entropy(eu),
                        "dimension": eu["dimension"],
                        "text": eu["text"][:120],
                    }
                    for eu in self.eu.values()
                },
                "target_nodes": [eu["id"] for eu in target_nodes],
                "global_entropy": global_entropy(self.eu),
            },
            "output": {
                "strategy": "cover_high_entropy_nodes",
                "target_node_ids": [eu["id"] for eu in target_nodes],
                "search_queries": {
                    "local_db":   local_db_queries[0] if local_db_queries else "",
                    "web_search": web_queries[0] if web_queries else "",
                    "reasoning":  (
                        f"Targeting {len(target_nodes)} high-entropy nodes: "
                        f"{[eu['id'] for eu in target_nodes]}. "
                        f"Combined query covers dimensions: "
                        f"{list(set(eu['dimension'] for eu in target_nodes))}."
                    ),
                },
                "expected_coverage": len(target_nodes),
            },
            "supervision": {
                "label": "query_coverage_score",
                "target_nodes": [eu["id"] for eu in target_nodes],
                "reward_signal": "fraction_of_target_nodes_with_new_citation_after_retrieval",
            },
        }

    # ── 策略B：Citation 对齐采样 ────────────
    def sample_citation_alignment(self) -> dict:
        """
        策略B：给定一篇文献和 plan 节点列表，
        判断该文献对每个节点的 citation_type 和 anchor_text。

        输入：文献 abstract + citation_context + 全部 EU 节点
        输出：per-node citation_type + anchor_text + confidence
        监督：与 aligned_final.json 的 ground truth 对比
        """
        # 随机选一篇有命中的文献
        aligned_refs = [
            (ref_id, data)
            for ref_id, data in self.g["align_map"].items()
            if any(nodes for nodes in data["cognitive_nodes"].values() if nodes)
        ]
        if not aligned_refs:
            return None

        ref_id, align_data = random.choice(aligned_refs)
        ref_info = self.refs.get(ref_id, {})

        # Ground truth：该文献命中的节点
        gt_nodes = {}
        for dim, nodes in align_data["cognitive_nodes"].items():
            for n in nodes:
                gt_nodes[n["local_id"]] = {
                    "citation_type": align_data["citation_type"],
                    "anchor_text":   n["anchor_text"],
                    "confidence":    n["confidence"],
                }

        return {
            "sample_type": "citation_alignment",
            "step": "result_aggregation",
            "input": {
                "ref": {
                    "ref_id":               ref_id,
                    "title":                ref_info.get("title", ""),
                    "abstract":             ref_info.get("abstract", ""),
                    "citation_type":        ref_info.get("citation_type", ""),
                    "citation_context":     ref_info.get("citation_context", ""),
                    "citation_type_reasoning": ref_info.get("citation_type_reasoning", ""),
                },
                "eu_nodes": [
                    {
                        "local_id":  eu["id"],
                        "dimension": eu["dimension"],
                        "text":      eu["text"],
                    }
                    for eu in self.eu.values()
                ],
            },
            "output": {
                "cognitive_nodes": {
                    dim: [] for dim in [
                        "claim","mechanism","evidence","assumption",
                        "boundary","contrast","open","formulation"
                    ]
                },
                "alignment_reasoning": align_data.get("alignment_reasoning", ""),
            },
            "supervision": {
                "label": "citation_node_alignment_accuracy",
                "ground_truth": gt_nodes,
                "source": "cognitive_nodes_aligned_final",
                "reward_signal": "exact_match_local_id_and_citation_type",
            },
        }

    # ── 策略C：熵评估 + 停止决策采样 ─────────
    def sample_entropy_decision(self, iteration: int = 1) -> dict:
        """
        策略C：给定当前图状态，判断是继续搜索还是停止，
        以及下一轮应该 focus 哪些节点。

        输入：当前 plan 所有节点的 status + confidence + citation 分布
        输出：stopping_decision + next_iteration_focus
        监督：最终 report 质量反推（弱监督）
        """
        g_entropy = global_entropy(self.eu)
        STOP_THRESHOLD = 0.20

        node_states = []
        for eu in self.eu.values():
            ct_dist = {
                ct: len(papers)
                for ct, papers in eu["citing_papers"].items()
            }
            node_states.append({
                "node_id":       eu["id"],
                "dimension":     eu["dimension"],
                "status":        eu["status"],
                "confidence":    eu["confidence"],
                "uncertainty":   node_entropy(eu),
                "indegree":      eu["indegree"],
                "citation_distribution": ct_dist,
            })

        # 下一轮 focus：entropy 最高的未解决节点
        focus_nodes = sorted(
            [n for n in node_states if n["status"] != "resolved"],
            key=lambda x: -x["uncertainty"]
        )[:3]

        should_stop = g_entropy < STOP_THRESHOLD
        resolved = sum(1 for eu in self.eu.values() if eu["status"] == "resolved")
        partial  = sum(1 for eu in self.eu.values() if eu["status"] == "partial")

        return {
            "sample_type": "entropy_decision",
            "step": "entropy_evaluation",
            "input": {
                "iteration":      iteration,
                "plan_state":     node_states,
                "global_entropy": g_entropy,
                "resolved_count": resolved,
                "partial_count":  partial,
                "unresolved_count": len(self.eu) - resolved - partial,
                "total_count":    len(self.eu),
            },
            "output": {
                "entropy_metrics": {
                    "global_entropy":  g_entropy,
                    "coverage_rate":   round(resolved / len(self.eu), 3),
                    "node_level":      node_states,
                },
                "stopping_decision": {
                    "should_stop": should_stop,
                    "reason": (
                        f"global_entropy={g_entropy} {'<' if should_stop else '>='} "
                        f"threshold={STOP_THRESHOLD}"
                    ),
                    "next_iteration_focus": [n["node_id"] for n in focus_nodes],
                },
            },
            "supervision": {
                "label": "stopping_decision_correctness",
                "reward_signal": "final_report_quality_rubric_score",
                "note": "weak supervision — reward derived from downstream report quality",
            },
        }

    # ── 全量采样 ────────────────────────────
    def sample_all(self, n_citation: int = 20) -> list:
        """
        生成所有类型的 SFT 样本。
        - 策略A：1条（当前图状态的 query 生成）
        - 策略B：n_citation 条（随机抽取 citation 对齐样本）
        - 策略C：1条（当前图状态的熵评估）
        """
        samples = []

        # 策略A
        s = self.sample_node_coverage()
        if s:
            samples.append(s)

        # 策略B
        seen = set()
        attempts = 0
        while len(seen) < n_citation and attempts < n_citation * 3:
            s = self.sample_citation_alignment()
            attempts += 1
            if s and s["input"]["ref"]["ref_id"] not in seen:
                seen.add(s["input"]["ref"]["ref_id"])
                samples.append(s)

        # 策略C
        s = self.sample_entropy_decision(iteration=1)
        samples.append(s)

        return samples


# ─────────────────────────────────────────
# 4. 主流程
# ─────────────────────────────────────────

def main():
    import argparse, sys

    parser = argparse.ArgumentParser(description="Graph sampler for SFT data generation")
    parser.add_argument("--kg",      default="knowledge_graph.json")
    parser.add_argument("--eu",      default="10_1101_2020_09_11_292474_epistemic_units_corrected.json")
    parser.add_argument("--graph",   default="10_1101_2020_09_11_292474_v2_graph_Final.json")
    parser.add_argument("--aligned", default="cognitive_nodes_aligned_final.json")
    parser.add_argument("--output",  default="sft_samples.jsonl")
    parser.add_argument("--n_citation", type=int, default=20)
    parser.add_argument("--seed",    type=int, default=42)
    args = parser.parse_args()

    print(f"Loading graph from {args.kg} ...")
    g = load_graph(args.kg, args.eu, args.graph, args.aligned)

    print(f"  EU nodes:     {len(g['eu_nodes'])}")
    print(f"  Paper nodes:  {len(g['ref_map'])}")
    print(f"  Edges:        {len(g['edges'])}")
    print(f"  Global entropy: {global_entropy(g['eu_nodes']):.3f}")
    print()

    sampler = GraphSampler(g, seed=args.seed)
    samples = sampler.sample_all(n_citation=args.n_citation)

    # 写 jsonl
    out = Path(args.output)
    with out.open("w") as f:
        for s in samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    # 统计
    type_counts = Counter(s["sample_type"] for s in samples)
    print(f"Generated {len(samples)} samples → {args.output}")
    for t, n in type_counts.items():
        print(f"  {t}: {n}")

    # 打印一个样例
    print()
    print("=== Sample preview (node_coverage) ===")
    for s in samples:
        if s["sample_type"] == "node_coverage":
            print(json.dumps(s, ensure_ascii=False, indent=2)[:800])
            print("...")
            break


if __name__ == "__main__":
    main()
PYEOF
