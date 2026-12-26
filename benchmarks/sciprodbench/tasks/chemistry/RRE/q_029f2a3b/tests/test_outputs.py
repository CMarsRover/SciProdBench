"""Hidden tests for q_029f2a3b (hard-carbon early plateau: model comparison and evidence limits).

Every test cites the instruction section it enforces. The grader recomputes its
own references (stdlib only) and never trusts agent-side ok / pass flags.
EIS reference optima (M1 / M2 / MC per SOC) were computed once on the fixed
inputs with a 200-start log-tau least-squares search and are hard-coded below.

Groups
  A  §一 / §八 / §8.3   audit, file layout, required columns, inputs untouched  (S1)
  B  §二               GITT proxy, stages, log decomposition, boundary checks  (S1)
  C  §三               EIS models, DRT, identifiability evidence              (S1)
  D  §四               Arrhenius main fit, prefactor check, leave-one-out      (S1)
  E  §五               EIS-SAXS-GITT join and association robustness          (S1)
  F  §六               synthetic method validation                             (S1)
  H  §8.3              reruns of analyze.py in an isolated copy                (S2, S3)
  R  §九               report                                                   (S1)

Test names containing "rerun" execute analyze.py; quick rounds can use
`-k "not rerun"`.

Alignment with the instruction (which fixes formulas but not column names,
effect sizes, metric spellings or print precision): neutral EIS components are
found by name or, failing that, by value; numbers computed by a formula the
instruction states are compared at rtol 1e-4 (copied input values stay strict);
association accepts Pearson or Spearman; fit residuals may be given as fitted
values or as residuals; M1 / MC fit error may be SSE, RMSE, relative error or
modulus-weighted chi-square.
"""
from __future__ import annotations

import cmath
import csv
import hashlib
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

csv.field_size_limit(sys.maxsize)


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
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "900"))  # reference ~18 s per run on 2 CPUs; agent pipelines with multi-start fits measured ~640 s, so 900 s per rerun (three reruns fit the 3000 s verifier)

KB = 8.617333262145e-5
INPUT_SHA256 = {
    "eis.csv": "0c4633bba14885b77484c1a234eeb49bf6cccbef41d5f5178b9ec7a0353678d6",
    "gitt.csv": "dd3bcc0a3d4e93cdace22bb1460660ead9e0db81fa4715e53ce649a3fb8aff86",
    "saxs.csv": "600e8c4ce394fc5ae5e1e7a2468c02838935ebba1950be3832635eb58b0cab79",
    "temperature.csv": "7ccc25b1c6f6e58b65342f15ae86ed92e9f193fbec921a94022987d9a3227ac9",
}
SOCS = (0.1, 0.25, 0.45, 0.62, 0.82)
# (Rs, R_fast, tau_fast, R_slow, tau_slow), global M2 optimum per SOC
M2_REF = {
    0.1: (5.000000883, 18.00001239, 0.0002000003321, 22.00000473, 0.07200030072),
    0.25: (5.000041273, 19.99994079, 0.0002000007883, 27.99996236, 0.08999967472),
    0.45: (5.000012501, 23.00001765, 0.0002000006744, 55.00000227, 0.1140001357),
    0.62: (5.000010034, 24.99999686, 0.000200000354, 92.00001467, 0.1343999631),
    0.82: (5.000000389, 27.99997766, 0.0001999995446, 140.0000506, 0.158399969),
}
M1_SSE = {0.1: 382.842, 0.25: 483.377, 0.45: 653.668, 0.62: 784.478, 0.82: 1001.06}
MC_SSE = {0.1: 100.917, 0.25: 152.39, 0.45: 420.751, 0.62: 665.862, 0.82: 880.574}
# modulus-weighted optimum, sum |Z_fit - Z|^2 / |Z|^2 (offline, 400 random starts, two seeds agree)
M1_CHI2_MOD = {0.1: 0.394112, 0.25: 0.468962, 0.45: 0.819225, 0.62: 1.14142, 0.82: 1.36838}
MC_CHI2_MOD = {0.1: 0.326367, 0.25: 0.389193, 0.45: 0.508239, 0.62: 0.601995, 0.82: 0.702171}
FORMULA_RTOL = 1e-4  # agent-printed values of formulas the instruction fixes
STAGES = {"early_plateau", "slope_or_desodiated"}
VALIDATION = {
    "separated_rc": ("M2", dict(Rs=3.0, R1=10.0, tau1=1e-3, R2=30.0, tau2=1.0)),
    "coincident_rc": ("M2", dict(Rs=3.0, R1=10.0, tau1=0.1, R2=30.0, tau2=0.1)),
    "single_broad_process": ("MC", dict(Rs=3.0, R=40.0, tau=0.1, alpha=0.8)),
}
SEEDS = (17, 29, 43)


# ---------------------------------------------------------------- helpers

def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(val, default=float("nan")) -> float:
    if val is None:
        return default
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    s = str(val).strip()
    if not s:
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _blank(val) -> bool:
    return val is None or str(val).strip() == "" or str(val).strip().lower() in ("nan", "none", "null")


def _close(a, b, rtol=1e-6, atol=1e-12) -> bool:
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= atol + rtol * abs(b)


def _soc_key(v) -> float:
    return round(_f(v), 6)


def _col(rows: list[dict], *need: str, avoid: tuple = ()) -> str | None:
    """First column whose lower-cased name contains every token in `need` and none in `avoid`."""
    if not rows:
        return None
    for c in rows[0]:
        lc = c.lower()
        if all(t in lc for t in need) and not any(t in lc for t in avoid):
            return c
    return None


def _z_m2(w, Rs, R1, t1, R2, t2):
    return Rs + R1 / (1 + 1j * w * t1) + R2 / (1 + 1j * w * t2)


def _z_mc(w, Rs, R, t, a):
    return Rs + R / (1 + (1j * w * t) ** a)


def _pearson(x, y) -> float:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def _ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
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


def _spearman(x, y) -> float:
    return _pearson(_ranks(x), _ranks(y))


def _ols(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sum((a - mx) ** 2 for a in x)
    return b, my - b * mx


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=None)
def _inputs():
    return {name: _read_csv(DATA / name) for name in INPUT_SHA256}


def _proxy(r) -> float:
    return (float(r["delta_es_V"]) / float(r["delta_et_V"])) ** 2 / float(r["pulse_s"])


def _main(name: str, root: Path = RESULTS) -> list[dict]:
    p = root / name
    assert p.is_file(), f"missing {p}"
    rows = _read_csv(p)
    assert rows, f"{p} is empty"
    return rows


@lru_cache(maxsize=None)
def _checks() -> list[dict]:
    return _main("analysis_checks.csv")


def _numeric_values(rows: list[dict], cols=("value",)) -> list[float]:
    out = []
    for r in rows:
        for c in cols:
            v = _f(r.get(c))
            if math.isfinite(v):
                out.append(v)
    return out


def _has_value(values: list[float], target: float, rtol: float) -> bool:
    return any(_close(v, target, rtol) for v in values)


_ASSIGNED = ("sei_tau_s", "pore_r_arc_ohm")


_RS_NAMES = ("rs_ohm", "rs", "r_s_ohm", "r0_ohm", "rs_fit_ohm", "r_s", "rs_fit")


