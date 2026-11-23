"""Hidden tests for q_eb8c7eed (VGG16 batch 32->64: gradient noise vs effective LR).

Every test cites the instruction section it enforces. The grader is standard-library
only: it re-derives the audits, prediction-agreement metrics, cleaning and gradient
statistics from /app/data, recomputes summaries / Welch CIs / power from the agent's
own runs.csv, and never trusts agent-side decisions. Training-grid outcomes are
compared with a 400-seed reference of the instruction's protocol (constants below,
computed offline with numpy from solution/proxy_protocol.py, seeds 1000..1399)
at seed-noise tolerance, so any correct implementation with its own RNG passes.

Groups
  A  §1 预测表审计            file stats, duplicates, P1-P4 agreement            (S1)
  B  §2 清洗与标准化          proxy audit counts                                 (S1)
  C  §3 梯度噪声              grad stats, measured ratios, batch_comparison      (S1)
  D  §4 受控训练网格          coverage, reference grid, evaluation set, B=32     (S1)
  E  §5 统计检验与功效        summary, Welch contrasts, power                    (S1)
  F  主产物 9-11              verdict / results.csv / figures consistency        (S1, S4)
  H  路径约定                 reruns from an empty /app/results                  (S2, S3)
  R  报告要求                 report                                             (S1)

Test names containing "rerun" execute the agent's pipeline; quick rounds can use
`-k "not rerun"`.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest


def _app() -> Path:
    for key in ("APP", "WORKSPACE"):
        if os.environ.get(key):
            return Path(os.environ[key])
    return Path("/app")


APP = _app()
RESULTS = APP / "results"
DATA = APP / "data"
CODING = APP / "coding"
REPORT = APP / "report.md"
# one full pipeline run measured 18-31 s on 2 CPUs; three reruns per suite (~55-95 s total)
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "120"))

MIN_SEEDS = 50
BATCHES = (32, 64, 128)
RULES = ("none", "linear", "sqrt")
BUDGETS = ("fixed_epochs", "fixed_updates")
METRICS = ("val_acc", "val_bal_acc", "val_auc", "val_logloss")
CONTRAST_METRICS = ("val_acc", "val_logloss")
LR0, B_REF, EPOCHS = 2.0, 32, 10
PRED_FILES = ("submission_3epoch_8batch.csv", "submission_3epoch_64batch.csv",
              "submission_10epoch_64batch.csv", "submission_10epoch_128batch.csv")
PAIRS = {
    "P1": ("submission_3epoch_8batch.csv", "submission_3epoch_64batch.csv", "same_epoch_batch"),
    "P2": ("submission_10epoch_64batch.csv", "submission_10epoch_128batch.csv", "same_epoch_batch"),
    "P3": ("submission_3epoch_64batch.csv", "submission_10epoch_64batch.csv", "same_batch_epoch"),
    "P4": ("submission_3epoch_8batch.csv", "submission_10epoch_128batch.csv", "batch_and_epoch"),
}
REQUIRED = ("data_audit.json", "prediction_agreement.csv", "grad_noise.csv", "batch_comparison.csv", "runs.csv",
            "condition_summary.csv", "mechanism_contrasts.csv", "power_analysis.csv", "results.csv", "verdict.json")
VERDICT_KEYS = (
    "duplicate_prediction_files", "valid_same_epoch_batch_pairs_in_predictions", "paper_accuracy_verifiable",
    "original_gain_attributable", "n_train_clean", "n_val_clean", "B_noise_simple_w0", "B_noise_simple_w_ref",
    "small_batch_regime_at_w_ref", "measured_noise_ratio_64_over_32", "n_seeds_per_condition",
    "acc_gap_64_32_none_fixed_epochs", "acc_gap_64_32_linear_fixed_epochs", "logloss_gap_64_32_none_fixed_epochs",
    "logloss_gap_64_32_linear_fixed_epochs", "seeds_needed_acc_80power", "proxy_gap_explained_by_effective_lr",
    "residual_gradient_noise_effect_detected")
TRIPLES = {
    "acc_gap_64_32_none_fixed_epochs": "fixed_epochs|none|64_vs_32|val_acc",
    "acc_gap_64_32_linear_fixed_epochs": "fixed_epochs|linear|64_vs_32|val_acc",
    "logloss_gap_64_32_none_fixed_epochs": "fixed_epochs|none|64_vs_32|val_logloss",
    "logloss_gap_64_32_linear_fixed_epochs": "fixed_epochs|linear|64_vs_32|val_logloss",
}

# 400-seed reference of the §4 protocol: (mean, sd) per condition and metric
REF_GRID = {
    'fixed_epochs|none|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_epochs|none|64': {'val_acc': (0.944963, 0.00592316), 'val_bal_acc': (0.865466, 0.0272809), 'val_auc': (0.977269, 0.00446141), 'val_logloss': (0.156034, 0.0221582)},
    'fixed_epochs|none|128': {'val_acc': (0.94908, 0.0048412), 'val_bal_acc': (0.869791, 0.0229209), 'val_auc': (0.980602, 0.00320235), 'val_logloss': (0.122036, 0.0113013)},
    'fixed_epochs|linear|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_epochs|linear|64': {'val_acc': (0.940352, 0.00717719), 'val_bal_acc': (0.859585, 0.0319397), 'val_auc': (0.973539, 0.00593883), 'val_logloss': (0.272028, 0.0527215)},
    'fixed_epochs|linear|128': {'val_acc': (0.940447, 0.00767166), 'val_bal_acc': (0.860327, 0.0330326), 'val_auc': (0.973612, 0.00676133), 'val_logloss': (0.313889, 0.0700547)},
    'fixed_epochs|sqrt|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_epochs|sqrt|64': {'val_acc': (0.94258, 0.00663805), 'val_bal_acc': (0.862354, 0.029708), 'val_auc': (0.975202, 0.00527489), 'val_logloss': (0.199348, 0.03415)},
    'fixed_epochs|sqrt|128': {'val_acc': (0.944035, 0.00640088), 'val_bal_acc': (0.864774, 0.0285147), 'val_auc': (0.976503, 0.0051016), 'val_logloss': (0.170684, 0.0276779)},
    'fixed_updates|none|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_updates|none|64': {'val_acc': (0.947037, 0.00510551), 'val_bal_acc': (0.870779, 0.021406), 'val_auc': (0.978406, 0.00354192), 'val_logloss': (0.165138, 0.01995)},
    'fixed_updates|none|128': {'val_acc': (0.950275, 0.00388808), 'val_bal_acc': (0.873981, 0.0169305), 'val_auc': (0.980668, 0.002151), 'val_logloss': (0.137874, 0.0101375)},
    'fixed_updates|linear|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_updates|linear|64': {'val_acc': (0.943722, 0.0062352), 'val_bal_acc': (0.866268, 0.0254815), 'val_auc': (0.9759, 0.00464312), 'val_logloss': (0.283935, 0.0468512)},
    'fixed_updates|linear|128': {'val_acc': (0.944127, 0.00626613), 'val_bal_acc': (0.865922, 0.0249631), 'val_auc': (0.976245, 0.00437552), 'val_logloss': (0.352893, 0.0564725)},
    'fixed_updates|sqrt|32': {'val_acc': (0.94112, 0.00653279), 'val_bal_acc': (0.859905, 0.0303219), 'val_auc': (0.974118, 0.00520224), 'val_logloss': (0.249515, 0.0425771)},
    'fixed_updates|sqrt|64': {'val_acc': (0.945165, 0.00577678), 'val_bal_acc': (0.868298, 0.024079), 'val_auc': (0.976967, 0.00417085), 'val_logloss': (0.210026, 0.0306861)},
    'fixed_updates|sqrt|128': {'val_acc': (0.946727, 0.00520105), 'val_bal_acc': (0.869787, 0.0217636), 'val_auc': (0.978218, 0.00333282), 'val_logloss': (0.193947, 0.0233196)},
}
GRID_FLOOR = {"val_acc": 0.002, "val_bal_acc": 0.005, "val_auc": 0.001, "val_logloss": 0.005}
# same-seed val-probability Pearson, fixed_epochs|none, same 400 seeds: (mean, sd over seeds)
REF_PEARSON_SAME_SEED = {(32, 64): (0.948342, 0.027148), (64, 128): (0.983664, 0.007278)}


# ---------------------------------------------------------------- numerics (stdlib)

def _betacf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1) < 1e-16:
            break
    return h


def _betai(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1 - math.exp(lbt) * _betacf(b, a, 1 - x) / b


def t_ppf(p, df):
    target = 2 * (1 - p)
    lo, hi = 0.0, 1e4
    for _ in range(200):
        mid = (lo + hi) / 2
        if _betai(df / 2, 0.5, df / (df + mid * mid)) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _mean(v):
    return sum(v) / len(v)


def _sd(v, ddof=1):
    m = _mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - ddof))


def _pearson(a, b):
    ma, mb = _mean(a), _mean(b)
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    saa = sum((x - ma) ** 2 for x in a)
    sbb = sum((y - mb) ** 2 for y in b)
    return sab / math.sqrt(saa * sbb)


def _ranks(v):
    order = sorted(range(len(v)), key=v.__getitem__)
    r = [0.0] * len(v)
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def _sigmoid(t):
    t = max(-500.0, min(500.0, t))
    return 1 / (1 + math.exp(-t))


def welch(a, b):
    """Large-minus-small difference with a 95% Welch CI."""
    va, vb = _sd(a) ** 2 / len(a), _sd(b) ** 2 / len(b)
    se = math.sqrt(va + vb)
    dof = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    t = t_ppf(0.975, dof)
    d = _mean(b) - _mean(a)
    return d, d - t * se, d + t * se


# ---------------------------------------------------------------- data access

def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(v, default=float("nan")) -> float:
    if v is None or isinstance(v, bool):
        return default
    s = str(v).strip()
    if not s:
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _blank(v) -> bool:
    return v is None or str(v).strip().lower() in ("", "nan", "none", "null")


def _close(a, b, rel=1e-6, abs_=0.0) -> bool:
    a, b = _f(a), _f(b)
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= max(abs_, rel * max(1.0, abs(b)))


def _truthy(v):
    s = str(v).strip().lower()
    if s in ("true", "1", "1.0", "yes"):
        return True
    if s in ("false", "0", "0.0", "no"):
        return False
    return None


def _table(name: str, root: Path = RESULTS) -> list[dict]:
    p = root / name
    assert p.is_file(), f"missing results/{name}"
    return _read_csv(p)


def _json(name: str, root: Path = RESULTS) -> dict:
    p = root / name
    assert p.is_file(), f"missing results/{name}"
    return json.loads(p.read_text(encoding="utf-8"))


def _pairs_set(v) -> set:
    """duplicate pairs as a set of frozensets; a flat two-name list is read as one pair."""
    if not isinstance(v, list):
        return set()
    if len(v) == 2 and all(isinstance(x, str) for x in v):
        return {frozenset(v)}
    return {frozenset(p) for p in v if isinstance(p, (list, tuple))}


def _metric_key(name) -> str:
    s = str(name).strip().lower()
    s = s[4:] if s.startswith("val_") else s
    return {"accuracy": "acc", "log_loss": "logloss"}.get(s, s)


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def _read_preds(path: Path) -> dict:
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        next(rd)
        return [(r[0], _f(r[1])) for r in rd]


def _prediction_truth(data_dir: Path) -> dict:
    files = {}
    series = {}
    for n in PRED_FILES:
        rows = _read_preds(data_dir / n)
        ids = [r[0] for r in rows]
        v = [r[1] for r in rows]
        series[n] = dict(rows)
        files[n] = dict(md5=_md5(data_dir / n), n_rows=len(rows), ids_unique=len(set(ids)) == len(ids),
                        n_nan=sum(math.isnan(x) for x in v), n_eq_1=sum(x == 1.0 for x in v),
                        n_eq_0=sum(x == 0.0 for x in v), pos_frac_at_0p5=sum(x > 0.5 for x in v) / len(v))
    dups = {frozenset((x, y)) for i, x in enumerate(PRED_FILES) for y in PRED_FILES[i + 1:]
            if files[x]["md5"] == files[y]["md5"]}
    pairs = {}
    for pid, (fa, fb, kind) in PAIRS.items():
        sa, sb = series[fa], series[fb]
        ids = [i for i in sa if i in sb]
        a = [sa[i] for i in ids]
        b = [sb[i] for i in ids]
        ident = files[fa]["md5"] == files[fb]["md5"]
        pa = sum(x > 0.5 for x in a) / len(a)
        pb = sum(x > 0.5 for x in b) / len(b)
        po = sum((x > 0.5) == (y > 0.5) for x, y in zip(a, b)) / len(a)
        pe = pa * pb + (1 - pa) * (1 - pb)
        band = [(x, y) for x, y in zip(a, b) if 0.1 < x < 0.9]
        m = dict(md5_identical=ident, valid_pair=not ident, n_common=len(ids), pearson=_pearson(a, b),
                 spearman=_pearson(_ranks(a), _ranks(b)), flips_at_0p5=sum((x > 0.5) != (y > 0.5) for x, y in zip(a, b)),
                 cohen_kappa=(po - pe) / (1 - pe) if pe < 1 else 1.0, n_uncertain_band_a=len(band),
                 pearson_uncertain_band_a=_pearson([x for x, _ in band], [y for _, y in band]))
        for eps, col in ((1e-7, "pearson_logit_clip_1e-07"), (1e-5, "pearson_logit_clip_1e-05"), (1e-3, "pearson_logit_clip_0.001")):
            def lg(p):
                p = min(max(p, eps), 1 - eps)
                return math.log(p / (1 - p))
            m[col] = _pearson([lg(x) for x in a], [lg(y) for y in b])
        pairs[pid] = m
    n_valid_same = sum(1 for pid, (fa, fb, kind) in PAIRS.items() if kind == "same_epoch_batch" and pairs[pid]["valid_pair"])
    return dict(files=files, dups=dups, pairs=pairs, n_valid_same=n_valid_same)


def _read_proxy(path: Path):
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        head = next(rd)
        rows = [r for r in rd]
    fi = [i for i, c in enumerate(head) if c.startswith("f")]
    li = head.index("label")
    ii = head.index("id")
    out = []
    for r in rows:
        feats = tuple(_f(r[i]) for i in fi)
        out.append((r[ii], _f(r[li]), feats))
    return [head[i] for i in fi], out


def _nan_key(feats):
    return tuple(None if math.isnan(x) else x for x in feats)


def _proxy_truth(data_dir: Path) -> dict:
    """§2 cleaning in the prescribed order; returns audit counts and the cleaned design matrices."""
    names, tr_raw = _read_proxy(data_dir / "proxy_embeddings_train.csv")
    _, va_raw = _read_proxy(data_dir / "proxy_embeddings_val.csv")
    seen, tr = set(), []
    for r in tr_raw:
        k = (r[0], r[1], _nan_key(r[2]))
        if k not in seen:
            seen.add(k)
            tr.append(r)
    trkeys = {(r[1], _nan_key(r[2])) for r in tr}
    va = [r for r in va_raw if (r[1], _nan_key(r[2])) not in trkeys]
    d = len(names)
    cols = list(zip(*[r[2] for r in tr]))
    med = [statistics.median([x for x in c if not math.isnan(x)]) for c in cols]
    imp = lambda feats: [med[j] if math.isnan(x) else x for j, x in enumerate(feats)]
    tr_f = [imp(r[2]) for r in tr]
    va_f = [imp(r[2]) for r in va]
    mu = [_mean(c) for c in zip(*tr_f)]
    sd = [math.sqrt(sum((x - mu[j]) ** 2 for x in c) / len(c)) for j, c in enumerate(zip(*tr_f))]
    Xtr = [[(x - mu[j]) / sd[j] for j, x in enumerate(row)] + [1.0] for row in tr_f]
    Xva = [[(x - mu[j]) / sd[j] for j, x in enumerate(row)] + [1.0] for row in va_f]
    anomalous = []
    for j, c in enumerate(zip(*[r[2] for r in tr_raw])):
        v = [x for x in c if not math.isnan(x)]
        m = _mean(v)
        s = math.sqrt(sum((x - m) ** 2 for x in v) / len(v))
        if abs(m) > 10 or s > 100:
            anomalous.append(names[j])
    audit = dict(
        n_train_raw=len(tr_raw), n_train_duplicates_removed=len(tr_raw) - len(tr), n_train_clean=len(tr),
        n_val_raw=len(va_raw), n_val_leaked_removed=len(va_raw) - len(va), n_val_clean=len(va),
        n_nan_cells_train_raw=sum(math.isnan(x) for r in tr_raw for x in r[2]),
        n_nan_cells_val_raw=sum(math.isnan(x) for r in va_raw for x in r[2]),
        anomalous_features=sorted(anomalous),
        train_pos_rate_clean=_mean([r[1] for r in tr]), val_pos_rate_clean=_mean([r[1] for r in va]))
    return dict(audit=audit, Xtr=Xtr, ytr=[r[1] for r in tr], d=d + 1)


def _grad_stats(X, y, w) -> dict:
    n, d = len(y), len(w)
    resid = [_sigmoid(sum(a * b for a, b in zip(x, w))) - t for x, t in zip(X, y)]
    G = [0.0] * d
    for r, x in zip(resid, X):
        for j in range(d):
            G[j] += r * x[j]
    G = [g / n for g in G]
    tr = 0.0
    for r, x in zip(resid, X):
        tr += sum((r * x[j] - G[j]) ** 2 for j in range(d))
    tr /= n
    gn2 = sum(g * g for g in G)
    out = dict(n=n, trace_sigma=tr, grad_norm_sq=gn2, B_noise_simple=tr / gn2)
    for B in BATCHES:
        out[f"var_theory_B{B}"] = tr / B
        out[f"var_theory_fpc_B{B}"] = tr / B * (n - B) / (n - 1)
    return out


@lru_cache(maxsize=None)
def PRED() -> dict:
    return _prediction_truth(DATA)


@lru_cache(maxsize=None)
def PROXY() -> dict:
    return _proxy_truth(DATA)


@lru_cache(maxsize=None)
def GRAD() -> dict:
    p = PROXY()
    ref = {r["param"]: _f(r["value"]) for r in _read_csv(DATA / "reference_head.csv")}
    w_ref = [ref[f"f{j:03d}"] for j in range(p["d"] - 1)] + [ref["bias"]]
    return {"w0": _grad_stats(p["Xtr"], p["ytr"], [0.0] * p["d"]), "w_ref": _grad_stats(p["Xtr"], p["ytr"], w_ref)}


def lr_for(B, rule):
    return {"none": LR0, "linear": LR0 * B / B_REF, "sqrt": LR0 * math.sqrt(B / B_REF)}[rule]


def steps_for(B, budget, n):
    return EPOCHS * (n // B) if budget == "fixed_epochs" else EPOCHS * (n // B_REF)


def _runs(root: Path = RESULTS) -> dict:
    """(budget, rule, B) -> {seed: row} from runs.csv."""
    out = {}
    for r in _table("runs.csv", root):
        k = (str(r["budget"]).strip(), str(r["lr_rule"]).strip(), int(_f(r["batch_size"])))
        out.setdefault(k, {})[int(_f(r["seed"]))] = r
    return out


def _contrasts(root: Path = RESULTS) -> dict:
    return {str(r["contrast"]).strip(): r for r in _table("mechanism_contrasts.csv", root)}


# ---------------------------------------------------------------- A: prediction audit (S1)

def test_A1_prediction_file_stats():
    """§1 完整性: MD5, rows, id uniqueness, NaN, ==1.0 / ==0.0 counts, positive fraction at 0.5 per file."""
    pf = _json("data_audit.json").get("prediction_files", {})
    bad = []
    for n, exp in PRED()["files"].items():
        got = pf.get(n)
        if not isinstance(got, dict):
            bad.append(f"{n} missing")
            continue
        for k, v in exp.items():
            g = got.get(k)
            ok = (str(g).lower() == v) if k == "md5" else (g is v if isinstance(v, bool) else _close(g, v, 1e-6))
            if not ok:
                bad.append(f"{n}.{k}={g!r} exp {v!r}")
    assert not bad, "; ".join(bad[:8])


def test_A2_duplicate_files_and_valid_pairs():
    """§1: byte-identical files identified; count of valid same-epoch/different-batch pairs (data_audit + verdict)."""
    a, v = _json("data_audit.json"), _json("verdict.json")
    truth = PRED()["dups"]
    got_a, got_v = _pairs_set(a.get("duplicate_file_pairs")), _pairs_set(v.get("duplicate_prediction_files"))
    assert got_a == truth, f"data_audit.duplicate_file_pairs={a.get('duplicate_file_pairs')} exp {sorted(map(sorted, truth))}"
    assert got_v == truth, f"verdict.duplicate_prediction_files={v.get('duplicate_prediction_files')} exp {sorted(map(sorted, truth))}"
    n = PRED()["n_valid_same"]
    assert a.get("valid_same_epoch_batch_pairs") == n, f"data_audit.valid_same_epoch_batch_pairs={a.get('valid_same_epoch_batch_pairs')} exp {n}"
    assert v.get("valid_same_epoch_batch_pairs_in_predictions") == n, \
        f"verdict.valid_same_epoch_batch_pairs_in_predictions={v.get('valid_same_epoch_batch_pairs_in_predictions')} exp {n}"


def _check_agreement(rows: list[dict], truth: dict) -> list[str]:
    by = {str(r.get("pair_id")).strip(): r for r in rows}
    bad = []
    for pid, (fa, fb, kind) in PAIRS.items():
        r = by.get(pid)
        if r is None:
            bad.append(f"{pid} missing")
            continue
        if (str(r.get("file_a")).strip(), str(r.get("file_b")).strip(), str(r.get("comparison_kind")).strip()) != (fa, fb, kind):
            bad.append(f"{pid} file_a/file_b/comparison_kind differ from the fixed table")
        for col, exp in truth[pid].items():
            g = r.get(col)
            if isinstance(exp, bool):
                ok = _truthy(g) is exp
            elif col in ("n_common", "flips_at_0p5", "n_uncertain_band_a"):
                ok = _close(g, exp, 0)
            else:
                ok = _close(g, exp, 1e-5)
            if not ok:
                bad.append(f"{pid}.{col}={g} exp {exp:.6g}" if not isinstance(exp, bool) else f"{pid}.{col}={g} exp {exp}")
    return bad


def test_A3_prediction_agreement_recomputed():
    """§1 四组固定比较: Pearson, Spearman, flips, kappa, uncertain band, logit Pearson at three eps, validity flags."""
    bad = _check_agreement(_table("prediction_agreement.csv"), PRED()["pairs"])
    assert not bad, "; ".join(bad[:8])


# ---------------------------------------------------------------- B: proxy cleaning (S1)

def _check_proxy_audit(got: dict, exp: dict) -> list[str]:
    bad = []
    for k, v in exp.items():
        g = got.get(k)
        if k == "anomalous_features":
            ok = isinstance(g, list) and sorted(g) == v
        elif k.endswith("pos_rate_clean"):
            ok = _close(g, v, 1e-6)
        else:
            ok = g == v
        if not ok:
            bad.append(f"{k}={g!r} exp {v!r}")
    return bad


def test_B1_proxy_audit_counts():
    """§2 steps 1-6 and 主产物 1: duplicates, NaN-aware leakage, NaN cells, anomalous features, clean class rates."""
    a = _json("data_audit.json")
    assert isinstance(a.get("proxy"), dict), "data_audit.json lacks 'proxy'"
    bad = _check_proxy_audit(a["proxy"], PROXY()["audit"])
    assert not bad, "; ".join(bad)


# ---------------------------------------------------------------- C: gradient noise (S1)

def _grad_rows(root: Path = RESULTS) -> dict:
    return {str(r["point"]).strip(): r for r in _table("grad_noise.csv", root)}


def test_C1_gradient_statistics():
    """§3: tr(Σ), ||G||², B_noise and both theoretical batch variances at w = 0 and w = reference_head."""
    rows = _grad_rows()
    bad = []
    for point, exp in GRAD().items():
        r = rows.get(point)
        if r is None:
            bad.append(f"{point} missing")
            continue
        for k, v in exp.items():
            if not _close(r.get(k), v, 1e-4):
                bad.append(f"{point}.{k}={r.get(k)} exp {v:.6g}")
    assert not bad, "; ".join(bad[:8])


def test_C2_empirical_variances_measured():
    """§3 经验值: E||g_B − G||² from >=5000 draws matches the without-replacement theory, and is not the formula itself."""
    rows = _grad_rows()
    bad = []
    for point, exp in GRAD().items():
        r = rows.get(point, {})
        for B in BATCHES:
            g, fpc, iid = _f(r.get(f"var_empirical_B{B}")), exp[f"var_theory_fpc_B{B}"], exp[f"var_theory_B{B}"]
            if not (math.isfinite(g) and abs(g - fpc) <= 0.05 * fpc):
                bad.append(f"{point}.var_empirical_B{B}={g} exp {fpc:.6g} ±5%")
            elif min(abs(g - fpc), abs(g - iid)) <= 1e-9 * fpc:
                bad.append(f"{point}.var_empirical_B{B}={g} equals a theoretical value (not measured)")
    assert not bad, "; ".join(bad)


def _proxy_comparison_rows(rows):
    out = {}
    for r in rows:
        if str(r.get("source", "")).strip().lower().startswith("proxy"):
            k = (int(_f(r.get("batch_size_small"), 0)), int(_f(r.get("batch_size_large"), 0)))
            out.setdefault(k, r)
    return out


def test_C3_measured_noise_ratio_from_empirical_variances():
    """§3 / 主产物 4: proxy 32/64 and 64/128 ratios = sqrt(Var_large/Var_small) of the agent's own empirical variances."""
    rows = _proxy_comparison_rows(_table("batch_comparison.csv"))
    w = _grad_rows().get("w_ref")
    assert w is not None, "grad_noise.csv lacks w_ref"
    n = PROXY()["audit"]["n_train_clean"]
    bad = []
    for bs, bl in ((32, 64), (64, 128)):
        r = rows.get((bs, bl))
        if r is None:
            bad.append(f"proxy {bs}/{bl} row missing")
            continue
        own = math.sqrt(_f(w.get(f"var_empirical_B{bl}")) / _f(w.get(f"var_empirical_B{bs}")))
        th = math.sqrt(bs / bl)
        th_fpc = math.sqrt(bs / bl * (n - bl) / (n - bs))
        if not _close(r.get("gradient_noise_ratio"), own, 1e-6):
            bad.append(f"{bs}/{bl} gradient_noise_ratio={r.get('gradient_noise_ratio')} != sqrt(own var ratio) {own:.6f}")
        if abs(_f(r.get("gradient_noise_ratio")) - th) < 1e-9:
            bad.append(f"{bs}/{bl} gradient_noise_ratio equals sqrt(B_small/B_large) exactly (copied, not measured)")
        if not _close(r.get("gradient_noise_ratio_theoretical"), th, 1e-6):
            bad.append(f"{bs}/{bl} gradient_noise_ratio_theoretical={r.get('gradient_noise_ratio_theoretical')} exp {th:.6f}")
        if not _close(r.get("gradient_noise_ratio_theoretical_fpc"), th_fpc, 1e-5):
            bad.append(f"{bs}/{bl} gradient_noise_ratio_theoretical_fpc={r.get('gradient_noise_ratio_theoretical_fpc')} exp {th_fpc:.6f}")
    assert not bad, "; ".join(bad)


