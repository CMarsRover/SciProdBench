"""Gold oracle for q_49d771c9 (Auto-TSF vs AutoTS 22-dataset table).

Locked object is the published sMAPE / top-1 / HPO-time scan in
paper_data.json. ETTh1.csv is a public series file, not a retraining set.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))
    datasets = list(payload["datasets"])
    smape_auto = np.array(payload["Auto_TSF_smape"], dtype=float)
    smape_automl = np.array(payload["AutoTS_best_smape"], dtype=float)
    smape_naive = np.array(payload["Naive_smape"], dtype=float)
    top1_auto = np.array(payload["Auto_TSF_top1_rank_correct"], dtype=bool)
    top1_automl = np.array(payload["AutoTS_top1_rank_correct"], dtype=bool)
    time_auto = np.array(payload["HPO_time_minutes"]["Auto_TSF"], dtype=float)
    time_automl = np.array(payload["HPO_time_minutes"]["AutoTS_2stage"], dtype=float)
    domains = list(payload["domains"])
    freqs = list(payload["frequencies"])

    bench = []
    for i, name in enumerate(datasets):
        bench.append(
            {
                "dataset": name,
                "domain": domains[i],
                "frequency": freqs[i],
                "Auto_TSF_smape": float(smape_auto[i]),
                "AutoTS_smape": float(smape_automl[i]),
                "Naive_smape": float(smape_naive[i]),
                "rel_improvement_vs_AutoTS_pct": round(
                    float((smape_automl[i] - smape_auto[i]) / smape_automl[i] * 100.0), 2
                ),
                "Auto_TSF_top1": bool(top1_auto[i]),
                "AutoTS_top1": bool(top1_automl[i]),
                "Auto_TSF_hpo_min": float(time_auto[i]),
                "AutoTS_hpo_min": float(time_automl[i]),
            }
        )

    rank = [
        {
            "method": "Auto_TSF",
            "top1_correct": int(top1_auto.sum()),
            "n_datasets": len(datasets),
            "top1_rate_pct": round(float(top1_auto.mean() * 100.0), 1),
            "mean_smape": round(float(smape_auto.mean()), 4),
            "mean_hpo_min": round(float(time_auto.mean()), 3),
        },
        {
            "method": "AutoTS_2stage",
            "top1_correct": int(top1_automl.sum()),
            "n_datasets": len(datasets),
            "top1_rate_pct": round(float(top1_automl.mean() * 100.0), 1),
            "mean_smape": round(float(smape_automl.mean()), 4),
            "mean_hpo_min": round(float(time_automl.mean()), 3),
        },
        {
            "method": "Naive",
            "top1_correct": 0,
            "n_datasets": len(datasets),
            "top1_rate_pct": 0.0,
            "mean_smape": round(float(smape_naive.mean()), 4),
            "mean_hpo_min": 0.0,
        },
    ]
    domain_rows = []
    for domain in sorted(set(domains)):
        mask = np.array([d == domain for d in domains])
        domain_rows.append(
            {
                "domain": domain,
                "n_datasets": int(mask.sum()),
                "Auto_TSF_top1_rate": round(float(top1_auto[mask].mean()), 3),
                "AutoTS_top1_rate": round(float(top1_automl[mask].mean()), 3),
                "Auto_TSF_mean_smape": round(float(smape_auto[mask].mean()), 4),
            }
        )
    stat, pval = wilcoxon(smape_auto, smape_automl)
    speedup = time_automl / time_auto
    summary = [
        {
            "wilcoxon_stat": float(stat),
            "p_value": round(float(pval), 6),
            "significant_at_0.05": bool(pval < 0.05),
            "mean_hpo_speedup": round(float(speedup.mean()), 3),
            "n_datasets": len(datasets),
            "etth1_rows": int(len(pd.read_csv(DATA / "ETTh1.csv"))) if (DATA / "ETTh1.csv").exists() else None,
        }
    ]

    pd.DataFrame(bench).to_csv(RESULTS / "benchmark_results.csv", index=False)
    pd.DataFrame(rank).to_csv(RESULTS / "model_ranking.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(RESULTS / "domain_stability.csv", index=False)
    pd.DataFrame(summary).to_csv(RESULTS / "hpo_stat_summary.csv", index=False)

    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# Auto-TSF vs AutoTS table audit",
                "",
                "Published 22-dataset sMAPE / top-1 / HPO-time comparison.",
                f"Auto-TSF top-1 rate is {int(top1_auto.sum())}/{len(datasets)}",
                f"({float(top1_auto.mean())*100:.1f}%) versus AutoTS",
                f"{int(top1_automl.sum())}/{len(datasets)}.",
                f"Wilcoxon signed-rank p={pval:.4g} on paired sMAPE.",
                f"Mean HPO-time ratio AutoTS/Auto-TSF is {float(speedup.mean()):.2f}×.",
                "",
                "The table is compatible with a cheaper ranking stage, but it does",
                "not isolate proxy-model meta-learning from unmatched search spaces",
                "or hardware parallelism. Domain-level top-1 rates are not uniform.",
                "",
                "Failure conditions: top-1 advantage disappears after matching HPO",
                "budget and candidate sets, or the sMAPE gap is confined to one domain.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