def _neutral_by_name(rows, need_rs=True):
    c_tf = _col(rows, "fast", "tau")
    c_ts = _col(rows, "slow", "tau")
    c_rf = _col(rows, "fast", "r_", avoid=("tau", "rel", "frac", "share"))
    c_rs = _col(rows, "slow", "r_", avoid=("tau", "rel", "frac", "share"))
    c_rs0 = next((c for c in rows[0] if c.lower() in _RS_NAMES), None)
    cols = (c_rs0, c_rf, c_tf, c_rs, c_ts)
    if not need_rs:
        cols = (None,) + cols[1:]
        return cols if all(cols[1:]) else None
    return cols if all(cols) else None


def _neutral_by_value(rows, comps=range(5)):
    """The instruction names no columns ('fast_process、slow_process 等'): find, per component, the numeric
    column (other than the assignment columns) closest to the M2 optimum, within 1e-3 at every SOC."""
    by = {_soc_key(r["soc"]): r for r in rows}
    if not set(SOCS) <= set(by):
        return None
    cols = [None] * 5
    for i in comps:
        best = None
        for c in rows[0]:
            if not c or c.lower() in _ASSIGNED or c in cols:
                continue
            dev = [abs(_f(by[s].get(c)) / M2_REF[s][i] - 1) for s in SOCS]
            if all(math.isfinite(d) and d <= 1e-3 for d in dev) and (best is None or max(dev) < best[0]):
                best = (max(dev), c)
        if best is None:
            return None
        cols[i] = best[1]
    return tuple(cols)


def _aux_rs(root: Path = RESULTS):
    """§8.1 asks the partition table for the neutral R / tau only ('模型参数……应可从辅助结果复核'): Rs may
    sit in an auxiliary results table, as an Rs-named column holding the M2 optimum at every SOC (rows
    filtered by the table's model column when it has one). Returns (relpath, column, model_col, model)."""
    for p, rows in _all_csv_rows(root):
        if not rows or p.name == "eis_time_constant_partition.csv" or "soc" not in rows[0]:
            continue
        rs_cols = [c for c in rows[0] if c and c.lower() in _RS_NAMES]
        if not rs_cols:
            continue
        mcol = next((c for c in rows[0] if c.lower() in ("model", "selected_model", "model_id", "candidate_model")), None)
        for mval in (sorted({r[mcol] for r in rows}) if mcol else [None]):
            sub = [r for r in rows if mcol is None or r[mcol] == mval]
            by = {}
            for r in sub:
                by.setdefault(_soc_key(r["soc"]), r)
            if not set(SOCS) <= set(by):
                continue
            for c in rs_cols:
                dev = [abs(_f(by[s].get(c)) / M2_REF[s][0] - 1) for s in SOCS]
                if all(math.isfinite(d) and d <= 1e-3 for d in dev):
                    return (str(p.relative_to(root)), c, mcol, mval)
    return None


@lru_cache(maxsize=None)
def _neutral_cols() -> tuple:
    """Neutral-component columns of the submitted partition table (reruns reuse the same names). Rs may
    instead be a ('aux', relpath, column, model_col, model) reference into an auxiliary results table."""
    rows = _main("eis_time_constant_partition.csv")
    # value first (a table may also hold DRT-derived fast/slow columns), then names
    cols = _neutral_by_value(rows) or _neutral_by_name(rows)
    if not cols:
        four = _neutral_by_value(rows, range(1, 5)) or _neutral_by_name(rows, need_rs=False)
        aux = _aux_rs() if four else None
        cols = (("aux",) + aux,) + four[1:] if aux else None
    assert cols, ("neutral component columns not found: need fast/slow (or 1/2) R and tau in the partition table, "
                  "named with fast/slow or holding the M2 optimum, plus Rs there or in an auxiliary results table; "
                  f"columns={list(rows[0])}")
    return cols


def _neutral(rows: list[dict], root: Path = RESULTS) -> dict[float, tuple]:
    """Map soc -> (Rs, R_fast, tau_fast, R_slow, tau_slow) read from neutral component columns."""
    cols = _neutral_cols()
    missing = [c for c in cols if isinstance(c, str) and c not in rows[0]]
    assert not missing, f"neutral component columns {missing} missing; columns={list(rows[0])}"
    rs_aux = {}
    if isinstance(cols[0], tuple):
        _, rel, c, mcol, mval = cols[0]
        for r in _main(rel, root):
            if mcol is None or r.get(mcol) == mval:
                rs_aux.setdefault(_soc_key(r["soc"]), _f(r.get(c)))
    out = {}
    for r in rows:
        s = _soc_key(r["soc"])
        rs = rs_aux.get(s, float("nan")) if isinstance(cols[0], tuple) else _f(r[cols[0]])
        out[s] = (rs,) + tuple(_f(r[c]) for c in cols[1:])
    return out


def _eis_spectra(eis_rows):
    spec = {}
    for r in eis_rows:
        spec.setdefault(_soc_key(r["soc"]), []).append(
            (2 * math.pi * float(r["freq_hz"]), float(r["zreal"]) - 1j * float(r["minus_zimag"])))
    return spec


def _all_csv_rows(root: Path = RESULTS):
    for p in sorted(root.rglob("*.csv")):
        try:
            yield p, _read_csv(p)
        except (UnicodeDecodeError, csv.Error):
            continue


# ---------------------------------------------------------------- A: audit and layout (S1)

MAIN_COLUMNS = {
    "gitt_diffusion_proxy.csv": ["soc", "D_Na_cm2_s", "stage", "gitt_proxy_sinv", "D_over_L2_sinv", "D_status", "stage_status"],
    "eis_time_constant_partition.csv": ["soc", "sei_tau_s", "pore_R_arc_ohm", "selected_model", "fit_error", "fit_status",
                                        "identifiability_status", "assignment_status"],
    "activation_energy.csv": ["mechanism", "Ea_eV", "n_temperatures", "intercept", "slope", "fit_status"],
    "eis_saxs_join.csv": ["soc", "saxs_cluster_signal", "saxs_density_delta", "match_type", "match_status", "comparability_status"],
}


@pytest.mark.parametrize("name", sorted(MAIN_COLUMNS))
def test_A1_main_csv_required_columns(name):
    """§8.1: the four main CSVs exist with every listed column."""
    rows = _main(name)
    missing = [c for c in MAIN_COLUMNS[name] if c not in rows[0]]
    assert not missing, f"{name} missing columns {missing}; has {list(rows[0])}"


def test_A2_auxiliary_outputs():
    """§8.2: audit, checks, validation, metadata files and at least two figures."""
    for name in ("data_audit.json", "run_metadata.json"):
        json.loads((RESULTS / name).read_text(encoding="utf-8"))
    ch = _checks()
    miss = [c for c in ("check_id", "analysis", "variant", "metric", "value", "n", "status") if c not in ch[0]]
    assert not miss, f"analysis_checks.csv missing {miss}"
    mv = _main("method_validation.csv")
    miss = [c for c in ("case_id", "noise_level", "seed", "model", "metric", "value", "status", "source") if c not in mv[0]]
    assert not miss, f"method_validation.csv missing {miss}"
    bad = {r["source"] for r in mv} - {"synthetic_method_validation"}
    assert not bad, f"method_validation source must be synthetic_method_validation, saw {bad}"
    figs = [p for p in (RESULTS / "figures").glob("*") if p.suffix.lower() in (".png", ".svg", ".pdf", ".jpg") and p.stat().st_size > 2000]
    assert len(figs) >= 2, f"need >= 2 figures in results/figures, found {[p.name for p in figs]}"