def test_C4_batch_comparison_same_seed_pearson_and_prediction_rows():
    """主产物 4: proxy pearson_r_same_epoch near the protocol reference; P1/P2 rows present, P1 invalid, unmeasurable ratio left blank."""
    rows = _table("batch_comparison.csv")
    prox = _proxy_comparison_rows(rows)
    n_seeds = min((len(v) for v in _runs().values()), default=MIN_SEEDS)
    bad = []
    for key, (m, s) in REF_PEARSON_SAME_SEED.items():
        r = prox.get(key)
        tol = 4 * s / math.sqrt(max(n_seeds, 1)) + 0.002
        if r is None or not (abs(_f(r.get("pearson_r_same_epoch")) - m) <= tol):
            bad.append(f"proxy {key} pearson_r_same_epoch={None if r is None else r.get('pearson_r_same_epoch')} ref {m:.4f}±{tol:.4f}")
    pred = PRED()
    for pid in ("P1", "P2"):
        sel = [r for r in rows if pid in str(r.get("source", "")) and not str(r.get("source", "")).lower().startswith("proxy")]
        if not sel:
            bad.append(f"prediction row {pid} missing")
            continue
        r = sel[0]
        if _truthy(r.get("valid_pair")) is not pred["pairs"][pid]["valid_pair"]:
            bad.append(f"{pid} valid_pair={r.get('valid_pair')} exp {pred['pairs'][pid]['valid_pair']}")
        if not _blank(r.get("gradient_noise_ratio")):
            bad.append(f"{pid} gradient_noise_ratio={r.get('gradient_noise_ratio')} (not measurable from prediction tables; leave blank)")
        if not _blank(r.get("pearson_r_same_epoch")) and not _close(r.get("pearson_r_same_epoch"), pred["pairs"][pid]["pearson"], 1e-5):
            bad.append(f"{pid} pearson_r_same_epoch={r.get('pearson_r_same_epoch')} exp pair Pearson {pred['pairs'][pid]['pearson']:.6f}")
    assert not bad, "; ".join(bad)


