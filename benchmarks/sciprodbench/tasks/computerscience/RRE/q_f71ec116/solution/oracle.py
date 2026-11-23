"""Gold oracle for q_f71ec116 (EST vs SInC Horn-rule tables).

Locked object is the published 8-dataset time/memory/aPCA/pruning scan,
with optional local KG files used only to check reported cardinalities.
Does not compile EST/SInC and does not invent rule counts.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def load_triples(path: Path):
    triples, rels, ents = [], set(), set()
    if not path.exists():
        return triples, rels, ents
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.strip().split("\t")
        if len(parts) < 3:
            parts = line.strip().split()
        if len(parts) < 3:
            continue
        h, r, t = parts[0], parts[1], parts[2]
        triples.append((h, r, t))
        rels.add(r)
        ents.update((h, t))
    return triples, rels, ents


def load_splits(base: Path):
    triples, rels, ents = [], set(), set()
    for split in ("train", "valid", "test"):
        t, r, e = load_triples(base / f"{split}.txt")
        triples.extend(t)
        rels.update(r)
        ents.update(e)
    return triples, rels, ents


def kg_stats(triples, rels, ents, name):
    rel_counts = defaultdict(int)
    for _h, r, _t in triples:
        rel_counts[r] += 1
    avg = len(triples) / max(len(rels), 1)
    mx = max(rel_counts.values()) if rel_counts else 0
    return {
        "dataset": name,
        "n_triples": len(triples),
        "n_relations": len(rels),
        "n_entities": len(ents),
        "avg_triples_per_relation": round(avg, 2),
        "max_triples_per_relation": mx,
        "imbalance_ratio": round(mx / max(avg, 1.0), 3),
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))
    datasets = payload["datasets"]
    names = [ds["name"] for ds in datasets]
    n_triples = np.array([ds["n_triples"] for ds in datasets], dtype=float)
    obs = np.array([ds["obs_ratio"] for ds in datasets], dtype=float)
    speedup = np.array(payload["speedup"], dtype=float)
    sinc_t = np.array(payload["SInC_time_s"], dtype=float)
    est_t = np.array(payload["EST_time_s"], dtype=float)
    sinc_m = np.array(payload["SInC_mem_MB"], dtype=float)
    est_m = np.array(payload["EST_mem_MB"], dtype=float)
    mem_red = np.array(payload["memory_reduction_pct"], dtype=float)
    prune = np.array(payload["pruning_rate_pct"], dtype=float)
    apca_s = np.array(payload["rule_quality_aPCA"]["SInC"], dtype=float)
    apca_e = np.array(payload["rule_quality_aPCA"]["EST"], dtype=float)

    perf, quality = [], []
    for i, ds in enumerate(datasets):
        kb = "YAGO" if ds["name"].startswith("YAGO") else (
            "DBpedia" if ds["name"].startswith("DBpedia") else ds["name"]
        )
        perf.append(
            {
                "dataset": ds["name"],
                "knowledge_base": kb,
                "n_triples": int(ds["n_triples"]),
                "n_relations": int(ds["n_relations"]),
                "obs_ratio": ds["obs_ratio"],
                "SInC_time_s": float(sinc_t[i]),
                "EST_time_s": float(est_t[i]),
                "time_s": float(sinc_t[i]),
                "speedup": float(speedup[i]),
                "SInC_mem_MB": float(sinc_m[i]),
                "EST_mem_MB": float(est_m[i]),
                "mem_reduction_pct": float(mem_red[i]),
                "pruning_rate_pct": float(prune[i]),
            }
        )
        quality.append(
            {
                "dataset": ds["name"],
                "knowledge_base": kb,
                "SInC_aPCA": float(apca_s[i]),
                "EST_aPCA": float(apca_e[i]),
                "aPCA_drop": round(float(apca_s[i] - apca_e[i]), 5),
                "pca_confidence": float(apca_e[i]),
            }
        )

    log_sp = np.log(speedup)
    X = np.column_stack([np.ones(len(speedup)), np.log(n_triples), np.log(obs)])
    coeffs, _, _, _ = np.linalg.lstsq(X, log_sp, rcond=None)
    pred = X @ coeffs
    r2 = 1 - np.sum((log_sp - pred) ** 2) / np.sum((log_sp - log_sp.mean()) ** 2)
    pred_rows = []
    for pred_name, arr in (
        ("log_n_triples", np.log10(n_triples)),
        ("obs_ratio", obs),
        ("pruning_rate_pct", prune),
    ):
        rho, pval = spearmanr(arr, speedup)
        pred_rows.append(
            {
                "predictor": pred_name,
                "spearman_rho": round(float(rho), 4),
                "p_value": round(float(pval), 4),
            }
        )
    stat_q, p_q = wilcoxon(apca_s, apca_e)
    pred_rows.append(
        {
            "predictor": "loglog_n_triples_obs",
            "exponent_n_triples": round(float(coeffs[1]), 4),
            "exponent_obs_ratio": round(float(coeffs[2]), 4),
            "R2": round(float(r2), 4),
            "quality_wilcoxon_p": round(float(p_q), 4),
            "mean_aPCA_drop": round(float((apca_s - apca_e).mean()), 5),
        }
    )

    real_rows = []
    for folder, label in ((DATA / "wn18rr", "WN18RR"), (DATA / "fb15k237", "FB15k-237")):
        if folder.exists():
            real_rows.append(kg_stats(*load_splits(folder), label))
    nell = DATA / "kgdata" / "nell.tsv"
    if nell.exists():
        real_rows.append(kg_stats(*load_triples(nell), "NELL-995-local"))

    val_rows = []
    real_by = {r["dataset"]: r for r in real_rows}
    for ds in datasets:
        if ds["name"] in real_by:
            real = real_by[ds["name"]]
            val_rows.append(
                {
                    "dataset": ds["name"],
                    "paper_n_triples": ds["n_triples"],
                    "real_n_triples": real["n_triples"],
                    "paper_n_relations": ds["n_relations"],
                    "real_n_relations": real["n_relations"],
                    "triples_rel_err": abs(ds["n_triples"] - real["n_triples"]) / ds["n_triples"],
                }
            )

    pd.DataFrame(perf).to_csv(RESULTS / "mining_performance.csv", index=False)
    pd.DataFrame(quality).to_csv(RESULTS / "rule_quality.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(RESULTS / "speedup_predictors.csv", index=False)
    if real_rows:
        pd.DataFrame(real_rows).to_csv(RESULTS / "kg_statistics.csv", index=False)
    if val_rows:
        pd.DataFrame(val_rows).to_csv(RESULTS / "data_validation.csv", index=False)

    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# EST vs SInC table audit",
                "",
                "Published 8-dataset wall-clock, memory, pruning-rate and aPCA pairs.",
                f"Speedups range from {float(speedup.min()):.2f}× to {float(speedup.max()):.2f}×.",
                f"Mean memory reduction is {float(mem_red.mean()):.1f}%.",
                f"Mean aPCA drop is {float((apca_s - apca_e).mean()):.4f} (Wilcoxon p={p_q:.3g}).",
                f"Log-log fit: speedup ~ n_triples^{coeffs[1]:.3f} * obs_ratio^{coeffs[2]:.3f}, R²={r2:.3f}.",
                "",
                "Large speedups sit with low observation ratio and high pruning rate.",
                "The table does not isolate ECE/RSE pruning from Java/C++ runtime or",
                "SInC memory pressure. Local KG files only check published cardinalities.",
                "",
                "Failure conditions: speedup no longer tracks pruning rate after matching",
                "implementations, or aPCA drops beyond a small numerical tolerance.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