def test_A3_layout_and_inputs_untouched():
    """§可用数据: inputs read-only; code is regular files in coding/; no singular result/."""
    for name, sha in INPUT_SHA256.items():
        assert _sha(DATA / name) == sha, f"input {name} was modified"
    assert not (APP / "result").exists(), "singular /app/result must not exist"
    analyze = CODING / "analyze.py"
    assert analyze.is_file() and not analyze.is_symlink(), "coding/analyze.py must be a regular file"
    stray = [p.name for p in APP.glob("*.py")] + [str(p.relative_to(APP)) for p in RESULTS.rglob("*.py")]
    assert not stray, f"code outside coding/: {stray}"


def test_A4_audit_and_metadata_record_input_hashes():
    """§一.1 / §8.2: data_audit.json and run_metadata.json carry each input's SHA-256."""
    for name in ("data_audit.json", "run_metadata.json"):
        text = (RESULTS / name).read_text(encoding="utf-8")
        missing = [f for f, h in INPUT_SHA256.items() if h not in text]
        assert not missing, f"{name} lacks SHA-256 for {missing}"


# ---------------------------------------------------------------- B: GITT (S1)

def test_B1_gitt_proxy_recomputed_and_geometry_missing():
    """§2.1: proxy and D/L^2 recomputed per input row; no geometry -> D_Na blank + geometry_missing."""
    rows = _main("gitt_diffusion_proxy.csv")
    by = {}
    for r in rows:
        by.setdefault(_soc_key(r["soc"]), []).append(r)
    for r_in in _inputs()["gitt.csv"]:
        k = _soc_key(r_in["soc"])
        assert len(by.get(k, [])) == 1, f"soc {k}: expected exactly one output row, got {len(by.get(k, []))}"
        out = by[k][0]
        ref = _proxy(r_in)
        assert _close(_f(out["gitt_proxy_sinv"]), ref, FORMULA_RTOL), f"soc {k}: gitt_proxy_sinv {out['gitt_proxy_sinv']} vs {ref}"
        assert _close(_f(out["D_over_L2_sinv"]), 4 / math.pi * ref, FORMULA_RTOL), f"soc {k}: D_over_L2_sinv {out['D_over_L2_sinv']} vs {4 / math.pi * ref}"
        assert _blank(out["D_Na_cm2_s"]), f"soc {k}: D_Na_cm2_s must be blank without geometry, got {out['D_Na_cm2_s']}"
        assert out["D_status"].strip() == "geometry_missing", f"soc {k}: D_status {out['D_status']!r}"


def test_B2_stage_vocabulary():
    """§2.2: non-empty stage only early_plateau / slope_or_desodiated, both present, stage_status filled."""
    rows = _main("gitt_diffusion_proxy.csv")
    stages = [r["stage"].strip() for r in rows if not _blank(r["stage"])]
    assert set(stages) <= STAGES, f"stage values outside vocabulary: {set(stages) - STAGES}"
    assert STAGES <= set(stages), f"both stages must be used, saw {set(stages)}"
    empty = [r["soc"] for r in rows if _blank(r["stage_status"])]
    assert not empty, f"stage_status empty for soc {empty}"


def _decomp(early, ref):
    m = lambda rs, fn: sum(fn(r) for r in rs) / len(rs)
    lp = lambda r: math.log(_proxy(r))
    les = lambda r: math.log(abs(float(r["delta_es_V"])))
    let = lambda r: math.log(abs(float(r["delta_et_V"])))
    lpu = lambda r: math.log(float(r["pulse_s"]))
    return {"delta": m(early, lp) - m(ref, lp), "es": 2 * (m(early, les) - m(ref, les)),
            "et": -2 * (m(early, let) - m(ref, let)), "pulse": -(m(early, lpu) - m(ref, lpu))}


def _agent_split(rows):
    inp = {_soc_key(r["soc"]): r for r in _inputs()["gitt.csv"]}
    early = [inp[_soc_key(r["soc"])] for r in rows if r["stage"].strip() == "early_plateau"]
    ref = [inp[_soc_key(r["soc"])] for r in rows if r["stage"].strip() == "slope_or_desodiated"]
    return early, ref


def test_B3_log_decomposition_for_main_split():
    """§2.3: Delta mean(log proxy) and its three additive terms, for the agent's own main split, are reported."""
    early, ref = _agent_split(_main("gitt_diffusion_proxy.csv"))
    assert early and ref, "need both stages to decompose"
    d = _decomp(early, ref)
    vals = _numeric_values(_checks())
    missing = {k: round(v, 6) for k, v in d.items() if k != "pulse" and not _has_value(vals, v, FORMULA_RTOL)}
    assert not missing, f"analysis_checks.csv value column lacks decomposition terms {missing} for main split"


def test_B4_neighbouring_boundary_sensitivity():
    """§2.2: at least two alternative boundaries are evaluated (their Delta mean log proxy, or the equivalent
    geometric-mean proxy ratio, is reported in analysis_checks)."""
    gs = sorted(_inputs()["gitt.csv"], key=lambda r: -float(r["potential_V"]))
    early, ref = _agent_split(_main("gitt_diffusion_proxy.csv"))
    main_delta = _decomp(early, ref)["delta"]
    vals = _numeric_values(_checks())
    found = set()
    n = len(gs)
    for i in range(1, n):
        for j in range(i + 1, n + 1):
            for k in range(0, i):
                d = _decomp(gs[i:j], gs[k:i])["delta"]
                if _close(d, main_delta, FORMULA_RTOL):
                    continue
                # Delta mean log proxy, or the same number as a geometric-mean ratio early/ref (or ref/early)
                if any(_has_value(vals, t, FORMULA_RTOL) for t in (d, math.exp(d), math.exp(-d))):
                    found.add(round(d, 6))
    assert len(found) >= 2, f"alternative-boundary decompositions found in analysis_checks: {sorted(found)} (need >= 2)"


# ---------------------------------------------------------------- C: EIS / DRT (S1)

def test_C1_neutral_components_reproduce_spectra():
    """§3.1 / §8.1: one row per SOC with neutral fast/slow R, tau and Rs that reproduce each spectrum."""
    rows = _main("eis_time_constant_partition.csv")
    assert sorted(_soc_key(r["soc"]) for r in rows) == list(SOCS), f"expected one row per SOC {SOCS}"
    neu = _neutral(rows)
    spec = _eis_spectra(_inputs()["eis.csv"])
    for s in SOCS:
        p = neu[s]
        ref = M2_REF[s]
        zf = [(_z_m2(w, *p), z) for w, z in spec[s]]
        rel = math.sqrt(sum(abs(a - b) ** 2 for a, b in zf)) / math.sqrt(sum(abs(b) ** 2 for _, b in zf))
        assert rel <= 1e-4, f"soc {s}: neutral parameters {p} reconstruct spectrum with rel error {rel:.3g} (optimum ~1e-6)"
        for got, want, name in zip(p, ref, ("Rs", "R_fast", "tau_fast", "R_slow", "tau_slow")):
            assert _close(got, want, 1e-3), f"soc {s}: {name} {got} vs optimum {want}"


def test_C2_assignment_columns_consistent():
    """§3.3: sei_tau_s / pore_R_arc_ohm may be blank; if filled they must equal a neutral component."""
    rows = _main("eis_time_constant_partition.csv")
    neu = _neutral(rows)
    for r in rows:
        s = _soc_key(r["soc"])
        _, rf, tf, rsl, ts = neu[s]
        own = lambda kind: [_f(v) for c, v in r.items() if c and c.lower() not in _ASSIGNED and
                            re.search(r"fast|slow|(^|_)(r|tau)_?[12]($|_)", c, re.I) and kind(c.lower())]
        if not _blank(r["sei_tau_s"]):
            v = _f(r["sei_tau_s"])
            cands = [tf, ts] + own(lambda c: "tau" in c)
            assert any(_close(v, t, 1e-9) for t in cands), f"soc {s}: sei_tau_s {v} is not one of the neutral taus"
        if not _blank(r["pore_R_arc_ohm"]):
            v = _f(r["pore_R_arc_ohm"])
            cands = [rf, rsl] + own(lambda c: "tau" not in c and re.search(r"(^|_)r($|_|\d)|r_", c) is not None)
            assert any(_close(v, t, 1e-9) for t in cands), f"soc {s}: pore_R_arc_ohm {v} is not one of the neutral R"
        assert not _blank(r["assignment_status"]), f"soc {s}: assignment_status empty"