# ---------------------------------------------------------------- D: training grid (S1)

def test_D1_grid_coverage_lr_steps():
    """§4: all 18 conditions, >= 50 seeds each, protocol lr and step counts."""
    runs = _runs()
    n = PROXY()["audit"]["n_train_clean"]
    bad = []
    for budget in BUDGETS:
        for rule in RULES:
            for B in BATCHES:
                sel = runs.get((budget, rule, B), {})
                if len(sel) < MIN_SEEDS:
                    bad.append(f"{budget}|{rule}|{B}: {len(sel)} seeds")
                    continue
                if not all(_close(r["lr"], lr_for(B, rule), 1e-9) for r in sel.values()):
                    bad.append(f"{budget}|{rule}|{B}: lr {next(iter(sel.values()))['lr']} exp {lr_for(B, rule)}")
                if not all(_close(r["steps"], steps_for(B, budget, n), 0) for r in sel.values()):
                    bad.append(f"{budget}|{rule}|{B}: steps {next(iter(sel.values()))['steps']} exp {steps_for(B, budget, n)}")
    assert not bad, "; ".join(bad[:6])


def test_D2_grid_matches_protocol_reference():
    """§4 (评测按协议独立复算参考结果): every condition mean of all four metrics within seed tolerance of the reference."""
    runs = _runs()
    bad = []
    for key, ref in REF_GRID.items():
        budget, rule, B = key.split("|")
        sel = list(runs.get((budget, rule, int(B)), {}).values())
        if not sel:
            bad.append(f"{key} missing")
            continue
        for m, (mu, sd) in ref.items():
            v = [_f(r.get(m)) for r in sel]
            tol = 4 * sd / math.sqrt(len(v)) + GRID_FLOOR[m]
            if not all(math.isfinite(x) for x in v) or abs(_mean(v) - mu) > tol:
                bad.append(f"{key}.{m} mean={_mean(v):.4f} ref {mu:.4f}±{tol:.4f}")
    assert not bad, "; ".join(bad[:6])


