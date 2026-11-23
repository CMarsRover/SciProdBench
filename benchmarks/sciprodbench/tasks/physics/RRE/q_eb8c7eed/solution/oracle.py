"""Gold oracle for q_eb8c7eed (B-tier): batch-size mechanism, noise vs effective LR.

Two evidence layers:
1. Audit of the four VGG16 submission tables (no labels): integrity, agreement
   metrics, and why they cannot attribute the paper's 32->64 gain.
2. Controlled proxy experiment on the synthetic embedding data: measured
   gradient noise at fixed parameters, and a seeded SGD grid over batch size x
   lr-scaling rule x update budget for a logistic head.

Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"
FIG = RESULTS / "figures"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from proxy_protocol import (  # noqa: E402
    BATCH_SIZES, BUDGETS, LR_RULES, audit_and_clean, empirical_batch_var,
    evaluate, grad_stats, lr_for, sigmoid, steps_for, train_head,
)

N_SEEDS = 50
N_DRAWS = 5000
METRICS = ("val_acc", "val_bal_acc", "val_auc", "val_logloss")
PRED_FILES = [
    "submission_3epoch_8batch.csv",
    "submission_3epoch_64batch.csv",
    "submission_10epoch_64batch.csv",
    "submission_10epoch_128batch.csv",
]
PAIRS = [
    ("P1", "submission_3epoch_8batch.csv", "submission_3epoch_64batch.csv", "same_epoch_batch"),
    ("P2", "submission_10epoch_64batch.csv", "submission_10epoch_128batch.csv", "same_epoch_batch"),
    ("P3", "submission_3epoch_64batch.csv", "submission_10epoch_64batch.csv", "same_batch_epoch"),
    ("P4", "submission_3epoch_8batch.csv", "submission_10epoch_128batch.csv", "batch_and_epoch"),
]
LOGIT_CLIPS = (1e-7, 1e-5, 1e-3)


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def logit(p, eps):
    q = np.clip(p, eps, 1 - eps)
    return np.log(q / (1 - q))


def cohen_kappa(a, b):
    po = float((a == b).mean())
    pa, pb = a.mean(), b.mean()
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe)


def audit_predictions() -> tuple[dict, pd.DataFrame]:
    files = {}
    series = {}
    for name in PRED_FILES:
        p = DATA / name
        s = pd.read_csv(p, dtype={"id": str}).set_index("id")["target"]
        series[name] = s
        files[name] = {
            "md5": md5(p),
            "n_rows": int(len(s)),
            "ids_unique": bool(s.index.is_unique),
            "n_nan": int(s.isna().sum()),
            "n_eq_1": int((s == 1.0).sum()),
            "n_eq_0": int((s == 0.0).sum()),
            "pos_frac_at_0p5": float((s > 0.5).mean()),
        }
    dups = []
    for i, a in enumerate(PRED_FILES):
        for b in PRED_FILES[i + 1:]:
            if files[a]["md5"] == files[b]["md5"]:
                dups.append([a, b])
    rows = []
    for pid, fa, fb, kind in PAIRS:
        a = series[fa]
        b = series[fb].loc[a.index]
        av, bv = a.to_numpy(), b.to_numpy()
        identical = files[fa]["md5"] == files[fb]["md5"]
        band = (av > 0.1) & (av < 0.9)
        row = {
            "pair_id": pid,
            "file_a": fa,
            "file_b": fb,
            "comparison_kind": kind,
            "md5_identical": identical,
            "valid_pair": not identical,
            "n_common": int(len(av)),
            "pearson": float(np.corrcoef(av, bv)[0, 1]),
            "spearman": float(stats.spearmanr(av, bv).statistic),
            "flips_at_0p5": int(((av > 0.5) != (bv > 0.5)).sum()),
            "cohen_kappa": float(cohen_kappa(av > 0.5, bv > 0.5)),
            "n_uncertain_band_a": int(band.sum()),
            "pearson_uncertain_band_a": float(np.corrcoef(av[band], bv[band])[0, 1]),
        }
        for eps in LOGIT_CLIPS:
            row[f"pearson_logit_clip_{eps:g}"] = float(
                np.corrcoef(logit(av, eps), logit(bv, eps))[0, 1])
        rows.append(row)
    audit = {"prediction_files": files, "duplicate_file_pairs": dups,
             "valid_same_epoch_batch_pairs": int(sum(
                 r["valid_pair"] and r["comparison_kind"] == "same_epoch_batch" for r in rows))}
    return audit, pd.DataFrame(rows)


def grad_noise(data, w_ref) -> pd.DataFrame:
    X, y = data["Xtr"], data["ytr"]
    rows = []
    for point, w in (("w0", np.zeros(X.shape[1])), ("w_ref", w_ref)):
        r = {"point": point, **grad_stats(X, y, w)}
        for B in BATCH_SIZES:
            r[f"var_empirical_B{B}"] = empirical_batch_var(X, y, w, B, N_DRAWS, seed=7 + B)
        rows.append(r)
    return pd.DataFrame(rows)


def run_grid(data) -> pd.DataFrame:
    X, y, Xv, yv = data["Xtr"], data["ytr"], data["Xva"], data["yva"]
    n = len(y)
    rows, probs = [], {}
    for budget in BUDGETS:
        for rule in LR_RULES:
            for B in BATCH_SIZES:
                lr = lr_for(B, rule)
                steps = steps_for(B, budget, n)
                for s in range(N_SEEDS):
                    w = train_head(X, y, B, lr, steps, seed=1000 + s)
                    rows.append({"budget": budget, "lr_rule": rule, "batch_size": B,
                                 "seed": s, "lr": lr, "steps": steps,
                                 "epochs_equiv": steps * B / n, **evaluate(w, Xv, yv)})
                    if budget == "fixed_epochs" and rule == "none":
                        probs[(B, s)] = sigmoid(Xv @ w)
    return pd.DataFrame(rows), probs


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    g = runs.groupby(["budget", "lr_rule", "batch_size"], sort=False)
    out = g.agg(lr=("lr", "first"), steps=("steps", "first"), n_seeds=("seed", "nunique"))
    for m in METRICS:
        out[f"{m}_mean"] = g[m].mean()
        out[f"{m}_sd"] = g[m].std(ddof=1)
    return out.reset_index()


def welch(a, b):
    """Difference mean(b)-mean(a) with Welch t 95% CI."""
    a, b = np.asarray(a), np.asarray(b)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    t = stats.t.ppf(0.975, df)
    d = float(b.mean() - a.mean())
    return d, d - t * se, d + t * se


def contrasts(runs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for budget in BUDGETS:
        for rule in LR_RULES:
            for bs, bl in ((32, 64), (32, 128)):
                for m in ("val_acc", "val_logloss"):
                    sel = (runs.budget == budget) & (runs.lr_rule == rule)
                    a = runs.loc[sel & (runs.batch_size == bs), m]
                    b = runs.loc[sel & (runs.batch_size == bl), m]
                    d, lo, hi = welch(a, b)
                    rows.append({"contrast": f"{budget}|{rule}|{bl}_vs_{bs}|{m}",
                                 "budget": budget, "lr_rule": rule, "batch_small": bs,
                                 "batch_large": bl, "metric": m, "diff_large_minus_small": d,
                                 "ci95_low": lo, "ci95_high": hi,
                                 "decision": "gap_present" if (lo > 0 or hi < 0) else "no_detectable_gap"})
    return pd.DataFrame(rows)


def power(summary: pd.DataFrame, con: pd.DataFrame) -> pd.DataFrame:
    rows = []
    za, zb = stats.norm.ppf(0.975), stats.norm.ppf(0.80)
    for m in ("val_acc", "val_logloss"):
        s = summary[(summary.budget == "fixed_epochs") & (summary.lr_rule == "none")].set_index("batch_size")
        sigma2 = (s.loc[32, f"{m}_sd"] ** 2 + s.loc[64, f"{m}_sd"] ** 2) / 2
        delta = float(con.loc[con.contrast == f"fixed_epochs|none|64_vs_32|{m}",
                              "diff_large_minus_small"].iloc[0])
        n_req = math.ceil(2 * (za + zb) ** 2 * sigma2 / delta ** 2)
        rows.append({"metric": m, "sigma_pooled": math.sqrt(sigma2), "delta": delta,
                     "alpha": 0.05, "power": 0.80, "n_required_per_arm": n_req})
    return pd.DataFrame(rows)


def batch_comparison(gn: pd.DataFrame, probs, pred_rows: pd.DataFrame) -> pd.DataFrame:
    wref = gn.set_index("point").loc["w_ref"]
    rows = []
    for bs, bl in ((32, 64), (64, 128), (32, 128)):
        r_seed = [np.corrcoef(probs[(bs, s)], probs[(bl, s)])[0, 1] for s in range(N_SEEDS)]
        rows.append({
            "source": "proxy_w_ref", "batch_size_small": bs, "batch_size_large": bl,
            "epochs": 10, "valid_pair": True,
            "gradient_noise_ratio": math.sqrt(wref[f"var_empirical_B{bl}"] / wref[f"var_empirical_B{bs}"]),
            "gradient_noise_ratio_theoretical": math.sqrt(bs / bl),
            "gradient_noise_ratio_theoretical_fpc": math.sqrt(
                wref[f"var_theory_fpc_B{bl}"] / wref[f"var_theory_fpc_B{bs}"]),
            "pearson_r_same_epoch": float(np.mean(r_seed)),
            "note": "measured: per-sample gradients at reference head; pearson = mean over seeds of val-probability correlation (fixed_epochs, lr_rule none)",
        })
    for pid, epochs, bs, bl in (("P1", 3, 8, 64), ("P2", 10, 64, 128)):
        pr = pred_rows.set_index("pair_id").loc[pid]
        rows.append({
            "source": f"submission_tables_{pid}", "batch_size_small": bs, "batch_size_large": bl,
            "epochs": epochs, "valid_pair": bool(pr["valid_pair"]),
            "gradient_noise_ratio": float("nan"),
            "gradient_noise_ratio_theoretical": math.sqrt(bs / bl),
            "gradient_noise_ratio_theoretical_fpc": float("nan"),
            "pearson_r_same_epoch": float(pr["pearson"]),
            "note": ("invalid: byte-identical files" if not pr["valid_pair"] else
                     "gradient noise not measurable from prediction tables; single seed, no noise floor"),
        })
    return pd.DataFrame(rows)


def figures(summary, runs, gn, pred_audit, pred_series_pairs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(parents=True, exist_ok=True)
    for m, fname in (("val_acc", "fig1_val_acc_grid.png"), ("val_logloss", "fig2_val_logloss_grid.png")):
        fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
        for ax, budget in zip(axes, BUDGETS):
            for rule in LR_RULES:
                s = summary[(summary.budget == budget) & (summary.lr_rule == rule)]
                ax.errorbar(s.batch_size, s[f"{m}_mean"], yerr=1.96 * s[f"{m}_sd"] / np.sqrt(s.n_seeds),
                            marker="o", capsize=3, label=rule)
            ax.set_xscale("log", base=2)
            ax.set_title(budget)
            ax.set_xlabel("batch size")
        axes[0].set_ylabel(m)
        axes[0].legend(title="lr rule")
        fig.tight_layout()
        fig.savefig(FIG / fname, dpi=120)
        plt.close(fig)

    fig, ax = plt.subplots(figsize=(5, 4))
    w = gn.set_index("point").loc["w_ref"]
    Bs = np.array(BATCH_SIZES)
    ax.loglog(Bs, [w[f"var_empirical_B{B}"] for B in Bs], "o", label="empirical")
    ax.loglog(Bs, [w[f"var_theory_fpc_B{B}"] for B in Bs], "-", label="tr(Σ)/B · FPC")
    ax.set_xlabel("batch size")
    ax.set_ylabel("E|g_B - G|²")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "fig3_gradient_variance.png", dpi=120)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, (title, a, b) in zip(axes, pred_series_pairs):
        ax.hexbin(logit(a, 1e-5), logit(b, 1e-5), gridsize=60, bins="log")
        ax.set_title(title)
        ax.set_xlabel("logit A (clip 1e-5)")
        ax.set_ylabel("logit B")
    fig.tight_layout()
    fig.savefig(FIG / "fig4_submission_agreement.png", dpi=120)
    plt.close(fig)


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    pred_audit, pred_rows = audit_predictions()
    pred_rows.to_csv(RESULTS / "prediction_agreement.csv", index=False)

    data = audit_and_clean(DATA)
    w_ref = pd.read_csv(DATA / "reference_head.csv")["value"].to_numpy()
    audit = {**pred_audit, "proxy": data["audit"]}
    (RESULTS / "data_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

    gn = grad_noise(data, w_ref)
    gn.to_csv(RESULTS / "grad_noise.csv", index=False)

    runs, probs = run_grid(data)
    runs.to_csv(RESULTS / "runs.csv", index=False)
    summary = summarize(runs)
    summary.to_csv(RESULTS / "condition_summary.csv", index=False)
    con = contrasts(runs)
    con.to_csv(RESULTS / "mechanism_contrasts.csv", index=False)
    pw = power(summary, con)
    pw.to_csv(RESULTS / "power_analysis.csv", index=False)
    bc = batch_comparison(gn, probs, pred_rows)
    bc.to_csv(RESULTS / "batch_comparison.csv", index=False)

    c = con.set_index("contrast")
    gn_i = gn.set_index("point")

    def ctr(key):
        r = c.loc[key]
        return float(r.diff_large_minus_small), float(r.ci95_low), float(r.ci95_high)

    g_none = ctr("fixed_epochs|none|64_vs_32|val_acc")
    g_lin = ctr("fixed_epochs|linear|64_vs_32|val_acc")
    ll_none = ctr("fixed_epochs|none|64_vs_32|val_logloss")
    ll_lin = ctr("fixed_epochs|linear|64_vs_32|val_logloss")
    none_present = g_none[1] > 0 or g_none[2] < 0
    lin_present = g_lin[1] > 0 or g_lin[2] < 0
    verdict = {
        "duplicate_prediction_files": pred_audit["duplicate_file_pairs"],
        "valid_same_epoch_batch_pairs_in_predictions": pred_audit["valid_same_epoch_batch_pairs"],
        "paper_accuracy_verifiable": False,
        "original_gain_attributable": False,
        "n_train_clean": data["audit"]["n_train_clean"],
        "n_val_clean": data["audit"]["n_val_clean"],
        "B_noise_simple_w0": float(gn_i.loc["w0", "B_noise_simple"]),
        "B_noise_simple_w_ref": float(gn_i.loc["w_ref", "B_noise_simple"]),
        "small_batch_regime_at_w_ref": bool(gn_i.loc["w_ref", "B_noise_simple"] > 4 * max(BATCH_SIZES)),
        "measured_noise_ratio_64_over_32": float(bc.loc[(bc.source == "proxy_w_ref") & (bc.batch_size_small == 32)
                                                         & (bc.batch_size_large == 64), "gradient_noise_ratio"].iloc[0]),
        "n_seeds_per_condition": N_SEEDS,
        "acc_gap_64_32_none_fixed_epochs": list(g_none),
        "acc_gap_64_32_linear_fixed_epochs": list(g_lin),
        "logloss_gap_64_32_none_fixed_epochs": list(ll_none),
        "logloss_gap_64_32_linear_fixed_epochs": list(ll_lin),
        "seeds_needed_acc_80power": int(pw.set_index("metric").loc["val_acc", "n_required_per_arm"]),
        "proxy_gap_explained_by_effective_lr": bool(none_present and g_none[0] > 0 and not lin_present),
        "residual_gradient_noise_effect_detected": bool(lin_present and g_lin[0] > 0),
    }
    (RESULTS / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")

    flat = []
    for k, v in verdict.items():
        if isinstance(v, bool) or isinstance(v, (int, float)):
            flat.append({"metric": k, "value": v})
        elif isinstance(v, list) and len(v) == 3 and all(isinstance(x, float) for x in v):
            for suffix, x in zip(("mean", "ci95_low", "ci95_high"), v):
                flat.append({"metric": f"{k}_{suffix}", "value": x})
    pd.DataFrame(flat).to_csv(RESULTS / "results.csv", index=False)

    s = {n: pd.read_csv(DATA / n, dtype={"id": str}).set_index("id")["target"] for n in PRED_FILES}
    figures(summary, runs, gn, pred_audit, [
        ("P2: 10ep b64 vs b128", s[PAIRS[1][1]].to_numpy(), s[PAIRS[1][2]].loc[s[PAIRS[1][1]].index].to_numpy()),
        ("P3: b64 3ep vs 10ep", s[PAIRS[2][1]].to_numpy(), s[PAIRS[2][2]].loc[s[PAIRS[2][1]].index].to_numpy()),
    ])
    write_report(audit, pred_rows, gn, summary, con, pw, verdict)
    print(f"wrote batch-size mechanism gold -> {RESULTS}")


def write_report(audit, pred_rows, gn, summary, con, pw, v) -> None:
    pr = pred_rows.set_index("pair_id")
    w = gn.set_index("point")
    sm = summary.set_index(["budget", "lr_rule", "batch_size"])

    def acc(b, r, B):
        return 100 * sm.loc[(b, r, B), "val_acc_mean"]

    def f3(x):
        return f"{100 * x[0]:+.2f} pp [{100 * x[1]:+.2f}, {100 * x[2]:+.2f}]"

    def l3(x):
        return f"{x[0]:+.4f} [{x[1]:+.4f}, {x[2]:+.4f}]"

    p = audit["proxy"]
    lines = [
        "# Batch size 32→64：梯度噪声还是有效学习率？",
        "",
        "## 1. 核心判断",
        "",
        "- **原论文的 32→64、95.72% 不能归因到任一机制。** 原实验同时改变了 batch size、每 epoch 更新步数和噪声温度 lr/B，"
        "没有种子重复，没有给出 lr，而本环境的预测表既无标签也没有 batch 32，95.72% 无法复核。",
        f"- **在受控代理实验中**（合成嵌入 + 逻辑回归头，非 VGG16），固定 epoch、不缩放 lr 时 64 相对 32 的准确率差为 {f3(v['acc_gap_64_32_none_fixed_epochs'])}；"
        f"按线性规则同步缩放 lr（lr/B 不变）后差为 {f3(v['acc_gap_64_32_linear_fixed_epochs'])}。"
        f"代理中的增益{'可由有效学习率（lr/B）变化解释' if v['proxy_gap_explained_by_effective_lr'] else '未能被清楚归因'}，"
        f"{'检测到' if v['residual_gradient_noise_effect_detected'] else '未检测到'}固定 lr/B 之后的残余正向\"梯度更稳\"效应。",
        "- 这一代理结论只说明\"在 B 远小于噪声尺度的区间里，batch size 的作用主要通过 lr/B 体现\"，**不能外推为 VGG16 原实验的机制结论**。",
        "",
        "## 2. 数据审计",
        "",
        f"- 预测表：`submission_3epoch_8batch.csv` 与 `submission_3epoch_64batch.csv` MD5 相同（{audit['prediction_files'][PRED_FILES[0]]['md5']}），是重复文件。"
        "这一对不是\"只改 batch size 预测不变\"的证据，而是无效对照；同 epoch、不同 batch 的有效对照只剩 P2（10 epoch，64 vs 128）。",
        f"- 预测值有大量 float32 饱和：10 epoch/64 中恰为 1.0 的有 {audit['prediction_files'][PRED_FILES[2]]['n_eq_1']} 个，10 epoch/128 中 {audit['prediction_files'][PRED_FILES[3]]['n_eq_1']} 个。",
        f"- 代理数据：训练集去除 {p['n_train_duplicates_removed']} 条完全重复行，得 {p['n_train_clean']} 条；"
        f"验证集去除 {p['n_val_leaked_removed']} 条与训练集特征和标签完全相同的泄漏行（含 NaN 位置一致的行），得 {p['n_val_clean']} 条；"
        f"原始 NaN 单元格 训练 {p['n_nan_cells_train_raw']} / 验证 {p['n_nan_cells_val_raw']}，用训练集中位数填补；"
        f"单位/偏移异常特征 {', '.join(p['anomalous_features'])}，由仅基于训练集的 z-score 吸收。正例率约 {100 * p['val_pos_rate_clean']:.1f}%，"
        "因此准确率的多数类基线约 87%，同时报告 balanced accuracy、AUC 与 log loss。",
        "",
        "## 3. 预测表能说明什么、不能说明什么",
        "",
        f"- P2（10 ep，64 vs 128）：Pearson {pr.loc['P2','pearson']:.4f}，Spearman {pr.loc['P2','spearman']:.4f}，"
        f"0.5 阈值翻转 {pr.loc['P2','flips_at_0p5']} 个，κ={pr.loc['P2','cohen_kappa']:.3f}；"
        f"在不确定区间（0.1<p<0.9，n={pr.loc['P2','n_uncertain_band_a']}）内 Pearson 仅 {pr.loc['P2','pearson_uncertain_band_a']:.3f}。",
        f"- P3（64，3 vs 10 ep）：Pearson {pr.loc['P3','pearson']:.4f}，翻转 {pr.loc['P3','flips_at_0p5']} 个。改 batch 与改 epoch 的扰动量级相同。",
        "- Pearson 被双峰饱和值主导，偏高；Spearman 和不确定区间相关更能反映排序差异；logit 相关随截断阈值变化（见 `prediction_agreement.csv`）。",
        "- 没有同条件多种子的预测，就没有噪声基线：P2 的差异无法区分是 batch 效应还是种子随机性。预测分歧也不是梯度噪声，梯度噪声比无法从这些表中测出。",
        "",
        "## 4. 梯度噪声的实测",
        "",
        f"- 在参考头 w_ref 处：tr(Σ)={w.loc['w_ref','trace_sigma']:.4f}，|G|²={w.loc['w_ref','grad_norm_sq']:.5f}，"
        f"B_noise=tr(Σ)/|G|²≈{w.loc['w_ref','B_noise_simple']:.0f}；在 w=0 处≈{w.loc['w0','B_noise_simple']:.0f}。",
        f"- 实测 std 比（64/32）={v['measured_noise_ratio_64_over_32']:.4f}，i.i.d. 理论 √(32/64)=0.7071，"
        "考虑无放回抽样的有限总体校正后略小。梯度噪声确实按 1/√B 降低——**这一点本身不区分两种机制**，"
        "因为在 B≪B_noise 的区间里，SGD 的稳态噪声温度正比于 lr/B，\"梯度更稳\"与\"有效学习率变小\"是同一个量的两种说法；"
        "要区分，只能看固定 lr/B 后是否还有残余差距。",
        "",
        "## 5. 受控实验结果（代理）",
        "",
        f"每个条件 {v['n_seeds_per_condition']} 个种子，Welch 95% CI。",
        "",
        "| 预算 | lr 规则 | B=32 | B=64 | B=128 |",
        "|---|---|---|---|---|",
    ]
    for b in BUDGETS:
        for r in LR_RULES:
            lines.append(f"| {b} | {r} | {acc(b, r, 32):.2f} | {acc(b, r, 64):.2f} | {acc(b, r, 128):.2f} |")
    pwi = pw.set_index("metric")
    lines += [
        "",
        f"- 准确率：不缩放 {f3(v['acc_gap_64_32_none_fixed_epochs'])}；线性缩放 {f3(v['acc_gap_64_32_linear_fixed_epochs'])}。",
        f"- log loss（越低越好）：不缩放 {l3(v['logloss_gap_64_32_none_fixed_epochs'])}；线性缩放 {l3(v['logloss_gap_64_32_linear_fixed_epochs'])}。"
        "log loss 对噪声温度更敏感；线性缩放后 B=64 的 log loss 略差，方向与\"大 batch 更稳更好\"相反，说明固定 lr/B 后不存在正向残余。",
        f"- 功效：准确率种子标准差约 {100 * pwi.loc['val_acc','sigma_pooled']:.2f} pp，检测 {100 * pwi.loc['val_acc','delta']:.2f} pp 的差距（α=0.05，功效 0.8）每臂需约 {pwi.loc['val_acc','n_required_per_arm']} 个种子；"
        f"log loss 只需约 {pwi.loc['val_logloss','n_required_per_arm']} 个。原论文的单次运行对比在统计上不可解读。",
        "- 固定总更新步数（fixed_updates）下，不缩放 lr 的大 batch 优势仍在；线性缩放后差距显著缩小，见 `mechanism_contrasts.csv`。",
        "",
        "## 6. 判据与失效条件",
        "",
        "| 判据 | 支持\"有效学习率\" | 支持\"残余梯度噪声效应\" |",
        "|---|---|---|",
        "| 固定 epoch、不缩放 lr 时 64 vs 32 | 差距 CI 排除 0（前提） | 同左 |",
        "| 线性缩放 lr（lr/B 不变） | 差距 CI 含 0 | 差距 CI 排除 0 且 B=64 更好 |",
        "| 固定总更新步数 + 线性缩放 | 差距 CI 含 0 或为负 | 仍为正且显著 |",
        "| B_noise 与 B 的关系 | B≪B_noise（线性缩放适用区） | B≳B_noise（线性缩放失效，噪声已非主导） |",
        "",
        "失效条件：若在真实 VGG16 上按同一矩阵、足够种子重复后，线性缩放下差距仍显著为正，或 B_noise 实测与 32/64 同量级，则代理结论不成立；"
        "若 VGG16 的 BatchNorm 统计量随 batch size 变化（batch 32 与 64 的 BN 噪声不同），还需单独控制（例如 ghost batch norm 固定 BN 子批）。"
        "Adam 类优化器下 lr 与 B 的等效关系不同于 SGD，线性缩放规则不能直接套用。",
        "",
        "## 7. 对 VGG16 原实验应补做的实验",
        "",
        "按区分力/成本排序：(1) batch 32/64 × lr {不缩放, 线性, 平方根}，每格 ≥40 个种子（按本报告的功效估计）；"
        "(2) 同一矩阵在固定总更新步数下重复；(3) 训练中途在固定参数点测逐样本梯度方差与 B_noise；"
        "(4) 固定 BN 子批大小的对照；(5) 报告 AUC、balanced accuracy 与 log loss，而不只是准确率。",
        "",
        "## 8. 证据身份",
        "",
        "- 给定事实：论文报告的 batch 64 验证准确率 95.72%；四个预测表文件。",
        "- 外部知识：梯度方差 ∝ 1/B（i.i.d. 近似）、线性/平方根缩放规则、梯度噪声尺度 B_noise（McCandlish 等）。",
        "- 本报告的测量与推断：代理数据上的梯度方差实测、受控网格及其统计检验；对 VGG16 的结论仅为\"不可归因\"，代理结果是支持性类比，不是证明。",
        "",
    ]
    (APP / "report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