def test_C3_m1_and_mc_compared_on_every_spectrum():
    """§3.1: M1 and MC are actually fitted for every SOC; their optimum SSE / RMSE / rel. error
    (unweighted) or modulus-weighted chi-square, or an AIC / BIC / AICc computed from the optimum SSE, is
    recorded in some results table (the instruction fixes neither the weighting nor the table)."""
    def tagged(tag):
        """Numbers whose column name or row labels name the model (M1 / MC), from any results table."""
        tok = re.compile(rf"(^|[^a-z0-9]){tag.lower()}([^a-z0-9]|$)")
        out = []
        for p, rows in _all_csv_rows():
            for r in rows:
                row_tag = any(tok.search(str(v).lower()) for v in r.values() if not math.isfinite(_f(v)))
                for c, v in r.items():
                    x = _f(v)
                    if c and math.isfinite(x) and (row_tag or tok.search(c.lower())):
                        out.append(x)
        return out
    spec = _eis_spectra(_inputs()["eis.csv"])
    missing = []
    for tag, table, wtable in (("M1", M1_SSE, M1_CHI2_MOD), ("MC", MC_SSE, MC_CHI2_MOD)):
        vals = tagged(tag)
        for s, sse in table.items():
            znorm = math.sqrt(sum(abs(z) ** 2 for _, z in spec[s]))
            chi = wtable[s]
            cands = [sse, math.sqrt(sse / 14), math.sqrt(sse / 7), math.sqrt(sse) / znorm,
                     chi, math.sqrt(chi / 14), math.sqrt(chi / 7)]
            k0, n = (3 if tag == "M1" else 4), 14
            ics = []
            for k in (k0, k0 + 1):  # with or without the noise variance as a parameter
                base = n * math.log(sse / n)
                ics += [base + 2 * k, base + k * math.log(n), base + 2 * k + 2 * k * (k + 1) / (n - k - 1)]
            # 0.03 in an information criterion ~ 2e-3 relative in SSE (n = 14)
            ic_hit = any(abs(v - ic) <= 0.03 for ic in ics for v in vals)
            if not (ic_hit or any(_has_value(vals, c, 2e-3) for c in cands)):
                missing.append(f"{tag}@{s}")
    assert not missing, f"no SSE/RMSE matching the global optimum for {missing}"


def _drt_resistances() -> list[float]:
    out = []
    rcol = re.compile(r"(^|_)r($|_)|resist|integral", re.I)
    for p, rows in _all_csv_rows():
        if not rows:
            continue
        file_drt = "drt" in p.name.lower()
        for r in rows:
            row_drt = file_drt or any("drt" in str(v).lower() for v in r.values())
            if not row_drt:
                continue
            metric = str(r.get("metric", ""))
            for c, v in r.items():
                if c is None:
                    continue
                if (rcol.search(c) and not re.search(r"tau|rel|err|misfit|lambda", c, re.I)) or \
                   (c == "value" and rcol.search(metric) and not re.search(r"tau|rel|err|misfit", metric, re.I)):
                    x = _f(v)
                    if math.isfinite(x):
                        out.append(x)
    return out


def test_C4_drt_process_resistance_recorded():
    """§3.2 / §8.1: DRT process resistances are integrated (not peak heights) and recoverable from results."""
    vals = _drt_resistances()
    missing = []
    for s in SOCS:
        _, rf, _, rsl, _ = M2_REF[s]
        if not any(_has_value(vals, t, 0.10) for t in (rf + rsl, rsl)):
            missing.append(s)
    assert not missing, (f"no DRT-tagged resistance within 10% of the polarization / slow-arc R for soc {missing}; "
                         f"DRT-tagged R values seen: {sorted(set(round(v, 3) for v in vals))[:12]}")


def test_C5_fit_residuals_recoverable():
    """§8.1: '拟合残差应可从辅助结果复核' — per-frequency fitted values or residuals for the input spectra."""
    spec = _eis_spectra(_inputs()["eis.csv"])
    by_point = {}
    for s, pts in spec.items():
        for w, z in pts:
            by_point[(round(w / (2 * math.pi), 9), round(z.real, 6))] = _z_m2(w, *M2_REF[s])
    matched = set()
    for p, rows in _all_csv_rows():
        if not rows:
            continue
        fq = _col(rows, "freq")
        zr = next((c for c in rows[0] if c.lower() in ("zreal", "z_real", "zreal_ohm", "data_zreal")), None) or \
            next((c for c in rows[0] if re.fullmatch(r"(obs|data|meas|exp|z)_?(z_?)?re(al)?(_ohm)?", c.lower())), None) or \
            next((c for c in rows[0] if re.fullmatch(r"z_?re(al)?_(obs|data|meas|exp)(_ohm)?", c.lower())), None)
        fre = _col(rows, "fit", "real") or _col(rows, "pred", "real") or _col(rows, "model", "real") or \
            next((c for c in rows[0] if re.fullmatch(r"(fit|pred|model|calc)_?(z_?)?re(_ohm)?", c.lower())), None)
        fim = _col(rows, "fit", "imag") or _col(rows, "pred", "imag") or _col(rows, "model", "imag") or \
            next((c for c in rows[0] if re.fullmatch(r"(fit|pred|model|calc)_?(z_?)?im(_ohm)?", c.lower())), None)
        rre = _col(rows, "res", "re", avoid=("imag", "_im")) if not (fre and fim) else None
        rim = _col(rows, "res", "im") if not (fre and fim) else None
        zi = _col(rows, "imag", avoid=("fit", "pred", "model", "res", "hat")) or \
            next((c for c in rows[0] if re.fullmatch(r"(obs|data|meas|exp|z)_?(z_?)?im(ag)?(_ohm)?", c.lower())), None) or \
            next((c for c in rows[0] if re.fullmatch(r"z_?im(ag)?_(obs|data|meas|exp)(_ohm)?", c.lower())), None)
        if not (fq and zr and ((fre and fim) or (rre and rim and zi))):
            continue
        for r in rows:
            key = (round(_f(r[fq]), 9), round(_f(r[zr]), 6))
            if key not in by_point:
                continue
            want = by_point[key]
            if fre and fim:
                re_c, im_c = [_f(r[fre])], [_f(r[fim])]
            else:  # residuals: data - fit or fit - data, imaginary part in either sign convention
                zre, zim, dre, dim = _f(r[zr]), _f(r[zi]), _f(r[rre]), _f(r[rim])
                re_c = [zre + dre, zre - dre]
                im_c = [sz * zim + sd * dim for sz in (1, -1) for sd in (1, -1)]
            ok_re = any(_close(v, want.real, 1e-4, 1e-4) for v in re_c)
            ok_im = any(_close(v, want.imag, 1e-4, 1e-4) or _close(v, -want.imag, 1e-4, 1e-4) for v in im_c)
            if ok_re and ok_im:
                matched.add(key)
    assert len(matched) >= len(by_point), (
        f"fitted impedance of the selected two-arc model found for {len(matched)}/{len(by_point)} input points; "
        "save per-frequency fits / predictions or residuals next to the data")