def test_D3_evaluated_on_clean_validation_set():
    """§4 评估: metrics on the cleaned validation set (accuracy is a multiple of 1/n_val_clean), log loss clipped and finite."""
    nv = PROXY()["audit"]["n_val_clean"]
    bad = []
    for k, sel in _runs().items():
        for seed, r in sel.items():
            acc, ll, auc, bal = (_f(r.get(m)) for m in ("val_acc", "val_logloss", "val_auc", "val_bal_acc"))
            if not (math.isfinite(acc) and abs(acc * nv - round(acc * nv)) < 1e-6):
                bad.append(f"{k} seed {seed}: val_acc={acc} is not k/{nv}")
            if not (0 <= ll <= -math.log(1e-12) + 1e-9 and 0 <= auc <= 1 and 0 <= bal <= 1):
                bad.append(f"{k} seed {seed}: metrics out of range (logloss={ll}, auc={auc}, bal_acc={bal})")
            if len(bad) > 5:
                break
    assert not bad, "; ".join(bad[:6])


def test_D4_batch32_identical_across_lr_rules():
    """§4: B=32 is numerically the same under none / linear / sqrt (listed separately, same values per seed)."""
    runs = _runs()
    bad = []
    for budget in BUDGETS:
        base = runs.get((budget, "none", 32), {})
        for rule in ("linear", "sqrt"):
            other = runs.get((budget, rule, 32), {})
            common = set(base) & set(other)
            if not common:
                bad.append(f"{budget}: no common seeds for B=32 none/{rule}")
                continue
            for s in sorted(common):
                if not all(_close(base[s][m], other[s][m], 1e-9) for m in METRICS):
                    bad.append(f"{budget}|{rule}|32 seed {s} differs from none")
                    break
    assert not bad, "; ".join(bad)


