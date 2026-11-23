"""Gold oracle for q_1bb54c1a (LSG vs HNSW/NSG/DiskANN tables).

Locked object is the published Tiny5M / Trevi / Gist recall–QPS table and
hub counts in paper_data.json, plus a small local-scaling surrogate.
Not an exact-kNN = 1.0 restudy and not a full ANN-benchmarks rerun.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def count_hubs(knn_idx, threshold_multiplier=3):
    occ = Counter(knn_idx.flatten())
    hub_thresh = threshold_multiplier * knn_idx.shape[1]
    n_hubs = sum(1 for c in occ.values() if c > hub_thresh)
    n_antihubs = knn_idx.shape[0] - len(occ)
    return n_hubs, n_antihubs


def synthetic_block(name, n, dim, seed, mix_density):
    rng = np.random.RandomState(seed)
    if mix_density:
        n_dense = n // 3
        x_dense = rng.randn(n_dense, dim).astype(np.float32) * 0.5
        x_sparse = rng.randn(n - n_dense, dim).astype(np.float32) * 3.0 + 8.0
        x = np.vstack([x_dense, x_sparse])
    else:
        x = rng.randn(n, dim).astype(np.float32)
    k = 10
    tree = cKDTree(x)
    _, knn_idx = tree.query(x, k=k + 1)
    knn_idx = knn_idx[:, 1:]
    sample_n = max(80, n // 20)
    sample = x[rng.choice(n, sample_n, replace=False)]
    sigma = np.mean(cKDTree(sample).query(x, k=min(10, sample_n))[0], axis=1)
    cand_d, cand_i = tree.query(x, k=min(31, n))
    cand_d, cand_i = cand_d[:, 1:], cand_i[:, 1:]
    ls_idx = np.zeros((n, k), dtype=int)
    for i in range(n):
        ls_d = cand_d[i] / np.sqrt(np.maximum(sigma[i] * sigma[cand_i[i]], 1e-12))
        ls_idx[i] = cand_i[i][np.argsort(ls_d)[:k]]
    h0, a0 = count_hubs(knn_idx)
    h1, a1 = count_hubs(ls_idx)
    return {
        "dataset": name,
        "n_vectors": n,
        "dim": dim,
        "n_hubs_standard": h0,
        "n_hubs_lsg": h1,
        "hub_reduction_pct": round((h0 - h1) / max(h0, 1) * 100.0, 2),
        "n_antihubs_standard": a0,
        "n_antihubs_lsg": a1,
        "mixed_density": mix_density,
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))
    pairs = [
        ("HNSW", "HNSW_LSG"),
        ("NSG", "NSG_LSG"),
        ("DiskANN", "DiskANN_LSG"),
        ("HNSWPQ", "HNSWPQ_LSG"),
    ]
    knn_rows = []
    cmp_rows = []
    for ds in payload["datasets"]:
        name = ds["name"]
        block = payload.get(name)
        if not isinstance(block, dict):
            continue
        for base_m, lsg_m in pairs:
            if base_m not in block or lsg_m not in block:
                continue
            base, lsg = block[base_m], block[lsg_m]
            for method, rec in ((base_m, base), (lsg_m, lsg)):
                knn_rows.append(
                    {
                        "dataset": name,
                        "method": method,
                        "recall_at_10": rec["recall_10"],
                        "qps": rec["qps"],
                        "p95_ms": rec["p95_ms"],
                        "p99_ms": rec["p99_ms"],
                        "mem_GB": rec["mem_GB"],
                    }
                )
            cmp_rows.append(
                {
                    "dataset": name,
                    "base_method": base_m,
                    "lsg_method": lsg_m,
                    "base_recall_10": base["recall_10"],
                    "lsg_recall_10": lsg["recall_10"],
                    "recall_gain": round(lsg["recall_10"] - base["recall_10"], 4),
                    "qps_overhead_pct": round((base["qps"] - lsg["qps"]) / base["qps"] * 100.0, 2),
                    "mem_overhead_pct": round((lsg["mem_GB"] - base["mem_GB"]) / base["mem_GB"] * 100.0, 2),
                }
            )

    hub = payload["local_scaling_analysis"]
    hub_red = (hub["hub_count_HNSW"] - hub["hub_count_HNSW_LSG"]) / hub["hub_count_HNSW"] * 100.0
    anti_red = (
        (hub["antihub_count_HNSW"] - hub["antihub_count_HNSW_LSG"])
        / hub["antihub_count_HNSW"]
        * 100.0
    )
    hub_rows = [
        {
            "dataset": "Tiny5M",
            "source": "paper_reported",
            "hub_count_HNSW": hub["hub_count_HNSW"],
            "hub_count_HNSW_LSG": hub["hub_count_HNSW_LSG"],
            "hub_reduction_pct": round(hub_red, 2),
            "antihub_count_HNSW": hub["antihub_count_HNSW"],
            "antihub_count_HNSW_LSG": hub["antihub_count_HNSW_LSG"],
            "antihub_reduction_pct": round(anti_red, 2),
            "lsg_formula": hub["formula"],
        }
    ]
    synth = [
        synthetic_block("synth_128d", 2500, 128, 42, True),
        synthetic_block("synth_192d", 2000, 192, 43, True),
        synthetic_block("synth_96d", 3000, 96, 44, True),
    ]
    rho, pval = spearmanr(
        [r["hub_reduction_pct"] for r in synth],
        [r["n_hubs_standard"] - r["n_hubs_lsg"] for r in synth],
    )
    hub_rows.append(
        {
            "dataset": "synthetic_summary",
            "source": "synthetic_lsg",
            "spearman_hubred_vs_hubdelta": round(float(rho), 4),
            "p_value": round(float(pval), 4),
        }
    )

    pd.DataFrame(knn_rows).to_csv(RESULTS / "knn_results.csv", index=False)
    pd.DataFrame(cmp_rows).to_csv(RESULTS / "comparison_table.csv", index=False)
    pd.DataFrame(hub_rows).to_csv(RESULTS / "hub_analysis.csv", index=False)
    pd.DataFrame(synth).to_csv(RESULTS / "synthetic_lsg_hubs.csv", index=False)

    gains = [r["recall_gain"] for r in cmp_rows]
    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# Local Scaling Graph recall attribution",
                "",
                "Published Tiny5M / Trevi recall–QPS pairs and Tiny5M hub counts,",
                "plus a small mixed-density local-scaling surrogate.",
                "",
                f"Paper-table recall@10 gains range from {min(gains):.4f} to {max(gains):.4f}.",
                f"Tiny5M reported hub reduction is {hub_red:.1f}%.",
                "QPS overhead on the published pairs stays a few percent.",
                "",
                "The table is compatible with hub / local-scale re-ranking, but it does",
                "not by itself prove that unmatched HNSW/NSG/DiskANN budgets or PQ/SSD",
                "paths are negligible. The surrogate only shows hub occupancy can move",
                "under local scaling; it is not Tiny5M.",
                "",
                "Failure conditions: recall gains vanish after matching graph degree",
                "and search budget, or hub counts do not move while recall still rises.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
