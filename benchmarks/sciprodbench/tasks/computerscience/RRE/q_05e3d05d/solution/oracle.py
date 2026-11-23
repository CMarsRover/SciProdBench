"""Gold oracle for q_05e3d05d (TRACER coverage-cost tables).

Locked object is the published Banking77/CLINC150 coverage–agreement–cost
scan in /app/data/paper_data.json, not a few-shot accuracy restudy.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))

    n_classes_real = None
    train_path = DATA / "banking77_train.csv"
    if train_path.exists():
        train = pd.read_csv(train_path)
        col = "category" if "category" in train.columns else train.columns[-1]
        n_classes_real = int(train[col].nunique())

    curve_rows = []
    attr_rows = []
    mono_rows = []
    for dataset in payload.get("datasets") or ["Banking77", "CLINC150"]:
        block = payload[dataset]
        teacher = float(block["teacher_cost_per_query_ms"])
        surrogate = float(block["surrogate_cost_per_query_ms"])
        alphas = list(block["alpha_levels"])
        tracer_cov = np.array(block["TRACER_coverage"], dtype=float)
        router_cov = np.array(block["LLM_routing_coverage"], dtype=float)
        l2d_cov = np.array(block["L2D_coverage"], dtype=float)
        tracer_ta = np.array(block["TRACER_teacher_agreement"], dtype=float)

        for i, alpha in enumerate(alphas):
            cost_tracer = tracer_cov[i] * surrogate + (1.0 - tracer_cov[i]) * teacher
            cost_router = router_cov[i] * surrogate + (1.0 - router_cov[i]) * teacher
            cost_l2d = l2d_cov[i] * surrogate + (1.0 - l2d_cov[i]) * teacher
            curve_rows.append(
                {
                    "dataset": dataset,
                    "alpha": alpha,
                    "TRACER_coverage": float(tracer_cov[i]),
                    "TRACER_teacher_agreement": float(tracer_ta[i]),
                    "LLM_routing_coverage": float(router_cov[i]),
                    "L2D_coverage": float(l2d_cov[i]),
                    "cost_TRACER_ms": round(float(cost_tracer), 4),
                    "cost_router_ms": round(float(cost_router), 4),
                    "cost_L2D_ms": round(float(cost_l2d), 4),
                    "cost_full_teacher_ms": teacher,
                    "coverage_gap_vs_router": round(float(tracer_cov[i] - router_cov[i]), 4),
                }
            )

        if np.std(tracer_cov) < 1e-12:
            rho, pval = float("nan"), float("nan")
        else:
            rho, pval = spearmanr(alphas, tracer_cov)
        attr_rows.append(
            {
                "dataset": dataset,
                "avg_coverage_gap_vs_router": round(float(np.mean(tracer_cov - router_cov)), 4),
                "avg_coverage_gap_vs_l2d": round(float(np.mean(tracer_cov - l2d_cov)), 4),
                "coverage_at_alpha_1_TRACER": float(tracer_cov[-1]),
                "coverage_at_alpha_1_router": float(router_cov[-1]),
                "coverage_at_alpha_1_L2D": float(l2d_cov[-1]),
                "rho_tracer_coverage_alpha": round(float(rho), 4),
                "n_classes_reported": int(block.get("n_classes", 0)),
                "n_classes_train_file": n_classes_real if dataset == "Banking77" else None,
            }
        )
        mono_rows.append(
            {
                "dataset": dataset,
                "spearman_rho_alpha_vs_coverage": round(float(rho), 4),
                "p_value": round(float(pval), 4),
                "monotone_negative": bool(rho < -0.7),
            }
        )

    pd.DataFrame(curve_rows).to_csv(RESULTS / "coverage_cost_curve.csv", index=False)
    pd.DataFrame(attr_rows).to_csv(RESULTS / "attribution_decomposition.csv", index=False)
    pd.DataFrame(mono_rows).to_csv(RESULTS / "alpha_coverage_monotonicity.csv", index=False)

    b77 = next(r for r in attr_rows if r["dataset"] == "Banking77")
    clinc = next(r for r in attr_rows if r["dataset"] == "CLINC150")
    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# TRACER coverage–cost attribution",
                "",
                "Sandbox diagnostic on the published Banking77 / CLINC150",
                "coverage–agreement scan (same teacher cost and surrogate cost).",
                "",
                f"Banking77 mean coverage gap vs LLM routing: {b77['avg_coverage_gap_vs_router']}.",
                f"CLINC150 mean coverage gap vs LLM routing: {clinc['avg_coverage_gap_vs_router']}.",
                f"At α=1.0, TRACER coverage is {b77['coverage_at_alpha_1_TRACER']} (Banking77)",
                f"and {clinc['coverage_at_alpha_1_TRACER']} (CLINC150).",
                "",
                "The α-constrained coverage objective is visible in the monotone",
                "coverage–α relationship. Protocol differences remain: routing / L2D",
                "use labeled deferral sets; the table does not isolate a residual",
                "that would remain after matching those sets.",
                "",
                "Failure conditions: the coverage gap vanishes after matching labeled",
                "routing data and the same acceptor objective, or the α–coverage",
                "relationship is not monotone.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
