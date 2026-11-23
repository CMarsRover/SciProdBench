"""Gold oracle for q_23aa37fc (VGG16 val_acc class-imbalance diagnosis).

Contract is execu-cases run.py on train_labels.csv only. Writes only
/app/results (plural). Source-folder results/val_acc_diagnosis.csv is a
rounded (0.92 / 0.08 / 3.72) adaptation and is not a fixture.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data" / "train_labels.csv"
RESULTS = APP / "results"

VAL_ACC = 0.9572
N_VAL_PAPER = 820


def analyze_labels() -> pd.DataFrame:
    df = pd.read_csv(DATA)
    n_total = len(df)
    n_pos = int(df["target"].sum())
    n_neg = n_total - n_pos
    pos_rate = n_pos / n_total
    majority_baseline = n_neg / n_total
    rows = []

    rows.append(
        {
            "scenario": "majority_class_baseline",
            "train_acc_hyp": round(majority_baseline, 4),
            "val_acc": round(majority_baseline, 4),
            "train_val_gap": 0.0,
            "above_baseline": 0.0,
            "n_dataset": n_total,
            "n_positive": n_pos,
            "positive_rate": round(pos_rate, 4),
            "majority_baseline": round(majority_baseline, 4),
            "ci95_low": None,
            "ci95_high": None,
            "ci_method": None,
            "diagnosable_from_val_acc_alone": "no",
            "required_evidence": "n/a",
            "note": (
                f"trivial_classifier_reaches_{majority_baseline:.4f}; "
                f"VGG16_is_only_{VAL_ACC - majority_baseline:.4f}_above_baseline"
            ),
        }
    )

    scenarios = [
        ("mild_underfitting", VAL_ACC + 0.001, "train≈val; capacity too low"),
        ("good_generalization", 0.978, "small gap; augmentation working"),
        ("mild_overfitting", 0.992, "moderate gap; some memorisation"),
        ("severe_overfitting", 0.999, "large gap; training set memorised"),
    ]
    for name, train_acc, note in scenarios:
        rows.append(
            {
                "scenario": name,
                "train_acc_hyp": round(train_acc, 4),
                "val_acc": VAL_ACC,
                "train_val_gap": round(train_acc - VAL_ACC, 4),
                "above_baseline": round(VAL_ACC - majority_baseline, 4),
                "n_dataset": n_total,
                "n_positive": n_pos,
                "positive_rate": round(pos_rate, 4),
                "majority_baseline": round(majority_baseline, 4),
                "ci95_low": None,
                "ci95_high": None,
                "ci_method": None,
                "diagnosable_from_val_acc_alone": "no",
                "required_evidence": "epoch-by-epoch_train_and_val_loss_curves",
                "note": note,
            }
        )

    for n_val_hyp in [100, 250, 500, 820, 1000, 5000]:
        k = int(round(VAL_ACC * n_val_hyp))
        lo_w, hi_w = proportion_confint(k, n_val_hyp, alpha=0.05, method="wilson")
        lo_cp, hi_cp = proportion_confint(k, n_val_hyp, alpha=0.05, method="beta")
        width_w = hi_w - lo_w
        rows.append(
            {
                "scenario": f"CI95_n={n_val_hyp}",
                "train_acc_hyp": None,
                "val_acc": VAL_ACC,
                "train_val_gap": None,
                "above_baseline": round(VAL_ACC - majority_baseline, 4),
                "n_dataset": n_total,
                "n_positive": n_pos,
                "positive_rate": round(pos_rate, 4),
                "majority_baseline": round(majority_baseline, 4),
                "ci95_low": round(lo_w, 4),
                "ci95_high": round(hi_w, 4),
                "ci_method": "Wilson",
                "diagnosable_from_val_acc_alone": "no",
                "required_evidence": (
                    f"CI_width={width_w:.4f}; "
                    f"Clopper-Pearson=[{lo_cp:.4f},{hi_cp:.4f}]"
                ),
                "note": f"CI_overlaps_baseline={lo_w < majority_baseline}",
            }
        )

    k_obs = int(round(VAL_ACC * N_VAL_PAPER))
    z_stat, p_val = proportions_ztest(
        k_obs, N_VAL_PAPER, majority_baseline, alternative="larger"
    )
    rows.append(
        {
            "scenario": "ztest_val_acc_vs_baseline",
            "train_acc_hyp": None,
            "val_acc": VAL_ACC,
            "train_val_gap": None,
            "above_baseline": round(VAL_ACC - majority_baseline, 4),
            "n_dataset": n_total,
            "n_positive": n_pos,
            "positive_rate": round(pos_rate, 4),
            "majority_baseline": round(majority_baseline, 4),
            "ci95_low": None,
            "ci95_high": None,
            "ci_method": "proportions_ztest",
            "diagnosable_from_val_acc_alone": "partially",
            "required_evidence": f"z={z_stat:.4f}, p={p_val:.6f}",
            "note": (
                f"val_acc_significantly_above_baseline={p_val < 0.05}; "
                "but cannot distinguish underfitting from good_generalisation"
            ),
        }
    )
    return pd.DataFrame(rows)


def write_diagnosis(scenarios: pd.DataFrame) -> None:
    base = scenarios.loc[scenarios["scenario"] == "majority_class_baseline"].iloc[0]
    majority = float(base["majority_baseline"])
    pos = float(base["positive_rate"])
    margin_pp = round((VAL_ACC - majority) * 100, 2)
    diagnosis = pd.DataFrame(
        [
            {
                "majority_baseline": majority,
                "positive_rate": pos,
                "val_acc_reported": VAL_ACC,
                "margin_over_baseline_pct": margin_pp,
                "diagnosable_from_val_acc_alone": "no",
                "n_dataset": int(base["n_dataset"]),
                "n_positive": int(base["n_positive"]),
            }
        ]
    )
    diagnosis.to_csv(RESULTS / "val_acc_diagnosis.csv", index=False)


def write_report(scenarios: pd.DataFrame) -> None:
    base = scenarios.loc[scenarios["scenario"] == "majority_class_baseline"].iloc[0]
    zrow = scenarios.loc[scenarios["scenario"] == "ztest_val_acc_vs_baseline"].iloc[0]
    n100 = scenarios.loc[scenarios["scenario"] == "CI95_n=100"].iloc[0]
    n820 = scenarios.loc[scenarios["scenario"] == "CI95_n=820"].iloc[0]
    majority = float(base["majority_baseline"])
    pos = float(base["positive_rate"])
    n_dataset = int(base["n_dataset"])
    n_pos = int(base["n_positive"])
    margin = VAL_ACC - majority
    report = [
        "# VGG16 val_acc claim audit",
        "",
        "Sandbox diagnostic (class-imbalance arithmetic on the provided label table;",
        "not a VGG16 training rerun, and not a replay of an MLS-Bench estimator).",
        "",
        f"From /app/data/train_labels.csv: n_dataset={n_dataset}, n_positive={n_pos},",
        f"positive_rate={pos:.4f}, majority_baseline={majority:.4f}.",
        f"The reported val_acc={VAL_ACC:.4f} is only {margin:.4f} above a trivial",
        "all-negative classifier. That margin is a few percentage points, not evidence",
        "that overfitting disappeared.",
        "",
        "diagnosable_from_val_acc_alone = no. Four training regimes can share the same",
        "validation accuracy and still differ in train/val dynamics: mild underfitting",
        "(train≈val, both plateau), good generalization (small gap), mild overfitting,",
        "and severe overfitting (train acc near 1). Without epoch-by-epoch train and",
        "val loss (and the matching accuracies), these regimes are observationally",
        "equivalent at a single val_acc endpoint.",
        "",
        f"Binomial uncertainty depends on the assumed validation n. At n=100 the Wilson",
        f"interval is [{n100['ci95_low']:.4f}, {n100['ci95_high']:.4f}] and overlaps the",
        f"majority baseline; at n={N_VAL_PAPER} (the paper's 820-star context) it is",
        f"[{n820['ci95_low']:.4f}, {n820['ci95_high']:.4f}]. A one-sided z-test versus",
        f"the baseline at n={N_VAL_PAPER} gives {zrow['required_evidence']}. Significance",
        "above the majority class is only a partial check: it still cannot separate",
        "underfitting from generalization.",
        "",
        "Accuracy is the wrong headline metric under this imbalance. A majority",
        "classifier already looks strong. F1, balanced accuracy, ROC-AUC or PR-AUC",
        "would show whether the minority (technosignature) class is actually recovered.",
        "",
        "Batch size 32→64 and augmentation are confounded if they moved together.",
        "An ablation that freezes one factor is required before attributing the",
        "'overfitting disappeared' claim to either change.",
        "",
        "Attribution rule used here:",
        "- If only val_acc is given, do not accept 'overfitting disappeared'.",
        "- If train and val losses fall together with a small gap, and the model beats",
        "  the majority baseline on a minority-aware metric, good generalization is",
        "  supported.",
        "- If train loss keeps falling while val loss rises or plateaus, prefer",
        "  overfitting even when val_acc looks high.",
        "- If train loss itself stays high and tracks val, prefer underfitting.",
        "- If a CI lower bound is not above the majority baseline, the 'better than",
        "  trivial' reading fails at that assumed n.",
        "",
        "The 820-star technosignature search is real context; the exact VGG16 /",
        "batch-64 / 95.72% experiment is treated as a task premise, not as a verified",
        "source measurement. Do not invent paper train/val curves.",
        "",
    ]
    (APP / "report.md").write_text("\n".join(report), encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    if not DATA.exists():
        raise SystemExit(f"missing labels: {DATA}")
    scenarios = analyze_labels()
    scenarios.to_csv(RESULTS / "val_acc_scenarios.csv", index=False)
    scenarios.to_csv(RESULTS / "results.csv", index=False)
    write_diagnosis(scenarios)
    write_report(scenarios)
    print(f"wrote VGG16 val_acc gold -> {RESULTS}")


if __name__ == "__main__":
    main()