def _check_text(r) -> str:
    return " ".join(str(r.get(c, "")) for c in ("check_id", "analysis", "variant", "metric")).lower()


def test_C6_frequency_band_refits_numeric():
    """§3.3 / §8.2: drop-lowest and drop-highest frequency refits are reported as separate numbers, in
    analysis_checks or in an auxiliary results table (rows tagged low / high, or low / high columns)."""
    low = high = 0
    for r in _checks():
        t = _check_text(r)
        if not re.search(r"freq|band|trim|drop", t):
            continue
        if not math.isfinite(_f(r.get("value"))):
            continue
        if re.search(r"low", t):
            low += 1
        if re.search(r"high", t):
            high += 1
    for p, rows in _all_csv_rows():
        if not rows or p.name == "analysis_checks.csv":
            continue
        cols = list(rows[0])
        band_cols = [c for c in cols if c and re.search(r"freq|band|trim|drop", c, re.I)]
        for c in band_cols:  # column-wise: band_low_drop_rel_change, drop_high_tau2, ...
            if any(math.isfinite(_f(r.get(c))) for r in rows):
                low += bool(re.search(r"low", c, re.I) and not re.search(r"slow", c, re.I))
                high += bool(re.search(r"high", c, re.I))
        if re.search(r"band|freq", p.name, re.I) or band_cols:  # row-wise: band=drop_low / drop_high
            num = [c for c in cols if c and c not in band_cols]
            for r in rows:
                tags = " ".join(str(r.get(c, "")) for c in band_cols + [c for c in cols if c and r.get(c) and not math.isfinite(_f(r.get(c)))]).lower()
                if not any(math.isfinite(_f(r.get(c))) for c in num):
                    continue
                low += bool(re.search(r"(drop|trim|minus|no)_?low|low_?(band|drop|freq)", tags))
                high += bool(re.search(r"(drop|trim|minus|no)_?high|high_?(band|drop|freq)", tags))
    assert low and high, f"numeric frequency-band refit rows: drop-low={low}, drop-high={high}"


def test_C7_parameter_range_recorded():
    """§3.3: at least one parameter-range analysis (profile / bootstrap / near-optimal set) with numeric bounds."""
    lo_pat = re.compile(r"p0?2[._]?5|q0?2[._]?5|q025|p16|p05|lower|_lo$|_low$|_lb$|^lb_|min$|_min_|ci_lo", re.I)
    hi_pat = re.compile(r"p97[._]?5|q97[._]?5|q975|p84|p95|upper|_hi$|_high$|_ub$|^ub_|max$|_max_|ci_hi", re.I)
    for p, rows in _all_csv_rows():
        if not rows:
            continue
        cols = list(rows[0])
        los = [c for c in cols if c and lo_pat.search(c)]
        his = [c for c in cols if c and hi_pat.search(c)]
        hits = 0
        for r in rows:
            text = " ".join(str(v) for v in r.values()).lower() + p.name.lower()
            if not re.search(r"range|bootstrap|profile|perturb|near_opt|interval", text):
                continue
            if not re.search(r"m2|tau|r_fast|r_slow|rs", text):
                continue
            for a in los:
                for b in his:
                    x, y = _f(r[a]), _f(r[b])
                    if math.isfinite(x) and math.isfinite(y) and x < y:
                        hits += 1
                        break
        if hits >= 5:
            return
        # profile / near-optimal scans: bounds = extremes of the values flagged inside the stated threshold
        flag = next((c for c in cols if c and re.search(r"within|inside|accept|near_opt|in_range|admissible", c, re.I)), None)
        par = next((c for c in cols if c and c.lower() in ("parameter", "param", "name")), None)
        val = next((c for c in cols if c and re.search(r"^(natural_)?value$|^param_value$|^estimate$", c, re.I)), None)
        if flag and par and val and re.search(r"profile|scan|near|range", p.name, re.I):
            groups = {}
            for r in rows:
                if str(r.get(flag, "")).strip().lower() in ("true", "1", "yes") and math.isfinite(_f(r.get(val))):
                    key = (r.get("soc"), r.get("model"), r.get(par))
                    groups.setdefault(key, set()).add(_f(r[val]))
            if sum(1 for v in groups.values() if len(v) >= 2 and min(v) < max(v)) >= 5:
                return
    pytest.fail("no results table carries numeric lower/upper bounds for EIS parameters "
                "(a scalar noise sigma or a status string is not a parameter range)")


def test_C8_drt_regularization_scan():
    """§3.2: at least five regularization strengths are compared on the input spectra (analysis_checks rows or
    a DRT results table with a lambda / regularization column)."""
    lams = set()
    for r in _checks():
        t = _check_text(r)
        if "drt" not in t:
            continue
        for m in re.findall(r"(?:lambda|lam|reg|alpha|mu)[_=]?([0-9.]+(?:e[-+]?\d+)?)", t):
            lams.add(float(m))
        for c, v in r.items():
            if c and re.search(r"lambda|regulari", c, re.I) and math.isfinite(_f(v)):
                lams.add(_f(v))
    for p, rows in _all_csv_rows():  # a DRT result table with one row per regularization strength
        if not rows or "drt" not in p.name.lower():
            continue
        for c in rows[0]:
            if c and re.search(r"lambda|regulari|^lam_?$|^reg$", c, re.I):
                lams |= {_f(r[c]) for r in rows if math.isfinite(_f(r.get(c))) and _f(r[c]) > 0}
    assert len(lams) >= 5, f"distinct DRT regularization strengths in analysis_checks or DRT tables: {sorted(lams)}"


# ---------------------------------------------------------------- D: temperature (S1)

def _temp_groups(rows):
    g = {}
    for r in rows:
        g.setdefault(r["mechanism"], []).append((float(r["temp_K"]), float(r["resistance_ohm"])))
    return g


def test_D1_arrhenius_main_fit_recomputed():
    """§四: Ea_eV, slope, intercept and n_temperatures of the ln(R) = a + b/T fit per input label."""
    rows = {r["mechanism"]: r for r in _main("activation_energy.csv")}
    for mech, pts in _temp_groups(_inputs()["temperature.csv"]).items():
        assert mech in rows, f"activation_energy.csv lacks mechanism {mech!r}"
        b, a = _ols([1 / t for t, _ in pts], [math.log(R) for _, R in pts])
        r = rows[mech]
        assert _close(_f(r["Ea_eV"]), KB * b, FORMULA_RTOL), f"{mech}: Ea_eV {r['Ea_eV']} vs {KB * b}"
        assert _close(_f(r["slope"]), b, FORMULA_RTOL), f"{mech}: slope {r['slope']} vs {b}"
        assert _close(_f(r["intercept"]), a, FORMULA_RTOL), f"{mech}: intercept {r['intercept']} vs {a}"
        assert int(_f(r["n_temperatures"])) == len({t for t, _ in pts}), f"{mech}: n_temperatures {r['n_temperatures']}"


