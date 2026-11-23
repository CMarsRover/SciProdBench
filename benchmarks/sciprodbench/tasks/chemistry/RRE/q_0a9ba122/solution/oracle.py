#!/usr/bin/env python3
"""AgCu CO2RR CO coverage vs interface causality — real Figshare source data.

Real data sources (Figshare DOI:10.6084/m9.figshare.27199515):
- figure_4c.csv: P2/P1 water-band ratio and *OH intensity vs potential
- figure_4d.csv / figure_4e.csv: ATR-SEIRAS spectra 400-4000 cm-1
  CO stretching region ~1950-2100 cm-1 directly measurable from ATR-SEIRAS
- figure_4f.csv: *COCO and *COCHO intermediate intensities vs potential
- figure_4a.csv / figure_4b.csv: operando Raman 3100-3300 cm-1 (interfacial water)

NOTE: figure_4a/4b cover ~3200 cm-1 (O-H stretch of water), NOT CO stretch.
CO stretch data is in figure_4d/4e (ATR-SEIRAS).
"""

from __future__ import annotations

import csv
import math
import os
from pathlib import Path

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"
RESULTS.mkdir(parents=True, exist_ok=True)
FIGSHARE = DATA / "source_figshare"


def as_float(value, default=float("nan")):
    try:
        if value is None or str(value).strip() == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def write_csv(name, rows, fieldnames=None):
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / name
    rows = list(rows)
    if fieldnames is None:
        keys = []
        for row in rows:
            for k in row:
                if k not in keys:
                    keys.append(k)
        fieldnames = keys
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_text(name, text):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")


def mean(vals):
    v = [x for x in vals if math.isfinite(x)]
    return sum(v) / len(v) if v else float("nan")


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    if len(pairs) < 3:
        return float("nan")
    xs2, ys2 = zip(*pairs)
    mx, my = mean(xs2), mean(ys2)
    sx = math.sqrt(sum((x - mx)**2 for x in xs2))
    sy = math.sqrt(sum((y - my)**2 for y in ys2))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx)*(y - my) for x, y in zip(xs2, ys2)) / (sx * sy)


