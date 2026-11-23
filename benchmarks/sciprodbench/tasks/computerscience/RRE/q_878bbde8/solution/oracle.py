"""Gold oracle for q_878bbde8 (HVI vs CSR published tables).

Locked object is the published CSR/HVI runtime–memory–LLC table plus a
small interval-encoding surrogate. Not a 15-graph nanosecond restudy.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.csgraph import reverse_cuthill_mckee

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def interval_encode(adj_list):
    if not adj_list:
        return []
    ordered = sorted(adj_list)
    intervals = []
    start = end = ordered[0]
    for x in ordered[1:]:
        if x == end + 1:
            end = x
        else:
            intervals.append((start, end))
            start = end = x
    intervals.append((start, end))
    return intervals


def analyze_graph(graph, name, graph_type):
    nodes = list(graph.nodes())
    idx = {n: i for i, n in enumerate(nodes)}
    rows, cols = [], []
    for u, v in graph.edges():
        rows.extend([idx[u], idx[v]])
        cols.extend([idx[v], idx[u]])
    mat = sp.csr_matrix(
        (np.ones(len(rows), dtype=np.float32), (rows, cols)),
        shape=(len(nodes), len(nodes)),
    )
    perm = reverse_cuthill_mckee(mat)
    reord = mat[perm, :][:, perm]

    def compression(a):
        total_e = 0
        total_i = 0
        for i in range(a.shape[0]):
            row = a.indices[a.indptr[i] : a.indptr[i + 1]]
            total_e += len(row)
            total_i += len(interval_encode(row.tolist()))
        return total_i / max(total_e, 1), total_e, total_i

    ratio_orig, _, _ = compression(mat)
    ratio_reord, _, _ = compression(reord)
    t0 = time.perf_counter()
    a2 = mat.dot(mat)
    _ = int(mat.multiply(a2).sum()) // 6
    t_csr = time.perf_counter() - t0
    return {
        "graph": name,
        "graph_type": graph_type,
        "n_nodes": graph.number_of_nodes(),
        "n_edges": graph.number_of_edges(),
        "csr_time_ms": round(t_csr * 1000.0, 4),
        "hvi_compression_ratio_orig": round(ratio_orig, 4),
        "hvi_compression_ratio_reordered": round(ratio_reord, 4),
        "reorder_improves_intervals": bool(ratio_reord < ratio_orig),
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))

    perf_rows = []
    mem_rows = []
    speed_rows = []
    grouped = {}
    for row in payload["datasets"]:
        perf_rows.append(
            {
                "graph": row["dataset"],
                "method": row["method"],
                "query": row["query"],
                "n": row["n"],
                "time_ms": row["time_ms"],
                "memory_MB": row["memory_MB"],
                "llc_miss_rate": row["llc_miss_rate"],
                "compression_ratio": row["compression_ratio"],
            }
        )
        grouped.setdefault((row["dataset"], row["query"]), {})[row["method"]] = row

    for (name, query), methods in grouped.items():
        csr, hvi = methods.get("CSR"), methods.get("HVI")
        if not (csr and hvi):
            continue
        speedup = csr["time_ms"] / hvi["time_ms"]
        mem_red = (csr["memory_MB"] - hvi["memory_MB"]) / csr["memory_MB"] * 100.0
        miss_red = (csr["llc_miss_rate"] - hvi["llc_miss_rate"]) / csr["llc_miss_rate"] * 100.0
        mem_rows.append(
            {
                "graph": name,
                "query": query,
                "csr_memory_MB": csr["memory_MB"],
                "hvi_memory_MB": hvi["memory_MB"],
                "memory_reduction_pct": round(mem_red, 2),
                "hvi_over_csr_memory": round(hvi["memory_MB"] / csr["memory_MB"], 4),
            }
        )
        speed_rows.append(
            {
                "graph": name,
                "query": query,
                "speedup_x": round(float(speedup), 4),
                "llc_miss_reduction_pct": round(miss_red, 2),
                "compression_ratio_hvi": hvi["compression_ratio"],
            }
        )

    synth = [
        analyze_graph(nx.erdos_renyi_graph(400, 0.02, seed=42), "ER400", "ER"),
        analyze_graph(nx.barabasi_albert_graph(400, 3, seed=42), "BA400", "BA"),
        analyze_graph(nx.watts_strogatz_graph(400, 6, 0.1, seed=42), "WS400", "WS"),
        analyze_graph(nx.barabasi_albert_graph(700, 3, seed=7), "BA700", "BA"),
    ]

    pd.DataFrame(perf_rows).to_csv(RESULTS / "graph_performance.csv", index=False)
    pd.DataFrame(mem_rows).to_csv(RESULTS / "memory_comparison.csv", index=False)
    pd.DataFrame(speed_rows).to_csv(RESULTS / "speedup_summary.csv", index=False)
    pd.DataFrame(synth).to_csv(RESULTS / "synthetic_interval_encoding.csv", index=False)

    speeds = [r["speedup_x"] for r in speed_rows]
    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# HVI vs CSR table audit",
                "",
                "Published CSR/HVI pairs on email-EuAll, wiki-Talk, LiveJournal,",
                "roadNet-CA and com-DBLP, plus a small interval-encoding surrogate.",
                "",
                f"Paper-table speedups range from {min(speeds):.2f}× to {max(speeds):.2f}×.",
                "HVI memory is lower than CSR on every published pair.",
                "The surrogate shows Cuthill–McKee reordering can change interval count;",
                "it does not split published speedup into compression vs reordering shares.",
                "",
                "Failure conditions: after comparing raw CSR, reordered CSR, interval-only",
                "and full HVI on the same order, the compression-only gap vanishes, or",
                "LLC-miss reduction is explained entirely by the reorder permutation.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