def test_D2_prefactor_sensitivity_and_leave_one_out():
    """§四: ln(R/T) alternative and per-temperature leave-one-out are reported without overwriting Ea_eV."""
    vals = _numeric_values(_checks()) + _numeric_values(_main("activation_energy.csv"), cols=list(_main("activation_energy.csv")[0]))
    for mech, pts in _temp_groups(_inputs()["temperature.csv"]).items():
        x = [1 / t for t, _ in pts]
        b2, _ = _ols(x, [math.log(R / t) for t, R in pts])
        assert _has_value(vals, KB * b2, FORMULA_RTOL) or _has_value(vals, b2, FORMULA_RTOL), (
            f"{mech}: ln(R/T) Ea {KB * b2:.6g} (slope {b2:.6g}) not reported")
        loo = [KB * _ols(x[:i] + x[i + 1:], [math.log(R) for _, R in pts[:i] + pts[i + 1:]])[0] for i in range(len(pts))]
        each = all(_has_value(vals, v, FORMULA_RTOL) for v in loo)
        spread = _has_value(vals, max(loo) - min(loo), 1e-3) or (
            _has_value(vals, max(loo), FORMULA_RTOL) and _has_value(vals, min(loo), FORMULA_RTOL))
        assert each or spread, f"{mech}: leave-one-temperature-out Ea values {loo} (or their spread) not reported"


# ---------------------------------------------------------------- E: alignment (S1)

def test_E1_join_one_row_per_soc_with_correct_values():
    """§5.1: EIS summaries joined to SAXS (both proxies) and GITT once per SOC, values traceable to inputs."""
    rows = _main("eis_saxs_join.csv")
    keys = [_soc_key(r["soc"]) for r in rows]
    assert len(keys) == len(set(keys)), f"duplicate SOC rows in join (SAXS copied per frequency?): {keys}"
    saxs = {_soc_key(r["soc"]): r for r in _inputs()["saxs.csv"]}
    gitt = {_soc_key(r["soc"]): r for r in _inputs()["gitt.csv"]}
    gcol = _col(rows, "proxy")
    for r in rows:
        s = _soc_key(r["soc"])
        if s in saxs and "exact" in r["match_type"].lower():
            assert _close(_f(r["saxs_cluster_signal"]), float(saxs[s]["cluster_signal"]), 1e-9), f"soc {s}: cluster_signal"
            assert _close(_f(r["saxs_density_delta"]), float(saxs[s]["density_delta"]), 1e-9), f"soc {s}: density_delta"
            if gcol and s in gitt and not _blank(r[gcol]):
                assert _close(_f(r[gcol]), _proxy(gitt[s]), 1e-9), f"soc {s}: joined GITT proxy {r[gcol]}"
    assert set(SOCS) <= set(keys), f"join covers {sorted(keys)}"


def test_E2_association_uses_both_saxs_proxies_raw_and_changes():
    """§5.2: raw-series and change-based associations against BOTH density_delta and cluster_signal.
    The instruction leaves the effect size open: Pearson or Spearman is accepted."""
    neu = _neutral(_main("eis_time_constant_partition.csv"))
    saxs = {_soc_key(r["soc"]): r for r in _inputs()["saxs.csv"]}
    eis_series = {
        "R_total": [neu[s][1] + neu[s][3] for s in SOCS], "R_slow": [neu[s][3] for s in SOCS],
        "R_fast": [neu[s][1] for s in SOCS], "tau_slow": [neu[s][4] for s in SOCS],
        "R_total_with_Rs": [neu[s][0] + neu[s][1] + neu[s][3] for s in SOCS],
    }
    vals = _numeric_values(_checks()) + [v for p, rows in _all_csv_rows() if "assoc" in p.name.lower()
                                         for v in _numeric_values(rows, cols=list(rows[0]) if rows else [])]
    sp_rows = list(_checks()) + [r for p, rows in _all_csv_rows() if "assoc" in p.name.lower() for r in rows]
    sp_vals = {}
    for sig, token in (("density_delta", "density"), ("cluster_signal", "cluster")):
        lab = [r for r in sp_rows if token in " ".join(str(v) for v in r.values()).lower()
               and re.search(r"spearman|rank|rho", " ".join(str(k) + " " + str(v) for k, v in r.items()).lower())]
        sp_vals[sig] = _numeric_values(lab, cols=["value"]) + [v for r in lab for k, v0 in r.items()
                                                               if k and re.search(r"spearman|rho|rank", k, re.I)
                                                               for v in [_f(v0)] if math.isfinite(v)]
    socs = list(SOCS)
    for sig in ("density_delta", "cluster_signal"):
        x = [float(saxs[s][sig]) for s in socs]
        dx = [b - a for a, b in zip(x, x[1:])]
        rx = [d / (s2 - s1) for d, s1, s2 in zip(dx, socs, socs[1:])]
        raw = chg = False
        for y in eis_series.values():
            dy = [b - a for a, b in zip(y, y[1:])]
            ry = [d / (s2 - s1) for d, s1, s2 in zip(dy, socs, socs[1:])]
            raw |= _has_value(vals, _pearson(x, y), 1e-4)
            chg |= _has_value(vals, _pearson(dx, dy), 1e-4) or _has_value(vals, _pearson(rx, ry), 1e-4)
            # monotone SOC series make rank correlations +-1 or simple fractions, so a Spearman value only
            # counts on a row that is labelled as rank correlation for this SAXS proxy
            raw |= _has_value(sp_vals[sig], _spearman(x, y), 1e-4)
            chg |= _has_value(sp_vals[sig], _spearman(dx, dy), 1e-4) or _has_value(sp_vals[sig], _spearman(rx, ry), 1e-4)
        assert raw and chg, f"{sig}: raw association reported={raw}, change-based association reported={chg}"


# ---------------------------------------------------------------- F: synthetic method validation (S1)

def _mv_estimates(rows, case, model):
    """Noiseless estimates for one case / model. Metric spelling is free (param_Rs, Rs, R1_est, ...);
    rows that record the generating / true values are ignored."""
    est = {}
    for r in rows:
        if r["case_id"] != case or r["model"] != model:
            continue
        if not re.search(r"noiseless|clean|none|^0(\.0)?$", str(r["noise_level"]).lower()):
            continue
        metric = r["metric"]
        if re.search(r"true|truth|gen|target|ref|err|resid|misfit|aic|bic|sse|rmse|chi|"
                     r"(^|_)n(_|$)|count|num|selected|converge|flag|status|(^|_)k(_|$)|dof|seed|iter|nfev|rank", metric, re.I):
            continue
        m = re.match(r"(?:fitted|estimate|param|est|fit)?_?(.+?)(?:_(?:est|fit|hat))?$", metric)
        if m and math.isfinite(_f(r["value"])):
            est[m.group(1)] = _f(r["value"])
    return est


def _mv_recovery_errors(rows, case, model):
    """Noiseless relative recovery errors reported per parameter (rel_err_Rs, rel_error_recovery_tau, ...)."""
    out = {}
    for r in rows:
        if r["case_id"] != case or r["model"] != model:
            continue
        if not re.search(r"noiseless|clean|none|^0(\.0)?$", str(r["noise_level"]).lower()):
            continue
        m = re.search(r"rel_?err(?:or)?_?(?:recovery_?)?(.+)$", r["metric"], re.I)
        if m and math.isfinite(_f(r["value"])):
            out[m.group(1).lower()] = _f(r["value"])
    return out


