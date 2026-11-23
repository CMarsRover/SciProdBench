"""Gold oracle for q_0c3df0f7 (SC-Insert vs SC-Baseline timing).

Locked object is the published PK/SK/SNAP/KONECT timing table plus a
small Barabási–Albert surrogate that records union-find vs BFS scan ops.
Not a Thorup k-connectivity complexity restudy.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
import time
from collections import defaultdict
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


class UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n
        self.ops = 0

    def find(self, x: int) -> int:
        self.ops += 1
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x: int, y: int) -> bool:
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return False
        self.ops += 1
        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx
        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1
        return True


def sc_insert(graph, new_edges, n):
    uf = UnionFind(n)
    for u, v in graph.edges():
        uf.union(u, v)
    t0 = time.perf_counter()
    for u, v in new_edges:
        uf.union(u % n, v % n)
    return time.perf_counter() - t0, uf.ops


def sc_baseline(graph, new_edges, n):
    adj = defaultdict(set)
    for u, v in graph.edges():
        adj[u].add(v)
        adj[v].add(u)
    scan_ops = 0
    t0 = time.perf_counter()
    for u, v in new_edges:
        un, vn = u % n, v % n
        visited = set()
        queue = [un]
        while queue:
            node = queue.pop()
            if node in visited:
                continue
            visited.add(node)
            scan_ops += len(adj[node])
            queue.extend(nb for nb in adj[node] if nb not in visited)
        adj[un].add(vn)
        adj[vn].add(un)
    return time.perf_counter() - t0, scan_ops


def run_ba(n_nodes, m_attach, n_ins, seed=42):
    graph = nx.barabasi_albert_graph(n_nodes, m_attach, seed=seed)
    rng = np.random.RandomState(seed)
    new_edges = []
    for _ in range(n_ins * 40):
        if len(new_edges) >= n_ins:
            break
        u = int(rng.randint(0, n_nodes))
        v = int(rng.randint(0, n_nodes))
        if u != v and not graph.has_edge(u, v):
            new_edges.append((u, v))
    t_ins, uf_ops = sc_insert(graph, new_edges, n_nodes)
    t_base, scan_ops = sc_baseline(graph, new_edges, n_nodes)
    return {
        "graph": f"BA(n={n_nodes},m={m_attach})",
        "source": "synthetic_BA",
        "n_nodes": n_nodes,
        "n_edges": graph.number_of_edges(),
        "clustering": float(nx.average_clustering(graph)),
        "sc_insert_time_s": t_ins,
        "sc_baseline_time_s": t_base,
        "speedup": t_base / t_ins if t_ins > 0 else float("nan"),
        "uf_ops": uf_ops,
        "baseline_scan_ops": scan_ops,
        "op_ratio": scan_ops / uf_ops if uf_ops else float("nan"),
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))

    timing_rows = []
    by_name = {}
    for row in payload["graphs"]:
        timing_rows.append(
            {
                "graph": row["graph_name"],
                "source": "paper_reported",
                "method": row["method"],
                "operation": row["operation"],
                "n_nodes": row["n_nodes"],
                "n_edges": row["n_edges"],
                "power_law_exponent": row["power_law_exponent"],
                "clustering_coefficient": row["clustering_coefficient"],
                "time_s": row["time_s"],
                "reported_speedup_ratio": row.get("speedup_ratio"),
            }
        )
        by_name.setdefault(row["graph_name"], {})[row["method"]] = row

    mech_rows = []
    for name, methods in by_name.items():
        baseline = methods.get("SC-Baseline")
        insert = methods.get("SC-Insert") or methods.get("SC-Delete*")
        if not (baseline and insert):
            continue
        speedup = baseline["time_s"] / insert["time_s"] if insert["time_s"] else float("nan")
        mech_rows.append(
            {
                "graph": name,
                "source": "paper_reported",
                "operation": insert["operation"],
                "baseline_time_s": baseline["time_s"],
                "fast_method": "SC-Insert" if "SC-Insert" in methods else "SC-Delete*",
                "fast_time_s": insert["time_s"],
                "speedup": round(float(speedup), 4),
                "power_law_exponent": baseline["power_law_exponent"],
                "clustering_coefficient": baseline["clustering_coefficient"],
            }
        )

    synth = [run_ba(n, m, ni) for n, m, ni in ((300, 3, 40), (600, 3, 60), (800, 5, 80))]
    synth_df = pd.DataFrame(synth)
    if len(synth_df) >= 3:
        mech_rows.append(
            {
                "graph": "synthetic_BA_summary",
                "source": "synthetic_BA",
                "operation": "edge_insertion",
                "baseline_time_s": float(synth_df["sc_baseline_time_s"].mean()),
                "fast_method": "SC-Insert",
                "fast_time_s": float(synth_df["sc_insert_time_s"].mean()),
                "speedup": round(float(synth_df["speedup"].mean()), 4),
                "corr_clustering_vs_speedup": round(
                    float(synth_df["clustering"].corr(synth_df["speedup"])), 4
                ),
                "mean_op_ratio": round(float(synth_df["op_ratio"].mean()), 4),
            }
        )

    pd.DataFrame(timing_rows).to_csv(RESULTS / "operation_timing.csv", index=False)
    pd.DataFrame(mech_rows).to_csv(RESULTS / "mechanism_checks.csv", index=False)
    synth_df.to_csv(RESULTS / "synthetic_ba_timing.csv", index=False)

    paper_speedups = [r["speedup"] for r in mech_rows if r["source"] == "paper_reported"]
    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# SC-Insert timing attribution",
                "",
                "Published PK / SK / SNAP / KONECT wall-clock pairs plus a small",
                "Barabási–Albert surrogate that counts union-find ops against BFS scans.",
                "",
                f"Paper-table speedups range from {min(paper_speedups):.2f}× to {max(paper_speedups):.2f}×.",
                f"Synthetic mean speedup is {float(synth_df['speedup'].mean()):.2f}× with",
                f"mean scan/union-find op ratio {float(synth_df['op_ratio'].mean()):.2f}.",
                "",
                "The surrogate shows a large operation-count gap between multi-round",
                "BFS scanning and union-find. The paper table alone does not separate",
                "that mechanism from power-law / clustering amplification on PK/KONECT/SNAP.",
                "",
                "Failure conditions: after matching certificate representation and update",
                "order, the speedup collapses, or synthetic speedup tracks clustering",
                "more tightly than the operation-count ratio.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