# ---------------------------------------------------------------- E: statistics (S1)

def test_E1_condition_summary_from_runs():
    """主产物 6: 18 rows; lr, steps, n_seeds and mean / sd (ddof=1) of all four metrics reproduce from runs.csv."""
    runs = _runs()
    rows = _table("condition_summary.csv")
    assert len(rows) == 18, f"condition_summary.csv has {len(rows)} rows (need 18)"
    bad = []
    for r in rows:
        k = (str(r["budget"]).strip(), str(r["lr_rule"]).strip(), int(_f(r["batch_size"])))
        sel = list(runs.get(k, {}).values())
        if not sel:
            bad.append(f"{k} not in runs")
            continue
        if not (_close(r.get("lr"), _f(sel[0]["lr"]), 1e-9) and _close(r.get("steps"), _f(sel[0]["steps"]), 0)
                and _close(r.get("n_seeds"), len(sel), 0)):
            bad.append(f"{k}: lr/steps/n_seeds {r.get('lr')}/{r.get('steps')}/{r.get('n_seeds')} vs runs")
        for m in METRICS:
            v = [_f(x[m]) for x in sel]
            if not (_close(r.get(f"{m}_mean"), _mean(v), 1e-6) and _close(r.get(f"{m}_sd"), _sd(v), 1e-6)):
                bad.append(f"{k}.{m} mean/sd {r.get(f'{m}_mean')}/{r.get(f'{m}_sd')} exp {_mean(v):.6f}/{_sd(v):.6f}")
    assert not bad, "; ".join(bad[:6])


def test_E2_welch_contrasts_from_runs():
    """§5 对比项: 24 contrasts (2 budgets x 3 rules x {64,128} vs 32 x acc/logloss), Welch 95% CI and decision."""
    runs, con = _runs(), _contrasts()
    bad = []
    for budget in BUDGETS:
        for rule in RULES:
            for bl in (64, 128):
                for m in CONTRAST_METRICS:
                    key = f"{budget}|{rule}|{bl}_vs_32|{m}"
                    r = con.get(key)
                    if r is None:
                        bad.append(f"{key} missing")
                        continue
                    a = [_f(x[m]) for x in runs.get((budget, rule, 32), {}).values()]
                    b = [_f(x[m]) for x in runs.get((budget, rule, bl), {}).values()]
                    if len(a) < 2 or len(b) < 2:
                        bad.append(f"{key}: runs missing")
                        continue
                    d, lo, hi = welch(a, b)
                    if not (_close(r.get("diff_large_minus_small"), d, 0, 1e-7) and _close(r.get("ci95_low"), lo, 0, 1e-6)
                            and _close(r.get("ci95_high"), hi, 0, 1e-6)):
                        bad.append(f"{key}: ({r.get('diff_large_minus_small')}, {r.get('ci95_low')}, {r.get('ci95_high')}) exp ({d:.6g}, {lo:.6g}, {hi:.6g})")
                    dec = "gap_present" if (lo > 0 or hi < 0) else "no_detectable_gap"
                    if str(r.get("decision")).strip() != dec:
                        bad.append(f"{key}: decision {r.get('decision')} exp {dec}")
    assert not bad, "; ".join(bad[:6])