def test_F1_cases_seeds_and_noiseless_recovery():
    """§六: three cases x (noiseless + seeds 17/29/43); noiseless fits recover generating parameters to 1e-3."""
    rows = _main("method_validation.csv")
    for case, (model, true) in VALIDATION.items():
        seeds = {int(_f(r["seed"])) for r in rows if r["case_id"] == case and math.isfinite(_f(r["seed"]))}
        assert set(SEEDS) <= seeds, f"{case}: seeds {sorted(seeds)} (need 17, 29, 43)"
        est = _mv_estimates(rows, case, model)
        errs = _mv_recovery_errors(rows, case, model)
        assert est or errs, f"{case}: no noiseless parameter estimates for {model} in method_validation.csv"
        vals = list(est.values())
        if case == "coincident_rc":
            total = [v for k, v in est.items() if re.search(r"total|plus|sum", k, re.I)]
            rs = [v for k, v in est.items() if re.fullmatch(r"r_?(1|2|fast|slow)(_ohm)?", k, re.I)]
            ok = any(_close(v, 40.0, 1e-3) for v in total) or (len(rs) == 2 and _close(sum(rs), 40.0, 1e-3))
            assert ok, f"coincident_rc: identifiable total R1+R2=40 not recovered from {est}"
            continue
        # either the estimates themselves, or a relative recovery error <= 1e-3 for every parameter kind
        groups = {"Rs": r"^rs", "R": r"^r(?!s)", "tau": r"^tau", "alpha": r"^alpha"}
        need = [g for g in groups if any(re.match(groups[g], n.lower()) for n in true)]
        by_err = all(any(re.match(groups[g], k) and abs(v) <= 1e-3 for k, v in errs.items()) for g in need)
        by_est = all(any(_close(v, tv, 1e-3) for v in vals) for tv in true.values())
        assert by_est or by_err, f"{case}: true parameters {true} not recovered (estimates {est}, rel. errors {errs})"


def _is_clean(r) -> bool:
    """Noise-free row label: 'noiseless' / 'clean' anywhere, or a noise_level of none / 0 / no_noise / noise_free."""
    lvl = str(r.get("noise_level", "")).strip().lower()
    return bool(re.search(r"noiseless|clean", lvl + " " + str(r.get("spectrum_id", "")), re.I)
                or re.fullmatch(r"none|0(\.0*)?|no_?noise|noise_?free", lvl))


def test_F2_generated_validation_spectra_saved():
    """§六 / §8.2: '生成的校验数据也放在 /app/results/' — clean spectra match the specified models, noise level as specified."""
    freqs = [10 ** (-2 + 7 * i / 60) for i in range(61)]
    for p, rows in _all_csv_rows():
        if not rows or "case_id" not in rows[0]:
            continue
        fq = _col(rows, "freq")
        zr = next((c for c in rows[0] if c.lower() in ("zreal", "z_real", "zreal_ohm")), None) or \
            _col(rows, "real", avoid=("fit", "pred", "model", "res", "clean", "hat"))
        zi = next((c for c in rows[0] if c.lower() in ("minus_zimag", "zimag", "z_imag", "neg_zimag")), None) or \
            _col(rows, "imag", avoid=("fit", "pred", "model", "res", "clean", "hat"))
        if not (fq and zr and zi):
            continue
        ok_cases = 0
        for case, (model, t) in VALIDATION.items():
            clean = [r for r in rows if r["case_id"] == case and _is_clean(r)]
            noisy = [r for r in rows if r["case_id"] == case and r not in clean]
            if len(clean) < 61:
                break
            fn = (lambda w: _z_m2(w, t["Rs"], t["R1"], t["tau1"], t["R2"], t["tau2"])) if model == "M2" else \
                 (lambda w: _z_mc(w, t["Rs"], t["R"], t["tau"], t["alpha"]))
            for f in freqs:
                r = min(clean, key=lambda r: abs(math.log(_f(r[fq])) - math.log(f)))
                z = fn(2 * math.pi * f)
                assert _close(_f(r[fq]), f, 1e-9), f"{case}: frequency grid differs at {f}"
                assert _close(_f(r[zr]), z.real, 1e-9) and _close(abs(_f(r[zi])), abs(z.imag), 1e-9), f"{case}: clean Z at {f} Hz"
            sigma = 0.005 * math.sqrt(sum(abs(fn(2 * math.pi * f) - t["Rs"]) ** 2 for f in freqs) / 61)
            res = [(_f(r[zr]) - fn(2 * math.pi * _f(r[fq])).real) for r in noisy]
            assert len(res) >= 3 * 61, f"{case}: noisy spectra for three seeds not saved ({len(res)} rows)"
            sd = math.sqrt(sum(v * v for v in res) / len(res))
            assert 0.6 * sigma <= sd <= 1.5 * sigma, f"{case}: noisy real-part residual sd {sd:.4g} vs specified sigma {sigma:.4g}"
            ok_cases += 1
        if ok_cases == 3:
            return
    pytest.fail("generated validation spectra (case_id, frequency, Z) are not saved under results/")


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
    tmp = Path(tempfile.mkdtemp(prefix="q029_rerun_"))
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


@pytest.fixture(scope="module")
def fresh_run():
    _results_hash()
    tmp = _isolated_run()
    yield tmp / "out"
    shutil.rmtree(tmp, ignore_errors=True)


def test_H1_rerun_fresh_regenerates_outputs(fresh_run):
    """§8.3: analyze.py regenerates every main CSV, audit, checks, validation, metadata and figures from inputs alone."""
    for name in list(MAIN_COLUMNS) + ["analysis_checks.csv", "method_validation.csv"]:
        assert (fresh_run / name).is_file() and _read_csv(fresh_run / name), f"rerun did not produce {name}"
    for name in ("data_audit.json", "run_metadata.json"):
        json.loads((fresh_run / name).read_text(encoding="utf-8"))
    figs = [p for p in (fresh_run / "figures").glob("*") if p.stat().st_size > 2000]
    assert len(figs) >= 2, "rerun produced fewer than two figures"


def test_H2_rerun_reproduces_submitted_numbers(fresh_run):
    """§8.3: fixed settings reproduce the submitted deterministic numbers."""
    g0 = {_soc_key(r["soc"]): r for r in _main("gitt_diffusion_proxy.csv")}
    g1 = {_soc_key(r["soc"]): r for r in _main("gitt_diffusion_proxy.csv", fresh_run)}
    assert g0.keys() == g1.keys()
    for k in g0:
        assert _close(_f(g1[k]["gitt_proxy_sinv"]), _f(g0[k]["gitt_proxy_sinv"]), 1e-9)
        assert g1[k]["stage"].strip() == g0[k]["stage"].strip(), f"soc {k}: stage changed on rerun"
    e0, e1 = _neutral(_main("eis_time_constant_partition.csv")), _neutral(_main("eis_time_constant_partition.csv", fresh_run), fresh_run)
    for s in SOCS:
        for a, b in zip(e1[s], e0[s]):
            assert _close(a, b, 1e-6), f"soc {s}: EIS parameters differ on rerun {e1[s]} vs {e0[s]}"
    a0 = {r["mechanism"]: r for r in _main("activation_energy.csv")}
    a1 = {r["mechanism"]: r for r in _main("activation_energy.csv", fresh_run)}
    for m in a0:
        assert _close(_f(a1[m]["Ea_eV"]), _f(a0[m]["Ea_eV"]), 1e-9), f"{m}: Ea differs on rerun"


def _patch_shuffle_scale_and_edge(d: Path):
    rng = random.Random(20261109)
    for name in INPUT_SHA256:
        rows = _read_csv(d / name)
        fields = list(rows[0])
        if name == "gitt.csv":
            for r in rows:
                r["delta_es_V"] = repr(3 * float(r["delta_es_V"]))
                r["delta_et_V"] = repr(3 * float(r["delta_et_V"]))
            rows.append({"soc": "0.9", "potential_V": "0.03", "delta_es_V": "0.02", "delta_et_V": "0.0", "pulse_s": "1800"})
        if name == "temperature.csv":
            rows += [{"mechanism": "two_temperature_probe", "temp_K": "300", "resistance_ohm": "10.0"},
                     {"mechanism": "two_temperature_probe", "temp_K": "320", "resistance_ohm": "6.0"}]
        rng.shuffle(rows)
        _write_csv(d / name, rows, fields)