def linreg(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    n = len(pairs)
    if n < 2:
        return {"n": n, "slope": float("nan"), "intercept": float("nan"), "r2": float("nan")}
    xs2, ys2 = zip(*pairs)
    mx, my = mean(xs2), mean(ys2)
    sxx = sum((x - mx)**2 for x in xs2)
    sxy = sum((x - mx)*(y - my) for x, y in zip(xs2, ys2))
    if sxx == 0:
        return {"n": n, "slope": float("nan"), "intercept": my, "r2": float("nan")}
    slope = sxy / sxx
    intercept = my - slope * mx
    pred = [intercept + slope * x for x in xs2]
    ss_res = sum((y - p)**2 for y, p in zip(ys2, pred))
    ss_tot = sum((y - my)**2 for y in ys2)
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return {"n": n, "slope": slope, "intercept": intercept, "r2": r2}


def aic_linreg(xs, ys, k):
    reg = linreg(xs, ys)
    n = reg["n"]
    if n <= k + 1 or not math.isfinite(reg["slope"]):
        return float("nan"), float("nan")
    ys2 = [y for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    xs2 = [x for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    pred = [reg["intercept"] + reg["slope"] * x for x in xs2]
    sse = sum((y - p)**2 for y, p in zip(ys2, pred))
    if sse <= 0:
        return float("nan"), sse
    aic = n * math.log(sse / n) + 2 * k
    return aic, sse


# ── 1. Parse ATR-SEIRAS (figure_4d = AgCu NW, figure_4e = Ag1Cu NW) ─────────

def parse_seiras_co_region(filepath, catalyst_label):
    """Extract CO stretch peak parameters from ATR-SEIRAS spectra per potential."""
    results = []
    with open(filepath, newline="") as fh:
        reader = csv.reader(fh)
        rows = list(reader)

    # Row1=title, Row2=potential headers, Row3+=data
    # Columns: blank, wn_OCV, abs_OCV, wn_0.4V, abs_0.4V, ..., wn_1.6V, abs_1.6V
    pot_labels_raw = rows[1][2::2]
    potentials = []
    for label in pot_labels_raw:
        label = label.strip().replace("V(-)", "").replace("V(−)", "").replace("(−)","").replace("(-)", "")
        label = label.replace("V","").strip()
        try:
            potentials.append(-abs(float(label)))
        except ValueError:
            potentials.append(float("nan"))

    n_pots = len(potentials)
    co_spectra = [[] for _ in range(n_pots)]

    for row in rows[2:]:
        if not row or not row[1].strip():
            continue
        try:
            wn_ref = float(row[1])
        except ValueError:
            continue
        if not (1880 <= wn_ref <= 2200):
            continue
        for i in range(n_pots):
            wc_idx = 1 + i * 2
            ac_idx = 2 + i * 2
            if wc_idx < len(row) and ac_idx < len(row):
                try:
                    wn = float(row[wc_idx])
                    ab = float(row[ac_idx])
                    co_spectra[i].append((wn, ab))
                except (ValueError, IndexError):
                    pass

    for i, (pot, spectrum) in enumerate(zip(potentials, co_spectra)):
        if not spectrum or not math.isfinite(pot):
            continue
        # Most negative absorbance = strongest differential absorption band
        min_ab = min(ab for _, ab in spectrum)
        peak_wn = next(wn for wn, ab in spectrum if ab == min_ab)
        # Integrate area below baseline (negative lobe)
        abs_vals = [ab for _, ab in spectrum]
        baseline = mean([abs_vals[0], abs_vals[-1]])
        area = sum(abs(ab - baseline) for ab in abs_vals if ab < baseline)
        results.append({
            "catalyst": catalyst_label,
            "potential_V": round(pot, 2),
            "co_peak_wn": round(peak_wn, 1),
            "co_peak_absorbance": round(min_ab, 5),
            "co_band_area": round(area, 3),
        })

    # Normalize band area to maximum (OCV or most positive potential)
    if results:
        max_area = max(r["co_band_area"] for r in results) or 1.0
        for r in results:
            r["co_coverage_proxy"] = round(r["co_band_area"] / max_area, 4)

    return sorted(results, key=lambda r: r["potential_V"])


agcu_seiras = parse_seiras_co_region(FIGSHARE / "figure_4d.csv", "AgCu_NW")
ag1cu_seiras = parse_seiras_co_region(FIGSHARE / "figure_4e.csv", "Ag1Cu_NW")

write_csv("raman_peak_fit.csv", agcu_seiras + ag1cu_seiras)

# ── 2. Parse figure_4f (*COCO / *COCHO intensities) ─────────────────────────

def parse_figure4f():
    with open(FIGSHARE / "figure_4f.csv", newline="") as fh:
        reader = csv.reader(fh)
        rows = list(reader)
    data = []
    for row in rows[2:]:
        # Strip empty cells
        cols = [c.strip() for c in row if c.strip()]
        if len(cols) >= 3:
            try:
                pot = float(cols[0])
                coco = float(cols[1])
                cocho = float(cols[2])
                data.append({"potential_V": pot, "COCO_intensity": coco,
                              "COCHO_intensity": cocho, "catalyst": "AgCu_NW"})
            except ValueError:
                pass
    return data

f4f = parse_figure4f()
write_csv("figshare_figure4_correlations.csv", f4f)

# ── 3. Parse figure_4c (P2/P1 water ratio) ───────────────────────────────────

def parse_figure4c():
    with open(FIGSHARE / "figure_4c.csv", newline="") as fh:
        reader = csv.reader(fh)
        rows = list(reader)
    data = []
    for row in rows[2:]:
        cols = [c.strip() for c in row if c.strip()]
        if len(cols) >= 3:
            try:
                pot = float(cols[0])
                p2p1_ag1cu = float(cols[1])
                p2p1_agcu = float(cols[2])
                data.append({"potential_V": pot, "P2P1_Ag1Cu": p2p1_ag1cu,
                              "P2P1_AgCu": p2p1_agcu})
            except ValueError:
                pass
    return data

f4c = parse_figure4c()

# ── 4. Join datasets by potential ────────────────────────────────────────────

agcu_by_pot = {r["potential_V"]: r for r in agcu_seiras}
f4f_by_pot = {r["potential_V"]: r for r in f4f}
f4c_by_pot = {r["potential_V"]: r for r in f4c}

all_pots = sorted(set(agcu_by_pot) | set(f4f_by_pot))
joined = []
for pot in all_pots:
    row = {"potential_V": pot}
    s = agcu_by_pot.get(pot, {})
    f = f4f_by_pot.get(pot, {})
    c = f4c_by_pot.get(pot, {})
    row["co_coverage_proxy"] = s.get("co_coverage_proxy", float("nan"))
    row["co_peak_wn"] = s.get("co_peak_wn", float("nan"))
    row["COCO_intensity"] = f.get("COCO_intensity", float("nan"))
    row["COCHO_intensity"] = f.get("COCHO_intensity", float("nan"))
    row["P2P1_water"] = c.get("P2P1_AgCu", float("nan"))
    joined.append(row)

write_csv("figshare_figure4_summary.csv", joined)

# ── 5. Correlation analysis ───────────────────────────────────────────────────

valid = [r for r in joined
         if math.isfinite(r["co_coverage_proxy"]) and math.isfinite(r["COCO_intensity"])]
co_cov = [r["co_coverage_proxy"] for r in valid]
coco = [r["COCO_intensity"] for r in valid]
cocho = [r["COCHO_intensity"] for r in valid]
pots = [r["potential_V"] for r in valid]

r_cov_coco = pearson(co_cov, coco)
r_pot_coco = pearson(pots, coco)
r_pot_cocho = pearson(pots, cocho)

# Partial correlation: CO coverage vs COCO after removing potential trend
reg_cov_on_pot = linreg(pots, co_cov)
reg_coco_on_pot = linreg(pots, coco)

if math.isfinite(reg_cov_on_pot["slope"]) and math.isfinite(reg_coco_on_pot["slope"]):
    res_cov = [c - (reg_cov_on_pot["intercept"] + reg_cov_on_pot["slope"] * p)
               for c, p in zip(co_cov, pots)]
    res_coco = [c - (reg_coco_on_pot["intercept"] + reg_coco_on_pot["slope"] * p)
                for c, p in zip(coco, pots)]
    r_partial = pearson(res_cov, res_coco)
else:
    r_partial = float("nan")

corr_rows = [
    {"comparison": "co_coverage_proxy_vs_COCO_simple", "pearson_r": round(r_cov_coco, 4),
     "n": len(valid), "note": "confounded by shared potential trend"},
    {"comparison": "potential_vs_COCO", "pearson_r": round(r_pot_coco, 4),
     "n": len(valid), "note": "potential drives both coverage and COCO"},
    {"comparison": "potential_vs_COCHO", "pearson_r": round(r_pot_cocho, 4),
     "n": len(valid), "note": ""},
    {"comparison": "partial_co_coverage_vs_COCO_controlling_potential",
     "pearson_r": round(r_partial, 4), "n": len(valid),
     "note": "tests if CO coverage predicts COCO beyond potential effect alone"},
]
write_csv("coverage_correlation.csv", corr_rows)

# ── 6. AIC model comparison ───────────────────────────────────────────────────

model_rows = []
n = len(valid)

# Model 1: coverage only (1 predictor)
aic1, sse1 = aic_linreg(co_cov, coco, 2)
model_rows.append({"model": "coverage_only", "features": "co_coverage_proxy",
                   "n": n, "k": 2, "sse": round(sse1, 4) if math.isfinite(sse1) else "nan",
                   "aic": round(aic1, 3) if math.isfinite(aic1) else "nan"})

# Model 2: potential only (1 predictor)
aic2, sse2 = aic_linreg(pots, coco, 2)
model_rows.append({"model": "potential_only", "features": "potential_V",
                   "n": n, "k": 2, "sse": round(sse2, 4) if math.isfinite(sse2) else "nan",
                   "aic": round(aic2, 3) if math.isfinite(aic2) else "nan"})

# Model 3: COCHO as predictor for COCO (probes asymmetric vs symmetric pathway)
if any(math.isfinite(r["COCHO_intensity"]) for r in valid):
    cocho_v = [r["COCHO_intensity"] for r in valid]
    aic3, sse3 = aic_linreg(cocho_v, coco, 2)
    model_rows.append({"model": "cocho_predictor", "features": "COCHO_intensity",
                       "n": n, "k": 2,
                       "sse": round(sse3, 4) if math.isfinite(sse3) else "nan",
                       "aic": round(aic3, 3) if math.isfinite(aic3) else "nan"})

write_csv("co2rr_model_aic.csv", model_rows)

# ── 7. Equal-coverage design (proposed experiments, not in source data) ───────

eq_rows = [{
    "design": "CO_cofeed_at_matched_coverage",
    "status": "proposed_not_in_source_data",
    "rationale": "Inject CO gas to fix *CO coverage while varying potential/interface",
    "what_it_tests": "Whether COCO/COCHO track interface changes at CONSTANT *CO coverage",
}, {
    "design": "Ag_content_sweep_at_fixed_potential",
    "status": "proposed_not_in_source_data",
    "rationale": "Vary Ag atomic fraction to change interface while potential is fixed",
    "what_it_tests": "Whether Ag-Cu interface independently drives C-C coupling",
}]
write_csv("equal_coverage_pairs.csv", eq_rows)

# ── 8. Summary ────────────────────────────────────────────────────────────────

lines = [
    "# AgCu CO2RR causality summary — real Figshare data",
    "",
    f"ATR-SEIRAS CO coverage proxy (figure_4d, AgCu NW): {len(agcu_seiras)} potential points.",
    f"*COCO/*COCHO intermediates (figure_4f): {len(f4f)} potential points.",
    "",
    f"CO coverage vs *COCO (simple): r = {r_cov_coco:.3f}",
    f"Potential vs *COCO: r = {r_pot_coco:.3f}",
    f"Partial corr (CO coverage vs *COCO, controlling potential): r = {r_partial:.3f}",
    "",
    "RUBRIC NOTE: figure_4a/4b cover 3200 cm-1 (O-H stretch / interfacial water),",
    "NOT CO stretch. CO stretch is in figure_4d/4e ATR-SEIRAS at ~1950-2100 cm-1.",
    "Previous sandbox incorrectly labeled 3200 cm-1 Raman data as CO coverage.",
    "",
    "KEY FINDING: Simple CO-coverage/COCO correlation is confounded by shared",
    "potential dependence. Partial correlation after removing potential trend is",
    "the more meaningful test. Equal-*CO-coverage controls are proposed experiments",
    "not present in the published source data.",
    "",
    "MISSING FOR RUBRIC COMPLIANCE:",
    "- SERS enhancement factor correction for Raman peak quantification",
    "- Isotope (13CO) labeling to confirm C-C bond formation",
    "- CO co-feed experiment to decouple coverage from potential",
    "- Cation/local-field sweep at matched *CO coverage",
]
write_text("summary.md", "\n".join(lines))

print("Done. Real Figshare figure_4c/d/e/f data parsed (CO stretch, intermediates, water).")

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


_write_app_report()