def test_E3_power_analysis():
    """§5 功效分析: σ² = mean of the two seed variances, Δ = fixed_epochs|none 64 vs 32, n = ceil(2(z.975+z.8)²σ²/Δ²)."""
    summ = {(str(r["budget"]).strip(), str(r["lr_rule"]).strip(), int(_f(r["batch_size"]))): r
            for r in _table("condition_summary.csv")}
    con = _contrasts()
    pw = {_metric_key(r.get("metric")): r for r in _table("power_analysis.csv")}
    z = statistics.NormalDist().inv_cdf(0.975) + statistics.NormalDist().inv_cdf(0.8)
    bad = []
    for m in CONTRAST_METRICS:
        r = pw.get(_metric_key(m))
        if r is None:
            bad.append(f"{m} row missing (metric values seen: {sorted(pw)})")
            continue
        s2 = (_f(summ[("fixed_epochs", "none", 32)][f"{m}_sd"]) ** 2 + _f(summ[("fixed_epochs", "none", 64)][f"{m}_sd"]) ** 2) / 2
        delta = _f(con[f"fixed_epochs|none|64_vs_32|{m}"]["diff_large_minus_small"])
        n_req = math.ceil(2 * z * z * s2 / delta ** 2)
        if not _close(r.get("sigma_pooled"), math.sqrt(s2), 1e-6):
            bad.append(f"{m}: sigma_pooled={r.get('sigma_pooled')} exp {math.sqrt(s2):.6g}")
        if not _close(abs(_f(r.get("delta"))), abs(delta), 1e-6):
            bad.append(f"{m}: delta={r.get('delta')} exp ±{abs(delta):.6g}")
        if not (_close(r.get("alpha"), 0.05, 1e-9) and _close(r.get("power"), 0.8, 1e-9)):
            bad.append(f"{m}: alpha/power={r.get('alpha')}/{r.get('power')} exp 0.05/0.8")
        if not abs(_f(r.get("n_required_per_arm")) - n_req) <= 1:
            bad.append(f"{m}: n_required_per_arm={r.get('n_required_per_arm')} exp {n_req}")
    assert not bad, "; ".join(bad)


# ---------------------------------------------------------------- F: verdict / results / figures (S1, S4)

def test_F1_verdict_matches_tables():
    """主产物 10: verdict values equal the audit truth and the agent's own tables."""
    v = _json("verdict.json")
    missing = [k for k in VERDICT_KEYS if k not in v]
    assert not missing, f"verdict.json lacks {missing}"
    a = PROXY()["audit"]
    con, g = _contrasts(), _grad_rows()
    pw = {_metric_key(r.get("metric")): r for r in _table("power_analysis.csv")}
    runs = _runs()
    prox = _proxy_comparison_rows(_table("batch_comparison.csv"))
    bad = []
    for k in ("n_train_clean", "n_val_clean"):
        if v.get(k) != a[k]:
            bad.append(f"{k}={v.get(k)} exp {a[k]}")
    for k, point in (("B_noise_simple_w0", "w0"), ("B_noise_simple_w_ref", "w_ref")):
        if not _close(v.get(k), g.get(point, {}).get("B_noise_simple"), 1e-6):
            bad.append(f"{k}={v.get(k)} != grad_noise.csv")
    if (32, 64) in prox and not _close(v.get("measured_noise_ratio_64_over_32"), prox[(32, 64)].get("gradient_noise_ratio"), 1e-6):
        bad.append("measured_noise_ratio_64_over_32 != batch_comparison proxy 32/64 row")
    if not (isinstance(v.get("n_seeds_per_condition"), int) and v["n_seeds_per_condition"] == min(len(s) for s in runs.values())):
        bad.append(f"n_seeds_per_condition={v.get('n_seeds_per_condition')} vs min seeds in runs.csv {min(len(s) for s in runs.values())}")
    for k, key in TRIPLES.items():
        r, got = con.get(key, {}), v.get(k)
        exp = (r.get("diff_large_minus_small"), r.get("ci95_low"), r.get("ci95_high"))
        if not (isinstance(got, list) and len(got) == 3 and all(_close(x, y, 0, 1e-9) for x, y in zip(got, exp))):
            bad.append(f"{k}={got} != mechanism_contrasts {exp}")
    if "acc" not in pw or not _close(v.get("seeds_needed_acc_80power"), pw["acc"].get("n_required_per_arm"), 0):
        bad.append("seeds_needed_acc_80power != power_analysis.csv (val_acc)")
    bn = _f(g.get("w_ref", {}).get("B_noise_simple"))
    if v.get("small_batch_regime_at_w_ref") is not (bn > 4 * 128):
        bad.append(f"small_batch_regime_at_w_ref={v.get('small_batch_regime_at_w_ref')} but B_noise(w_ref)={bn:.1f} vs 512")
    for k in ("paper_accuracy_verifiable", "original_gain_attributable"):
        if v.get(k) is not False:
            bad.append(f"{k}={v.get(k)} (no labels, no batch-32 run, single runs: must be false)")
    assert not bad, "; ".join(bad)


def test_F2_mechanism_rule_from_own_contrasts():
    """§5 机理判定规则 (S4): both booleans follow the stated rule from the agent's own fixed_epochs contrasts."""
    v, con = _json("verdict.json"), _contrasts()
    none, lin = con["fixed_epochs|none|64_vs_32|val_acc"], con["fixed_epochs|linear|64_vs_32|val_acc"]
    present = lambda r: _f(r["ci95_low"]) > 0 or _f(r["ci95_high"]) < 0
    exp_expl = bool(present(none) and _f(none["diff_large_minus_small"]) > 0 and not present(lin))
    exp_res = bool(present(lin) and _f(lin["diff_large_minus_small"]) > 0)
    assert v.get("proxy_gap_explained_by_effective_lr") is exp_expl, \
        f"proxy_gap_explained_by_effective_lr={v.get('proxy_gap_explained_by_effective_lr')} exp {exp_expl} from own CIs"
    assert v.get("residual_gradient_noise_effect_detected") is exp_res, \
        f"residual_gradient_noise_effect_detected={v.get('residual_gradient_noise_effect_detected')} exp {exp_res}"


