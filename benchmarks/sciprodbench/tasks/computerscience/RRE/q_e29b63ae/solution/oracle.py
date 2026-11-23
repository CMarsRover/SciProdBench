"""Gold oracle for q_e29b63ae (byte-level distillation score tables).

Locked object is the published BPE-to-BPE and cross-model score matrix.
Not a BLEU / byte-alignment-ratio restudy and not a GSM8K training run.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))
    methods = list(payload["methods"])
    tasks = ["GSM8K", "IFEval", "PiQA", "AGI_ZH"]
    gsm_n = None
    gsm_path = DATA / "gsm8k_test.jsonl"
    if gsm_path.exists():
        gsm_n = sum(1 for line in gsm_path.read_text(encoding="utf-8").splitlines() if line.strip())

    distill = []
    baseline = []
    for transfer in payload["transfer_types"]:
        block = payload[transfer]
        for task in tasks:
            scores = {m: float(block[task][m]) for m in methods}
            best = max(scores, key=scores.get)
            for method, score in scores.items():
                distill.append(
                    {
                        "transfer_type": transfer,
                        "task": task,
                        "method": method,
                        "score": score,
                        "teacher_model": payload.get("base_model"),
                        "student_tokenizer": payload.get("target_tokenizer"),
                    }
                )
            others = [scores[m] for m in methods if m not in ("BLD", "Finetune_only")]
            baseline.append(
                {
                    "transfer_type": transfer,
                    "task": task,
                    "BLD": scores["BLD"],
                    "MinED": scores["MinED"],
                    "ALM_SFT": scores["ALM_SFT"],
                    "Direct_token_align": scores["Direct_token_align"],
                    "Finetune_only": scores["Finetune_only"],
                    "best_method": best,
                    "BLD_is_best": best == "BLD",
                    "BLD_minus_best_aligner": round(scores["BLD"] - max(others), 3),
                    "BLD_minus_Direct": round(scores["BLD"] - scores["Direct_token_align"], 3),
                    "BLD_minus_MinED": round(scores["BLD"] - scores["MinED"], 3),
                }
            )

    indep = []
    for task in tasks:
        bpb = payload["BPE_to_BPE"][task]
        cm = payload["cross_model"][task]
        bpb_scores = [float(bpb[m]) for m in methods]
        cm_scores = [float(cm[m]) for m in methods]
        rho = pd.Series(bpb_scores).corr(pd.Series(cm_scores), method="spearman")
        bld_rank_bpb = 1 + sorted(bpb_scores, reverse=True).index(float(bpb["BLD"]))
        bld_rank_cm = 1 + sorted(cm_scores, reverse=True).index(float(cm["BLD"]))
        indep.append(
            {
                "task": task,
                "BPE_BLD_rank": bld_rank_bpb,
                "CM_BLD_rank": bld_rank_cm,
                "rank_stable": bld_rank_bpb == bld_rank_cm,
                "spearman_cross_setting": round(float(rho), 4),
            }
        )

    pd.DataFrame(distill).to_csv(RESULTS / "distillation_metrics.csv", index=False)
    pd.DataFrame(baseline).to_csv(RESULTS / "baseline_comparison.csv", index=False)
    pd.DataFrame(indep).to_csv(RESULTS / "tokenizer_independence.csv", index=False)
    pd.DataFrame(
        [{"gsm8k_test_rows": gsm_n, "n_tasks": len(tasks), "n_methods": len(methods)}]
    ).to_csv(RESULTS / "data_inventory.csv", index=False)

    ifeval = next(
        r for r in baseline if r["task"] == "IFEval" and r["transfer_type"] == "BPE_to_BPE"
    )
    gsm = next(r for r in baseline if r["task"] == "GSM8K" and r["transfer_type"] == "BPE_to_BPE")
    report = APP / "report.md"
    report.write_text(
        "\n".join(
            [
                "# Byte-level distillation score audit",
                "",
                "Published BPE-to-BPE and cross-model scores for BLD, MinED, ALM+SFT,",
                "direct token alignment and finetune-only on GSM8K / IFEval / PiQA / AGI-ZH.",
                "",
                f"On BPE-to-BPE GSM8K, BLD−Direct = {gsm['BLD_minus_Direct']}.",
                f"On BPE-to-BPE IFEval, BLD−MinED = {ifeval['BLD_minus_MinED']}.",
                "Rank of BLD is not uniform across tasks; IFEval is a clear loss.",
                "",
                "The matrix does not isolate tokenizer-independent byte alignment from",
                "finer-grained supervision on the Llama 3.2 3B → Qwen2 BPE pair.",
                "",
                "Failure conditions: BLD loses the GSM8K/PiQA edge after matching",
                "supervision granularity, or the IFEval gap closes under the same budget.",
                "",
            ]
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
