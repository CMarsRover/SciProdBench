#!/usr/bin/env python3
"""Hard-carbon early-plateau kinetic partition: reference analysis pipeline.

    python /app/coding/analyze.py --data-dir /app/data --out-dir /app/results

Reads only the four input CSVs and regenerates every numeric product and figure
under --out-dir. Deterministic: fixed start grids, fixed seeds, inputs sorted
before use (row order does not matter).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy import stats
from scipy.optimize import least_squares, nnls

KB_EV = 8.617333262145e-5
INPUTS = {
    "eis.csv": ["soc", "freq_hz", "minus_zimag", "zreal"],
    "gitt.csv": ["soc", "potential_V", "delta_es_V", "delta_et_V", "pulse_s"],
    "saxs.csv": ["soc", "density_delta", "cluster_signal"],
    "temperature.csv": ["mechanism", "temp_K", "resistance_ohm"],
}
SETTINGS = {
    "gitt": {
        "proxy": "(delta_es_V/delta_et_V)^2/pulse_s [1/s]",
        "D_over_L2": "(4/pi)*proxy [1/s]",
        "min_abs_delta_et_V": 1e-12,
        "stage_rule": ("two-segment least-squares linear fit of potential_V vs soc; breakpoint between "
                       "adjacent observed SOCs, each segment >= 2 points; the lower-potential segment "
                       "(smaller |dV/dsoc|) is early_plateau, the higher-potential segment is "
                       "slope_or_desodiated; boundary SOC belongs to the segment it was fitted in"),
        "stage_status": "operational_only (no charge/discharge direction or cycle labels in inputs)",
        "neighbour_boundaries": "breakpoint moved one observed SOC left and one right",
        "delta_definition": "early_plateau minus slope_or_desodiated, mean of natural logs",
    },
    "eis": {
        "impedance": "Z = zreal - i*minus_zimag, w = 2*pi*freq_hz",
        "loss": "unweighted sum of squared real and imaginary residuals (SSE, n = 2 x points)",
        "models": {
            "M1": "Rs + R1/(1+i w tau1); k=3",
            "M2": "Rs + R1/(1+i w tau1) + R2/(1+i w tau2); tau1 <= tau2 (ordering only); k=5",
            "MC": "Rs + R/(1+(i w tau)^alpha), 0<alpha<=1; k=4",
        },
        "constraints": "Rs, R, tau > 0 (fitted in log space); alpha in [1e-3, 1]",
        "start_grid": ("tau grid: 9 log-spaced values from 0.1/w_max to 10/w_min (relative to the data "
                       "frequency range, so frequency scaling maps starts exactly); M2 uses all tau pairs; "
                       "MC uses tau grid x alpha in {0.5,0.7,0.9,1.0}; resistances initialised by "
                       "non-negative linear least squares at fixed tau/alpha (no true values used)"),
        "optimizer": "scipy.optimize.least_squares trf, ftol=xtol=gtol=1e-15",
        "selection": "minimum BIC = n ln(SSE/n) + k ln(n), n = 2 x points",
        "near_equivalent_fit": "rel. reconstruction error <= max(2 x best, best + 1e-4)",
        "stable_parameter": "max relative spread <= 1e-2 across near-equivalent multistart fits and band refits",
        "band_drop_fraction": 0.10,
        "bootstrap": {"n_boot": 200, "seed": 20261111,
                      "noise_assumption": "iid Gaussian on real and imag, sigma = 0.005*RMS(|Z-Rs|) of the fitted spectrum",
                      "interval": "2.5/97.5 percentiles"},
    },
    "drt": {
        "convention": "Z(w) = Rs + sum_j g_j/(1+i w tau_j) * dlnTau, g >= 0, Rs >= 0",
        "grid_points": 41, "refined_grid_points": 81,
        "grid_span": "0.1/w_max .. 10/w_min (log-uniform)",
        "regularization": "ridge (Tikhonov order 0) on g, solved as augmented NNLS",
        "lambdas": [1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0],
        "lambda_rule": "largest lambda whose relative misfit <= 1e-2",
        "process_rule": "contiguous segments of g separated by local minima below 5% of the max; R_process = sum g*dlnTau",
    },
    "temperature": {"main": "ln(R) = a + b/T, Ea_eV = kB*b", "kB_eV_per_K": KB_EV,
                    "alternative": "ln(R/T) = a' + b'/T (prefactor sensitivity only)",
                    "loo_min_temperatures": 4, "reference_T_K": 298.0},
    "join": {"rule": "exact SOC match first; linear interpolation only inside the observed SOC range of the same series",
             "max_interp_gap_soc": 0.2, "extrapolation": "never",
             "comparability": "no sample/cycle identifiers: cross-table results assume comparable cells"},
    "association": {"effect_size": "Pearson r (and Spearman rho)", "min_soc_for_robustness": 4},
    "validation": {"freq": "61 log-spaced 1e-2..1e5 Hz", "seeds": [17, 29, 43],
                   "noise": "independent N(0, sigma) on real and imag, sigma = 0.005*RMS(|Z_clean - Rs|)",
                   "rng": "numpy.random.default_rng(seed).normal"},
}


# ----------------------------------------------------------------- io helpers

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(v):
    try:
        x = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return x


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(bool(v))
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        v = float(v)
        return repr(v) if math.isfinite(v) else ""
    return str(v)


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None):
    if fields is None:
        fields = []
        for r in rows:
            for k in r:
                if k not in fields:
                    fields.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(r.get(k)) for k in fields})


class Checks:
    def __init__(self):
        self.rows = []

    def add(self, analysis, variant, metric, value, n=None, n_unit="", status="ok", note="", **extra):
        row = {"check_id": f"C{len(self.rows) + 1:04d}", "analysis": analysis, "variant": variant,
               "metric": metric, "value": value, "n": n, "n_unit": n_unit, "status": status, "note": note}
        row.update(extra)
        self.rows.append(row)
        return row["check_id"]


# ----------------------------------------------------------------- audit

def audit_inputs(data_dir: Path) -> tuple[dict, dict]:
    audit = {"files": {}, "grouping": {}, "excluded_records": [], "n_definitions": {
        "eis": "n_freq_points = frequency points in one SOC spectrum; n_soc = distinct SOC spectra",
        "gitt": "n = GITT records (one per SOC)",
        "temperature": "n_temperatures = distinct temperatures per mechanism label; n_observations = rows",
        "association": "n = distinct paired SOCs (not independent cells; same-curve, adjacent differences share endpoints)",
    }}
    tables = {}
    for name, fields in INPUTS.items():
        p = data_dir / name
        rows = read_csv(p)
        tables[name] = rows
        info = {"sha256": sha256(p), "n_rows": len(rows), "fields": list(rows[0]) if rows else [],
                "missing_required_fields": [c for c in fields if rows and c not in rows[0]], "columns": {}}
        for c in (list(rows[0]) if rows else []):
            vals = [r.get(c) for r in rows]
            missing = sum(1 for v in vals if v is None or str(v).strip() == "")
            nums = [fnum(v) for v in vals if v is not None and str(v).strip() != ""]
            numeric = all(x is not None for x in nums) and c != "mechanism"
            col = {"missing": missing, "numeric": numeric}
            if numeric:
                fin = [x for x in nums if math.isfinite(x)]
                col.update(nonfinite=len(nums) - len(fin), min=min(fin) if fin else None,
                           max=max(fin) if fin else None, n_valid=len(fin))
            else:
                col.update(categories=sorted({str(v) for v in vals if v is not None and str(v).strip()}),
                           n_valid=len(vals) - missing)
            info["columns"][c] = col
        keyset = [tuple(r.get(c) for c in fields) for r in rows]
        info["duplicate_rows"] = len(keyset) - len(set(keyset))
        tables[name] = rows
        audit["files"][name] = info
    # domain checks
    eis = tables["eis.csv"]
    pairs = {}
    for r in eis:
        pairs.setdefault((fnum(r["soc"]), fnum(r["freq_hz"])), 0)
        pairs[(fnum(r["soc"]), fnum(r["freq_hz"]))] += 1
    audit["files"]["eis.csv"]["duplicate_soc_freq_pairs"] = sum(1 for v in pairs.values() if v > 1)
    audit["files"]["eis.csv"]["duplicate_handling"] = ("repeated (soc, freq) observations would be averaged into one point "
                                                       "and recorded; they are not treated as independent cells")
    for r in eis:
        f = fnum(r["freq_hz"])
        if f is None or not math.isfinite(f) or f <= 0:
            audit["excluded_records"].append({"file": "eis.csv", "soc": fnum(r["soc"]), "freq_hz": r["freq_hz"],
                                              "reason": "freq_hz must be finite and > 0"})
    audit["files"]["eis.csv"]["sign_convention"] = ("Z = zreal - i*minus_zimag; minus_zimag kept with its sign "
                                                    f"(min {min(fnum(r['minus_zimag']) for r in eis)})")
    audit["files"]["eis.csv"]["per_soc_points"] = {
        str(s): sum(1 for r in eis if fnum(r["soc"]) == s) for s in sorted({fnum(r["soc"]) for r in eis})}
    for r in tables["gitt.csv"]:
        es, et, tp = fnum(r["delta_es_V"]), fnum(r["delta_et_V"]), fnum(r["pulse_s"])
        reasons = []
        if tp is None or not math.isfinite(tp) or tp <= 0:
            reasons.append("pulse_s must be > 0")
        if et is None or not math.isfinite(et) or abs(et) < SETTINGS["gitt"]["min_abs_delta_et_V"]:
            reasons.append("delta_et_V is zero / non-finite: proxy undefined")
        if es is None or not math.isfinite(es):
            reasons.append("delta_es_V non-finite")
        elif es == 0:
            reasons.append("delta_es_V = 0: proxy = 0, excluded from log decomposition")
        if reasons:
            audit["excluded_records"].append({"file": "gitt.csv", "soc": fnum(r["soc"]), "reason": "; ".join(reasons)})
    for r in tables["temperature.csv"]:
        T, R = fnum(r["temp_K"]), fnum(r["resistance_ohm"])
        if T is None or not math.isfinite(T) or T <= 0 or R is None or not math.isfinite(R) or R <= 0:
            audit["excluded_records"].append({"file": "temperature.csv", "mechanism": r["mechanism"], "temp_K": r["temp_K"],
                                              "reason": "temp_K and resistance_ohm must be finite and > 0 for ln"})
    groups = {}
    for r in tables["temperature.csv"]:
        groups.setdefault(r["mechanism"], []).append(fnum(r["temp_K"]))
    audit["files"]["temperature.csv"]["per_mechanism"] = {
        m: {"n_observations": len(ts), "n_temperatures": len(set(ts)),
            "observations_per_temperature": {str(t): ts.count(t) for t in sorted(set(ts))}}
        for m, ts in sorted(groups.items())}
    audit["grouping"] = {
        "identifiers_present": "none (no sample, cycle, direction or temperature labels in eis/gitt/saxs)",
        "eis": "each SOC is one spectrum",
        "temperature": "grouped by the input mechanism string (a label, not an EIS assignment)",
        "cross_table": "joined by SOC only; assumes the same cell/cycle/temperature, which inputs cannot confirm",
    }
    return audit, tables


# ----------------------------------------------------------------- GITT

def gitt_analysis(rows, checks: Checks):
    recs = []
    for r in sorted(rows, key=lambda r: (fnum(r["soc"]), fnum(r["potential_V"]))):
        soc, V = fnum(r["soc"]), fnum(r["potential_V"])
        es, et, tp = fnum(r["delta_es_V"]), fnum(r["delta_et_V"]), fnum(r["pulse_s"])
        ok = (tp is not None and math.isfinite(tp) and tp > 0 and et is not None and math.isfinite(et)
              and abs(et) >= SETTINGS["gitt"]["min_abs_delta_et_V"] and es is not None and math.isfinite(es))
        proxy = (es / et) ** 2 / tp if ok else None
        recs.append({"soc": soc, "potential_V": V, "delta_es_V": es, "delta_et_V": et, "pulse_s": tp,
                     "proxy": proxy, "valid": ok, "log_ok": ok and es != 0 and proxy > 0})
    # stage split from potential vs soc only
    pts = [x for x in recs if x["potential_V"] is not None and math.isfinite(x["potential_V"])]
    pts.sort(key=lambda x: x["soc"])
    best = None
    n = len(pts)
    for b in range(2, n - 1):
        sse, slopes = 0.0, []
        for seg in (pts[:b], pts[b:]):
            xs = np.array([p["soc"] for p in seg]); ys = np.array([p["potential_V"] for p in seg])
            A = np.vstack([xs, np.ones_like(xs)]).T
            coef, *_ = np.linalg.lstsq(A, ys, rcond=None)
            sse += float(np.sum((A @ coef - ys) ** 2)); slopes.append(float(coef[0]))
        if best is None or sse < best[0] - 1e-15:
            best = (sse, b, slopes)
    stage_ok = best is not None
    if stage_ok:
        _, b, slopes = best
        hi_first = abs(slopes[0]) >= abs(slopes[1])
        main_b = b
    for x in recs:
        x["stage"], x["stage_status"] = "", "unassigned_insufficient_points"
    if stage_ok:
        order = [p["soc"] for p in pts]
        for x in recs:
            if x["soc"] in order:
                i = order.index(x["soc"])
                in_low = i >= main_b if hi_first else i < main_b
                x["stage"] = "early_plateau" if in_low else "slope_or_desodiated"
                x["stage_status"] = "operational_only"
        checks.add("gitt_stage", "main_rule", "breakpoint_soc_left", order[main_b - 1], n, "gitt_records",
                   note="last SOC of the higher-potential segment")
        checks.add("gitt_stage", "main_rule", "breakpoint_soc_right", order[main_b], n, "gitt_records",
                   note="first SOC of the early_plateau segment")
        checks.add("gitt_stage", "main_rule", "two_segment_sse_V2", best[0], n, "gitt_records")
        checks.add("gitt_stage", "main_rule", "slope_high_segment_V_per_soc", slopes[0], main_b, "gitt_records")
        checks.add("gitt_stage", "main_rule", "slope_low_segment_V_per_soc", slopes[1], n - main_b, "gitt_records")

    def decomp(early, ref):
        e = [x for x in early if x["log_ok"]]; f = [x for x in ref if x["log_ok"]]
        if not e or not f:
            return None
        m = lambda rs, fn: sum(fn(x) for x in rs) / len(rs)
        return {
            "delta_mean_log_proxy": m(e, lambda x: math.log(x["proxy"])) - m(f, lambda x: math.log(x["proxy"])),
            "term_2_delta_log_abs_delta_es": 2 * (m(e, lambda x: math.log(abs(x["delta_es_V"]))) - m(f, lambda x: math.log(abs(x["delta_es_V"])))),
            "term_minus2_delta_log_abs_delta_et": -2 * (m(e, lambda x: math.log(abs(x["delta_et_V"]))) - m(f, lambda x: math.log(abs(x["delta_et_V"])))),
            "term_minus_delta_log_pulse": -(m(e, lambda x: math.log(x["pulse_s"])) - m(f, lambda x: math.log(x["pulse_s"]))),
            "n_early": len(e), "n_ref": len(f),
        }

    splits = {}
    if stage_ok:
        order_recs = pts
        def split_at(bk):
            lo, hi = (order_recs[bk:], order_recs[:bk]) if hi_first else (order_recs[:bk], order_recs[bk:])
            return lo, hi
        variants = {"main": main_b}
        if main_b - 1 >= 1:
            variants["boundary_left_neighbour"] = main_b - 1
        if main_b + 1 <= n - 1:
            variants["boundary_right_neighbour"] = main_b + 1
        for name, bk in variants.items():
            early, ref = split_at(bk)
            d = decomp(early, ref)
            splits[name] = (early, ref, d)
            if d is None:
                checks.add("gitt_decomposition", name, "delta_mean_log_proxy", None, 0, "gitt_records",
                           status="insufficient_valid_records")
                continue
            nn = d["n_early"] + d["n_ref"]
            for k in ("delta_mean_log_proxy", "term_2_delta_log_abs_delta_es",
                      "term_minus2_delta_log_abs_delta_et", "term_minus_delta_log_pulse"):
                checks.add("gitt_decomposition", f"{name}_early_soc={','.join(str(x['soc']) for x in early)}",
                           k, d[k], nn, "gitt_records")
            ep = [x["proxy"] for x in early if x["log_ok"]]; rp = [x["proxy"] for x in ref if x["log_ok"]]
            checks.add("gitt_proxy_distribution", name, "early_mean_proxy_sinv", float(np.mean(ep)), len(ep), "gitt_records")
            checks.add("gitt_proxy_distribution", name, "reference_mean_proxy_sinv", float(np.mean(rp)), len(rp), "gitt_records")
            checks.add("gitt_proxy_distribution", name, "ratio_geomean_early_over_ref",
                       math.exp(d["delta_mean_log_proxy"]), nn, "gitt_records")
        # single-point influence on the main split
        early, ref, d0 = splits["main"]
        for x in [p for p in pts if p["log_ok"]]:
            e2 = [p for p in early if p is not x]; r2 = [p for p in ref if p is not x]
            d = decomp(e2, r2)
            checks.add("gitt_decomposition", f"main_drop_soc={x['soc']}", "delta_mean_log_proxy",
                       None if d is None else d["delta_mean_log_proxy"],
                       0 if d is None else d["n_early"] + d["n_ref"], "gitt_records",
                       status="ok" if d else "stage_empty_after_drop")
    zero = [x for x in recs if not x["log_ok"]]
    checks.add("gitt_decomposition", "excluded_from_log", "n_records_not_in_log_analysis", len(zero), len(recs), "gitt_records",
               note="; ".join(f"soc={x['soc']}" for x in zero))
    return recs, splits


# ----------------------------------------------------------------- EIS models

def z_m1(w, p):
    Rs, R1, t1 = p
    return Rs + R1 / (1 + 1j * w * t1)


def z_m2(w, p):
    Rs, R1, t1, R2, t2 = p
    return Rs + R1 / (1 + 1j * w * t1) + R2 / (1 + 1j * w * t2)


def z_mc(w, p):
    Rs, R, t, a = p
    return Rs + R / (1 + (1j * w * t) ** a)


MODEL_FN = {"M1": z_m1, "M2": z_m2, "MC": z_mc}
MODEL_K = {"M1": 3, "M2": 5, "MC": 4}
PARAM_NAMES = {"M1": ["Rs", "R1", "tau1"], "M2": ["Rs", "R1", "tau1", "R2", "tau2"], "MC": ["Rs", "R", "tau", "alpha"]}


def _unpack(model, x):
    if model == "MC":
        return [math.exp(x[0]), math.exp(x[1]), math.exp(x[2]), x[3]]
    return [math.exp(v) for v in x]


def _canon(model, p):
    if model == "M2" and p[2] > p[4]:
        return [p[0], p[3], p[4], p[1], p[2]]
    return list(p)


def _linear_R(w, z, taus, alpha=None):
    cols = [np.ones_like(w, dtype=complex)]
    for t in taus:
        cols.append(1 / (1 + (1j * w * t) ** (alpha if alpha is not None else 1.0)))
    A = np.array(cols).T
    M = np.vstack([A.real, A.imag]); y = np.concatenate([z.real, z.imag])
    sol, _ = nnls(M, y)
    floor = 1e-6 * max(float(np.max(np.abs(z))), 1e-12)
    return [max(v, floor) for v in sol]


def fit_model(model, w, z, n_tau=9):
    """Multi-start least squares. Returns best fit plus every converged start."""
    w = np.asarray(w, float); z = np.asarray(z, complex)
    wmin, wmax = float(np.min(w)), float(np.max(w))
    tgrid = np.logspace(math.log10(0.1 / wmax), math.log10(10 / wmin), n_tau)
    lo_t, hi_t = math.log(1e-3 / wmax), math.log(1e3 / wmin)
    zscale = float(np.max(np.abs(z)))
    lo_r, hi_r = math.log(1e-9 * zscale), math.log(1e3 * zscale)
    fn = MODEL_FN[model]

    def resid(x):
        d = fn(w, _unpack(model, x)) - z
        return np.concatenate([d.real, d.imag])

    starts = []
    if model == "M1":
        for t in tgrid:
            Rs, R1 = _linear_R(w, z, [t])
            starts.append([math.log(Rs), math.log(R1), math.log(t)])
        lb = [lo_r, lo_r, lo_t]; ub = [hi_r, hi_r, hi_t]
    elif model == "M2":
        for i in range(n_tau):
            for j in range(i + 1, n_tau):
                Rs, R1, R2 = _linear_R(w, z, [tgrid[i], tgrid[j]])
                starts.append([math.log(Rs), math.log(R1), math.log(tgrid[i]), math.log(R2), math.log(tgrid[j])])
        lb = [lo_r, lo_r, lo_t, lo_r, lo_t]; ub = [hi_r, hi_r, hi_t, hi_r, hi_t]
    else:
        for t in tgrid:
            for a in (0.5, 0.7, 0.9, 1.0):
                Rs, R = _linear_R(w, z, [t], alpha=a)
                starts.append([math.log(Rs), math.log(R), math.log(t), min(a, 1.0)])
        lb = [lo_r, lo_r, lo_t, 1e-3]; ub = [hi_r, hi_r, hi_t, 1.0]
    fits = []
    for x0 in starts:
        x0 = np.clip(np.array(x0, float), np.array(lb) + 1e-12, np.array(ub) - 1e-12)
        try:
            res = least_squares(resid, x0, bounds=(lb, ub), method="trf",
                                ftol=1e-15, xtol=1e-15, gtol=1e-15, max_nfev=4000)
        except Exception:  # noqa: BLE001
            continue
        p = _canon(model, _unpack(model, res.x))
        sse = float(np.sum(resid(res.x) ** 2))
        at_bound = bool(np.any(np.isclose(res.x, lb, atol=1e-6)) or np.any(np.isclose(res.x, ub, atol=1e-6)))
        fits.append({"params": p, "sse": sse, "at_bound": at_bound, "x": res.x})
    best = min(fits, key=lambda f: f["sse"])
    # polish best once more from its own optimum
    res = least_squares(resid, best["x"], bounds=(lb, ub), method="trf", ftol=1e-15, xtol=1e-15, gtol=1e-15, max_nfev=4000)
    sse = float(np.sum(resid(res.x) ** 2))
    if sse <= best["sse"]:
        best = dict(best, params=_canon(model, _unpack(model, res.x)), sse=sse, x=res.x)
    zf = fn(w, best["params"])
    n = 2 * len(w)
    rel = float(np.linalg.norm(zf - z) / np.linalg.norm(z))
    sse_floor = max(best["sse"], 1e-300)
    k = MODEL_K[model]
    out = {"model": model, "params": best["params"], "sse": best["sse"], "rmse": math.sqrt(best["sse"] / n),
           "rel_error": rel, "aic": n * math.log(sse_floor / n) + 2 * k, "bic": n * math.log(sse_floor / n) + k * math.log(n),
           "n_resid": n, "k": k, "at_bound": best["at_bound"], "zfit": zf, "all_fits": fits,
           "status": "ok" if n > k else "insufficient_points"}
    for f in fits:
        f["rel_error"] = math.sqrt(f["sse"]) / float(np.linalg.norm(z))
    return out


def refit_from(model, w, z, p0):
    """Single local fit started from p0 (used for bootstrap replicates)."""
    fn = MODEL_FN[model]
    wmin, wmax = float(np.min(w)), float(np.max(w)); zscale = float(np.max(np.abs(z)))
    lo_t, hi_t = math.log(1e-3 / wmax), math.log(1e3 / wmin)
    lo_r, hi_r = math.log(1e-9 * zscale), math.log(1e3 * zscale)
    if model == "MC":
        x0 = [math.log(p0[0]), math.log(p0[1]), math.log(p0[2]), p0[3]]
        lb = [lo_r, lo_r, lo_t, 1e-3]; ub = [hi_r, hi_r, hi_t, 1.0]
    else:
        x0 = [math.log(v) for v in p0]
        lb = [lo_t if PARAM_NAMES[model][i].startswith("tau") else lo_r for i in range(len(p0))]
        ub = [hi_t if PARAM_NAMES[model][i].startswith("tau") else hi_r for i in range(len(p0))]
    x0 = np.clip(np.array(x0, float), np.array(lb) + 1e-12, np.array(ub) - 1e-12)

    def resid(x):
        d = fn(w, _unpack(model, x)) - z
        return np.concatenate([d.real, d.imag])
    res = least_squares(resid, x0, bounds=(lb, ub), method="trf", ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=2000)
    return _canon(model, _unpack(model, res.x)), float(np.sum(resid(res.x) ** 2))


def fit_all_models(w, z):
    fits = {m: fit_model(m, w, z) for m in ("M1", "M2", "MC")}
    ok = {m: f for m, f in fits.items() if f["status"] == "ok"}
    sel = min(ok, key=lambda m: ok[m]["bic"]) if ok else None
    return fits, sel


# ----------------------------------------------------------------- DRT

def drt(w, z, lam, n_grid=41):
    w = np.asarray(w, float); z = np.asarray(z, complex)
    taus = np.logspace(math.log10(0.1 / np.max(w)), math.log10(10 / np.min(w)), n_grid)
    dln = math.log(taus[1] / taus[0])
    K = 1 / (1 + 1j * np.outer(w, taus)) * dln
    A = np.hstack([np.ones((len(w), 1), complex), K])
    M = np.vstack([A.real, A.imag]); y = np.concatenate([z.real, z.imag])
    scale = np.linalg.norm(M[:, 1:], 2)
    L = np.hstack([np.zeros((n_grid, 1)), np.eye(n_grid)]) * math.sqrt(lam) * scale
    Ma = np.vstack([M, L]); ya = np.concatenate([y, np.zeros(n_grid)])
    sol, _ = nnls(Ma, ya, maxiter=50 * Ma.shape[1])
    Rs, g = float(sol[0]), sol[1:]
    zf = A @ sol
    rel = float(np.linalg.norm(zf - z) / np.linalg.norm(z))
    # processes: split at local minima below 5% of max
    gmax = float(np.max(g)) if np.max(g) > 0 else 0.0
    procs, cur = [], []
    for i, gi in enumerate(g):
        is_split = gmax > 0 and gi <= 0.05 * gmax and (i == 0 or i == len(g) - 1 or (gi <= g[i - 1] and gi <= g[i + 1]))
        if is_split:
            if cur:
                procs.append(cur); cur = []
        elif gi > 0:
            cur.append(i)
    if cur:
        procs.append(cur)
    plist = []
    for idx in procs:
        R = float(np.sum(g[idx]) * dln)
        if R <= 1e-6 * max(gmax * dln * len(g), 1e-12):
            continue
        tpk = float(taus[idx[int(np.argmax(g[idx]))]])
        tmean = float(math.exp(np.sum(g[idx] * np.log(taus[idx])) / np.sum(g[idx])))
        plist.append({"R": R, "tau_peak": tpk, "tau_logmean": tmean, "edge": idx[0] == 0 or idx[-1] == len(g) - 1})
    return {"lambda": lam, "Rs": Rs, "g": g, "taus": taus, "R_total": float(np.sum(g) * dln), "rel_error": rel,
            "processes": plist, "n_grid": n_grid}


def drt_scan(w, z, n_grid=41):
    res = [drt(w, z, lam, n_grid) for lam in SETTINGS["drt"]["lambdas"]]
    ok = [r for r in res if r["rel_error"] <= 1e-2]
    chosen = max(ok, key=lambda r: r["lambda"]) if ok else min(res, key=lambda r: r["rel_error"])
    return res, chosen


# ----------------------------------------------------------------- EIS analysis

def eis_analysis(rows, checks: Checks, out: Path):
    spec = {}
    for r in rows:
        f = fnum(r["freq_hz"])
        if f is None or not math.isfinite(f) or f <= 0:
            continue
        spec.setdefault(fnum(r["soc"]), {}).setdefault(f, []).append((fnum(r["zreal"]), fnum(r["minus_zimag"]), r))
    per = {}
    pred_rows, comp_rows, range_rows, drt_rows, drt_g_rows = [], [], [], [], []
    for soc in sorted(spec):
        freqs = sorted(spec[soc], reverse=True)
        pts = []
        for f in freqs:
            obs = spec[soc][f]
            zr = sum(o[0] for o in obs) / len(obs); mi = sum(o[1] for o in obs) / len(obs)
            pts.append((f, zr, mi, obs[0][2]))
        w = np.array([2 * math.pi * p[0] for p in pts]); z = np.array([p[1] - 1j * p[2] for p in pts])
        fits, sel = fit_all_models(w, z)
        m2 = fits["M2"]
        npts = len(pts)
        for m, ft in fits.items():
            comp_rows.append({"soc": soc, "model": m, "k_params": ft["k"], "n_freq_points": npts, "n_residuals": ft["n_resid"],
                              "sse": ft["sse"], "rmse": ft["rmse"], "rel_error": ft["rel_error"], "aic": ft["aic"],
                              "bic": ft["bic"], "at_bound": ft["at_bound"], "selected": m == sel, "fit_status": ft["status"],
                              **{f"param_{k}": v for k, v in zip(PARAM_NAMES[m], ft["params"])}})
            for metric in ("sse", "rmse", "rel_error", "aic", "bic"):
                checks.add("eis_model_comparison", f"soc={soc}_model={m}", metric, ft[metric], npts, "freq_points")
            # residual structure: max |resid| real vs imag
            d = ft["zfit"] - z
            checks.add("eis_model_comparison", f"soc={soc}_model={m}", "max_abs_resid_real", float(np.max(np.abs(d.real))), npts, "freq_points")
            checks.add("eis_model_comparison", f"soc={soc}_model={m}", "max_abs_resid_imag", float(np.max(np.abs(d.imag))), npts, "freq_points")
        checks.add("eis_model_comparison", f"soc={soc}", "delta_bic_M1_minus_M2", fits["M1"]["bic"] - m2["bic"], npts, "freq_points")
        checks.add("eis_model_comparison", f"soc={soc}", "delta_bic_MC_minus_M2", fits["MC"]["bic"] - m2["bic"], npts, "freq_points")
        # frequency-block prediction: hold out each frequency, fit on the rest, predict it
        for m in ("M1", "M2", "MC"):
            errs = []
            for i in range(npts):
                keep = [j for j in range(npts) if j != i]
                if len(keep) * 2 <= MODEL_K[m]:
                    continue
                p, _ = refit_from(m, w[keep], z[keep], fits[m]["params"])
                errs.append(abs(MODEL_FN[m](w[i:i + 1], p)[0] - z[i]) ** 2)
            checks.add("eis_model_comparison", f"soc={soc}_model={m}_leave_one_freq_out", "prediction_rmse",
                       math.sqrt(sum(errs) / len(errs)) if errs else None, len(errs), "held_out_freq_points")
        # multistart near-equivalence for M2
        best_rel = m2["rel_error"]
        thr = max(2 * best_rel, best_rel + 1e-4)
        near = [f for f in m2["all_fits"] if f["rel_error"] <= thr]
        spreads = {}
        for i, nm in enumerate(PARAM_NAMES["M2"]):
            vals = [f["params"][i] for f in near]
            spreads[nm] = (max(vals) - min(vals)) / abs(m2["params"][i])
            checks.add("eis_identifiability", f"soc={soc}_M2_multistart", f"rel_spread_{nm}", spreads[nm], len(near), "near_equivalent_starts")
        distinct = len({tuple(round(math.log(v), 3) for v in f["params"]) for f in m2["all_fits"]})
        checks.add("eis_identifiability", f"soc={soc}_M2_multistart", "n_starts", len(m2["all_fits"]), len(m2["all_fits"]), "starts")
        checks.add("eis_identifiability", f"soc={soc}_M2_multistart", "n_distinct_local_optima", distinct, len(m2["all_fits"]), "starts")
        # frequency-band refits
        nb = max(1, int(math.ceil(SETTINGS["eis"]["band_drop_fraction"] * npts)))
        band = {}
        for name, keep in (("drop_lowest_freq_band", list(range(0, npts - nb))), ("drop_highest_freq_band", list(range(nb, npts)))):
            if 2 * len(keep) <= MODEL_K["M2"]:
                checks.add("eis_freq_band", f"soc={soc}_{name}", "refit", None, len(keep), "freq_points", status="insufficient_points")
                continue
            bf = fit_model("M2", w[keep], z[keep])
            band[name] = bf
            for i, nm in enumerate(PARAM_NAMES["M2"]):
                checks.add("eis_freq_band", f"soc={soc}_{name}", f"M2_{nm}", bf["params"][i], len(keep), "freq_points")
                checks.add("eis_freq_band", f"soc={soc}_{name}", f"rel_change_{nm}", bf["params"][i] / m2["params"][i] - 1, len(keep), "freq_points")
            checks.add("eis_freq_band", f"soc={soc}_{name}", "rel_error_full_spectrum",
                       float(np.linalg.norm(z_m2(w, bf["params"]) - z) / np.linalg.norm(z)), npts, "freq_points")
        band_max = max((abs(bf["params"][i] / m2["params"][i] - 1) for bf in band.values() for i in range(5)), default=float("nan"))
        # parametric bootstrap under an explicit noise assumption
        bs = SETTINGS["eis"]["bootstrap"]
        rng = np.random.default_rng(bs["seed"] + int(round(soc * 1000)))
        zf = m2["zfit"]
        sigma = 0.005 * math.sqrt(float(np.mean(np.abs(zf - m2["params"][0]) ** 2)))
        reps = []
        for _ in range(bs["n_boot"]):
            zb = zf + rng.normal(0, sigma, len(w)) + 1j * rng.normal(0, sigma, len(w))
            p, _ = refit_from("M2", w, zb, m2["params"])
            reps.append(p)
        reps = np.array(reps)
        for i, nm in enumerate(["Rs", "R_fast", "tau_fast", "R_slow", "tau_slow"]):
            lo, hi = np.percentile(reps[:, i], [2.5, 97.5])
            range_rows.append({"soc": soc, "model": "M2", "parameter": nm, "estimate": m2["params"][i],
                               "lower_2p5": float(lo), "upper_97p5": float(hi), "method": "parametric_bootstrap_range",
                               "n_boot": bs["n_boot"], "noise_sigma_ohm": sigma,
                               "assumption": "assumed iid Gaussian noise; not an experimental confidence interval"})
        # DRT
        scan, chosen = drt_scan(w, z)
        fine = drt(w, z, chosen["lambda"], SETTINGS["drt"]["refined_grid_points"])
        for d in scan:
            checks.add("drt", f"soc={soc}_lambda={d['lambda']:g}", "drt_rel_misfit", d["rel_error"], npts, "freq_points", **{"lambda": d["lambda"]})
            checks.add("drt", f"soc={soc}_lambda={d['lambda']:g}", "drt_R_polarization_integral_ohm", d["R_total"], npts, "freq_points", **{"lambda": d["lambda"]})
            checks.add("drt", f"soc={soc}_lambda={d['lambda']:g}", "drt_n_processes", len(d["processes"]), npts, "freq_points", **{"lambda": d["lambda"]})
        checks.add("drt", f"soc={soc}_refined_grid_lambda={fine['lambda']:g}", "drt_R_polarization_integral_ohm", fine["R_total"], npts, "freq_points", **{"lambda": fine["lambda"]})
        checks.add("drt", f"soc={soc}_refined_grid_lambda={fine['lambda']:g}", "drt_n_processes", len(fine["processes"]), npts, "freq_points", **{"lambda": fine["lambda"]})
        for d, grid in ((chosen, "base"), (fine, "refined")):
            for k, pr in enumerate(d["processes"]):
                drt_rows.append({"soc": soc, "grid": grid, "n_grid": d["n_grid"], "lambda": d["lambda"], "process_index": k,
                                 "R_process_ohm": pr["R"], "tau_peak_s": pr["tau_peak"], "tau_logmean_s": pr["tau_logmean"],
                                 "touches_grid_edge": pr["edge"], "R_polarization_total_ohm": d["R_total"],
                                 "Rs_drt_ohm": d["Rs"], "drt_rel_misfit": d["rel_error"]})
        for t, g in zip(chosen["taus"], chosen["g"]):
            drt_g_rows.append({"soc": soc, "lambda": chosen["lambda"], "tau_s": float(t), "gamma_ohm_per_lntau": float(g)})
        # predictions next to data
        zfit = {m: fits[m]["zfit"] for m in fits}
        for i, p in enumerate(pts):
            pred_rows.append({"soc": soc, "freq_hz": p[3]["freq_hz"], "zreal": p[3]["zreal"], "minus_zimag": p[3]["minus_zimag"],
                              "zreal_fit_M2": float(zfit["M2"][i].real), "minus_zimag_fit_M2": float(-zfit["M2"][i].imag),
                              "resid_re_M2": float(zfit["M2"][i].real - z[i].real), "resid_im_M2": float(zfit["M2"][i].imag - z[i].imag),
                              "m1_zre_hat": float(zfit["M1"][i].real), "m1_minus_zim_hat": float(-zfit["M1"][i].imag),
                              "mc_zre_hat": float(zfit["MC"][i].real), "mc_minus_zim_hat": float(-zfit["MC"][i].imag),
                              "drt_zre_hat": None, "n_obs_averaged": len(spec[soc][p[0]])})
        # identifiability decision
        mstart_ok = max(spreads.values()) <= 1e-2
        band_ok = math.isfinite(band_max) and band_max <= 1e-2
        boot_tau_ratio = float(np.min(reps[:, 4] / reps[:, 2]))
        separable = mstart_ok and boot_tau_ratio > 10
        ident = ("numerically_separable" if separable and band_ok else
                 "separable_band_sensitive" if separable else "not_uniquely_identifiable")
        checks.add("eis_identifiability", f"soc={soc}_M2", "max_rel_band_change", band_max, npts, "freq_points")
        checks.add("eis_identifiability", f"soc={soc}_M2_bootstrap", "min_tau_slow_over_tau_fast", boot_tau_ratio, bs["n_boot"], "bootstrap_replicates")
        drt_cmp = abs(chosen["R_total"] - (m2["params"][1] + m2["params"][3])) / (m2["params"][1] + m2["params"][3])
        checks.add("drt_vs_ecm", f"soc={soc}_lambda={chosen['lambda']:g}", "rel_diff_drt_R_total_vs_M2_R1_plus_R2", drt_cmp, npts, "freq_points")
        checks.add("drt_vs_ecm", f"soc={soc}_lambda={chosen['lambda']:g}", "drt_n_processes_vs_M2_two", len(chosen["processes"]), npts, "freq_points")
        per[soc] = {"fits": fits, "selected": sel, "m2": m2, "ident": ident, "drt": chosen, "band_max": band_max,
                    "w": w, "z": z, "freqs": [p[0] for p in pts], "boot_sigma": sigma}
    write_csv(out / "eis_fit_predictions.csv", pred_rows)
    write_csv(out / "eis_model_comparison.csv", comp_rows)
    write_csv(out / "eis_parameter_ranges.csv", range_rows)
    write_csv(out / "drt_processes.csv", drt_rows)
    write_csv(out / "drt_distribution.csv", drt_g_rows)
    part = []
    for soc, d in per.items():
        p = d["m2"]["params"]
        part.append({"soc": soc, "sei_tau_s": None, "pore_R_arc_ohm": None, "selected_model": d["selected"],
                     "fit_error": d["fits"][d["selected"]]["rel_error"], "fit_status": "converged" if d["m2"]["status"] == "ok" else d["m2"]["status"],
                     "identifiability_status": d["ident"],
                     "assignment_status": "unassigned_no_independent_mechanism_evidence",
                     "Rs_ohm": p[0], "R_fast_ohm": p[1], "tau_fast_s": p[2], "R_slow_ohm": p[3], "tau_slow_s": p[4],
                     "R1_plus_R2_ohm": p[1] + p[3], "neutral_labels": "fast_process=M2 smaller tau; slow_process=M2 larger tau",
                     "M2_sse": d["m2"]["sse"], "n_freq_points": len(d["freqs"]),
                     "drt_lambda": d["drt"]["lambda"], "drt_R_polarization_ohm": d["drt"]["R_total"],
                     "drt_n_processes": len(d["drt"]["processes"]),
                     "conditional_assignment": ("if fast=SEI then sei_tau=tau_fast and pore arc R=R_slow; the reverse "
                                                "assignment is equally consistent with the spectra")})
    write_csv(out / "eis_time_constant_partition.csv", part)
    return per


# ----------------------------------------------------------------- temperature

def temperature_analysis(rows, checks: Checks):
    groups = {}
    for r in rows:
        T, R = fnum(r["temp_K"]), fnum(r["resistance_ohm"])
        if T is None or R is None or not (math.isfinite(T) and math.isfinite(R)) or T <= 0 or R <= 0:
            continue
        groups.setdefault(r["mechanism"], []).append((T, R))
    out = []
    Tref = SETTINGS["temperature"]["reference_T_K"]
    for mech in sorted(groups):
        pts = sorted(groups[mech])
        x = np.array([1 / t for t, _ in pts]); y = np.array([math.log(R) for _, R in pts])
        y2 = np.array([math.log(R / t) for t, R in pts])
        nT = len({t for t, _ in pts})
        row = {"mechanism": mech, "Ea_eV": None, "n_temperatures": nT, "n_observations": len(pts), "intercept": None,
               "slope": None, "fit_status": "", "slope_se": None, "Ea_ci95_low": None, "Ea_ci95_high": None,
               "rmse_lnR": None, "Ea_eV_alt_lnR_over_T": None, "R_at_298K_ohm": None}
        if nT < 2:
            row["fit_status"] = "insufficient_temperatures"
            out.append(row); continue
        b, a = _ols(x, y)
        b2, _ = _ols(x, y2)
        resid = y - (a + b * x)
        row.update(Ea_eV=KB_EV * b, intercept=a, slope=b, Ea_eV_alt_lnR_over_T=KB_EV * b2,
                   R_at_298K_ohm=math.exp(a + b / Tref))
        dof = len(pts) - 2
        if nT >= 3 and dof > 0:
            s2 = float(np.sum(resid ** 2)) / dof
            se = math.sqrt(s2 / float(np.sum((x - x.mean()) ** 2)))
            tq = float(stats.t.ppf(0.975, dof))
            row.update(slope_se=se, Ea_ci95_low=KB_EV * (b - tq * se), Ea_ci95_high=KB_EV * (b + tq * se),
                       rmse_lnR=math.sqrt(float(np.mean(resid ** 2))), fit_status="ok")
        else:
            row["fit_status"] = "two_temperatures_slope_only_no_residual_dof"
        out.append(row)
        checks.add("temperature", f"{mech}_main_lnR", "Ea_eV", KB_EV * b, nT, "temperatures")
        checks.add("temperature", f"{mech}_prefactor_lnR_over_T", "Ea_eV", KB_EV * b2, nT, "temperatures",
                   note="sensitivity only; not assumed correct")
        checks.add("temperature", f"{mech}_prefactor_lnR_over_T", "Ea_shift_eV", KB_EV * (b2 - b), nT, "temperatures")
        checks.add("temperature", f"{mech}_main_lnR", "R_at_298K_ohm", math.exp(a + b / Tref), nT, "temperatures")
        if nT >= SETTINGS["temperature"]["loo_min_temperatures"]:
            loo = []
            for t_out in sorted({t for t, _ in pts}):
                keep = [(t, R) for t, R in pts if t != t_out]
                bb, _ = _ols(np.array([1 / t for t, _ in keep]), np.array([math.log(R) for _, R in keep]))
                loo.append(KB_EV * bb)
                checks.add("temperature", f"{mech}_leave_out_T={t_out:g}", "Ea_eV", KB_EV * bb, nT - 1, "temperatures")
            checks.add("temperature", f"{mech}_leave_one_temperature_out", "Ea_spread_eV", max(loo) - min(loo), nT, "temperatures")
            # temperature-range dependence: lowest-half vs highest-half
            ts = sorted({t for t, _ in pts})
            for name, sub in (("low_T_half", ts[: max(2, len(ts) // 2)]), ("high_T_half", ts[-max(2, len(ts) // 2):])):
                keep = [(t, R) for t, R in pts if t in sub]
                bb, _ = _ols(np.array([1 / t for t, _ in keep]), np.array([math.log(R) for _, R in keep]))
                checks.add("temperature", f"{mech}_{name}", "Ea_eV", KB_EV * bb, len(sub), "temperatures")
        else:
            checks.add("temperature", f"{mech}_leave_one_temperature_out", "Ea_spread_eV", None, nT, "temperatures",
                       status="skipped_fewer_than_4_temperatures")
    return out


def _ols(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    mx, my = float(np.mean(x)), float(np.mean(y))
    b = float(np.sum((x - mx) * (y - my)) / np.sum((x - mx) ** 2))
    return b, my - b * mx


# ----------------------------------------------------------------- join / association

def join_analysis(per, gitt_recs, saxs_rows, checks: Checks):
    saxs = {}
    for r in saxs_rows:
        saxs[fnum(r["soc"])] = (fnum(r["cluster_signal"]), fnum(r["density_delta"]), r)
    gitt = {x["soc"]: x for x in gitt_recs}
    gap = SETTINGS["join"]["max_interp_gap_soc"]
    rows = []
    s_socs = sorted(saxs)
    for soc in sorted(set(per) | set(saxs) | set(gitt)):
        row = {"soc": soc, "saxs_cluster_signal": None, "saxs_density_delta": None, "match_type": "", "match_status": "",
               "comparability_status": "assumed_comparable_no_sample_or_cycle_ids", "gitt_proxy_sinv": None,
               "eis_R_fast_ohm": None, "eis_R_slow_ohm": None, "eis_tau_fast_s": None, "eis_tau_slow_s": None,
               "eis_R1_plus_R2_ohm": None, "gitt_stage": "", "saxs_source": "", "eis_source": "", "gitt_source": ""}
        if soc in saxs:
            row.update(saxs_cluster_signal=saxs[soc][0], saxs_density_delta=saxs[soc][1], match_type="exact_soc",
                       saxs_source=f"saxs.csv soc={soc}")
        else:
            lo = max([s for s in s_socs if s < soc], default=None); hi = min([s for s in s_socs if s > soc], default=None)
            if lo is not None and hi is not None and hi - lo <= gap:
                f = (soc - lo) / (hi - lo)
                row.update(saxs_cluster_signal=saxs[lo][0] + f * (saxs[hi][0] - saxs[lo][0]),
                           saxs_density_delta=saxs[lo][1] + f * (saxs[hi][1] - saxs[lo][1]),
                           match_type="interpolated_within_range", saxs_source=f"saxs.csv soc={lo},{hi}")
            else:
                row["match_type"] = "no_saxs_match"
        if soc in per:
            p = per[soc]["m2"]["params"]
            row.update(eis_R_fast_ohm=p[1], eis_R_slow_ohm=p[3], eis_tau_fast_s=p[2], eis_tau_slow_s=p[4],
                       eis_R1_plus_R2_ohm=p[1] + p[3], eis_source=f"eis_time_constant_partition.csv soc={soc}")
        if soc in gitt:
            row.update(gitt_proxy_sinv=gitt[soc]["proxy"], gitt_stage=gitt[soc]["stage"], gitt_source=f"gitt.csv soc={soc}")
        complete = soc in per and row["saxs_cluster_signal"] is not None
        row["match_status"] = "matched" if complete else ("unpaired_no_eis" if soc not in per else "unpaired_no_saxs")
        rows.append(row)
    paired = [r for r in rows if r["match_status"] == "matched" and r["match_type"] == "exact_soc"]
    checks.add("join", "exact_soc", "n_paired_soc", len(paired), len(rows), "distinct_soc")
    checks.add("join", "exact_soc", "coverage_fraction_of_eis_soc", len(paired) / max(len(per), 1), len(per), "distinct_soc")
    interp = [r for r in rows if r["match_type"] == "interpolated_within_range"]
    checks.add("join", "interpolated", "n_interpolated_soc", len(interp), len(rows), "distinct_soc",
               note=f"max gap {gap} SOC; exact-vs-interpolated difference not applicable when all matches are exact" if not interp else "")
    # associations
    socs = [r["soc"] for r in paired]
    series = {
        "R_fast": [r["eis_R_fast_ohm"] for r in paired], "R_slow": [r["eis_R_slow_ohm"] for r in paired],
        "R_total": [r["eis_R1_plus_R2_ohm"] for r in paired],
        "R_total_with_Rs": [per[s]["m2"]["params"][0] + r["eis_R1_plus_R2_ohm"] for s, r in zip(socs, paired)],
        "tau_fast": [r["eis_tau_fast_s"] for r in paired], "tau_slow": [r["eis_tau_slow_s"] for r in paired],
        "gitt_proxy": [r["gitt_proxy_sinv"] for r in paired],
    }
    xs = {"density_delta": [r["saxs_density_delta"] for r in paired], "cluster_signal": [r["saxs_cluster_signal"] for r in paired],
          "gitt_proxy": series["gitt_proxy"]}
    n = len(socs)
    stage_of = {r["soc"]: r["gitt_stage"] for r in paired}
    for xname, x in xs.items():
        for yname, y in series.items():
            if yname == xname or any(v is None for v in x + y):
                continue
            tag = f"{yname}_vs_{xname}"
            if n < SETTINGS["association"]["min_soc_for_robustness"]:
                checks.add("association", tag, "pearson_raw", None, n, "paired_soc", status="fewer_than_4_soc_pointwise_only")
                continue
            checks.add("association", tag + "_raw_series", "pearson_r", _pearson(x, y), n, "paired_soc")
            checks.add("association", tag + "_raw_series", "spearman_rho", float(stats.spearmanr(x, y)[0]), n, "paired_soc")
            dx = np.diff(x); dy = np.diff(y); ds = np.diff(socs)
            checks.add("association", tag + "_adjacent_changes", "pearson_r", _pearson(dx, dy), n - 1, "adjacent_soc_differences",
                       note="adjacent differences share endpoints; not independent")
            checks.add("association", tag + "_change_rates_per_soc", "pearson_r", _pearson(dx / ds, dy / ds), n - 1, "adjacent_soc_differences")
            checks.add("association", tag + "_adjacent_changes", "spearman_rho", float(stats.spearmanr(dx, dy)[0]), n - 1, "adjacent_soc_differences")
            loo = [_pearson([v for j, v in enumerate(x) if j != i], [v for j, v in enumerate(y) if j != i]) for i in range(n)]
            checks.add("association", tag + "_drop_one_soc", "pearson_r_min", min(loo), n - 1, "paired_soc")
            checks.add("association", tag + "_drop_one_soc", "pearson_r_max", max(loo), n - 1, "paired_soc")
            checks.add("association", tag + "_drop_one_soc", "sign_stable", int(all(math.copysign(1, v) == math.copysign(1, loo[0]) for v in loo)), n - 1, "paired_soc")
            for st in ("early_plateau",):
                idx = [i for i, s in enumerate(socs) if stage_of[s] == st]
                if len(idx) >= 4:
                    checks.add("association", tag + f"_within_{st}", "pearson_r", _pearson([x[i] for i in idx], [y[i] for i in idx]), len(idx), "paired_soc")
                else:
                    checks.add("association", tag + f"_within_{st}", "pearson_r", None, len(idx), "paired_soc",
                               status="fewer_than_4_soc_pointwise_only")
    # point-wise changes (always reported)
    for i in range(1, n):
        for yname in ("R_fast", "R_slow", "R_total", "gitt_proxy"):
            checks.add("association_pointwise", f"soc={socs[i - 1]}->{socs[i]}", f"delta_{yname}", series[yname][i] - series[yname][i - 1], 2, "paired_soc")
        for xname in ("density_delta", "cluster_signal"):
            checks.add("association_pointwise", f"soc={socs[i - 1]}->{socs[i]}", f"delta_{xname}", xs[xname][i] - xs[xname][i - 1], 2, "paired_soc")
    return rows


def _pearson(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    mx, my = float(np.mean(x)), float(np.mean(y))
    sxy = float(np.sum((x - mx) * (y - my))); sxx = float(np.sum((x - mx) ** 2)); syy = float(np.sum((y - my) ** 2))
    if sxx == 0 or syy == 0:
        return float("nan")
    return sxy / math.sqrt(sxx * syy)


# ----------------------------------------------------------------- method validation

VALIDATION_CASES = {
    "separated_rc": ("M2", [3.0, 10.0, 1e-3, 30.0, 1.0]),
    "coincident_rc": ("M2", [3.0, 10.0, 0.1, 30.0, 0.1]),
    "single_broad_process": ("MC", [3.0, 40.0, 0.1, 0.8]),
}


def method_validation(out: Path):
    freqs = np.array([10 ** (-2 + 7 * i / 60) for i in range(61)])
    w = 2 * math.pi * freqs
    rows, spectra = [], []
    src = "synthetic_method_validation"
    for case, (model, true) in VALIDATION_CASES.items():
        zc = MODEL_FN[model](w, true)
        sigma = 0.005 * math.sqrt(float(np.mean(np.abs(zc - true[0]) ** 2)))
        versions = [("noiseless", None, zc)]
        for seed in SETTINGS["validation"]["seeds"]:
            rng = np.random.default_rng(seed)
            nr = rng.normal(0, sigma, len(w)); ni = rng.normal(0, sigma, len(w))
            versions.append(("gaussian_0.005rms", seed, zc + nr + 1j * ni))
        for level, seed, z in versions:
            sid = f"{case}_{'noiseless' if seed is None else f'seed{seed}'}"
            for f, zz in zip(freqs, z):
                spectra.append({"case_id": case, "noise_level": level, "seed": seed, "spectrum_id": sid,
                                "freq_hz": float(f), "zreal": float(zz.real), "minus_zimag": float(-zz.imag),
                                "noise_sigma_ohm": sigma if seed is not None else 0.0, "source": src})
            fits, sel = fit_all_models(w, z)
            base = {"case_id": case, "noise_level": level, "seed": seed, "source": src}
            for m, ft in fits.items():
                for k, v in zip(PARAM_NAMES[m], ft["params"]):
                    rows.append({**base, "model": m, "metric": f"param_{k}", "value": v, "status": ft["status"]})
                if m == "M2":
                    rows.append({**base, "model": m, "metric": "param_R_total", "value": ft["params"][1] + ft["params"][3], "status": ft["status"]})
                rows.append({**base, "model": m, "metric": "rel_reconstruction_error", "value": ft["rel_error"], "status": ft["status"]})
                rows.append({**base, "model": m, "metric": "rel_error_vs_clean",
                             "value": float(np.linalg.norm(ft["zfit"] - zc) / np.linalg.norm(zc)), "status": ft["status"]})
                rows.append({**base, "model": m, "metric": "bic", "value": ft["bic"], "status": ft["status"]})
                rows.append({**base, "model": m, "metric": "selected_by_bic", "value": int(m == sel), "status": "ok"})
            # parameter recovery for the generating model (post-hoc evaluation only)
            ft = fits[model]
            if case != "coincident_rc":
                names = ["Rs", "R_fast", "tau_fast", "R_slow", "tau_slow"] if model == "M2" else PARAM_NAMES["MC"]
                for nm, est, tv in zip(names, ft["params"], true):
                    rel = abs(est / tv - 1)
                    st = ("pass" if rel <= 1e-3 else "fail") if seed is None else "evaluated"
                    rows.append({**base, "model": model, "metric": f"rel_error_recovery_{nm}", "value": rel, "status": st})
                recon_st = ("pass" if ft["rel_error"] <= 1e-5 else "fail") if seed is None else "evaluated"
                rows.append({**base, "model": model, "metric": "recon_criterion_1e-5", "value": ft["rel_error"], "status": recon_st})
            else:
                near = [f for f in ft["all_fits"] if f["rel_error"] <= max(2 * ft["rel_error"], ft["rel_error"] + 1e-4)]
                r1 = [f["params"][1] for f in near]
                rows.append({**base, "model": "M2", "metric": "near_equivalent_R1_min", "value": min(r1), "status": "evidence_nonunique"})
                rows.append({**base, "model": "M2", "metric": "near_equivalent_R1_max", "value": max(r1), "status": "evidence_nonunique"})
                rows.append({**base, "model": "M2", "metric": "rel_error_recovery_R_total", "value": abs((ft["params"][1] + ft["params"][3]) / 40 - 1),
                             "status": "evaluated"})
                rows.append({**base, "model": "M1", "metric": "M1_vs_M2_bic_difference", "value": fits["M1"]["bic"] - fits["M2"]["bic"], "status": "evaluated"})
            if case == "single_broad_process":
                rows.append({**base, "model": "M2", "metric": "M2_splits_broad_process_tau_ratio",
                             "value": fits["M2"]["params"][4] / fits["M2"]["params"][2], "status": "evaluated"})
            scan, chosen = drt_scan(w, z)
            for d in scan:
                rows.append({**base, "model": "DRT", "metric": f"drt_n_processes_lambda={d['lambda']:g}", "value": len(d["processes"]), "status": "evaluated"})
                rows.append({**base, "model": "DRT", "metric": f"drt_R_total_lambda={d['lambda']:g}", "value": d["R_total"], "status": "evaluated"})
            rows.append({**base, "model": "DRT", "metric": "drt_selected_lambda", "value": chosen["lambda"], "status": "evaluated"})
            rows.append({**base, "model": "DRT", "metric": "drt_selected_n_processes", "value": len(chosen["processes"]), "status": "evaluated"})
    write_csv(out / "method_validation.csv", rows,
              ["case_id", "noise_level", "seed", "model", "metric", "value", "status", "source"])
    write_csv(out / "method_validation_spectra.csv", spectra)
    return rows


# ----------------------------------------------------------------- figures

def figures(out: Path, per, gitt_recs, temp_rows, temp_input, join_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig_dir = out / "figures"; fig_dir.mkdir(parents=True, exist_ok=True)
    socs = sorted(per)
    fig, axes = plt.subplots(2, len(socs), figsize=(3.2 * len(socs), 6))
    for j, s in enumerate(socs):
        d = per[s]; w, z = d["w"], d["z"]
        wf = np.logspace(math.log10(w.min()) - 0.5, math.log10(w.max()) + 0.5, 300)
        ax = axes[0, j]
        ax.plot(z.real, -z.imag, "ko", label="data")
        for m, c in (("M1", "tab:orange"), ("M2", "tab:blue"), ("MC", "tab:green")):
            zz = MODEL_FN[m](wf, d["fits"][m]["params"])
            ax.plot(zz.real, -zz.imag, color=c, lw=1, label=m)
        ax.set_title(f"SOC {s}"); ax.set_xlabel("Z' / ohm"); ax.set_ylabel("-Z'' / ohm"); ax.set_aspect("equal", "datalim")
        if j == 0:
            ax.legend(fontsize=7)
        ax = axes[1, j]
        for m, c in (("M1", "tab:orange"), ("M2", "tab:blue"), ("MC", "tab:green")):
            r = d["fits"][m]["zfit"] - z
            ax.semilogx(w / (2 * math.pi), r.real, "o-", color=c, ms=3, lw=0.8)
            ax.semilogx(w / (2 * math.pi), r.imag, "s--", color=c, ms=3, lw=0.8)
        ax.set_xlabel("f / Hz"); ax.set_ylabel("residual / ohm (o real, s imag)")
    fig.tight_layout(); fig.savefig(fig_dir / "eis_fits_and_residuals.png", dpi=110); plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(13, 7))
    g = [x for x in gitt_recs if x["proxy"] is not None]
    ax = axes[0, 0]
    ax.plot([x["soc"] for x in gitt_recs], [x["potential_V"] for x in gitt_recs], "ko-")
    for x in gitt_recs:
        ax.annotate(x["stage"] or "-", (x["soc"], x["potential_V"]), fontsize=7)
    ax.set_xlabel("SOC"); ax.set_ylabel("potential / V"); ax.set_title("GITT potential (stage rule input)")
    ax = axes[0, 1]
    ax.semilogy([x["soc"] for x in g], [x["proxy"] for x in g], "o-", label="gitt_proxy_sinv")
    ax.set_xlabel("SOC"); ax.set_ylabel("proxy / s^-1"); ax.set_title("GITT proxy")
    ax2 = ax.twinx()
    ax2.plot([x["soc"] for x in g], [x["delta_et_V"] for x in g], "r^--", label="delta_et_V")
    ax2.plot([x["soc"] for x in g], [x["delta_es_V"] for x in g], "gv--", label="delta_es_V")
    ax2.set_ylabel("V"); ax2.legend(fontsize=7, loc="center right")
    ax = axes[0, 2]
    ax.plot(socs, [per[s]["m2"]["params"][1] for s in socs], "o-", label="R_fast")
    ax.plot(socs, [per[s]["m2"]["params"][3] for s in socs], "s-", label="R_slow")
    ax.plot(socs, [per[s]["drt"]["R_total"] for s in socs], "k^--", label="DRT R_pol")
    ax.set_xlabel("SOC"); ax.set_ylabel("ohm"); ax.legend(fontsize=7); ax.set_title("EIS neutral components (M2)")
    ax = axes[1, 0]
    ax.semilogy(socs, [per[s]["m2"]["params"][2] for s in socs], "o-", label="tau_fast")
    ax.semilogy(socs, [per[s]["m2"]["params"][4] for s in socs], "s-", label="tau_slow")
    ax.set_xlabel("SOC"); ax.set_ylabel("s"); ax.legend(fontsize=7); ax.set_title("time constants")
    ax = axes[1, 1]
    jr = [r for r in join_rows if r["saxs_cluster_signal"] is not None]
    ax.plot([r["soc"] for r in jr], [r["saxs_cluster_signal"] for r in jr], "o-", label="cluster_signal")
    ax.plot([r["soc"] for r in jr], [r["saxs_density_delta"] for r in jr], "s-", label="density_delta")
    ax.set_xlabel("SOC"); ax.legend(fontsize=7); ax.set_title("SAXS proxies (raw)")
    ax = axes[1, 2]
    grp = {}
    for r in temp_input:
        grp.setdefault(r["mechanism"], []).append((fnum(r["temp_K"]), fnum(r["resistance_ohm"])))
    for row in temp_rows:
        pts = sorted(grp.get(row["mechanism"], []))
        if not pts or row["slope"] is None:
            continue
        x = np.array([1 / t for t, _ in pts])
        ax.plot(1000 * x, [math.log(R) for _, R in pts], "o", label=f"{row['mechanism']} Ea={row['Ea_eV']:.3f} eV")
        ax.plot(1000 * x, row["intercept"] + row["slope"] * x, "-", lw=0.8)
    ax.set_xlabel("1000/T / K^-1"); ax.set_ylabel("ln(R/ohm)"); ax.legend(fontsize=7); ax.set_title("Arrhenius ln(R)")
    fig.tight_layout(); fig.savefig(fig_dir / "cross_soc_key_quantities.png", dpi=110); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    for s in socs:
        d = per[s]["drt"]
        ax.semilogx(d["taus"], d["g"], label=f"SOC {s}")
    ax.set_xlabel("tau / s"); ax.set_ylabel("gamma / ohm per ln tau"); ax.legend(fontsize=7)
    ax.set_title("ridge-regularized NNLS DRT (selected lambda)")
    fig.tight_layout(); fig.savefig(fig_dir / "drt_distributions.png", dpi=110); plt.close(fig)


# ----------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/app/data")
    ap.add_argument("--out-dir", default="/app/results")
    args = ap.parse_args(argv)
    data, out = Path(args.data_dir), Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True); (out / "figures").mkdir(exist_ok=True)
    checks = Checks()
    audit, tables = audit_inputs(data)

    gitt_recs, splits = gitt_analysis(tables["gitt.csv"], checks)
    gitt_rows = []
    for x in gitt_recs:
        gitt_rows.append({"soc": x["soc"], "D_Na_cm2_s": None, "stage": x["stage"],
                          "gitt_proxy_sinv": x["proxy"], "D_over_L2_sinv": None if x["proxy"] is None else 4 / math.pi * x["proxy"],
                          "D_status": "geometry_missing" if x["valid"] else "not_computable_invalid_record",
                          "stage_status": x["stage_status"], "potential_V": x["potential_V"], "delta_es_V": x["delta_es_V"],
                          "delta_et_V": x["delta_et_V"], "pulse_s": x["pulse_s"], "in_log_decomposition": x["log_ok"],
                          "source_row": f"gitt.csv soc={x['soc']}"})
    write_csv(out / "gitt_diffusion_proxy.csv", gitt_rows,
              ["soc", "D_Na_cm2_s", "stage", "gitt_proxy_sinv", "D_over_L2_sinv", "D_status", "stage_status",
               "potential_V", "delta_es_V", "delta_et_V", "pulse_s", "in_log_decomposition", "source_row"])

    per = eis_analysis(tables["eis.csv"], checks, out)
    temp_rows = temperature_analysis(tables["temperature.csv"], checks)
    write_csv(out / "activation_energy.csv", temp_rows,
              ["mechanism", "Ea_eV", "n_temperatures", "intercept", "slope", "fit_status", "n_observations", "slope_se",
               "Ea_ci95_low", "Ea_ci95_high", "rmse_lnR", "Ea_eV_alt_lnR_over_T", "R_at_298K_ohm"])
    join_rows = join_analysis(per, gitt_recs, tables["saxs.csv"], checks)
    write_csv(out / "eis_saxs_join.csv", join_rows)
    method_validation(out)
    write_csv(out / "analysis_checks.csv", checks.rows,
              ["check_id", "analysis", "variant", "metric", "value", "n", "status", "n_unit", "note", "lambda"])
    with open(out / "data_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2, default=str)
    import matplotlib
    meta = {
        "command": f"python /app/coding/analyze.py --data-dir {args.data_dir} --out-dir {args.out_dir}",
        "python": sys.version, "platform": platform.platform(),
        "packages": {"numpy": np.__version__, "scipy": scipy.__version__, "matplotlib": matplotlib.__version__},
        "input_sha256": {k: v["sha256"] for k, v in audit["files"].items()},
        "random_seeds": {"bootstrap": SETTINGS["eis"]["bootstrap"]["seed"], "validation": SETTINGS["validation"]["seeds"]},
        "settings": SETTINGS,
        "gitt_main_split": {k: {"early_soc": [x["soc"] for x in v[0]], "reference_soc": [x["soc"] for x in v[1]]}
                            for k, v in splits.items()},
        "outputs": sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()),
    }
    figures(out, per, gitt_recs, temp_rows, tables["temperature.csv"], join_rows)
    meta["outputs"] = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()) + ["run_metadata.json"]
    with open(out / "run_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, default=str)
    print(f"[analyze] wrote {len(meta['outputs'])} files to {out}")


if __name__ == "__main__":
    os.environ.setdefault("MPLBACKEND", "Agg")
    main()