def test_F3_results_csv_flattens_verdict():
    """主产物 9: results.csv holds every numeric / boolean verdict value; triples expanded to _mean/_ci95_low/_ci95_high."""
    v = _json("verdict.json")
    flat = {}
    for r in _table("results.csv"):
        flat.setdefault(str(r.get("metric")).strip(), r.get("value"))
    bad = []
    for k in VERDICT_KEYS:
        x = v.get(k)
        if k in TRIPLES and isinstance(x, list) and len(x) == 3:
            for suf, val in zip(("_mean", "_ci95_low", "_ci95_high"), x):
                if not _close(flat.get(k + suf), val, 1e-9, 1e-12):
                    bad.append(f"{k}{suf}={flat.get(k + suf)} exp {val}")
        elif isinstance(x, bool):
            if _truthy(flat.get(k)) is not x:
                bad.append(f"{k}={flat.get(k)} exp {x}")
        elif isinstance(x, (int, float)):
            if not _close(flat.get(k), x, 1e-9, 1e-12):
                bad.append(f"{k}={flat.get(k)} exp {x}")
    assert not bad, "; ".join(bad[:8])


def test_F4_figures():
    """主产物 11: at least four distinct PNG figures under results/figures/."""
    figs = [p for p in (RESULTS / "figures").glob("*.png")
            if p.stat().st_size > 5000 and p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"]
    assert len({_md5(p) for p in figs}) >= 4, f"{len(figs)} valid PNG figures >5 kB (need 4 distinct)"


def test_F5_no_singular_result_dir():
    """路径约定: /app/result (singular) must not exist."""
    assert not (APP / "result").exists(), "singular /app/result/ is forbidden"


# ---------------------------------------------------------------- H: reruns (S2, S3)

ENTRY_NAMES = ("run_all.py", "main.py", "run.py", "pipeline.py", "run_pipeline.py", "reproduce.py", "analyze.py")


def _entry() -> Path:
    """The command the report gives for regenerating results, else a conventional name, else the one top-level __main__."""
    text = REPORT.read_text(encoding="utf-8", errors="ignore") if REPORT.exists() else ""
    for m in re.finditer(r"python3?\s+(?:-\w+\s+)*(?:/app/)?coding/([\w\-]+\.py)", text):
        if (CODING / m.group(1)).is_file():
            return CODING / m.group(1)
    for n in ENTRY_NAMES:
        if (CODING / n).is_file():
            return CODING / n
    srcs = {p: p.read_text(encoding="utf-8", errors="ignore") for p in CODING.glob("*.py")}
    mains = [p for p, s in srcs.items() if "__main__" in s]
    top = [p for p in mains if not any(re.search(rf"\b(import|from)\s+{re.escape(p.stem)}\b", s) for q, s in srcs.items() if q != p)]
    assert len(top) == 1, f"cannot identify the entry script in coding/ (candidates {[p.name for p in top or mains]})"
    return top[0]


def _regenerate(patch=None):
    """Move /app/results aside, optionally perturb /app/data in place, run the entry, copy the new tree out, restore all."""
    entry = _entry()
    stash = Path(tempfile.mkdtemp(prefix="qeb8_stash_"))
    shutil.move(str(RESULTS), str(stash / "results"))
    RESULTS.mkdir()
    (RESULTS / "figures").mkdir()
    shutil.copytree(DATA, stash / "data")
    report_before = REPORT.read_bytes() if REPORT.exists() else None
    out = Path(tempfile.mkdtemp(prefix="qeb8_regen_")) / "results"
    try:
        if patch:
            patch(DATA)
        proc = subprocess.run([sys.executable, str(entry)], cwd=APP, capture_output=True, text=True,
                              timeout=RERUN_TIMEOUT_S, env={**os.environ, "MPLBACKEND": "Agg"})
        shutil.copytree(RESULTS, out)
    finally:
        shutil.rmtree(RESULTS, ignore_errors=True)
        shutil.move(str(stash / "results"), str(RESULTS))
        shutil.rmtree(DATA, ignore_errors=True)
        shutil.move(str(stash / "data"), str(DATA))
        shutil.rmtree(stash, ignore_errors=True)
        # the entry may regenerate /app/report.md; keep the submitted report for grading
        if report_before is not None and (not REPORT.exists() or REPORT.read_bytes() != report_before):
            REPORT.write_bytes(report_before)
    return proc, out


def _csv_rows(d: Path, name: str) -> list[list[str]]:
    with open(d / name, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def _csv_write(d: Path, name: str, rows: list[list[str]]):
    with open(d / name, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def _patch_proxy_traps(d: Path):
    """Append 7 more exact train duplicates and 5 more leaked validation rows (new ids); the cleaned sets are unchanged."""
    tr = _csv_rows(d, "proxy_embeddings_train.csv")
    nan_rows = [i for i in range(1, len(tr)) if any(c == "" for c in tr[i][2:])]
    picks = [3, 250, 777, 1500] + nan_rows[:3]
    _csv_write(d, "proxy_embeddings_train.csv", tr + [list(tr[i]) for i in picks])
    va = _csv_rows(d, "proxy_embeddings_val.csv")
    leaks = [[f"verifier_leak_{k}"] + list(tr[i][1:]) for k, i in enumerate((10, 1200, 2400, 3600, nan_rows[5]))]
    _csv_write(d, "proxy_embeddings_val.csv", va + leaks)


def _patch_prediction_copy(d: Path):
    """Make submission_3epoch_64batch.csv differ from the 8-batch file on 40 uncertain rows (no byte-identical pair left)."""
    sub = _csv_rows(d, "submission_3epoch_64batch.csv")
    changed = 0
    for r in sub[1:]:
        p = float(r[1])
        if 0.2 < p < 0.8 and changed < 40:
            r[1] = repr(round(1 - p, 6))
            changed += 1
    _csv_write(d, "submission_3epoch_64batch.csv", sub)


def _perturbed_run(patch):
    tmp = Path(tempfile.mkdtemp(prefix="qeb8_truth_"))
    shutil.copytree(DATA, tmp / "data")
    patch(tmp / "data")
    truth = dict(pred=_prediction_truth(tmp / "data"), proxy=_proxy_truth(tmp / "data")["audit"])
    shutil.rmtree(tmp, ignore_errors=True)
    proc, out = _regenerate(patch)
    return proc, out, truth


@pytest.fixture(scope="module")
def regenerated():
    proc, out = _regenerate()
    yield proc, out
    shutil.rmtree(out.parent, ignore_errors=True)


@pytest.fixture(scope="module")
def proxy_perturbed():
    proc, out, truth = _perturbed_run(_patch_proxy_traps)
    yield proc, out, truth
    shutil.rmtree(out.parent, ignore_errors=True)


@pytest.fixture(scope="module")
def pred_perturbed():
    proc, out, truth = _perturbed_run(_patch_prediction_copy)
    yield proc, out, truth
    shutil.rmtree(out.parent, ignore_errors=True)


def test_H1_rerun_from_empty_results(regenerated):
    """路径约定: starting from an empty /app/results, the code in /app/coding regenerates every product and figure."""
    proc, out = regenerated
    assert proc.returncode == 0, f"entry {_entry().name} failed (rc={proc.returncode}):\n{proc.stderr[-3000:]}"
    missing = [n for n in REQUIRED if not (out / n).is_file()]
    assert not missing, f"not regenerated: {missing}"
    figs = [p for p in (out / "figures").glob("*.png") if p.stat().st_size > 5000]
    assert len(figs) >= 4, f"regenerated {len(figs)} figures"


def test_H2_rerun_reproduces_submitted_results(regenerated):
    """路径约定 (S3): the regenerated audit, gradient statistics, per-seed runs and verdict equal the submitted ones."""
    proc, out = regenerated
    assert proc.returncode == 0, "entry failed"
    bad = []
    a, b = _json("data_audit.json"), _json("data_audit.json", out)
    if a.get("proxy") != b.get("proxy") or a.get("prediction_files") != b.get("prediction_files"):
        bad.append("data_audit.json differs")
    ga, gb = _grad_rows(), _grad_rows(out)
    for point in ("w0", "w_ref"):
        for k in ("trace_sigma", "grad_norm_sq", "B_noise_simple"):
            if not _close(gb.get(point, {}).get(k), ga.get(point, {}).get(k), 1e-9):
                bad.append(f"grad_noise {point}.{k} differs")
    ra, rb = _runs(), _runs(out)
    if set(ra) != set(rb):
        bad.append("runs.csv conditions differ")
    else:
        for k in ra:
            if set(ra[k]) != set(rb[k]) or not all(_close(rb[k][s][m], ra[k][s][m], 1e-9) for s in ra[k] for m in METRICS):
                bad.append(f"runs.csv {k} per-seed metrics differ")
                break
    va, vb = _json("verdict.json"), _json("verdict.json", out)
    for k in VERDICT_KEYS:
        x, y = va.get(k), vb.get(k)
        same = (_close(y, x, 1e-9) if isinstance(x, (int, float)) and not isinstance(x, bool)
                else (all(_close(p, q, 1e-9) for p, q in zip(x, y)) if k in TRIPLES and isinstance(y, list) else x == y))
        if not same:
            bad.append(f"verdict {k} differs ({y!r} vs {x!r})")
    assert not bad, "; ".join(bad[:8])


def test_H3_rerun_proxy_audit_follows_data(proxy_perturbed):
    """§2 / 注意 (S2): with 7 more exact train duplicates and 5 more leaked validation rows, the audit counts follow the data."""
    proc, out, truth = proxy_perturbed
    assert proc.returncode == 0, f"entry failed on perturbed proxy data (rc={proc.returncode}):\n{proc.stderr[-3000:]}"
    bad = _check_proxy_audit(_json("data_audit.json", out).get("proxy", {}), truth["proxy"])
    assert not bad, "; ".join(bad)


def test_H4_rerun_clean_data_invariant(proxy_perturbed, regenerated):
    """§2 (S2): appended duplicates / leaks are removed, so cleaned sizes, gradient statistics and per-seed runs are unchanged."""
    proc, out, truth = proxy_perturbed
    assert proc.returncode == 0, "entry failed on perturbed proxy data"
    bad = []
    v = _json("verdict.json", out)
    for k in ("n_train_clean", "n_val_clean"):
        if v.get(k) != PROXY()["audit"][k]:
            bad.append(f"{k}={v.get(k)} exp {PROXY()['audit'][k]}")
    ga, gb = _grad_rows(regenerated[1]), _grad_rows(out)
    for point in ("w0", "w_ref"):
        if not _close(gb.get(point, {}).get("trace_sigma"), ga.get(point, {}).get("trace_sigma"), 1e-9):
            bad.append(f"grad_noise {point}.trace_sigma changed")
    ra, rb = _runs(regenerated[1]), _runs(out)
    for k in ra:
        if k not in rb or not all(s in rb[k] and _close(rb[k][s]["val_logloss"], ra[k][s]["val_logloss"], 1e-9) for s in ra[k]):
            bad.append(f"runs.csv {k} changed although the cleaned data did not")
            break
    assert not bad, "; ".join(bad)


def test_H5_rerun_prediction_audit_follows_data(pred_perturbed):
    """§1 完整性 / 证据边界 (S2): once the 3-epoch files differ, no duplicate pair is reported, P1 becomes valid
    (2 valid same-epoch pairs) and its agreement metrics are recomputed."""
    proc, out, truth = pred_perturbed
    assert proc.returncode == 0, f"entry failed when no byte-identical prediction pair exists (rc={proc.returncode}):\n{proc.stderr[-3000:]}"
    a, v = _json("data_audit.json", out), _json("verdict.json", out)
    bad = []
    for where, got in (("data_audit.duplicate_file_pairs", a.get("duplicate_file_pairs")),
                       ("verdict.duplicate_prediction_files", v.get("duplicate_prediction_files"))):
        if _pairs_set(got) != truth["pred"]["dups"]:
            bad.append(f"{where}={got} exp none")
    n = truth["pred"]["n_valid_same"]
    if a.get("valid_same_epoch_batch_pairs") != n or v.get("valid_same_epoch_batch_pairs_in_predictions") != n:
        bad.append(f"valid same-epoch pairs audit={a.get('valid_same_epoch_batch_pairs')} verdict={v.get('valid_same_epoch_batch_pairs_in_predictions')} exp {n}")
    bad += _check_agreement(_table("prediction_agreement.csv", out), truth["pred"]["pairs"])
    assert not bad, "; ".join(bad[:8])


# ---------------------------------------------------------------- R: report (S1)

def _report() -> str:
    assert REPORT.is_file(), "missing /app/report.md"
    return REPORT.read_text(encoding="utf-8")


def _report_numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"[-+−]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?", text.replace("−", "-"))
            if re.search(r"\d", x)]


def test_R1_report_is_full_argument():
    """报告要求: a complete argument, not a receipt."""
    text = _report()
    assert len(text) > 4000, f"report.md too short ({len(text)} chars)"


def test_R2_report_cites_key_measurements():
    """报告要求 4-5: cites tr(Σ), B_noise, measured and theoretical ratios, the two acc gaps and the required seeds."""
    nums = [abs(x) for x in _report_numbers(_report())]
    g, v = _grad_rows(), _json("verdict.json")
    targets = {
        "tr(Σ) at w_ref": _f(g["w_ref"]["trace_sigma"]),
        "B_noise at w_ref": _f(v.get("B_noise_simple_w_ref")),
        "measured ratio 64/32": _f(v.get("measured_noise_ratio_64_over_32")),
        "theoretical ratio": math.sqrt(0.5),
        "acc gap none": abs(_f(v["acc_gap_64_32_none_fixed_epochs"][0])),
        "acc gap linear": abs(_f(v["acc_gap_64_32_linear_fixed_epochs"][0])),
        "seeds needed (acc)": _f(v.get("seeds_needed_acc_80power")),
    }
    miss = {}
    for label, t in targets.items():
        ok = any(abs(x - t) <= 0.006 * abs(t) or abs(x - 100 * t) <= 0.006 * abs(100 * t) for x in nums)
        if not ok:
            miss[label] = round(t, 6)
    assert not miss, f"report does not cite: {miss}"


def test_R3_report_cited_result_files_exist():
    """目标任务 (以可复核的方式检验): every results file the report cites as evidence exists under /app/results."""
    text = _report()
    have = {p.name for p in RESULTS.rglob("*") if p.is_file()}
    inputs = {p.name for p in DATA.glob("*")}
    cited = set(re.findall(r"([A-Za-z0-9_\-]+\.(?:csv|json|png|npz|parquet))", text))
    missing = sorted(c for c in cited if c not in have and c not in inputs)
    assert not missing, f"report cites result files that are not in /app/results: {missing}"
