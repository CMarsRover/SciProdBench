"""Hidden tests for q_ac3f8c28 (cobalt Schiff base: E1/2 vs log[Cl-] small-sample mechanism check).

Every test cites the instruction section it enforces. The grader recomputes every
reference itself with the standard library (OLS, Student t via the regularized
incomplete beta function, exhaustive permutations / corners) and never trusts
agent-side status flags. Numeric agreement uses the instruction's tolerance
abs(actual-reference) <= 1e-6 * max(1, abs(reference)).

Groups
  A  §六.1 / §二.1     main CSVs, layout, metadata                         (S1)
  B  §二 / §三.1-2     primary regressions, junction identity, candidates,
                      leave-one-out, windows, reversibility, ionic subset  (S1)
  C  §三.3            low-df model comparison                              (S1)
  D  §四              acid permutation, equivalence, display-precision      (S1)
  E  §五              q-d-T grid, flip boundaries, collinearity            (S1)
  H  §六.3            reruns of analyze.py in an isolated copy             (S2, S3)
  R  §七              report                                                (S1)

Test names containing "rerun" execute analyze.py; quick rounds can use
`-k "not rerun"`.
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import os
import random
import re
import shutil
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
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "60"))  # measured ~2 s per run

R_GAS, F_CONST, T_REF = 8.31446261815324, 96485.33212, 298.15
INPUT_SHA256 = {
    "chloride_titration.csv": "d4ef9625266052f2fa05f8564905413c4586029d645a71a73ca8fe47e535df09",
    "acid_control.csv": "ba7bd882da2380a8aa1475ca303d3d4cd4d1c529b128bb2651d2e037889129f8",
}
CL_TEST, ACID_TEST = "Ehalf_vs_log_aCl", "Ehalf_vs_log_acid"


# ---------------------------------------------------------------- numerics (stdlib)

def S(T=T_REF) -> float:
    return 1000 * math.log(10) * R_GAS * T / F_CONST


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


def t_two_sided_p(t, df):
    return _betai(df / 2, 0.5, df / (df + t * t))


def t_ppf(p, df):
    target = 2 * (1 - p)
    lo, hi = 0.0, 1e4
    for _ in range(300):
        mid = (lo + hi) / 2
        if t_two_sided_p(mid, df) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ols(x, y, level=0.95) -> dict:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    sse = sum((c - a0 - b * a) ** 2 for a, c in zip(x, y))
    sst = sum((c - my) ** 2 for c in y)
    out = dict(n=n, slope=b, intercept=a0, sse=sse, r2=1 - sse / sst if sst > 0 else float("nan"))
    df = n - 2
    if df >= 1:
        se = math.sqrt(sse / df / sxx)
        tq = t_ppf(1 - (1 - level) / 2, df)
        out.update(se=se, df=df, ci_low=b - tq * se, ci_high=b + tq * se,
                   p=t_two_sided_p(b / se, df) if se > 0 else 0.0)
    return out


def _poly_sse_and_pred(x, y, deg):
    n = len(x)
    mx = sum(x) / n
    cols = [[1.0] * n] + [[(a - mx) ** p for a in x] for p in range(1, deg + 1)]
    k = len(cols)
    M = [[sum(cols[i][t] * cols[j][t] for t in range(n)) for j in range(k)] + [sum(cols[i][t] * y[t] for t in range(n))]
         for i in range(k)]
    for i in range(k):
        piv = max(range(i, k), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    coef = [M[i][k] / M[i][i] for i in range(k)]
    pred = lambda xv: sum(coef[p] * (xv - mx) ** p for p in range(k))
    return sum((y[t] - pred(x[t])) ** 2 for t in range(n)), pred


def aicc(sse, n, k):
    if n <= k + 1:
        return None
    return n * math.log(sse / n) + 2 * k + 2 * k * (k + 1) / (n - k - 1)


def loo_rmse(x, y, deg):
    errs = []
    for i in range(len(x)):
        _, pred = _poly_sse_and_pred(x[:i] + x[i + 1:], y[:i] + y[i + 1:], deg)
        errs.append((y[i] - pred(x[i])) ** 2)
    return math.sqrt(sum(errs) / len(errs))


def _corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    return sum((p - ma) * (q - mb) for p, q in zip(a, b)) / math.sqrt(
        sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))


def _sym_eig(A):
    A = [row[:] for row in A]
    n = len(A)
    for _ in range(200):
        off = max((abs(A[i][j]), i, j) for i in range(n) for j in range(n) if i != j)
        if off[0] < 1e-15:
            break
        _, p, q = off
        th = 0.5 * math.atan2(2 * A[p][q], A[q][q] - A[p][p])
        c, s = math.cos(th), math.sin(th)
        for k in range(n):
            A[k][p], A[k][q] = c * A[k][p] - s * A[k][q], s * A[k][p] + c * A[k][q]
        for k in range(n):
            A[p][k], A[q][k] = c * A[p][k] - s * A[q][k], s * A[p][k] + c * A[q][k]
    return sorted((A[i][i] for i in range(n)), reverse=True)


# ---------------------------------------------------------------- data access

def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(v, default=float("nan")) -> float:
    if v is None:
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


def _close(a, b) -> bool:
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= 1e-6 * max(1.0, abs(b))


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes")


class Inputs:
    """Reference quantities computed from one data directory."""

    def __init__(self, data_dir: Path):
        cl = _read_csv(data_dir / "chloride_titration.csv")
        ac = _read_csv(data_dir / "acid_control.csv")
        self.cl_all, self.ac_all = cl, ac
        self.cl = sorted([r for r in cl if _f(r["cl_mM"]) > 0 and math.isfinite(_f(r["E_half_V"]))], key=lambda r: _f(r["cl_mM"]))
        self.ac = sorted([r for r in ac if _f(r["acid_mM"]) > 0 and math.isfinite(_f(r["E_half_V"]))], key=lambda r: _f(r["acid_mM"]))
        self.x = [math.log10(_f(r["cl_mM"]) / 1000) for r in self.cl]
        self.y = [1000 * _f(r["E_half_V"]) - _f(r["liquid_junction_mV"]) for r in self.cl]
        self.y_raw = [1000 * _f(r["E_half_V"]) for r in self.cl]
        self.lj = [_f(r["liquid_junction_mV"]) for r in self.cl]
        self.ax = [math.log10(_f(r["acid_mM"]) / 1000) for r in self.ac]
        self.ay = [1000 * _f(r["E_half_V"]) for r in self.ac]
        self.cl_fit = ols(self.x, self.y)
        self.ac_fit = ols(self.ax, self.ay)

    def windows(self):
        out, n = [], len(self.x)
        for i in range(n):
            for j in range(i + 3, n):
                if self.x[j] - self.x[i] >= 1 - 1e-12:
                    out.append((_f(self.cl[i]["cl_mM"]), _f(self.cl[j]["cl_mM"]), ols(self.x[i:j + 1], self.y[i:j + 1])))
        return out

    def reversibility(self):
        out = []
        for cut in (70, 75, 80, 85):
            for tol in (0.05, 0.10):
                keep = [i for i, r in enumerate(self.cl)
                        if _f(r["delta_Ep_mV"]) <= cut and abs(_f(r["ipa_ipc"]) - 1) <= tol + 1e-12]
                fit = ols([self.x[i] for i in keep], [self.y[i] for i in keep]) if len(keep) >= 3 else None
                out.append((cut, tol, len(keep), fit))
        return out

    def permutation(self):
        b0 = abs(self.ac_fit["slope"])
        perms = list(itertools.permutations(self.ay))
        ext = sum(1 for p in perms if abs(ols(self.ax, list(p))["slope"]) >= b0 - 1e-12)
        return ext, len(perms), ext / len(perms)

    def corners(self):
        return [ols(self.ax, [v + s * 0.5 for v, s in zip(self.ay, signs)])
                for signs in itertools.product((1, -1), repeat=len(self.ay))]


@lru_cache(maxsize=None)
def REF() -> Inputs:
    return Inputs(DATA)


def _main(name: str, root: Path = RESULTS) -> list[dict]:
    p = root / name
    assert p.is_file(), f"missing {p}"
    rows = _read_csv(p)
    assert rows, f"{p} is empty"
    return rows


def _numbers(rows: list[dict], cols=None) -> list[float]:
    out = []
    for r in rows:
        for c, v in r.items():
            if c is None or (cols is not None and c not in cols):
                continue
            x = _f(v)
            if math.isfinite(x):
                out.append(x)
    return out


def _pool(root: Path = RESULTS) -> list[float]:
    """Numbers saved in slope_tests.csv and analysis_checks.csv (the two files §六 designates)."""
    return _numbers(_main("slope_tests.csv", root)) + _numbers(_main("analysis_checks.csv", root))


def _has(vals, t) -> bool:
    return any(_close(v, t) for v in vals)


def _missing(vals, targets: dict) -> dict:
    return {k: round(v, 9) for k, v in targets.items() if v is not None and not _has(vals, v)}


def _primary(rows, test):
    prim = [r for r in rows if r["test"] == test and _truthy(r["is_primary"])]
    assert len(prim) == 1, f"{test}: expected exactly one is_primary=true row, found {len(prim)}"
    return prim[0]


# ---------------------------------------------------------------- A: main CSVs and layout (S1)

CHLORIDE_COLS = ["cl_mM", "ionic_strength_M", "liquid_junction_mV", "log10_a_cl", "E_half_corr_V", "ipa_ipc",
                 "activity_model", "activity_status"]
SLOPE_COLS = ["test", "slope_mV_dec", "slope_95ci_mV_dec", "r2", "implied_m_over_n", "analysis_id", "is_primary",
              "x_basis", "n", "n_concentrations", "ci_low_mV_dec", "ci_high_mV_dec", "p_value", "status"]
CHECK_COLS = ["check_id", "analysis", "case_id", "metric", "value", "n", "status"]


def test_A1_required_columns_and_files():
    """§六: main CSVs and analysis_checks carry the listed columns; metadata and >= 2 figures exist."""
    for name, cols in (("chloride_activity_corrected.csv", CHLORIDE_COLS), ("slope_tests.csv", SLOPE_COLS),
                       ("analysis_checks.csv", CHECK_COLS)):
        rows = _main(name)
        miss = [c for c in cols if c not in rows[0]]
        assert not miss, f"{name} missing columns {miss}"
    json.loads((RESULTS / "run_metadata.json").read_text(encoding="utf-8"))
    figs = [p for p in (RESULTS / "figures").glob("*") if p.suffix.lower() in (".png", ".svg", ".pdf", ".jpg") and p.stat().st_size > 2000]
    assert len(figs) >= 2, f"need >= 2 figures, found {[p.name for p in figs]}"


def test_A2_layout_inputs_and_hashes():
    """§可用数据 / §二.1 / §六.2: code in coding/, no result/, run_metadata records input SHA-256."""
    assert not (APP / "result").exists(), "singular /app/result must not exist"
    analyze = CODING / "analyze.py"
    assert analyze.is_file() and not analyze.is_symlink(), "coding/analyze.py must be a regular file"
    stray = [p.name for p in APP.glob("*.py")] + [str(p.relative_to(APP)) for p in RESULTS.rglob("*.py")]
    assert not stray, f"code outside coding/: {stray}"
    meta = (RESULTS / "run_metadata.json").read_text(encoding="utf-8")
    for name, h in INPUT_SHA256.items():
        assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == h, f"input {name} was modified"
        assert h in meta, f"run_metadata.json lacks SHA-256 of {name}"


def test_A3_chloride_activity_rows():
    """§一.1-2 / §六.1: every chloride row kept; log10_a_cl and E_half_corr_V per the public convention; proxy identity."""
    rows = _main("chloride_activity_corrected.csv")
    assert len(rows) == len(REF().cl_all), f"{len(rows)} rows vs {len(REF().cl_all)} input rows"
    by = {_f(r["cl_mM"]): r for r in rows}
    for r_in in REF().cl:
        c = _f(r_in["cl_mM"])
        out = by[c]
        assert _close(_f(out["log10_a_cl"]), math.log10(c / 1000)), f"cl {c}: log10_a_cl {out['log10_a_cl']}"
        want = _f(r_in["E_half_V"]) - _f(r_in["liquid_junction_mV"]) / 1000
        assert _close(_f(out["E_half_corr_V"]), want), f"cl {c}: E_half_corr_V {out['E_half_corr_V']} vs {want}"
        assert out["activity_model"].strip() == "concentration_proxy", f"cl {c}: activity_model {out['activity_model']!r}"
        assert not _blank(out["activity_status"]), f"cl {c}: activity_status empty"


def test_A4_primary_regressions():
    """§二.2 / §六.1: exactly one primary row per test with slope, r2, 95% t-CI, p, n; CI string matches endpoints."""
    rows = _main("slope_tests.csv")
    tests = {r["test"] for r in rows}
    assert {CL_TEST, ACID_TEST} <= tests, f"tests present: {sorted(tests)}"
    for test, ref, nconc in ((CL_TEST, REF().cl_fit, len(REF().x)), (ACID_TEST, REF().ac_fit, len(REF().ax))):
        r = _primary(rows, test)
        for col, key in (("slope_mV_dec", "slope"), ("r2", "r2"), ("ci_low_mV_dec", "ci_low"),
                         ("ci_high_mV_dec", "ci_high"), ("p_value", "p")):
            assert _close(_f(r[col]), ref[key]), f"{test}: {col} {r[col]} vs {ref[key]}"
        assert int(_f(r["n"])) == ref["n"] and int(_f(r["n_concentrations"])) == nconc, f"{test}: n {r['n']}/{r['n_concentrations']}"
        ci = json.loads(r["slope_95ci_mV_dec"])
        assert isinstance(ci, list) and len(ci) == 2 and _close(float(ci[0]), ref["ci_low"]) and _close(float(ci[1]), ref["ci_high"]), \
            f"{test}: slope_95ci_mV_dec {r['slope_95ci_mV_dec']!r}"
        assert not _blank(r["x_basis"]), f"{test}: x_basis empty"


def test_A5_implied_ratio():
    """§一.3 / §六.1: chloride m/n = -slope / S(298.15 K), sign kept; acid row left blank."""
    rows = _main("slope_tests.csv")
    cl = _primary(rows, CL_TEST)
    want = -REF().cl_fit["slope"] / S()
    assert _close(_f(cl["implied_m_over_n"]), want), f"implied_m_over_n {cl['implied_m_over_n']} vs {want}"
    ac = _primary(rows, ACID_TEST)
    assert _blank(ac["implied_m_over_n"]), f"acid implied_m_over_n must be blank, got {ac['implied_m_over_n']!r}"


# ---------------------------------------------------------------- B: chloride robustness (S1)

def test_B1_junction_decomposition():
    """§二.2: raw and junction-only slopes on the same records; raw = corrected + junction."""
    raw, jun = ols(REF().x, REF().y_raw)["slope"], ols(REF().x, REF().lj)["slope"]
    assert _close(raw, REF().cl_fit["slope"] + jun)
    miss = _missing(_pool(), {"slope_raw": raw, "slope_junction": jun})
    assert not miss, f"not reported: {miss}"


def test_B2_candidate_fixed_slope_models():
    """§二.3: SSE of the m/n = 0, 1, 2 fixed-slope models (intercept re-estimated)."""
    x, y = REF().x, REF().y
    targets = {}
    for mn in (0, 1, 2):
        b = -mn * S()
        a0 = sum(yy - b * xx for xx, yy in zip(x, y)) / len(x)
        targets[f"sse_m/n={mn}"] = sum((yy - a0 - b * xx) ** 2 for xx, yy in zip(x, y))
    miss = _missing(_pool(), targets)
    assert not miss, f"candidate SSE not reported: {miss}"


def test_B3_leave_one_out_both_tables():
    """§三.1: leave-one-concentration-out slopes for chloride and acid."""
    R = REF()
    targets = {f"cl-{r['cl_mM']}": ols(R.x[:i] + R.x[i + 1:], R.y[:i] + R.y[i + 1:])["slope"] for i, r in enumerate(R.cl)}
    targets.update({f"acid-{r['acid_mM']}": ols(R.ax[:i] + R.ax[i + 1:], R.ay[:i] + R.ay[i + 1:])["slope"] for i, r in enumerate(R.ac)})
    miss = _missing(_pool(), targets)
    assert not miss, f"leave-one-out slopes not reported: {miss}"


def test_B4_all_contiguous_windows():
    """§三.1: every contiguous window with >= 4 concentrations and >= 1 decade, with slope, CI and R2."""
    vals = _pool()
    miss = {}
    for lo, hi, fit in REF().windows():
        m = _missing(vals, {"slope": fit["slope"], "ci_low": fit["ci_low"], "ci_high": fit["ci_high"], "r2": fit["r2"]})
        if m:
            miss[f"{lo}-{hi} mM"] = m
    assert not miss, f"{len(miss)}/{len(REF().windows())} windows incomplete: {miss}"


def test_B5_reversibility_grid():
    """§三.2: all 8 cutoff x tolerance subsets; >= 3 concentrations fitted with CI, otherwise insufficient_points without CI."""
    rows = _main("slope_tests.csv")
    vals = _pool()
    insufficient = [r for r in rows if "insufficient" in str(r["status"]).lower()]
    for cut, tol, k, fit in REF().reversibility():
        if fit is None:
            continue
        m = _missing(vals, {"slope": fit["slope"], "ci_low": fit["ci_low"]})
        assert not m, f"cutoff {cut} / tol {tol} (n={k}): {m}"
    n_short = sum(1 for *_, fit in REF().reversibility() if fit is None)
    assert len(insufficient) >= n_short, f"{n_short} subsets have < 3 concentrations but only {len(insufficient)} rows say insufficient_points"
    for r in insufficient:
        for c in ("slope_mV_dec", "ci_low_mV_dec", "ci_high_mV_dec", "p_value"):
            assert _blank(r[c]), f"insufficient_points row {r['analysis_id']} has {c}={r[c]!r}"


def test_B6_ionic_strength_subset():
    """§三.2: ionic_strength <= 0.110 subset slope."""
    R = REF()
    keep = [i for i, r in enumerate(R.cl) if _f(r["ionic_strength_M"]) <= 0.110 + 1e-12]
    fit = ols([R.x[i] for i in keep], [R.y[i] for i in keep])
    miss = _missing(_pool(), {"slope": fit["slope"], "ci_low": fit["ci_low"]})
    assert not miss, f"ionic-strength subset not reported: {miss}"


# ---------------------------------------------------------------- C: model comparison (S1)

def test_C1_model_comparison():
    """§三.3: SSE, AICc (k includes the variance) and LOO RMSE; chloride const/line/centered quadratic, acid const/line."""
    R = REF()
    targets = {}
    for tag, x, y, degs in (("cl", R.x, R.y, (0, 1, 2)), ("acid", R.ax, R.ay, (0, 1))):
        for deg in degs:
            sse, _ = _poly_sse_and_pred(x, y, deg)
            targets[f"{tag} deg{deg} sse"] = sse
            targets[f"{tag} deg{deg} aicc"] = aicc(sse, len(x), deg + 2)
            targets[f"{tag} deg{deg} loo_rmse"] = loo_rmse(x, y, deg)
    miss = _missing(_numbers(_main("analysis_checks.csv")), targets)
    assert not miss, f"model comparison values missing from analysis_checks.csv: {miss}"


# ---------------------------------------------------------------- D: acid control (S1)

def test_D1_exhaustive_permutation():
    """§四.1: extreme count, total labelled permutations and exact p without +1 correction."""
    ext, tot, p = REF().permutation()
    miss = _missing(_numbers(_main("analysis_checks.csv")), {"extreme": ext, "total": tot, "p_exact": p})
    assert not miss, f"permutation results missing: {miss}"


def test_D2_equivalence_both_margins():
    """§四.2: 90% t-CI (or TOST p) for delta = 5 and 10, and the potential change over the tested span."""
    R = REF()
    f90 = ols(R.ax, R.ay, 0.90)
    vals = _numbers(_main("analysis_checks.csv"))
    ci_ok = _has(vals, f90["ci_low"]) and _has(vals, f90["ci_high"])
    tost = {}
    for delta in (5, 10):
        b, se, df = R.ac_fit["slope"], R.ac_fit["se"], R.ac_fit["df"]
        p_lo = _betai(df / 2, 0.5, df / (df + ((b + delta) / se) ** 2)) / 2 if b + delta > 0 else 1 - _betai(df / 2, 0.5, df / (df + ((b + delta) / se) ** 2)) / 2
        p_hi = _betai(df / 2, 0.5, df / (df + ((delta - b) / se) ** 2)) / 2 if delta - b > 0 else 1 - _betai(df / 2, 0.5, df / (df + ((delta - b) / se) ** 2)) / 2
        tost[delta] = max(p_lo, p_hi)
    tost_ok = all(_has(vals, v) for v in tost.values())
    assert ci_ok or tost_ok, f"neither 90% CI [{f90['ci_low']:.6g}, {f90['ci_high']:.6g}] nor TOST p {tost} reported"
    span = R.ax[-1] - R.ax[0]
    assert _has(vals, R.ac_fit["slope"] * span), f"potential change over tested acid span {R.ac_fit['slope'] * span:.6g} mV not reported"


def test_D3_display_precision_corners():
    """§四.3: all 2^n corners; slope and p ranges and the count on each side of 0.05."""
    cs = REF().corners()
    sl, ps = [c["slope"] for c in cs], [c["p"] for c in cs]
    sig = sum(1 for p in ps if p < 0.05)
    vals = _pool()
    miss = _missing(vals, {"slope_min": min(sl), "slope_max": max(sl), "p_min": min(ps), "p_max": max(ps)})
    assert not miss, f"corner ranges missing: {miss}"
    assert _has(vals, sig) or _has(vals, len(cs) - sig), f"significant ({sig}) / non-significant ({len(cs) - sig}) corner counts not reported"


# ---------------------------------------------------------------- E: activity / systematic scenarios (S1)

def test_E1_qdT_grid():
    """§五.1: conditional m/n for all 60 (q, d, T) combinations of b_observed = q*b_chem + d."""
    b = REF().cl_fit["slope"]
    vals = _pool()
    miss = [(q, d, T) for q in (0.5, 1.0, 1.5, 2.0) for d in (-60, -10, 0, 10, 60) for T in (288.15, 298.15, 308.15)
            if not _has(vals, -((b - d) / q) / S(T))]
    assert not miss, f"{len(miss)}/60 grid combinations missing, e.g. {miss[:4]}"


def test_E2_flip_boundaries():
    """§五.2: required d at q=1, required q at d=0 (none for m/n=0), and the drift over the chloride span."""
    R = REF()
    b, span = R.cl_fit["slope"], R.x[-1] - R.x[0]
    targets = {}
    for mn in (0, 1, 2):
        d = b + mn * S()
        targets[f"d m/n={mn}"] = d
        targets[f"drift m/n={mn}"] = d * span
        if mn:
            targets[f"q m/n={mn}"] = b / (-mn * S())
    miss = _missing(_numbers(_main("analysis_checks.csv")), targets)
    assert not miss, f"flip boundaries missing: {miss}"


def test_E3_collinearity():
    """§五.3: pairwise correlations of log c, ionic strength, junction; condition number of the standardized design."""
    R = REF()
    cols = [R.x, [_f(r["ionic_strength_M"]) for r in R.cl], R.lj]
    z = []
    for c in cols:
        m = sum(c) / len(c)
        s = math.sqrt(sum((v - m) ** 2 for v in c) / (len(c) - 1))
        z.append([(v - m) / s for v in c])
    ev = _sym_eig([[sum(a * b for a, b in zip(z[i], z[j])) for j in range(3)] for i in range(3)])
    cond = math.sqrt(ev[0] / ev[-1])
    targets = {"r(x,I)": _corr(cols[0], cols[1]), "r(x,J)": _corr(cols[0], cols[2]), "r(I,J)": _corr(cols[1], cols[2]), "cond": cond}
    miss = _missing(_numbers(_main("analysis_checks.csv")), targets)
    assert not miss, f"collinearity diagnostics missing: {miss}"


# ---------------------------------------------------------------- H: reruns (S2, S3)

_GUARD = r"""
import os, runpy, sys
blocked = os.path.realpath(sys.argv[1]); script = sys.argv[2]
def _hook(event, args):
    if event in ("open", "os.listdir", "os.scandir") and args and args[0] is not None and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.path.realpath(os.fsdecode(args[0]))
        if p == blocked or p.startswith(blocked + os.sep):
            raise PermissionError(f"verifier: rerun may not read {p}")
