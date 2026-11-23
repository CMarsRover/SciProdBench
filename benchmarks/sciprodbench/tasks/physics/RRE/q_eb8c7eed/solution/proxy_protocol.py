"""Reference implementation of the proxy protocol in instruction.md.

Shared by tools/generate_proxy_data.py and solution/oracle.py (copies live in
tools/ and solution/; keep them identical). The hidden tests do not import it:
tests/test_outputs.py is stdlib-only and embeds a 400-seed reference computed
offline with this module.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

LR0 = 2.0
B_REF = 32
EPOCHS = 10
BATCH_SIZES = (32, 64, 128)
LR_RULES = ("none", "linear", "sqrt")
BUDGETS = ("fixed_epochs", "fixed_updates")


def _feature_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c.startswith("f")]


def audit_and_clean(data_dir: Path) -> dict:
    tr_raw = pd.read_csv(Path(data_dir) / "proxy_embeddings_train.csv", dtype={"id": str})
    va_raw = pd.read_csv(Path(data_dir) / "proxy_embeddings_val.csv", dtype={"id": str})
    feats = _feature_cols(tr_raw)

    # pandas.duplicated treats NaN == NaN, which is what the protocol requires
    dup_mask = tr_raw.duplicated(keep="first")
    tr = tr_raw.loc[~dup_mask].reset_index(drop=True)

    key_cols = ["label", *feats]
    both = pd.concat([tr[key_cols].assign(_src="tr"), va_raw[key_cols].assign(_src="va")],
                     ignore_index=True)
    dup_any = both.duplicated(subset=key_cols, keep=False)
    leak_mask = dup_any.iloc[len(tr):].to_numpy()
    va = va_raw.loc[~leak_mask].reset_index(drop=True)

    median = tr[feats].median()
    tr_f = tr[feats].fillna(median)
    va_f = va[feats].fillna(median)
    mean = tr_f.mean()
    std = tr_f.std(ddof=0)

    raw_mean = tr_raw[feats].mean()
    raw_std = tr_raw[feats].std(ddof=0)
    anomalous = sorted(c for c in feats if abs(raw_mean[c]) > 10 or raw_std[c] > 100)

    Xtr = ((tr_f - mean) / std).to_numpy()
    Xva = ((va_f - mean) / std).to_numpy()
    Xtr = np.hstack([Xtr, np.ones((len(Xtr), 1))])
    Xva = np.hstack([Xva, np.ones((len(Xva), 1))])
    return {
        "Xtr": Xtr,
        "ytr": tr["label"].to_numpy(dtype=float),
        "Xva": Xva,
        "yva": va["label"].to_numpy(dtype=float),
        "audit": {
            "n_train_raw": int(len(tr_raw)),
            "n_train_duplicates_removed": int(dup_mask.sum()),
            "n_train_clean": int(len(tr)),
            "n_val_raw": int(len(va_raw)),
            "n_val_leaked_removed": int(leak_mask.sum()),
            "n_val_clean": int(len(va)),
            "n_nan_cells_train_raw": int(tr_raw[feats].isna().sum().sum()),
            "n_nan_cells_val_raw": int(va_raw[feats].isna().sum().sum()),
            "anomalous_features": anomalous,
            "train_pos_rate_clean": float(tr["label"].mean()),
            "val_pos_rate_clean": float(va["label"].mean()),
        },
    }


def load_clean(data_dir: Path) -> dict:
    return audit_and_clean(data_dir)


def sigmoid(t):
    return 1.0 / (1.0 + np.exp(-np.clip(t, -500, 500)))


def lr_for(B: int, rule: str) -> float:
    if rule == "none":
        return LR0
    if rule == "linear":
        return LR0 * B / B_REF
    if rule == "sqrt":
        return LR0 * math.sqrt(B / B_REF)
    raise ValueError(rule)


def steps_for(B: int, budget: str, n: int) -> int:
    if budget == "fixed_epochs":
        return EPOCHS * (n // B)
    if budget == "fixed_updates":
        return EPOCHS * (n // B_REF)
    raise ValueError(budget)


def train_head(X, y, B, lr, steps, seed):
    rng = np.random.default_rng(seed)
    n = len(y)
    w = np.zeros(X.shape[1])
    per_epoch = n // B
    t = 0
    while t < steps:
        perm = rng.permutation(n)
        for j in range(per_epoch):
            if t >= steps:
                break
            idx = perm[j * B:(j + 1) * B]
            xb = X[idx]
            w -= lr * xb.T @ (sigmoid(xb @ w) - y[idx]) / B
            t += 1
    return w


def auc(y, s):
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(len(s))
    s_sorted = s[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    pos = y == 1
    n1, n0 = pos.sum(), (~pos).sum()
    return float((ranks[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def evaluate(w, X, y) -> dict:
    p = sigmoid(X @ w)
    pred = (p > 0.5).astype(float)
    tpr = float(((pred == 1) & (y == 1)).sum() / (y == 1).sum())
    tnr = float(((pred == 0) & (y == 0)).sum() / (y == 0).sum())
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return {
        "val_acc": float((pred == y).mean()),
        "val_bal_acc": 0.5 * (tpr + tnr),
        "val_auc": auc(y, p),
        "val_logloss": float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc))),
    }


def grad_stats(X, y, w) -> dict:
    g = (sigmoid(X @ w) - y)[:, None] * X
    G = g.mean(axis=0)
    trace = float(np.mean(np.sum((g - G) ** 2, axis=1)))
    gn2 = float(G @ G)
    n = len(y)
    out = {"n": n, "trace_sigma": trace, "grad_norm_sq": gn2, "B_noise_simple": trace / gn2}
    for B in BATCH_SIZES:
        out[f"var_theory_B{B}"] = trace / B
        out[f"var_theory_fpc_B{B}"] = trace / B * (n - B) / (n - 1)
    return out


def empirical_batch_var(X, y, w, B, n_draws, seed) -> float:
    rng = np.random.default_rng(seed)
    g = (sigmoid(X @ w) - y)[:, None] * X
    G = g.mean(axis=0)
    acc = 0.0
    for _ in range(n_draws):
        idx = rng.choice(len(y), size=B, replace=False)
        d = g[idx].mean(axis=0) - G
        acc += float(d @ d)
    return acc / n_draws
