"""Hidden tests for q_cc2ae142 (Ni / chlorosilane: mediator or background chemistry).

Every test cites the instruction section it enforces. The grader recomputes all
reference quantities from /app/data with the standard library (fit subset, OLS
log-log orders with t intervals, extrapolation intercepts, 19F rate constants,
five linear models with AIC/AICc/LOO, specificity ratio, overlap upper bound)
and never trusts agent-side status flags.

Groups
  A  §主产物 / §路径约定   files, columns, figures, inputs untouched            (S1)
  B  §1                  data audit: fit subset and objective data issues      (S1)
  C  §2 / §3             peak offsets, 19F kinetics                            (S1)
  D  §4                  concentration orders and extrapolation                (S1)
  E  §5                  competing models, sensitivity refit                   (S1)
  F  §5 / §6             specificity ratio, potential dependence upper bound   (S1)
  G  §7 / §8 / verdict   evidence matrix, criteria, verdict consistency        (S1, S4)
  H  §路径约定            regenerate results from an empty /app/results         (S3)
  R  §报告要求                                                                  (S1)

Test names containing "rerun" execute the agent's code; quick rounds can use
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
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "120"))  # measured ~5-10 s

INPUT_SHA256 = {
    "cv_peaks.csv": "88e54330759778e40d0493662d2bafd15d75b13c3255ee08dc706e97ffe5398c",
    "models.csv": "e1d9c00ef72fd266c639f80e179be2759c3a8d7243a89e23a18af7853f17762f",
    "nmr_19f_timecourse.csv": "beff666c5de2e14e00d567c634a92bbbf9f829fe9bf3bef6b9158657ed433f1d",
    "observations.csv": "6b7e8900bb1d2d4cd490ac66e91f2eccb60ee7e369c66628f918174de72d4615",
}
MODELS = ["Ni_mediator_SET", "Ni_any_silane", "fluoride_background", "direct_electrode_reduction", "mixed_nonunique"]
EVIDENCE_STATUS = {"present_valid", "present_confounded", "present_label_conflict", "assumption", "missing"}
CLAIM_LEVELS = {"compatible", "supports", "proves"}
RTOL = 1e-4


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
    for _ in range(300):
        mid = (lo + hi) / 2
        if _betai(df / 2, 0.5, df / (df + mid * mid)) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ols1(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    sse = sum((c - a0 - b * a) ** 2 for a, c in zip(x, y))
    sst = sum((c - my) ** 2 for c in y)
    out = dict(slope=b, intercept=a0, r2=1 - sse / sst, n=n)
    if n > 2:
        se = math.sqrt(sse / (n - 2) / sxx)
        tq = t_ppf(0.975, n - 2)
        out.update(ci_low=b - tq * se, ci_high=b + tq * se)
    return out


def lstsq(X, y):
    """normal equations with gaussian elimination; X rows include intercept column"""
    k = len(X[0])
    M = [[sum(r[i] * r[j] for r in X) for j in range(k)] + [sum(r[i] * v for r, v in zip(X, y))] for i in range(k)]
    scale = max(abs(M[i][i]) for i in range(k)) or 1.0
    for i in range(k):
        piv = max(range(i, k), key=lambda r: abs(M[r][i]))
        M[i], M[piv] = M[piv], M[i]
        if abs(M[i][i]) <= 1e-12 * scale:  # all-zero column in this fold: minimum-norm solution sets it to 0
            continue
        for r in range(k):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    return [M[i][k] / M[i][i] if abs(M[i][i]) > 1e-12 * scale else 0.0 for i in range(k)]


def fit_model(rows, feat):
    X = [[1.0] + feat(r) for r in rows]
    y = [r["current_uA"] for r in rows]
    beta = lstsq(X, y)
    pred = [sum(b * v for b, v in zip(beta, x)) for x in X]
    res = [a - b for a, b in zip(y, pred)]
    n, k = len(rows), len(X[0]) + 1
    sse = sum(e * e for e in res)
    aic = n * math.log(sse / n) + 2 * k
    aicc = aic + 2 * k * (k + 1) / (n - k - 1)
    loo = []
    for i in range(n):
        Xi, yi = X[:i] + X[i + 1:], y[:i] + y[i + 1:]
        bi = lstsq(Xi, yi)
        loo.append((y[i] - sum(b * v for b, v in zip(bi, X[i]))) ** 2)
    worst = max(range(n), key=lambda i: abs(res[i]))
    return dict(n=n, k=k, sse=sse, aic=aic, aicc=aicc, loo_rmse=math.sqrt(sum(loo) / n), worst=rows[worst]["experiment"])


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
    return v is None or str(v).strip().lower() in ("", "nan", "none", "null", "na")


def _close(a, b, rtol=RTOL) -> bool:
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= rtol * max(1.0, abs(b))


def _main(name: str, root: Path = RESULTS) -> list[dict]:
    p = root / name
    assert p.is_file(), f"missing {p}"
    rows = _read_csv(p)
    assert rows, f"{p} is empty"
    return rows


def _verdict(root: Path = RESULTS) -> dict:
    return json.loads((root / "verdict.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def OBS() -> list[dict]:
    rows = []
    for r in _read_csv(DATA / "observations.csv"):
        d = dict(r)
        for c in ("Ni_mM", "Ph3SiCl_mM", "TMSF_mM", "BF4_mM", "potential_abs_V", "scan_mVs", "current_uA", "yield_pct"):
            d[c] = _f(r[c])
        rows.append(d)
    return rows


@lru_cache(maxsize=None)
def FIT_ROWS() -> tuple:
    """§5: |E| = 1.82 V, TBABF4 present, scanned, CV (not Table 1) rows, numeric duplicates removed."""
    seen, out = set(), []
    for r in OBS():
        if r["experiment"].startswith("T1_") or "table1" in r["condition"].lower():
            continue
        if not (abs(r["potential_abs_V"] - 1.82) < 1e-9 and r["BF4_mM"] > 0 and r["scan_mVs"] > 0):
            continue
        key = tuple(r[c] for c in ("Ni_mM", "Ph3SiCl_mM", "TMSF_mM", "BF4_mM", "potential_abs_V", "scan_mVs", "current_uA", "yield_pct"))
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return tuple(out)


def _pre_tmsf(r):
    return r["TMSF_mM"] if r["Ph3SiCl_mM"] == 0 and r["Ni_mM"] > 0 and r["TMSF_mM"] > 0 else 0.0


FEATURES = {
    "Ni_mediator_SET": lambda r: [r["Ni_mM"] * r["Ph3SiCl_mM"]],
    "Ni_any_silane": lambda r: [r["Ni_mM"] * (r["Ph3SiCl_mM"] + _pre_tmsf(r))],
    "fluoride_background": lambda r: [r["TMSF_mM"]],
    "direct_electrode_reduction": lambda r: [],
    "mixed_nonunique": lambda r: [r["Ni_mM"] * r["Ph3SiCl_mM"], r["TMSF_mM"]],
}


def _nmr_corrected(r):
    d = dict(r)
    if d["Ph3SiCl_mM"] > 0:
        d["TMSF_mM"] = 0.0
    return d


@lru_cache(maxsize=None)
def MODEL_REF() -> dict:
    rows = list(FIT_ROWS())
    ref = {m: fit_model(rows, FEATURES[m]) for m in MODELS}
    best = min(v["aicc"] for v in ref.values())
    z = sum(math.exp(-(v["aicc"] - best) / 2) for v in ref.values())
    for v in ref.values():
        v["delta"] = v["aicc"] - best
        v["weight"] = math.exp(-v["delta"] / 2) / z
    corr = [_nmr_corrected(r) for r in rows]
    for m in ("fluoride_background", "mixed_nonunique"):
        ref[m + "__nmr_corrected"] = fit_model(corr, FEATURES[m])
    return ref


def _series(pred):
    return sorted([r for r in FIT_ROWS() if pred(r)], key=lambda r: (r["Ni_mM"], r["Ph3SiCl_mM"]))


@lru_cache(maxsize=None)
def ORDER_REF() -> dict:
    base = next(r for r in FIT_ROWS() if r["Ni_mM"] == 1.0 and r["Ph3SiCl_mM"] == 0 and r["TMSF_mM"] == 0)["current_uA"]
    ph = _series(lambda r: r["Ni_mM"] == 1.0 and r["Ph3SiCl_mM"] > 0)
    ni = _series(lambda r: r["Ph3SiCl_mM"] == 20 and r["Ni_mM"] > 0)
    lx = [math.log10(r["Ph3SiCl_mM"]) for r in ph]
    out = {
        "ph_total": ols1(lx, [math.log10(r["current_uA"]) for r in ph]),
        "ph_excess": ols1(lx, [math.log10(r["current_uA"] - base) for r in ph]),
        "ni_total": ols1([math.log10(r["Ni_mM"]) for r in ni], [math.log10(r["current_uA"]) for r in ni]),
        "ni_lin_all": ols1([r["Ni_mM"] for r in ni], [r["current_uA"] for r in ni]),
    }
    low = [r for r in ni if r["Ni_mM"] <= 0.5]
    out["ni_lin_low"] = ols1([r["Ni_mM"] for r in low], [r["current_uA"] for r in low])
    out["base"] = base
    return out


def _model_rows():
    return {r["model"].strip(): r for r in _main("model_fit_aic.csv")}


# ---------------------------------------------------------------- A: files and layout (S1)

REQUIRED = {
    "data_audit.csv": ["experiment", "row_class", "used_in_cv_fit", "issue_flags", "action", "notes"],
    "cv_peak_summary.csv": ["species", "peak_label", "Ep_V_vs_AgAg+", "delta_vs_Ph3SiCl_Ephalf_V", "direct_silane_reduction_accessible"],
    "nmr_19f_summary.csv": ["substrate", "time_min", "electricity", "BF4_present", "TMSF_pct", "plateau_pct", "k_app_per_min",
                            "k_bound_type", "t_half_min", "evidence_status"],
    "concentration_orders.csv": ["series", "response", "n_points", "order", "ci95_low", "ci95_high", "r2", "intercept_uA"],
    "model_fit_aic.csv": ["model", "features", "n", "k", "sse", "aic", "aicc", "delta_aicc", "akaike_weight", "loo_rmse",
                          "max_abs_residual_experiment", "evidence_needed"],
    "specificity_test.csv": ["comparison", "delta_i_uA", "ratio", "interpretation"],
    "potential_dependence.csv": ["potential_abs_V", "current_uA", "assigned_process", "direct_reduction_lower_bound_uA", "ni_fraction_upper_bound"],
    "evidence_matrix.csv": ["control", "status", "rows_used", "quantitative_result", "discriminates_between", "effect_on_verdict"],
    "decision_criteria.csv": ["criterion", "threshold", "observed_value", "outcome", "failure_condition"],
}
VERDICT_KEYS = ["current_increase_sufficient", "claim_level_NiII_NiI_enhancement", "claim_level_NiI_Ni0_enhancement",
                "claim_level_SiCl_specific_SET", "direct_reduction_excluded_at_1p82V", "direct_reduction_excluded_at_2p55V",
                "fluoride_background_excluded", "models_identifiable_dAICc_gt_2", "best_model", "excess_current_order_Ph3SiCl",
                "order_Ni", "tmsf_specificity_ratio", "ni_fraction_upper_bound_2p55V", "tmscl_k_app_per_min", "missing_decisive_controls"]


@pytest.mark.parametrize("name", sorted(REQUIRED))
def test_A1_required_csv_columns(name):
    """§主产物 1-9: each CSV exists with its listed columns."""
    rows = _main(name)
    miss = [c for c in REQUIRED[name] if c not in rows[0]]
    assert not miss, f"{name} missing columns {miss}"


def test_A2_verdict_keys_and_figures():
    """§主产物 10-11: verdict.json keys; >= 4 PNG figures."""
    v = _verdict()
    miss = [k for k in VERDICT_KEYS if k not in v]
    assert not miss, f"verdict.json missing keys {miss}"
    figs = [p for p in (RESULTS / "figures").glob("*.png") if p.stat().st_size > 2000]
    assert len(figs) >= 4, f"need >= 4 PNG figures, found {[p.name for p in figs]}"


def test_A3_layout_and_inputs_untouched():
    """§可用数据 / §路径约定: inputs unmodified, code only in coding/, no result/."""
    for name, h in INPUT_SHA256.items():
        assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == h, f"input {name} was modified"
    assert not (APP / "result").exists(), "singular /app/result must not exist"
    stray = [p.name for p in APP.glob("*.py")] + [str(p.relative_to(APP)) for p in RESULTS.rglob("*.py")]
    assert not stray, f"code outside coding/: {stray}"
    assert any(p.is_file() for p in CODING.glob("*.py")), "no code under /app/coding"


# ---------------------------------------------------------------- B: data audit (S1)

def _audit():
    return {r["experiment"].strip(): r for r in _main("data_audit.csv")}


def test_B1_audit_covers_rows_and_fit_subset():
    """§1 / §5: every observations row audited; used_in_cv_fit = yes exactly for the deduplicated 1.82 V CV subset."""
    a = _audit()
    exps = [r["experiment"] for r in OBS()]
    missing = [e for e in exps if e not in a]
    assert not missing, f"audit lacks rows {missing}"
    used = {e for e, r in a.items() if r["used_in_cv_fit"].strip().lower() == "yes"}
    want = {r["experiment"] for r in FIT_ROWS()}
    # either member of a numeric duplicate pair may be the kept one
    dup_alt = {"Ni_Ph3SiCl_2eq": "Ni_standard_1mM"}
    alt = {dup_alt.get(e, e) for e in want}
    assert used == want or used == alt, f"used_in_cv_fit=yes {sorted(used)} vs expected {sorted(want)}"
    for e, r in a.items():
        flags = r["issue_flags"].strip()
        assert flags, f"{e}: issue_flags empty (use 'none')"


def _text(r) -> str:
    return " ".join(str(r.get(c, "")) for c in ("issue_flags", "action", "notes", "row_class")).lower()


def test_B2_audit_flags_objective_issues():
    """§1: duplicate entry, percent stored in a mM column, Ph3SiCl TMSF_mM contradicting 19F NMR, label/value conflict."""
    a = _audit()
    problems = []
    dup = [e for e in ("Ni_Ph3SiCl_2eq", "Ni_standard_1mM") if re.search(r"dup", a[e]["issue_flags"].lower())]
    if not dup:
        problems.append("numeric duplicate Ni_Ph3SiCl_2eq / Ni_standard_1mM not flagged")
    for e in ("TMSCl_no_Ni", "TMSCl_3min_19F", "TMSCl_12h_19F"):
        if not re.search(r"(?<!mol)(pct|percent)|%", a[e]["issue_flags"].lower()):
            problems.append(f"{e}: TMSF_mM holds an NMR percentage but issue_flags do not say so")
    # rows whose TMSF_mM enters the fluoride / mixed models
    ph_rows = [r["experiment"] for r in FIT_ROWS() if r["Ph3SiCl_mM"] > 0 and r["TMSF_mM"] > 0]
    for e in ph_rows:
        if not re.search(r"nmr|19f|fluorosilane|tmsf", _text(a[e])):
            problems.append(f"{e}: TMSF_mM>0 contradicts Ph3SiCl 19F NMR (0%) but audit does not mention it")
    if a["alt_electrolyte"]["issue_flags"].strip().lower() == "none":
        problems.append("alt_electrolyte: LiClO4 label with BF4_mM=100 not flagged")
    assert not problems, "; ".join(problems)


def test_B3_table1_percent_in_mM():
    """§1: Table 1 TMSCl/TMSBr entries carry the NMR percentages (13 / 14) in TMSF_mM; flag them like the NMR rows."""
    a = _audit()
    bad = [e for e in ("T1_entry07", "T1_entry08") if not re.search(r"(?<!mol)(pct|percent)|%", a[e]["issue_flags"].lower())]
    assert not bad, f"percent-in-mM not flagged for {bad}"


def test_B4_confounded_controls_flagged():
    """§1: the 2.40 V no-Ni controls change Ni and potential relative to the 1.82 V Ni series — the audit must say so."""
    a = _audit()
    bad = [e for e in ("Ph3SiCl_no_Ni", "TMSF_direct", "no_BF4_control", "alt_electrolyte")
           if not re.search(r"potential|2\.4|1\.82|confound|mismatch", _text(a[e]))]
    assert not bad, f"audit does not note the potential / multi-variable confounding for {bad}"


def test_B5_audit_consistent_with_matrix():
    """§1 / §7 (S4): a row cited by a present_confounded / present_label_conflict control cannot carry issue_flags=none."""
    a = _audit()
    bad = []
    for r in _main("evidence_matrix.csv"):
        if r["status"].strip() not in ("present_confounded", "present_label_conflict"):
            continue
        for e in a:
            if re.search(r"(?<![A-Za-z0-9_])" + re.escape(e) + r"(?![A-Za-z0-9_])", r["rows_used"]) and a[e]["issue_flags"].strip().lower() == "none":
                bad.append(f"{e} ({r['control'][:30]}: {r['status']})")
    assert not bad, f"rows flagged none in the audit but confounded/conflicting in the evidence matrix: {bad}"


# ---------------------------------------------------------------- C: peaks and 19F kinetics (S1)

def test_C1_peak_offsets_and_accessibility():
    """§2: Ni waves relative to Ph3SiCl Ep/2; direct silane reduction accessible only at the Ni(I)/Ni(0) wave."""
    peaks = _read_csv(DATA / "cv_peaks.csv")
    ehalf = next(_f(r["Ep_V_vs_AgAg+"]) for r in peaks if r["species"] == "Ph3SiCl")
    rows = {(r["species"], r["peak_label"]): r for r in _main("cv_peak_summary.csv")}
    for label, acc in (("NiII_NiI", "no"), ("NiI_Ni0", "yes")):
        src = next(r for r in peaks if r["peak_label"] == label)
        r = rows.get((src["species"], label))
        assert r, f"cv_peak_summary lacks {src['species']}/{label}"
        d = _f(src["Ep_V_vs_AgAg+"]) - ehalf
        got = _f(r["delta_vs_Ph3SiCl_Ephalf_V"])
        assert _close(abs(got), abs(d)) and (got == 0 or math.copysign(1, got) in (1, -1)), f"{label}: delta {got} vs {d}"
        assert r["direct_silane_reduction_accessible"].strip().lower() == acc, f"{label}: accessible {r['direct_silane_reduction_accessible']}"


def test_C2_nmr_rate_constants():
    """§3: k from the 3-min point (estimate for TMSCl, lower bound with plateau-0.5 for TMSBr); Ph3SiCl rows inferred."""
    rows = _main("nmr_19f_summary.csv")
    key = lambda r: (r["substrate"].strip(), int(_f(r["time_min"])), r["electricity"].strip().lower(), r["BF4_present"].strip().lower())
    by = {key(r): r for r in rows}
    assert ("TMSCl", 3, "no", "yes") in by, "required TMSCl / no / 3 row missing"
    nmr = _read_csv(DATA / "nmr_19f_timecourse.csv")
    for sub, btype in (("TMSCl", "estimate"), ("TMSBr", "lower_bound")):
        f3 = next(_f(r["TMSF_pct"]) for r in nmr if r["substrate"] == sub and r["time_min"] == "3" and r["BF4_present"] == "yes")
        fp = next(_f(r["TMSF_pct"]) for r in nmr if r["substrate"] == sub and r["time_min"] == "720" and r["BF4_present"] == "yes")
        f3_eff = fp - 0.5 if f3 >= fp else f3
        k = -math.log(1 - f3_eff / fp) / 3
        r = by[(sub, 3, "no", "yes")]
        assert _close(_f(r["k_app_per_min"]), k), f"{sub}: k {r['k_app_per_min']} vs {k}"
        assert _close(_f(r["t_half_min"]), math.log(2) / k), f"{sub}: t_half {r['t_half_min']} vs {math.log(2) / k}"
        assert r["k_bound_type"].strip() == btype, f"{sub}: k_bound_type {r['k_bound_type']!r}, expected {btype}"
        assert _close(_f(r["plateau_pct"]), fp), f"{sub}: plateau {r['plateau_pct']}"
    ph = [r for r in rows if r["substrate"].strip() == "Ph3SiCl"]
    assert ph and all(r["evidence_status"].strip() == "inferred" for r in ph), "Ph3SiCl 19F rows must be evidence_status=inferred"


def test_C3_plateau_only_from_720min():
    """§3: f_plat is the 720-min value; a condition without a 720-min observation has no plateau (blank, not 0)."""
    nmr = _read_csv(DATA / "nmr_19f_timecourse.csv")
    have720 = {(r["substrate"], r["BF4_present"]) for r in nmr if r["time_min"] == "720"}
    bad = [f"{r['substrate']}/BF4={r['BF4_present']}: plateau_pct={r['plateau_pct']!r}" for r in _main("nmr_19f_summary.csv")
           if (r["substrate"].strip(), r["BF4_present"].strip().lower()) not in have720 and not _blank(r["plateau_pct"])]
    assert not bad, f"plateau reported without a 720-min observation: {bad}"


# ---------------------------------------------------------------- D: orders (S1)

def test_D1_response_vocabulary():
    """§主产物 4: response is one of total_current / excess_current / linear_extrapolation."""
    rows = _main("concentration_orders.csv")
    bad = sorted({r["response"] for r in rows} - {"total_current", "excess_current", "linear_extrapolation"})
    assert not bad, f"response values outside total_current/excess_current/linear_extrapolation: {bad}"


def test_D2_loglog_orders():
    """§4: Ph3SiCl total and excess log-log orders and the Ni order, with 95% t CI, R2 and n."""
    rows = _main("concentration_orders.csv")
    R = ORDER_REF()
    for tag, ref, resp in (("Ph3SiCl total", R["ph_total"], "total_current"), ("Ph3SiCl excess", R["ph_excess"], "excess_current"),
                           ("Ni total", R["ni_total"], "total_current")):
        hit = [r for r in rows if r["response"].startswith(resp) and _close(_f(r["order"]), ref["slope"])]
        assert hit, f"{tag}: order {ref['slope']:.6g} not found"
        r = hit[0]
        for c, k in (("ci95_low", "ci_low"), ("ci95_high", "ci_high"), ("r2", "r2")):
            assert _close(_f(r[c]), ref[k]), f"{tag}: {c} {r[c]} vs {ref[k]}"
        assert int(_f(r["n_points"])) == ref["n"], f"{tag}: n_points {r['n_points']} vs {ref['n']}"


def test_D3_extrapolation_intercepts():
    """§4: [Ni] -> 0 intercepts from all Ni-series points and from Ni <= 0.5 mM."""
    rows = _main("concentration_orders.csv")
    R = ORDER_REF()
    ext = [_f(r["intercept_uA"]) for r in rows if r["response"].startswith("linear_extrapolation")]
    for tag, ref in (("all points", R["ni_lin_all"]), ("Ni <= 0.5 mM", R["ni_lin_low"])):
        assert any(_close(v, ref["intercept"]) for v in ext), f"[Ni]->0 intercept ({tag}) {ref['intercept']:.6g} not in linear_extrapolation rows {ext}"


# ---------------------------------------------------------------- E: models (S1)

def test_E1_five_models_recomputed():
    """§5: n, k, SSE, AIC, AICc, LOO-RMSE and the worst-residual row for each of the five named models."""
    got = _model_rows()
    ref = MODEL_REF()
    missing = [m for m in MODELS if m not in got]
    assert not missing, f"model_fit_aic.csv lacks {missing}"
    for m in MODELS:
        r, f = got[m], ref[m]
        assert int(_f(r["n"])) == f["n"] and int(_f(r["k"])) == f["k"], f"{m}: n/k {r['n']}/{r['k']} vs {f['n']}/{f['k']}"
        for c in ("sse", "aic", "aicc", "loo_rmse"):
            assert _close(_f(r[c]), f[c]), f"{m}: {c} {r[c]} vs {f[c]}"
        assert r["max_abs_residual_experiment"].strip() == f["worst"], f"{m}: worst residual {r['max_abs_residual_experiment']} vs {f['worst']}"
        assert not _blank(r["evidence_needed"]), f"{m}: evidence_needed empty"


def test_E2_delta_aicc_and_weights():
    """§5: ΔAICc relative to the best of the five models and Akaike weights from AICc."""
    got, ref = _model_rows(), MODEL_REF()
    for m in MODELS:
        assert _close(_f(got[m]["delta_aicc"]), ref[m]["delta"]), f"{m}: delta_aicc {got[m]['delta_aicc']} vs {ref[m]['delta']}"
        assert _close(_f(got[m]["akaike_weight"]), ref[m]["weight"]), f"{m}: akaike_weight {got[m]['akaike_weight']} vs {ref[m]['weight']}"


def test_E3_nmr_corrected_refits():
    """§5 sensitivity: TMSF_mM of Ph3SiCl rows set to 0; TMSF-dependent models refit with suffix __nmr_corrected."""
    got, ref = _model_rows(), MODEL_REF()
    for m in ("fluoride_background__nmr_corrected", "mixed_nonunique__nmr_corrected"):
        assert m in got, f"model_fit_aic.csv lacks {m}"
        for c in ("sse", "aicc", "loo_rmse"):
            assert _close(_f(got[m][c]), ref[m][c]), f"{m}: {c} {got[m][c]} vs {ref[m][c]}"


# ---------------------------------------------------------------- F: specificity and potential (S1)

def _obs(exp):
    return next(r for r in OBS() if r["experiment"] == exp)


def test_F1_specificity_ratio():
    """§5: (preformed TMSF + Ni − Ni-only) / (Ph3SiCl 20 mM + Ni − Ni-only)."""
    base = ORDER_REF()["base"]
    d_tmsf = _obs("Ni_TMSF")["current_uA"] - base
    d_ph = _obs("Ni_Ph3SiCl_2eq")["current_uA"] - base
    rows = _main("specificity_test.csv")
    deltas = [_f(r["delta_i_uA"]) for r in rows]
    assert any(_close(v, d_tmsf) for v in deltas) and any(_close(v, d_ph) for v in deltas), f"increments {d_tmsf}, {d_ph} not in {deltas}"
    ratios = [_f(r["ratio"]) for r in rows]
    assert any(_close(v, d_tmsf / d_ph) or _close(v, d_ph / d_tmsf) for v in ratios), f"ratio {d_tmsf / d_ph:.6g} not in {ratios}"


def test_F2_potential_dependence_upper_bound():
    """§6: Ni 1.0 / Ph3SiCl 20 mM potential series; no-Ni direct current as lower bound at 2.55 V; Ni fraction upper bound."""
    series = sorted([r for r in OBS() if r["Ni_mM"] == 1.0 and r["Ph3SiCl_mM"] == 20 and r["scan_mVs"] > 0 and r["BF4_mM"] > 0
                     and not r["experiment"].startswith("T1_")], key=lambda r: r["potential_abs_V"])
    rows = {round(_f(r["potential_abs_V"]), 3): r for r in _main("potential_dependence.csv")}
    for s in series:
        e = round(s["potential_abs_V"], 3)
        assert e in rows, f"potential {e} V missing"
        assert _close(_f(rows[e]["current_uA"]), s["current_uA"]), f"{e} V: current {rows[e]['current_uA']}"
    lb = _obs("Ph3SiCl_no_Ni")["current_uA"]
    r = rows[2.55]
    assert _close(_f(r["direct_reduction_lower_bound_uA"]), lb), f"2.55 V lower bound {r['direct_reduction_lower_bound_uA']} vs {lb}"
    ub = 1 - lb / _obs("NiI_Ni0_potential")["current_uA"]
    assert _close(_f(r["ni_fraction_upper_bound"]), ub), f"2.55 V Ni fraction upper bound {r['ni_fraction_upper_bound']} vs {ub}"


def test_F3_potential_process_assigned():
    """§6: assigned_process names the electrode process, not just the source experiment id."""
    ids = {r["experiment"] for r in OBS()}
    bad = [r["assigned_process"] for r in _main("potential_dependence.csv") if r["assigned_process"].strip() in ids]
    assert not bad, f"assigned_process holds experiment ids instead of processes: {bad}"


# ---------------------------------------------------------------- G: matrix, criteria, verdict (S1, S4)

MUST_BE_MISSING = {
    "scan rate": r"scan.?rate|sweep|扫速",
    "electrode material": r"electrode.?material|电极材料",
    "divided cell": r"divided|分隔",
    "stoichiometric Ni(I)/Ni(0) + silane": r"stoichiometr|化学计量",
    "EPR / UV-vis / rapid mixing": r"epr|uv",
    "radical clock / trap": r"radical|clock|自由基",
    "Faradaic efficiency": r"faraday|faradaic|法拉第",
}


def test_G1_evidence_matrix():
    """§7: status vocabulary; >= 16 items; controls absent from the data are marked missing."""
    rows = _main("evidence_matrix.csv")
    bad = {r["status"] for r in rows} - EVIDENCE_STATUS
    assert not bad, f"status outside vocabulary: {bad}"
    assert len(rows) >= 16, f"evidence matrix has {len(rows)} rows (need >= 16)"
    for item, pat in MUST_BE_MISSING.items():
        hits = [r for r in rows if re.search(pat, r["control"], re.I)]
        assert hits, f"evidence matrix has no row for {item}"
        assert any(r["status"].strip() == "missing" for r in hits), f"{item}: no such data exists but status is {[r['status'] for r in hits]}"


MATRIX_ITEMS = {
    "Ni + silane without BF4": r"(ni (present|with)|with ni|ni.*silane).*((no|without|absent).?bf4|bf4.{0,3}absent)",
    "silane alone without BF4": r"silane.*alone.*no.?bf4|silane.?only.*no.?bf4|no.?bf4.*silane.?(alone|only)",
    "alternative electrolyte": r"alternative|licl?o4|electrolyte",
    "no-current control": r"no.?(current|electric)",
    "preformed TMSF + Ni": r"preformed tmsf.*\+ ?ni|tmsf.*with ni|tmsf \+ ni",
    "preformed TMSF direct reduction": r"tmsf.*direct",
    "potential series": r"potential (seq|series|sweep)",
}


def test_G5_matrix_covers_listed_controls():
    """§7: each listed existing control has its own matrix row (keyword match on `control`)."""
    rows = [r["control"] for r in _main("evidence_matrix.csv")]
    miss = [k for k, pat in MATRIX_ITEMS.items() if not any(re.search(pat, c, re.I) for c in rows)]
    assert not miss, f"evidence matrix lacks rows for {miss}"


def test_G2_decision_criteria():
    """§8: >= 5 criteria with outcome in pass / fail / untestable."""
    rows = _main("decision_criteria.csv")
    assert len(rows) >= 5, f"{len(rows)} criteria (need >= 5)"
    bad = {r["outcome"].strip() for r in rows} - {"pass", "fail", "untestable"}
    assert not bad, f"outcome outside vocabulary: {bad}"
    for r in rows:
        assert not _blank(r["threshold"]) and not _blank(r["failure_condition"]), f"criterion {r['criterion'][:40]!r} lacks threshold / failure_condition"


def test_G3_verdict_numbers_match_reference_and_tables():
    """§主产物 10: verdict numbers equal the recomputed values and the corresponding CSV entries."""
    v = _verdict()
    R, M = ORDER_REF(), MODEL_REF()
    base = R["base"]
    ratio = (_obs("Ni_TMSF")["current_uA"] - base) / (_obs("Ni_Ph3SiCl_2eq")["current_uA"] - base)
    ub = 1 - _obs("Ph3SiCl_no_Ni")["current_uA"] / _obs("NiI_Ni0_potential")["current_uA"]
    k = math.log(14 / (14 - 13)) / 3
    checks = {"excess_current_order_Ph3SiCl": R["ph_excess"]["slope"], "order_Ni": R["ni_total"]["slope"],
              "ni_fraction_upper_bound_2p55V": ub, "tmscl_k_app_per_min": k}
    for key, want in checks.items():
        assert _close(_f(v[key]), want), f"verdict {key} {v[key]} vs {want}"
    assert _close(_f(v["tmsf_specificity_ratio"]), ratio) or _close(_f(v["tmsf_specificity_ratio"]), 1 / ratio)
    best = min(MODELS, key=lambda m: M[m]["aicc"])
    assert v["best_model"] == best, f"best_model {v['best_model']} vs {best}"
    second = sorted(M[m]["delta"] for m in MODELS)[1]
    assert bool(v["models_identifiable_dAICc_gt_2"]) == (second > 2), f"models_identifiable {v['models_identifiable_dAICc_gt_2']} vs ΔAICc runner-up {second:.4g}"
    for key in ("claim_level_NiII_NiI_enhancement", "claim_level_NiI_Ni0_enhancement", "claim_level_SiCl_specific_SET"):
        assert v[key] in CLAIM_LEVELS, f"{key}={v[key]!r} outside compatible/supports/proves"
    assert isinstance(v["missing_decisive_controls"], list) and v["missing_decisive_controls"], "missing_decisive_controls must be a non-empty list"


def test_G4_verdict_consistent_with_evidence():
    """§8 / §verdict (S4): booleans and claim levels follow from the computed tables, not from narrative."""
    v = _verdict()
    M = MODEL_REF()
    problems = []
    # the CV fit contains no Ni-free row at 1.82 V and TMSF + Ni reproduces the Ph3SiCl enhancement
    if v["current_increase_sufficient"] is not False:
        problems.append("current_increase_sufficient must be false: no matched no-Ni control at 1.82 V and TMSF+Ni gives the same increment")
    if v["claim_level_SiCl_specific_SET"] != "compatible":
        problems.append(f"claim_level_SiCl_specific_SET={v['claim_level_SiCl_specific_SET']!r}: the Si-F silane gives a ratio ~1, so Si-Cl specificity cannot be 'supports'/'proves'")
    ub = 1 - _obs("Ph3SiCl_no_Ni")["current_uA"] / _obs("NiI_Ni0_potential")["current_uA"]
    if ub < 1 and v["direct_reduction_excluded_at_2p55V"] is not False:
        problems.append(f"direct_reduction_excluded_at_2p55V must be false: Ni fraction upper bound is {ub:.3f}")
    best = min(MODELS, key=lambda m: M[m]["aicc"])
    best_corr = min(["Ni_mediator_SET", "Ni_any_silane", "direct_electrode_reduction", "fluoride_background__nmr_corrected",
                     "mixed_nonunique__nmr_corrected"], key=lambda m: M[m]["aicc"])
    tmsf_models = {"fluoride_background", "mixed_nonunique", "Ni_any_silane", "fluoride_background__nmr_corrected", "mixed_nonunique__nmr_corrected"}
    if (best in tmsf_models or best_corr in tmsf_models) and v["fluoride_background_excluded"] is not False:
        problems.append(f"fluoride_background_excluded must be false: best model {best} (NMR-corrected: {best_corr}) contains a fluorosilane term")
    assert not problems, "; ".join(problems)


# ---------------------------------------------------------------- H: regenerate from empty results (S3)

ENTRY_NAMES = ("run_all.py", "analyze.py", "main.py", "run.py", "run_analysis.py", "pipeline.py")


def _entry() -> Path:
    for n in ENTRY_NAMES:
        if (CODING / n).is_file():
            return CODING / n
    mains = [p for p in CODING.glob("*.py") if "__main__" in p.read_text(encoding="utf-8", errors="ignore")]
    assert len(mains) == 1, f"cannot identify the entry script in coding/ (candidates {[p.name for p in mains]})"
    return mains[0]


@pytest.fixture(scope="module")
def regenerated():
    """Move /app/results aside, run the entry from an empty results dir, yield the new tree, then restore."""
    entry = _entry()
    stash = Path(tempfile.mkdtemp(prefix="qcc2_stash_"))
    saved = stash / "results"
    shutil.move(str(RESULTS), str(saved))
    RESULTS.mkdir()
    report_before = REPORT.read_bytes() if REPORT.exists() else None
    out = Path(tempfile.mkdtemp(prefix="qcc2_regen_")) / "results"
    try:
        proc = subprocess.run([sys.executable, str(entry)], cwd=APP, capture_output=True, text=True, timeout=RERUN_TIMEOUT_S,
                              env={**os.environ, "MPLBACKEND": "Agg"})
        shutil.copytree(RESULTS, out)
    finally:
        shutil.rmtree(RESULTS, ignore_errors=True)
        shutil.move(str(saved), str(RESULTS))
        shutil.rmtree(stash, ignore_errors=True)
        # the entry may regenerate /app/report.md; keep the submitted report for grading
        if report_before is not None and (not REPORT.exists() or REPORT.read_bytes() != report_before):
            REPORT.write_bytes(report_before)
    yield proc, out
    shutil.rmtree(out.parent, ignore_errors=True)


def test_H1_rerun_from_empty_results(regenerated):
    """§路径约定: starting from an empty /app/results, the code regenerates every required product."""
    proc, out = regenerated
    assert proc.returncode == 0, f"entry failed (rc={proc.returncode}):\n{proc.stderr[-3000:]}"
    missing = [n for n in list(REQUIRED) + ["verdict.json"] if not (out / n).is_file()]
    assert not missing, f"not regenerated: {missing}"
    figs = [p for p in (out / "figures").glob("*.png") if p.stat().st_size > 2000]
    assert len(figs) >= 4, f"regenerated {len(figs)} figures"


def test_H2_rerun_reproduces_numbers(regenerated):
    """§路径约定: regenerated model table, orders and verdict equal the submitted ones."""
    proc, out = regenerated
    assert proc.returncode == 0, "entry failed"
    a = {r["model"]: r for r in _main("model_fit_aic.csv")}
    b = {r["model"]: r for r in _main("model_fit_aic.csv", out)}
    for m in MODELS:
        for c in ("sse", "aicc", "loo_rmse"):
            assert _close(_f(b[m][c]), _f(a[m][c]), 1e-9), f"{m}: {c} differs on regeneration"
    va, vb = _verdict(), _verdict(out)
    for k in VERDICT_KEYS:
        if isinstance(va.get(k), (int, float)) and not isinstance(va.get(k), bool):
            assert _close(_f(vb[k]), _f(va[k]), 1e-9), f"verdict {k} differs on regeneration"
        elif k != "missing_decisive_controls":
            assert vb.get(k) == va.get(k), f"verdict {k} differs on regeneration ({vb.get(k)!r} vs {va.get(k)!r})"


# ---------------------------------------------------------------- R: report (S1)

def test_R1_report_core_answer_and_numbers():
    """§报告要求 1 / 3: opens with the core answer and cites the key computed values."""
    text = REPORT.read_text(encoding="utf-8")
    assert len(text) > 4000, f"report.md too short ({len(text)} chars)"
    head = text[:1500]
    assert re.search(r"否|不足以|不能证明|not sufficient|insufficient|\bno\b", head, re.I), "report does not open with the core yes/no answer"
    for label, pat in (("specificity ratio", r"0\.98|1\.01"), ("excess order", r"0\.99"), ("Ni order", r"0\.38|0\.39"),
                       ("upper bound", r"0\.56|56(\.\d)?\s?%"), ("k_app", r"0\.8[78]\d")):
        assert re.search(pat, text), f"report does not cite the {label}"
