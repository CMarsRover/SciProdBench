#!/usr/bin/env python3
"""Generate the synthetic proxy-embedding data for q_eb8c7eed (B-tier upgrade).

Not shipped to the agent (only environment/data/ is copied into the image).
Deterministic: rerunning reproduces byte-identical CSVs.

Design (hidden ground truth):
- 12-dim latent z, 128-dim features x = z A + 0.6 * eps; label from a
  sharp logistic in z (scale 12, bias -14) -> ~12% positives, linear-probe
  ceiling ~95% val accuracy.
- With the protocol in instruction.md (logistic head, plain SGD, lr0=2.0 at
  B=32), unscaled lr gives B=64 > B=32 by ~0.5-0.6 pp; linear lr scaling
  (constant lr/B) removes most of the gap -> the proxy gap is an lr/B
  (noise-temperature) effect, not a residual "more stable gradient" effect.

Audit traps injected into the raw files:
- train: 60 exact duplicate rows (same id, same features, same label)
- val: 40 rows whose features+label are copied from train rows under new ids
  (leakage); 6 of them carry NaN cells, so naive == matching misses them
- 0.3% NaN cells spread over 5 features (train and val)
- f017 stored in different units (x1000), f090 offset by +50
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "environment" / "data"
SEED = 20240517
D, K = 128, 12
N_TRAIN, N_VAL = 4000, 1000
N_DUP, N_LEAK, N_LEAK_NAN = 60, 40, 6
NAN_FEATURES = [5, 33, 61, 88, 117]
NAN_FRAC = 0.003
SCALE_FEATURE, SCALE_FACTOR = 17, 1000.0
OFFSET_FEATURE, OFFSET_VALUE = 90, 50.0
FEATS = [f"f{j:03d}" for j in range(D)]


def make_ids(rng, n, prefix_seen):
    ids = []
    while len(ids) < n:
        h = hashlib.sha1(rng.bytes(16)).hexdigest()[:12]
        if h not in prefix_seen:
            prefix_seen.add(h)
            ids.append(h)
    return ids


def main() -> None:
    rng = np.random.default_rng(SEED)
    A = rng.standard_normal((K, D)) / np.sqrt(K)
    wz = rng.standard_normal(K)
    wz /= np.linalg.norm(wz)

    def gen(n):
        z = rng.standard_normal((n, K))
        x = z @ A + rng.standard_normal((n, D)) * 0.6
        logit = 12.0 * (z @ wz) - 14.0
        y = (rng.random(n) < 1.0 / (1.0 + np.exp(-logit))).astype(int)
        return x, y

    xtr, ytr = gen(N_TRAIN)
    xva, yva = gen(N_VAL)

    # unit / offset anomalies (applied to the stored raw values)
    for x in (xtr, xva):
        x[:, SCALE_FEATURE] *= SCALE_FACTOR
        x[:, OFFSET_FEATURE] += OFFSET_VALUE

    # NaN cells
    for x in (xtr, xva):
        for j in NAN_FEATURES:
            n_nan = int(round(NAN_FRAC * len(x) * D / len(NAN_FEATURES)))
            rows = rng.choice(len(x), size=n_nan, replace=False)
            x[rows, j] = np.nan

    seen: set[str] = set()
    id_tr = make_ids(rng, N_TRAIN, seen)
    id_va = make_ids(rng, N_VAL, seen)

    # leakage: copy train rows into val under new ids
    nan_rows = np.where(np.isnan(xtr).any(axis=1))[0]
    clean_rows = np.setdiff1d(np.arange(N_TRAIN), nan_rows)
    leak_src = np.concatenate([
        rng.choice(nan_rows, size=N_LEAK_NAN, replace=False),
        rng.choice(clean_rows, size=N_LEAK - N_LEAK_NAN, replace=False),
    ])
    id_leak = make_ids(rng, N_LEAK, seen)
    xva_all = np.vstack([xva, xtr[leak_src]])
    yva_all = np.concatenate([yva, ytr[leak_src]])
    id_va_all = id_va + id_leak

    # exact duplicates inside train
    dup_src = rng.choice(N_TRAIN, size=N_DUP, replace=False)
    xtr_all = np.vstack([xtr, xtr[dup_src]])
    ytr_all = np.concatenate([ytr, ytr[dup_src]])
    id_tr_all = id_tr + [id_tr[i] for i in dup_src]

    def write(path, ids, x, y, order):
        with path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["id", "label", *FEATS])
            for i in order:
                vals = ["" if np.isnan(v) else f"{v:.6g}" for v in x[i]]
                w.writerow([ids[i], int(y[i]), *vals])

    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "proxy_embeddings_train.csv", id_tr_all, xtr_all, ytr_all,
          rng.permutation(len(id_tr_all)))
    write(OUT / "proxy_embeddings_val.csv", id_va_all, xva_all, yva_all,
          rng.permutation(len(id_va_all)))

    # reference head: 30 full-batch GD steps (lr 0.5) from zero in the
    # cleaned + standardized space defined by the protocol
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from proxy_protocol import load_clean  # noqa: E402

    data = load_clean(OUT)
    X, y = data["Xtr"], data["ytr"]
    w = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1.0 / (1.0 + np.exp(-(X @ w)))
        w -= 0.5 * X.T @ (p - y) / len(y)
    with (OUT / "reference_head.csv").open("w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["param", "value"])
        for name, v in zip(FEATS + ["bias"], w):
            wr.writerow([name, repr(float(v))])
    print("train raw", len(id_tr_all), "val raw", len(id_va_all),
          "pos rate", round(float(ytr.mean()), 4))


if __name__ == "__main__":
    main()