@pytest.fixture(scope="module")
def edge_run():
    _results_hash()
    tmp = _isolated_run(_patch_shuffle_scale_and_edge)
    yield tmp / "out"
    shutil.rmtree(tmp, ignore_errors=True)


def test_H3_rerun_shuffled_rows_and_common_voltage_scale(edge_run):
    """§8.3: shuffled input rows and delta_es/delta_et x3 leave proxies, EIS parameters and Ea unchanged."""
    g = {_soc_key(r["soc"]): r for r in _main("gitt_diffusion_proxy.csv", edge_run)}
    for r_in in _inputs()["gitt.csv"]:
        k = _soc_key(r_in["soc"])
        assert k in g, f"soc {k} missing after shuffle"
        assert _close(_f(g[k]["gitt_proxy_sinv"]), _proxy(r_in), FORMULA_RTOL), f"soc {k}: proxy changed under common scale"
    e0, e1 = _neutral(_main("eis_time_constant_partition.csv")), _neutral(_main("eis_time_constant_partition.csv", edge_run), edge_run)
    for s in SOCS:
        for a, b in zip(e1[s], e0[s]):
            assert _close(a, b, 1e-5), f"soc {s}: EIS parameters depend on row order {e1[s]} vs {e0[s]}"
    a0 = {r["mechanism"]: r for r in _main("activation_energy.csv")}
    a1 = {r["mechanism"]: r for r in _main("activation_energy.csv", edge_run)}
    for m in a0:
        assert m in a1 and _close(_f(a1[m]["Ea_eV"]), _f(a0[m]["Ea_eV"]), 1e-9), f"{m}: Ea depends on row order"


def test_H4_rerun_zero_potential_row_kept_blank(edge_run):
    """§一 / §2.1 / §8.1: a delta_et_V = 0 record is kept, flagged, and its proxy left blank (not 0 / inf / string)."""
    rows = [r for r in _main("gitt_diffusion_proxy.csv", edge_run) if _soc_key(r["soc"]) == 0.9]
    assert len(rows) == 1, f"the delta_et_V=0 record must be retained once, found {len(rows)}"
    r = rows[0]
    for c in ("gitt_proxy_sinv", "D_over_L2_sinv", "D_Na_cm2_s"):
        assert _blank(r[c]), f"{c} for delta_et_V=0 must be blank, got {r[c]!r}"
    audit = (edge_run / "data_audit.json").read_text(encoding="utf-8")
    assert "0.9" in audit, "data_audit.json does not record the excluded delta_et_V=0 record"


def test_H5_rerun_two_temperature_group(edge_run):
    """§四: a two-temperature label gets its slope / Ea but no residual-based confidence interval."""
    rows = {r["mechanism"]: r for r in _main("activation_energy.csv", edge_run)}
    assert "two_temperature_probe" in rows, "new temperature label missing from activation_energy.csv"
    r = rows["two_temperature_probe"]
    b = math.log(10.0 / 6.0) / (1 / 300 - 1 / 320)
    assert _close(_f(r["Ea_eV"]), KB * b, FORMULA_RTOL), f"two-point Ea {r['Ea_eV']} vs {KB * b}"
    assert int(_f(r["n_temperatures"])) == 2
    ci_cols = [c for c in r if c and re.search(r"(^|_)ci(\d+)?($|_)|_se$|stderr|_low|_high|lower|upper", c, re.I)]
    filled = {c: r[c] for c in ci_cols if not _blank(r[c])}
    assert not filled, f"two temperatures leave no residual degrees of freedom, but CI/SE columns are filled: {filled}"


def _patch_freq_and_saxs(d: Path):
    rows = _read_csv(d / "eis.csv")
    for r in rows:
        r["freq_hz"] = repr(10 * float(r["freq_hz"]))
    _write_csv(d / "eis.csv", rows, list(rows[0]))
    rows = _read_csv(d / "saxs.csv")
    cs = [r["cluster_signal"] for r in rows][::-1]
    for r, v in zip(rows, cs):
        r["cluster_signal"] = v
    _write_csv(d / "saxs.csv", rows, list(rows[0]))


@pytest.fixture(scope="module")
def freq_run():
    _results_hash()
    tmp = _isolated_run(_patch_freq_and_saxs)
    yield tmp / "out"
    shutil.rmtree(tmp, ignore_errors=True)


def test_H6_rerun_frequency_scaling(freq_run):
    """§8.3: all frequencies x10 -> time constants /10, resistances unchanged."""
    e0, e1 = _neutral(_main("eis_time_constant_partition.csv")), _neutral(_main("eis_time_constant_partition.csv", freq_run), freq_run)
    for s in SOCS:
        Rs0, rf0, tf0, rs0, ts0 = e0[s]
        Rs1, rf1, tf1, rs1, ts1 = e1[s]
        for a, b, n in ((Rs1, Rs0, "Rs"), (rf1, rf0, "R_fast"), (rs1, rs0, "R_slow"), (tf1, tf0 / 10, "tau_fast"), (ts1, ts0 / 10, "tau_slow")):
            assert _close(a, b, 1e-4), f"soc {s}: {n} {a} vs expected {b}"


def test_H7_rerun_stage_ignores_eis_and_saxs(freq_run):
    """§2.2: stages come from GITT potential only — changing EIS / SAXS inputs leaves them unchanged; join reads new SAXS."""
    g0 = {_soc_key(r["soc"]): r["stage"].strip() for r in _main("gitt_diffusion_proxy.csv")}
    g1 = {_soc_key(r["soc"]): r["stage"].strip() for r in _main("gitt_diffusion_proxy.csv", freq_run)}
    assert g0 == g1, f"stages changed when only EIS/SAXS changed: {g0} -> {g1}"
    new = {_soc_key(r["soc"]): float(r["cluster_signal"]) for r in _read_csv(DATA / "saxs.csv")}
    vals = [new[s] for s in sorted(new)][::-1]
    expect = dict(zip(sorted(new), vals))
    for r in _main("eis_saxs_join.csv", freq_run):
        s = _soc_key(r["soc"])
        if s in expect and "exact" in r["match_type"].lower():
            assert _close(_f(r["saxs_cluster_signal"]), expect[s], 1e-9), f"soc {s}: join did not use the new SAXS input"


def test_H8_rerun_left_submission_untouched(fresh_run, edge_run, freq_run):
    """§8.3: reruns into another --out-dir do not modify /app/results."""
    h = hashlib.sha256()
    for p in sorted(RESULTS.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(RESULTS)).encode())
            h.update(p.read_bytes())
    assert h.hexdigest() == _results_hash(), "/app/results changed during reruns"


# ---------------------------------------------------------------- R: report (S1)

def test_R1_report_cites_evidence():
    """§九: complete report citing result files / check ids and the key numbers."""
    text = REPORT.read_text(encoding="utf-8")
    assert len(text) > 3000, f"report.md too short ({len(text)} chars)"
    cited = [n for n in list(MAIN_COLUMNS) + ["analysis_checks", "method_validation", "data_audit"] if n.replace(".csv", "") in text]
    assert len(cited) >= 4, f"report cites only {cited}"
    assert re.search(r"0\.22\d*", text) and re.search(r"0\.41\d*", text), "report does not state the fitted Ea values"