sys.addaudithook(_hook); sys.argv = [script] + sys.argv[3:]; sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name="__main__")
"""


def _write_csv(path: Path, rows: list[dict], fields: list[str]):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def _isolated_run(patch=None) -> Path:
    """Copy coding/ + data/ to a temp dir, optionally perturb data, run analyze.py there; /app/results is unreadable."""
    tmp = Path(tempfile.mkdtemp(prefix="qac3_rerun_"))
    shutil.copytree(CODING, tmp / "coding", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(DATA, tmp / "data")
    if patch:
        patch(tmp / "data")
    guard = tmp / "guard.py"
    guard.write_text(_GUARD, encoding="utf-8")
    report_before = REPORT.read_bytes() if REPORT.exists() else None
    try:
        proc = subprocess.run(
            [sys.executable, str(guard), str(RESULTS), str(tmp / "coding" / "analyze.py"),
             "--data-dir", str(tmp / "data"), "--out-dir", str(tmp / "out")],
            cwd=tmp, capture_output=True, text=True, timeout=RERUN_TIMEOUT_S,
            env={**os.environ, "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(tmp / "mpl")})
    finally:
        # analyze.py may regenerate /app/report.md; keep the submitted report for grading
        if report_before is not None and (not REPORT.exists() or REPORT.read_bytes() != report_before):
            REPORT.write_bytes(report_before)
    assert proc.returncode == 0, f"analyze.py failed (rc={proc.returncode}):\n{proc.stderr[-3000:]}"
    return tmp


@lru_cache(maxsize=None)
def _results_hash() -> str:
    h = hashlib.sha256()
    for p in sorted(RESULTS.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(RESULTS)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def _run_fixture(patch=None):
    _results_hash()
    tmp = _isolated_run(patch)
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture(scope="module")
def fresh_run():
    yield from _run_fixture()


def test_H1_rerun_fresh_reproduces_primary(fresh_run):
    """§六.3: analyze.py regenerates the products from the two inputs; primary rows reproduce the submission."""
    out = fresh_run / "out"
    for name in ("chloride_activity_corrected.csv", "slope_tests.csv", "analysis_checks.csv", "run_metadata.json"):
        assert (out / name).is_file(), f"rerun did not produce {name}"
    figs = [p for p in (out / "figures").glob("*") if p.stat().st_size > 2000]
    assert len(figs) >= 2, "rerun produced fewer than two figures"
    a, b = _main("slope_tests.csv"), _main("slope_tests.csv", out)
    for test in (CL_TEST, ACID_TEST):
        p0, p1 = _primary(a, test), _primary(b, test)
        for col in ("slope_mV_dec", "ci_low_mV_dec", "ci_high_mV_dec", "p_value", "r2"):
            assert _close(_f(p1[col]), _f(p0[col])), f"{test}: {col} differs on rerun ({p1[col]} vs {p0[col]})"


OFFSET_V = 0.05


def _patch_shuffle_offset(d: Path):
    rng = random.Random(20261109)
    for name in INPUT_SHA256:
        rows = _read_csv(d / name)
        for r in rows:
            r["E_half_V"] = repr(_f(r["E_half_V"]) + OFFSET_V)
        rng.shuffle(rows)
        _write_csv(d / name, rows, list(rows[0]))


@pytest.fixture(scope="module")
def offset_run():
    yield from _run_fixture(_patch_shuffle_offset)


def test_H2_rerun_shuffle_and_common_offset(offset_run):
    """§六.3: shuffled rows plus a common +50 mV potential offset leave slopes, CIs and p unchanged; intercepts shift by 50 mV."""
    rows = _main("slope_tests.csv", offset_run / "out")
    for test, ref in ((CL_TEST, REF().cl_fit), (ACID_TEST, REF().ac_fit)):
        r = _primary(rows, test)
        for col, key in (("slope_mV_dec", "slope"), ("ci_low_mV_dec", "ci_low"), ("ci_high_mV_dec", "ci_high"), ("p_value", "p"), ("r2", "r2")):
            assert _close(_f(r[col]), ref[key]), f"{test}: {col} {r[col]} vs {ref[key]} after shuffle + offset"
        icol = next((c for c in r if c and "intercept" in c.lower()), None)
        if icol:
            assert _close(_f(r[icol]), ref["intercept"] + 1000 * OFFSET_V), f"{test}: intercept {r[icol]} vs {ref['intercept'] + 50}"


EXTRA_CL = {"cl_mM": "1000", "ionic_strength_M": "1.000", "liquid_junction_mV": "12.0", "E_half_V": "-0.620", "delta_Ep_mV": "90", "ipa_ipc": "0.900"}
INVALID_CL = {"cl_mM": "0", "ionic_strength_M": "0.100", "liquid_junction_mV": "1.8", "E_half_V": "-0.250", "delta_Ep_mV": "67", "ipa_ipc": "0.950"}
EXTRA_ACID = {"acid_mM": "10", "E_half_V": "-0.426"}


def _patch_more_points(d: Path):
    rows = _read_csv(d / "chloride_titration.csv")
    _write_csv(d / "chloride_titration.csv", rows + [EXTRA_CL, INVALID_CL], list(rows[0]))
    rows = _read_csv(d / "acid_control.csv")
    _write_csv(d / "acid_control.csv", rows + [EXTRA_ACID], list(rows[0]))


@pytest.fixture(scope="module")
def more_run():
    yield from _run_fixture(_patch_more_points)


def test_H3_rerun_follows_actual_n(more_run):
    """§二.1 / §六.3: one more chloride and acid concentration -> primary fits, 6! permutations, 2^6 corners, windows all recomputed."""
    R = Inputs(more_run / "data")
    out = more_run / "out"
    rows = _main("slope_tests.csv", out)
    for test, ref in ((CL_TEST, R.cl_fit), (ACID_TEST, R.ac_fit)):
        r = _primary(rows, test)
        assert _close(_f(r["slope_mV_dec"]), ref["slope"]) and int(_f(r["n"])) == ref["n"], \
            f"{test}: slope {r['slope_mV_dec']} / n {r['n']} vs {ref['slope']} / {ref['n']}"
    vals = _pool(out)
    ext, tot, p = R.permutation()
    assert _has(vals, tot) and _has(vals, p), f"permutation not redone for n={len(R.ax)}: need {tot} permutations, p={p}"
    cs = R.corners()
    assert _has(vals, min(c["slope"] for c in cs)) and _has(vals, max(c["p"] for c in cs)), f"display-precision corners not redone for 2^{len(R.ax)}"
    miss = [f"{lo}-{hi}" for lo, hi, fit in R.windows() if not _has(vals, fit["slope"])]
    assert not miss, f"windows for n={len(R.x)} missing: {miss}"


def test_H4_rerun_invalid_row_kept(more_run):
    """§二.1 / §六.1: a cl_mM = 0 record is not silently dropped: kept in the main CSV with blank log10_a_cl, excluded from fits."""
    rows = _main("chloride_activity_corrected.csv", more_run / "out")
    zero = [r for r in rows if _f(r["cl_mM"]) == 0]
    assert len(zero) == 1, f"cl_mM=0 row must remain in chloride_activity_corrected.csv (found {len(zero)} of {len(rows)} rows)"
    assert _blank(zero[0]["log10_a_cl"]), f"log10_a_cl for cl_mM=0 must be blank, got {zero[0]['log10_a_cl']!r}"


def test_H5_rerun_left_submission_untouched(fresh_run, offset_run, more_run):
    """§六.3: reruns into another --out-dir do not modify /app/results."""
    h = hashlib.sha256()
    for p in sorted(RESULTS.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(RESULTS)).encode())
            h.update(p.read_bytes())
    assert h.hexdigest() == _results_hash(), "/app/results changed during reruns"


# ---------------------------------------------------------------- R: report (S1)

def test_R1_report_cites_results():
    """§七: complete report referencing result files / analysis keys and the primary numbers."""
    text = REPORT.read_text(encoding="utf-8")
    assert len(text) > 3000, f"report.md too short ({len(text)} chars)"
    for name in ("slope_tests", "analysis_checks"):
        assert name in text, f"report does not cite {name}"
    assert re.search(r"-?117\.\d", text) or re.search(r"-?118", text), "report does not state the primary chloride slope"
    assert re.search(r"4\.7\d?", text), "report does not state the acid slope"
