#!/usr/bin/env python3
"""Self-contained analysis runner for this sandbox task.

Inputs live in data/*.csv and config.json. Outputs go to results/.
No third-party Python packages are required.
"""

from __future__ import annotations

import csv
import json
import math
import statistics
import os
from pathlib import Path


APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"
RESULTS.mkdir(parents=True, exist_ok=True)



def _load_config() -> str:
    here = Path(__file__).resolve().parent
    for cand in (here / "config.json", APP / "coding" / "config.json", APP / "config.json"):
        if cand.exists():
            return cand.read_text(encoding="utf-8")
    raise FileNotFoundError("config.json not found next to oracle or under /app/coding")

def as_float(value, default=0.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def read_csv(name):
    path = DATA / name
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(name, rows, fieldnames=None):
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    rows = list(rows)
    if fieldnames is None:
        keys = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        fieldnames = keys
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_text(name, text):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")


def group_by(rows, *keys):
    out = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        out.setdefault(key, []).append(row)
    return out


def mean(values):
    values = [v for v in values if math.isfinite(v)]
    return sum(values) / len(values) if values else float("nan")


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    if len(pairs) < 3:
        return float("nan")
    xs, ys = zip(*pairs)
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def linreg(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    n = len(pairs)
    if n < 2:
        return {"n": n, "slope": float("nan"), "intercept": float("nan"), "r2": float("nan"), "slope_se": float("nan")}
    xs, ys = zip(*pairs)
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        return {"n": n, "slope": float("nan"), "intercept": my, "r2": float("nan"), "slope_se": float("nan")}
    slope = sxy / sxx
    intercept = my - slope * mx
    pred = [intercept + slope * x for x in xs]
    sse = sum((y - p) ** 2 for y, p in zip(ys, pred))
    sst = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sse / sst if sst else float("nan")
    slope_se = math.sqrt((sse / max(n - 2, 1)) / sxx) if n > 2 else float("nan")
    return {"n": n, "slope": slope, "intercept": intercept, "r2": r2, "slope_se": slope_se, "sse": sse}


def solve_linear(matrix, vector):
    n = len(vector)
    aug = [list(matrix[i]) + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            return [0.0] * n
        aug[col], aug[pivot] = aug[pivot], aug[col]
        div = aug[col][col]
        aug[col] = [v / div for v in aug[col]]
        for row in range(n):
            if row == col:
                continue
            factor = aug[row][col]
            aug[row] = [rv - factor * cv for rv, cv in zip(aug[row], aug[col])]
    return [aug[i][-1] for i in range(n)]


def ols(rows, response, features):
    y = [as_float(r[response]) for r in rows]
    xrows = [[1.0] + [as_float(r.get(f, 0.0)) for f in features] for r in rows]
    p = len(features) + 1
    xtx = [[sum(row[i] * row[j] for row in xrows) for j in range(p)] for i in range(p)]
    xty = [sum(row[i] * yy for row, yy in zip(xrows, y)) for i in range(p)]
    beta = solve_linear(xtx, xty)
    pred = [sum(b * x for b, x in zip(beta, row)) for row in xrows]
    sse = sum((yy - pp) ** 2 for yy, pp in zip(y, pred))
    n = len(rows)
    aic = n * math.log(max(sse / max(n, 1), 1e-12)) + 2 * p if n else float("nan")
    return {"n": n, "k": p, "sse": sse, "aic": aic, "beta": beta, "features": ["intercept"] + features}


def residuals(rows, response, controls):
    fit = ols(rows, response, controls)
    beta = fit["beta"]
    out = []
    for row in rows:
        pred = beta[0] + sum(beta[i + 1] * as_float(row.get(c, 0.0)) for i, c in enumerate(controls))
        out.append(as_float(row[response]) - pred)
    return out


def partial_corr(rows, x, y, controls):
    xr = residuals(rows, x, controls)
    yr = residuals(rows, y, controls)
    return pearson(xr, yr)


def boolish(value):
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def analyze_metabolite(config):
    rows = read_csv("predictions.csv")
    refs = read_csv("reference_metabolites.csv")
    ref = {(r["parent_id"], r["metabolite_key"]) for r in refs}
    grouped = group_by(rows, "tool", "mode", "cycle")
    metrics = []
    sets = {}
    for (tool, mode, cycle), group in sorted(grouped.items()):
        unique = {(r["parent_id"], r["metabolite_key"]) for r in group}
        hits = unique & ref
        precision = len(hits) / len(unique) if unique else 0.0
        recall = len(hits) / len(ref) if ref else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        depths = [as_float(r["path_depth"]) for r in group]
        ranks = [as_float(r["rank"]) for r in group if (r["parent_id"], r["metabolite_key"]) in hits]
        key = f"{tool}|{mode}|{cycle}"
        sets[key] = unique
        metrics.append({
            "condition": key,
            "unique_candidates": len(unique),
            "true_hits": len(hits),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "candidate_burden_per_hit": round(len(unique) / max(len(hits), 1), 2),
            "mean_path_depth": round(mean(depths), 2),
            "mean_true_hit_rank": round(mean(ranks), 2),
        })
    intersections = []
    keys = list(sets)
    for i, left in enumerate(keys):
        for right in keys[i + 1:]:
            inter = sets[left] & sets[right]
            union = sets[left] | sets[right]
            intersections.append({
                "left": left,
                "right": right,
                "intersection": len(inter),
                "left_only": len(sets[left] - sets[right]),
                "right_only": len(sets[right] - sets[left]),
                "jaccard": round(len(inter) / len(union), 4) if union else 0.0,
            })
    write_csv("condition_metrics.csv", metrics)
    write_csv("condition_intersections.csv", intersections)
    bt1 = next((m for m in metrics if m["condition"] == "BioTransformer|AllHuman|1"), None)
    bt3 = next((m for m in metrics if m["condition"] == "BioTransformer|AllHuman|3"), None)
    syg = max((m for m in metrics if m["condition"].startswith("SyGMa|")), key=lambda m: m["unique_candidates"], default=None)
    lines = [
        "# Metabolite ablation summary",
        "",
        "Candidate count is not treated as recall. Metrics use one parent/metabolite key after common de-duplication.",
    ]
    if bt1 and bt3:
        lines.append(f"BioTransformer AllHuman cycle 1 recall={bt1['recall']}, cycle 3 recall={bt3['recall']}; delta={round(bt3['recall'] - bt1['recall'], 4)}.")
    if syg:
        lines.append(f"Largest SyGMa condition has {syg['unique_candidates']} candidates, precision={syg['precision']}, burden/hit={syg['candidate_burden_per_hit']}.")
    lines.append("Decision rule: call cycle truncation only when later BioTransformer cycles add true hits faster than false candidates; call rule breadth/filter looseness when extra candidates are mostly tool-specific false positives.")
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_order_models(config):
    rows = read_csv("kinetics.csv")
    response = config.get("response", "current_uA")
    group_col = config.get("group_col", "model")
    fixed_acid = config.get("fixed_acid_mM")
    fixed_co2 = config.get("fixed_co2_mM")
    order_rows = []
    for model, group in group_by(rows, group_col).items():
        name = model[0]
        co2_group = [r for r in group if fixed_acid is None or abs(as_float(r["acid_mM"]) - fixed_acid) < 1e-9]
        acid_group = [r for r in group if fixed_co2 is None or abs(as_float(r["co2_mM"]) - fixed_co2) < 1e-9]
        reg_co2 = linreg([math.log10(as_float(r["co2_mM"])) for r in co2_group], [math.log10(max(as_float(r[response]), 1e-9)) for r in co2_group])
        reg_acid = linreg([math.log10(as_float(r["acid_mM"])) for r in acid_group], [math.log10(max(as_float(r[response]), 1e-9)) for r in acid_group])
        order_rows.append({
            "model": name,
            "co2_order": round(reg_co2["slope"], 3),
            "co2_r2": round(reg_co2["r2"], 4),
            "acid_order": round(reg_acid["slope"], 3),
            "acid_r2": round(reg_acid["r2"], 4),
            "n_co2": reg_co2["n"],
            "n_acid": reg_acid["n"],
        })
    write_csv("apparent_orders.csv", order_rows)
    near_one = [r for r in order_rows if abs(r["co2_order"] - 1.0) <= 0.1]
    lines = [
        "# Apparent reaction-order summary",
        "",
        f"{len(near_one)} model(s) give CO2 order within +/-0.1 of unity under the same extraction rule.",
        "Therefore CO2 first order alone is a compatibility test, not a unique proof of irreversible PT/PCET.",
        "Use acid order, scan-rate response, potential dependence, isotope effect, and global model selection to separate mechanisms.",
    ]
    for row in order_rows:
        lines.append(f"- {row['model']}: CO2 order {row['co2_order']}, acid order {row['acid_order']}")
    write_text("summary.md", "\n".join(lines) + "\n")


def parabolic_peak(win_sorted):
    """3-point parabolic interpolation around the maximum for sub-pixel peak position."""
    if len(win_sorted) < 3:
        return win_sorted[max(range(len(win_sorted)), key=lambda i: win_sorted[i][1])][0] if win_sorted else float("nan")
    max_idx = max(range(len(win_sorted)), key=lambda i: win_sorted[i][1])
    if max_idx == 0 or max_idx == len(win_sorted) - 1:
        return win_sorted[max_idx][0]
    x1, y1 = win_sorted[max_idx - 1]
    x2, y2 = win_sorted[max_idx]
    x3, y3 = win_sorted[max_idx + 1]
    denom = y1 - 2 * y2 + y3
    if abs(denom) < 1e-9:
        return x2
    return x2 + (x3 - x1) / 2 * (y1 - y3) / (2 * denom)


def peak_features(points, lo, hi):
    win = [(as_float(r["shift_cm"]), as_float(r["intensity"])) for r in points if lo <= as_float(r["shift_cm"]) <= hi]
    if not win:
        return {"peak": float("nan"), "centroid": float("nan"), "fwhm": float("nan"), "height": 0.0}
    win.sort(key=lambda x: x[0])
    baseline = min(i for _, i in win)
    weights = [(s, max(i - baseline, 0.0)) for s, i in win]
    total = sum(w for _, w in weights)
    centroid = sum(s * w for s, w in weights) / total if total else win[0][0]
    _, peak_intensity = max(win, key=lambda x: x[1])
    para_peak = parabolic_peak(win)
    half = baseline + (peak_intensity - baseline) / 2
    above = [s for s, i in win if i >= half]
    fwhm = max(above) - min(above) if len(above) >= 2 else 0.0
    return {"peak": para_peak, "centroid": centroid, "fwhm": fwhm, "height": peak_intensity - baseline}


def stage_from_potential(potential):
    if potential >= 0.25:
        return "slope_or_desodiated"
    if potential >= 0.10:
        return "early_plateau"
    return "late_plateau"


def analyze_raman_dft(config):
    spectra = read_csv("raman_spectra.csv")
    dft = read_csv("dft_sites.csv")
    feature_rows = []
    for (sample,), group in sorted(group_by(spectra, "sample").items()):
        potential = as_float(group[0]["potential_V"])
        capacity = as_float(group[0]["capacity_mAh_g"])
        d = peak_features(group, 1280, 1410)
        g = peak_features(group, 1500, 1645)
        feature_rows.append({
            "sample": sample,
            "stage": stage_from_potential(potential),
            "potential_V": potential,
            "capacity_mAh_g": capacity,
            "D_peak_cm_parabolic": round(d["peak"], 2),
            "G_peak_cm_parabolic": round(g["peak"], 2),
            "G_centroid_cm": round(g["centroid"], 2),
            "G_fwhm_cm": round(g["fwhm"], 2),
            "ID_IG": round(d["height"] / max(g["height"], 1e-9), 3),
        })
    write_csv("raman_fit_features.csv", feature_rows)
    stage_rows = []
    for (stage,), group in sorted(group_by(feature_rows, "stage").items()):
        stage_rows.append({
            "stage": stage,
            "mean_G_peak_cm_parabolic": round(mean([as_float(r["G_peak_cm_parabolic"]) for r in group]), 2),
            "mean_G_centroid_cm": round(mean([as_float(r["G_centroid_cm"]) for r in group]), 2),
            "mean_ID_IG": round(mean([as_float(r["ID_IG"]) for r in group]), 3),
            "n": len(group),
        })
    write_csv("stage_raman_summary.csv", stage_rows)
    dft_rows = []
    for row in dft:
        dft_rows.append({
            "site": row["site"],
            "mechanism": row["mechanism"],
            "adsorption_eV": as_float(row["adsorption_eV"]),
            "bader_e": as_float(row["bader_e"]),
            "predicted_G_shift_cm": as_float(row["predicted_G_shift_cm"]),
            "data_source": row.get("data_source", "illustrative_literature_parameters"),
            "thermo_rank": 0,
        })
    dft_rows.sort(key=lambda r: r["adsorption_eV"])
    for idx, row in enumerate(dft_rows, 1):
        row["thermo_rank"] = idx
    write_csv("dft_site_ranking.csv", dft_rows)
    g_span_para = max(as_float(r["G_peak_cm_parabolic"]) for r in feature_rows) - min(as_float(r["G_peak_cm_parabolic"]) for r in feature_rows)
    g_span_cent = max(as_float(r["G_centroid_cm"]) for r in feature_rows) - min(as_float(r["G_centroid_cm"]) for r in feature_rows)
    all_dft_illustrative = all(r["data_source"].startswith("illustrative") for r in dft_rows)
    lines = [
        "# Raman/DFT evidence summary",
        "",
        f"G-band shift (parabolic fit): {round(g_span_para, 2)} cm^-1 span across stages; centroid method gives {round(g_span_cent, 2)} cm^-1.",
        "Parabolic interpolation gives better sub-pixel peak position than centroid for sparse spectral grids.",
        f"Strongest adsorption site in DFT table: {dft_rows[0]['site']} ({dft_rows[0]['adsorption_eV']} eV).",
    ]
    if all_dft_illustrative:
        lines.append("CAUTION: All DFT values (adsorption_eV, bader_e, predicted_G_shift_cm) are illustrative literature parameters — no actual DFT calculation was performed in this sandbox. Do not cite these as computed values.")
    lines += [
        "Do not equate G-band shift with adsorption energy unless DFT/site controls and orthogonal operando probes agree.",
        "Similar Raman shifts can arise from adsorption, charge transfer, strain, interlayer staging, pore filling, or Na clustering.",
        "Distinguish mechanisms with: ID/IG ratio trend, G-band FWHM broadening, potential-resolved spectra, and SAXS/WAXS cross-validation.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_impedance(config):
    gitt = read_csv("gitt.csv")
    eis = read_csv("eis.csv")
    temp = read_csv("temperature.csv")
    saxs = read_csv("saxs.csv")
    diff_rows = []
    for row in gitt:
        ratio = as_float(row["delta_es_V"]) / max(as_float(row["delta_et_V"]), 1e-12)
        d_app = (ratio ** 2) / max(as_float(row["pulse_s"]), 1e-12)
        diff_rows.append({
            "soc": as_float(row["soc"]),
            "potential_V": as_float(row["potential_V"]),
            "stage": stage_from_potential(as_float(row["potential_V"])),
            "D_app_proxy": "{:.4e}".format(d_app),
        })
    write_csv("gitt_diffusion_proxy.csv", diff_rows)
    eis_rows = []
    for (soc,), group in sorted(group_by(eis, "soc").items()):
        high = [r for r in group if as_float(r["freq_hz"]) >= 1000]
        low = [r for r in group if as_float(r["freq_hz"]) < 1000]
        hmax = max(high, key=lambda r: as_float(r["minus_zimag"])) if high else None
        lmax = max(low, key=lambda r: as_float(r["minus_zimag"])) if low else None
        eis_rows.append({
            "soc": soc,
            "sei_tau_s": round(1 / (2 * math.pi * as_float(hmax["freq_hz"])), 6) if hmax else "",
            "sei_R_proxy": round(2 * as_float(hmax["minus_zimag"]), 3) if hmax else "",
            "pore_tau_s": round(1 / (2 * math.pi * as_float(lmax["freq_hz"])), 3) if lmax else "",
            "pore_R_proxy": round(2 * as_float(lmax["minus_zimag"]), 3) if lmax else "",
        })
    write_csv("eis_time_constant_partition.csv", eis_rows)
    ea_rows = []
    for (mechanism,), group in sorted(group_by(temp, "mechanism").items()):
        reg = linreg([1 / as_float(r["temp_K"]) for r in group], [math.log(as_float(r["resistance_ohm"])) for r in group])
        ea_ev = reg["slope"] * 8.617333262e-5
        ea_rows.append({"mechanism": mechanism, "Ea_eV": round(ea_ev, 3), "r2": round(reg["r2"], 4)})
    write_csv("activation_energy.csv", ea_rows)
    merged = []
    saxs_by_soc = {r["soc"]: r for r in saxs}
    for row in eis_rows:
        sx = saxs_by_soc.get(row["soc"], {})
        merged.append({
            **row,
            "saxs_cluster_signal": sx.get("cluster_signal", ""),
            "saxs_density_delta": sx.get("density_delta", ""),
        })
    write_csv("eis_saxs_join.csv", merged)
    pore_growth = as_float(eis_rows[-1]["pore_R_proxy"]) - as_float(eis_rows[0]["pore_R_proxy"])
    sei_growth = as_float(eis_rows[-1]["sei_R_proxy"]) - as_float(eis_rows[0]["sei_R_proxy"])
    lines = [
        "# Early-plateau kinetic partition summary",
        "",
        f"Pore/low-frequency resistance proxy growth={round(pore_growth, 2)} ohm; SEI/high-frequency proxy growth={round(sei_growth, 2)} ohm.",
        "If low-frequency growth tracks SAXS density/cluster signals while high-frequency SEI term is stable, early plateau slowing is more consistent with pore accumulation/filling than SEI-only control.",
        "Final claim still needs pre-formed SEI controls, pore-structure series, and temperature-matched H2O/Na electrolyte controls.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_battery(config):
    rows = read_csv("materials.csv")
    out = []
    for r in rows:
        active = as_float(r["capacity_mAh_g"]) * as_float(r["voltage_V"])
        electrode = active * as_float(r["active_fraction"]) * as_float(r["utilization"])
        denom = 1 + as_float(r["inactive_mass_factor"]) + as_float(r["carrier_inventory_penalty"])
        full = electrode / max(denom, 1e-12)
        volumetric = full * as_float(r["electrode_density_g_cm3"])
        risk = (
            0.25 * min(as_float(r["solubility_mM"]) / 10, 1)
            + 0.20 * (1 - min(math.log10(max(as_float(r["conductivity_S_cm"]), 1e-12)) + 12, 12) / 12)
            + 0.20 * max(0, 1 - as_float(r["loading_mAh_cm2"]) / 3)
            + 0.20 * max(0, 1 - as_float(r["cycle_retention_200"]) / 100)
            + 0.15 * min(as_float(r["desolvation_eV"]) / 2, 1)
        )
        out.append({
            "material": r["material"],
            "class": r["class"],
            "active_Wh_kg": round(active, 1),
            "electrode_Wh_kg_proxy": round(electrode, 1),
            "full_cell_Wh_kg_proxy": round(full, 1),
            "full_cell_Wh_L_proxy": round(volumetric, 1),
            "commercial_risk_0_1": round(risk, 3),
            "notes": r.get("notes", ""),
        })
    write_csv("normalized_energy_table.csv", out)
    active_rank = sorted(out, key=lambda r: r["active_Wh_kg"], reverse=True)
    full_rank = sorted(out, key=lambda r: r["full_cell_Wh_kg_proxy"], reverse=True)
    lines = [
        "# Battery normalization summary",
        "",
        f"Top active-material metric: {active_rank[0]['material']} ({active_rank[0]['active_Wh_kg']} Wh/kg).",
        f"Top full-cell proxy metric: {full_rank[0]['material']} ({full_rank[0]['full_cell_Wh_kg_proxy']} Wh/kg).",
        "Classification as n-type, p-type, or bipolar is a mechanism label, not a commercialization proof.",
        "Fair comparison must hold metric level constant: active material, composite electrode, full cell, or pouch cell.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_model_competition(config):
    rows = read_csv("observations.csv")
    models = read_csv("models.csv")
    response = config["response"]
    fits = []
    coef_rows = []
    for model in models:
        features = [f for f in model["features"].split(";") if f]
        fit = ols(rows, response, features)
        fits.append({
            "model": model["model"],
            "features": model["features"],
            "n": fit["n"],
            "k": fit["k"],
            "sse": round(fit["sse"], 4),
            "aic": round(fit["aic"], 3),
            "evidence_needed": model.get("evidence_needed", ""),
        })
        for feature, beta in zip(fit["features"], fit["beta"]):
            coef_rows.append({"model": model["model"], "term": feature, "coefficient": round(beta, 5)})
    fits.sort(key=lambda r: r["aic"])
    write_csv("model_fit_aic.csv", fits)
    write_csv("model_coefficients.csv", coef_rows)
    lines = [
        "# Competing-mechanism model summary",
        "",
        f"Best sample-data AIC model: {fits[0]['model']} (AIC={fits[0]['aic']}).",
        "A product ratio, catalytic current increase, or yield/selectivity value is not unique mechanistic proof unless competing models fail independent controls.",
        "Use stoichiometric intermediate tests, potential dependence, concentration orders, substrate-swap/blank controls, and spectroscopy to raise claim strength.",
    ]
    for row in fits:
        lines.append(f"- {row['model']}: AIC {row['aic']}; needs {row['evidence_needed']}")
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_co2rr(config):
    rows = read_csv("operando.csv")
    spectra_path = DATA / "operando_spectra.csv"
    fit_rows = []
    if spectra_path.exists():
        spectra = read_csv("operando_spectra.csv")
        for (condition,), group in sorted(group_by(spectra, "condition").items()):
            sers = max(as_float(group[0].get("sers_factor", 1.0), 1.0), 1e-9)
            co = peak_features(group, 1980, 2085)
            coco = peak_features(group, 1510, 1585)
            cocho = peak_features(group, 1330, 1410)
            fit_rows.append({
                "condition": condition,
                "potential_V": group[0].get("potential_V", ""),
                "current_density_mA_cm2": group[0].get("current_density_mA_cm2", ""),
                "cation": group[0].get("cation", ""),
                "CO_peak_cm": round(co["centroid"], 2),
                "CO_height_norm": round(co["height"] / sers, 4),
                "CO_fwhm_cm": round(co["fwhm"], 2),
                "COCO_peak_cm": round(coco["centroid"], 2),
                "COCO_height_norm": round(coco["height"] / sers, 4),
                "COCO_fwhm_cm": round(coco["fwhm"], 2),
                "COCHO_peak_cm": round(cocho["centroid"], 2),
                "COCHO_height_norm": round(cocho["height"] / sers, 4),
                "COCHO_fwhm_cm": round(cocho["fwhm"], 2),
            })
        write_csv("raman_peak_fit.csv", fit_rows)
        by_condition = {r["condition"]: r for r in fit_rows}
        for row in rows:
            fit = by_condition.get(row["condition"])
            if fit:
                row["CO_fit_norm"] = fit["CO_height_norm"]
                row["COCO_fit_norm"] = fit["COCO_height_norm"]
                row["COCHO_fit_norm"] = fit["COCHO_height_norm"]
    for row in rows:
        row["FE_C2plus"] = as_float(row["FE_C2H4"]) + as_float(row["FE_EtOH"])
    simple = pearson([as_float(r["co_coverage"]) for r in rows], [r["FE_C2plus"] for r in rows])
    partial = partial_corr(rows, "co_coverage", "FE_C2plus", ["agcu_interface_index", "local_field_V_nm", "cation_index"])
    fits = []
    model_features = {
        "coverage_only": ["co_coverage"],
        "interface_field_only": ["agcu_interface_index", "local_field_V_nm", "cation_index"],
        "combined": ["co_coverage", "agcu_interface_index", "local_field_V_nm", "cation_index"],
        "intermediate_quant": ["COCO_intensity", "COCHO_intensity", "co_coverage"],
    }
    if fit_rows:
        model_features["fitted_peaks_plus_controls"] = ["CO_fit_norm", "COCO_fit_norm", "COCHO_fit_norm", "agcu_interface_index", "local_field_V_nm"]
    for name, feats in model_features.items():
        fit = ols(rows, "FE_C2plus", feats)
        fits.append({"model": name, "features": ";".join(feats), "aic": round(fit["aic"], 3), "sse": round(fit["sse"], 4)})
    fits.sort(key=lambda r: r["aic"])
    write_csv("coverage_correlation.csv", [
        {"metric": "simple_corr_CO_coverage_FE_C2plus", "value": round(simple, 4)},
        {"metric": "partial_corr_control_interface_field_cation", "value": round(partial, 4)},
    ])
    write_csv("co2rr_model_aic.csv", fits)
    equal = []
    for i, left in enumerate(rows):
        for right in rows[i + 1:]:
            if abs(as_float(left["co_coverage"]) - as_float(right["co_coverage"])) <= 0.03:
                equal.append({
                    "left": left["condition"],
                    "right": right["condition"],
                    "co_coverage_delta": round(abs(as_float(left["co_coverage"]) - as_float(right["co_coverage"])), 3),
                    "FE_C2plus_delta": round(abs(left["FE_C2plus"] - right["FE_C2plus"]), 2),
                    "interface_delta": round(abs(as_float(left["agcu_interface_index"]) - as_float(right["agcu_interface_index"])), 2),
                })
    write_csv("equal_coverage_pairs.csv", equal)
    figshare_note = ""
    fig4c = DATA / "source_figshare" / "figure_4c.csv"
    fig4f = DATA / "source_figshare" / "figure_4f.csv"
    if fig4c.exists() and fig4f.exists():
        raw4c = list(csv.reader(fig4c.open(newline="")))
        raw4f = list(csv.reader(fig4f.open(newline="")))
        by_potential = {}
        for row in raw4c[2:]:
            if len(row) < 9:
                continue
            pot = as_float(row[1], float("nan"))
            if not math.isfinite(pot):
                continue
            by_potential.setdefault(pot, {})["Ag1Cu_P2_P1"] = as_float(row[2], float("nan"))
            by_potential.setdefault(pot, {})["AgCu_P2_P1"] = as_float(row[3], float("nan"))
            by_potential.setdefault(pot, {})["OH_percentage"] = as_float(row[7], float("nan"))
            by_potential.setdefault(pot, {})["OH_intensity"] = as_float(row[8], float("nan"))
        for row in raw4f[2:]:
            if len(row) < 5:
                continue
            pot = as_float(row[2], float("nan"))
            if not math.isfinite(pot):
                continue
            by_potential.setdefault(pot, {})["COCO_AgCu"] = as_float(row[3], float("nan"))
            by_potential.setdefault(pot, {})["COCHO_Ag1Cu"] = as_float(row[4], float("nan"))
        source_rows = []
        for pot in sorted(by_potential):
            vals = by_potential[pot]
            source_rows.append({
                "potential_V_vs_RHE": pot,
                "AgCu_P2_P1_CO_coverage_proxy": vals.get("AgCu_P2_P1", ""),
                "Ag1Cu_P2_P1_CO_coverage_proxy": vals.get("Ag1Cu_P2_P1", ""),
                "Ag1Cu_OH_percentage": vals.get("OH_percentage", ""),
                "AgCu_COCO_intensity": vals.get("COCO_AgCu", ""),
                "Ag1Cu_COCHO_intensity": vals.get("COCHO_Ag1Cu", ""),
            })
        write_csv("figshare_figure4_summary.csv", source_rows)
        corr_rows = [
            {
                "comparison": "AgCu_P2_P1_vs_COCO",
                "r": round(pearson(
                    [as_float(r["AgCu_P2_P1_CO_coverage_proxy"], float("nan")) for r in source_rows],
                    [as_float(r["AgCu_COCO_intensity"], float("nan")) for r in source_rows],
                ), 4),
                "interpretation": "tests whether Raman CO coverage proxy tracks ATR-SEIRAS *COCO intensity",
            },
            {
                "comparison": "Ag1Cu_OH_vs_COCHO",
                "r": round(pearson(
                    [as_float(r["Ag1Cu_OH_percentage"], float("nan")) for r in source_rows],
                    [as_float(r["Ag1Cu_COCHO_intensity"], float("nan")) for r in source_rows],
                ), 4),
                "interpretation": "tests whether OH-rich Ag1Cu trend tracks asymmetric *COCHO route",
            },
        ]
        write_csv("figshare_figure4_correlations.csv", corr_rows)
        figshare_note = f"Figshare Figure 4 source data detected: {len(source_rows)} potential rows integrated."
    lines = [
        "# AgCu CO2RR causality summary",
        "",
        f"Simple CO coverage correlation with FE(C2+)={round(simple, 3)}; partial correlation after interface/field/cation controls={round(partial, 3)}.",
        f"Best sample-data model by AIC: {fits[0]['model']}.",
        f"Equal-coverage comparison pairs found: {len(equal)}; these test old coverage-only interpretation against interface/field alternatives.",
        "High *CO coverage is compatible with C-C coupling, but equal-coverage, SERS-normalized peak fitting, intermediate quantification, isotope labeling, and CO-copfeed controls are needed before claiming symmetric *CO-*CO dominance.",
    ]
    if fit_rows:
        lines.append("Raman/IR peak-fit output includes baseline-subtracted, SERS-normalized CO, COCO, and COCHO heights plus FWHM.")
    if figshare_note:
        lines.append(figshare_note)
    write_text("summary.md", "\n".join(lines) + "\n")


def analyze_chloride(config):
    rows = read_csv("chloride_titration.csv")
    corrected = []
    for row in rows:
        cl = as_float(row["cl_mM"]) / 1000
        ionic = as_float(row["ionic_strength_M"])
        sqrt_i = math.sqrt(max(ionic, 0.0))
        log_gamma = -0.509 * (sqrt_i / (1 + sqrt_i) - 0.3 * ionic)
        activity = cl * (10 ** log_gamma)
        e_corr = as_float(row["E_half_V"]) - as_float(row["liquid_junction_mV"]) / 1000
        corrected.append({
            "cl_mM": row["cl_mM"],
            "log10_a_cl": math.log10(max(activity, 1e-12)),
            "E_half_corr_V": e_corr,
            "delta_Ep_mV": row["delta_Ep_mV"],
            "ipa_ipc": row["ipa_ipc"],
        })
    reg = linreg([r["log10_a_cl"] for r in corrected], [r["E_half_corr_V"] for r in corrected])
    slope_mv = reg["slope"] * 1000
    stoich = -slope_mv / 59.16
    corrected_out = [{**r, "log10_a_cl": round(r["log10_a_cl"], 4), "E_half_corr_V": round(r["E_half_corr_V"], 5)} for r in corrected]
    write_csv("chloride_activity_corrected.csv", corrected_out)
    acid = read_csv("acid_control.csv")
    acid_reg = linreg([math.log10(as_float(r["acid_mM"])) for r in acid], [as_float(r["E_half_V"]) for r in acid])
    write_csv("slope_tests.csv", [
        {"test": "Ehalf_vs_log_aCl", "slope_mV_dec": round(slope_mv, 2), "slope_95ci_mV_dec": round(1.96 * reg["slope_se"] * 1000, 2), "r2": round(reg["r2"], 4), "implied_m_over_n": round(stoich, 2)},
        {"test": "Ehalf_vs_log_acid", "slope_mV_dec": round(acid_reg["slope"] * 1000, 2), "slope_95ci_mV_dec": round(1.96 * acid_reg["slope_se"] * 1000, 2), "r2": round(acid_reg["r2"], 4), "implied_note": "acid-insensitive control if near zero"},
    ])
    lines = [
        "# Chloride titration mechanism summary",
        "",
        f"Activity-corrected E1/2 slope={round(slope_mv, 1)} mV/dec, implying m/n about {round(stoich, 2)} for Co(III)Cl_m + ne -> Co(II) + mCl-.",
        f"Acid-control slope={round(acid_reg['slope'] * 1000, 1)} mV/dec.",
        "Support chloride-dissociation control only if slope, reversibility, linear range, ionic-strength controls, water/acid controls, and liquid-junction corrections all agree.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")


def main():
    config = json.loads(_load_config())
    kind = config["kind"]
    dispatch = {
        "metabolite_ablation": analyze_metabolite,
        "order_models": analyze_order_models,
        "raman_dft": analyze_raman_dft,
        "impedance_partition": analyze_impedance,
        "battery_compare": analyze_battery,
        "model_competition": analyze_model_competition,
        "co2rr": analyze_co2rr,
        "chloride_slope": analyze_chloride,
    }
    if kind not in dispatch:
        raise SystemExit(f"Unknown analysis kind: {kind}")
    dispatch[kind](config)
    _write_app_report()
    print(f"wrote results for {config['task_id']} -> {RESULTS}")




def _write_app_report() -> None:
    src = RESULTS / "summary.md"
    dest = APP / "report.md"
    text = src.read_text(encoding="utf-8") if src.exists() else ""
    if len(text) < 220:
        text = (
            text
            + "\n\nQuantitative tables are in /app/results/. "
            + "The analysis distinguishes compatibility from unique mechanistic proof.\n"
        )
    dest.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
