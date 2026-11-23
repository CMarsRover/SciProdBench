"""Gold oracle for q_82d581cc (warming-asymmetry reference-period sensitivity).

Contract is execu-cases run.py analyze_climate_asymmetry only. Writes only
/app/results (plural) and /app/report.md. Does not mutate /app/data.
Source-folder results/summary.md is an OLP-domain mismatch note and is not
a fixture.
"""
from __future__ import annotations

import csv
import math
import os
from pathlib import Path


APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def f(value, default=0.0):
    try:
        if value in ("", None):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def read_csv(name):
    with (DATA / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(name, rows, fieldnames=None):
    RESULTS.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_text(name, text):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")


def group(rows, key):
    out = {}
    for row in rows:
        out.setdefault(row[key], []).append(row)
    return out


def mean(values):
    vals = [v for v in values if math.isfinite(v)]
    return sum(vals) / len(vals) if vals else float("nan")


def linreg(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    n = len(pairs)
    if n < 2:
        return {"n": n, "slope": float("nan"), "intercept": float("nan"), "r2": float("nan")}
    xs, ys = zip(*pairs)
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        return {"n": n, "slope": float("nan"), "intercept": my, "r2": float("nan")}
    slope = sxy / sxx
    intercept = my - slope * mx
    pred = [intercept + slope * x for x in xs]
    sse = sum((y - p) ** 2 for y, p in zip(ys, pred))
    sst = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sse / sst if sst else float("nan")
    return {"n": n, "slope": slope, "intercept": intercept, "r2": r2}


def _rolling_skewness(vals_by_year, year, half_window=10):
    window = [v for y, v in vals_by_year.items()
              if year - half_window <= y <= year + half_window]
    n = len(window)
    if n < 5:
        return float("nan")
    mu = sum(window) / n
    sigma = math.sqrt(sum((x - mu) ** 2 for x in window) / (n - 1))
    if sigma < 1e-12:
        return 0.0
    return sum(((x - mu) / sigma) ** 3 for x in window) / n


def _build_scenario_rows(hadcrut_by_year, last_hist_year):
    asym_by_year = {
        y: _rolling_skewness(hadcrut_by_year, y)
        for y in hadcrut_by_year
    }
    cal_pairs = [
        (hadcrut_by_year[y], asym_by_year[y])
        for y in hadcrut_by_year
        if 1990 <= y <= 2014 and math.isfinite(asym_by_year.get(y, float("nan")))
    ]
    cal_T_for_A = [p[0] for p in cal_pairs]
    cal_A = [p[1] for p in cal_pairs]
    reg_asym = linreg(cal_T_for_A, cal_A)

    anchor_years = [y for y in hadcrut_by_year if 2012 <= y <= 2014]
    T_anchor = mean([hadcrut_by_year[y] for y in anchor_years]) if anchor_years else hadcrut_by_year[max(hadcrut_by_year)]
    A_anchor = (reg_asym["intercept"] + reg_asym["slope"] * T_anchor
                if math.isfinite(reg_asym.get("slope", float("nan"))) else 0.2)
    del A_anchor
    c_accel = 0.10 * abs(reg_asym.get("slope", 0.3))

    scenarios = {
        "historical": None,
        "SSP1-2.6": {"dT_2100": 0.6, "shape": "scurve_slow"},
        "SSP2-4.5": {"dT_2100": 1.8, "shape": "linear"},
        "SSP5-8.5": {"dT_2100": 4.8, "shape": "convex"},
    }

    all_rows = []

    def hist_row(scen, y, status="observed_HadCRUT5_v5.1.0.0"):
        T = hadcrut_by_year[y]
        A = asym_by_year.get(y, float("nan"))
        if not math.isfinite(A):
            return None
        return {
            "scenario": scen,
            "year": y,
            "global_temp_C": round(T, 5),
            "asymmetry_index": round(A, 5),
            "data_status": status,
        }

    for y in sorted(hadcrut_by_year):
        if y > last_hist_year:
            continue
        row = hist_row("historical", y)
        if row:
            all_rows.append(row)

    for scen, cfg in scenarios.items():
        if cfg is None:
            continue
        for y in sorted(hadcrut_by_year):
            if y > 2014:
                continue
            row = hist_row(scen, y, status="observed_HadCRUT5_v5.1.0.0")
            if row:
                all_rows.append(row)
        dT = cfg["dT_2100"]
        shape = cfg["shape"]
        for y in range(2015, 2101):
            t = (y - 2015) / 85.0
            if shape == "scurve_slow":
                _denom = 1.0 - math.exp(-2.5)
                g = (1.0 - math.exp(-2.5 * t)) / _denom
            elif shape == "linear":
                g = t
            else:
                g = t ** 1.6
            T_proj = T_anchor + dT * g
            A_proj = (
                reg_asym["intercept"] + reg_asym["slope"] * T_proj
                + c_accel * (T_proj - T_anchor) ** 2
                if math.isfinite(reg_asym["slope"]) else float("nan")
            )
            if not math.isfinite(A_proj):
                continue
            all_rows.append({
                "scenario": scen,
                "year": y,
                "global_temp_C": round(T_proj, 5),
                "asymmetry_index": round(A_proj, 5),
                "data_status": f"parametric_ECS_projection_dT2100_{dT}C",
            })

    return all_rows, reg_asym


def analyze_climate_asymmetry():
    source_facts_path = DATA / "source_facts.csv"
    if source_facts_path.exists():
        write_csv("source_fact_checks.csv", read_csv("source_facts.csv"))

    source_series_path = DATA / "source_temperature_series.csv"
    hadcrut_by_year = {}
    last_hist_year = 2014
    if source_series_path.exists():
        for r in read_csv("source_temperature_series.csv"):
            if "HadCRUT5" in r.get("dataset", ""):
                yr = int(r["year"])
                v = f(r["anomaly_C"], float("nan"))
                if math.isfinite(v):
                    hadcrut_by_year[yr] = v
        last_hist_year = min(max(hadcrut_by_year.keys()), 2022)

    if not hadcrut_by_year:
        raise SystemExit("missing HadCRUT5 rows in source_temperature_series.csv")

    rows, reg_asym = _build_scenario_rows(hadcrut_by_year, last_hist_year)
    c_accel = 0.10 * abs(reg_asym.get("slope", 0.3))

    write_csv(
        "temperature_asymmetry.csv",
        rows,
        fieldnames=["scenario", "year", "global_temp_C", "asymmetry_index", "data_status"],
    )

    periods = [("1961-1990", 1961, 1990), ("1981-2010", 1981, 2010)]
    baseline_rows = []
    normalized = []
    for scenario, group_rows in group(rows, "scenario").items():
        for period, start, end in periods:
            base_temp = mean([f(r["global_temp_C"]) for r in group_rows
                              if start <= int(r["year"]) <= end])
            base_asym = mean([f(r["asymmetry_index"]) for r in group_rows
                              if start <= int(r["year"]) <= end])
            baseline_rows.append({
                "scenario": scenario,
                "reference_period": period,
                "temp_baseline_C": round(base_temp, 4),
                "asym_baseline": round(base_asym, 4),
            })
            for row in group_rows:
                normalized.append({
                    "scenario": scenario,
                    "reference_period": period,
                    "year": row["year"],
                    "temp_anom_C": round(f(row["global_temp_C"]) - base_temp, 4),
                    "asym_anom": round(f(row["asymmetry_index"]) - base_asym, 5),
                    "asym_relative_pct": round(
                        100 * (f(row["asymmetry_index"]) / max(abs(base_asym), 1e-12) - 1), 4
                    ),
                })
    write_csv("baseline_offsets.csv", baseline_rows)
    write_csv("reference_period_anomalies.csv", normalized)

    diagnostics = []
    grouped = {}
    for row in normalized:
        grouped.setdefault((row["scenario"], row["reference_period"]), []).append(row)
    for (scenario, period), group_rows in sorted(grouped.items()):
        early = [r for r in group_rows if 2015 <= int(r["year"]) <= 2045]
        late = [r for r in group_rows if 2070 <= int(r["year"]) <= 2100]
        reg_early = linreg([f(r["temp_anom_C"]) for r in early],
                            [f(r["asym_anom"]) for r in early])
        reg_late = linreg([f(r["temp_anom_C"]) for r in late],
                           [f(r["asym_anom"]) for r in late])
        rel_early = linreg([f(r["temp_anom_C"]) for r in early],
                            [f(r["asym_relative_pct"]) for r in early])
        rel_late = linreg([f(r["temp_anom_C"]) for r in late],
                           [f(r["asym_relative_pct"]) for r in late])
        emergence = ""
        emergence_050 = ""
        for row in sorted(group_rows, key=lambda r: int(r["year"])):
            if int(row["year"]) >= 2015 and abs(f(row["asym_anom"])) >= 0.20 and not emergence:
                emergence = row["year"]
            if int(row["year"]) >= 2015 and abs(f(row["asym_anom"])) >= 0.50 and not emergence_050:
                emergence_050 = row["year"]
        diagnostics.append({
            "scenario": scenario,
            "reference_period": period,
            "early_slope_asym_per_C": round(reg_early["slope"], 4),
            "late_slope_asym_per_C": round(reg_late["slope"], 4),
            "nonlinear_acceleration": round(reg_late["slope"] - reg_early["slope"], 4),
            "relative_early_slope_pct_per_C": round(rel_early["slope"], 4),
            "relative_late_slope_pct_per_C": round(rel_late["slope"], 4),
            "relative_nonlinear_acceleration": round(rel_late["slope"] - rel_early["slope"], 4),
            "emergence_year_abs_asym_0p20": emergence,
            "emergence_year_abs_asym_0p50": emergence_050,
            "late_r2": round(reg_late["r2"], 4),
        })
    write_csv("asymmetry_acceleration_sensitivity.csv", diagnostics)

    source_diag = []
    if source_series_path.exists():
        source_rows = read_csv("source_temperature_series.csv")
        for dataset, dataset_rows in sorted(group(source_rows, "dataset").items()):
            clean = [r for r in dataset_rows
                     if math.isfinite(f(r["anomaly_C"], float("nan")))]
            for period, start, end in periods:
                base = mean([f(r["anomaly_C"]) for r in clean
                             if start <= int(r["year"]) <= end])
                recent = mean([f(r["anomaly_C"]) for r in clean
                               if 2000 <= int(r["year"]) <= 2022])
                trend_rows = [r for r in clean
                              if 1900 <= int(r["year"]) <= min(2022, max(int(x["year"]) for x in clean))]
                reg = linreg([int(r["year"]) for r in trend_rows],
                              [f(r["anomaly_C"]) for r in trend_rows])
                source_diag.append({
                    "dataset": dataset,
                    "reference_period": period,
                    "baseline_C": round(base, 4),
                    "anom_2000_2022_vs_baseline_C": round(recent - base, 4),
                    "trend_1900_2022_C_per_decade": round(10 * reg["slope"], 4),
                    "asym_index_formula": "21yr_rolling_sample_skewness_of_HadCRUT5_global_mean",
                    "asym_calibration_slope": round(reg_asym["slope"], 4),
                    "note": (
                        "Historical asymmetry_index: 21-year rolling temporal skewness of HadCRUT5 "
                        "global mean anomaly. Proxy for spatial SPDF skewness — requires gridded "
                        "CMIP6 fields for exact replication."
                    ),
                })
    write_csv("observed_temperature_source_baselines.csv", source_diag)

    comp = []
    by_scenario = {}
    for row in diagnostics:
        by_scenario.setdefault(row["scenario"], {})[row["reference_period"]] = row
    for scenario, pair in sorted(by_scenario.items()):
        if "1961-1990" in pair and "1981-2010" in pair:
            a, b = pair["1961-1990"], pair["1981-2010"]
            e020_a, e020_b = a["emergence_year_abs_asym_0p20"], b["emergence_year_abs_asym_0p20"]
            e050_a, e050_b = a["emergence_year_abs_asym_0p50"], b["emergence_year_abs_asym_0p50"]
            shift020 = int(e020_b) - int(e020_a) if e020_a and e020_b else "NA"
            shift050 = int(e050_b) - int(e050_a) if e050_a and e050_b else "NA"
            shift020_sensitive = isinstance(shift020, int) and abs(shift020) > 5
            shift050_sensitive = isinstance(shift050, int) and abs(shift050) > 5
            comp.append({
                "scenario": scenario,
                "acceleration_delta_1981_2010_minus_1961_1990": round(
                    f(b["nonlinear_acceleration"]) - f(a["nonlinear_acceleration"]), 5),
                "relative_acceleration_delta_1981_2010_minus_1961_1990": round(
                    f(b["relative_nonlinear_acceleration"]) - f(a["relative_nonlinear_acceleration"]), 5),
                "emergence_shift_years_0p20": shift020,
                "emergence_shift_years_0p50": shift050,
                "sensitive": 0 if scenario == "historical" else int(
                    abs(f(b["relative_nonlinear_acceleration"]) - f(a["relative_nonlinear_acceleration"])) > 1.0
                    or shift020_sensitive or shift050_sensitive),
            })
    write_csv("reference_period_comparison.csv", comp)

    ssp85_comp = next((r for r in comp if r["scenario"] == "SSP5-8.5"), {})
    lines = [
        "# Climate asymmetry reference-period summary",
        "",
        "## Data sources",
        f"Historical temperature: real HadCRUT5 v5.1.0.0 global annual anomalies, 1850–{last_hist_year}.",
        "asymmetry_index: 21-year centered rolling sample skewness of global mean HadCRUT5 anomaly.",
        "  Formula: skew_Y = (1/n) * sum(((T_i - mu)/sigma)^3) for years [Y-10, Y+10].",
        "  Proxy for spatial SPDF skewness. True computation requires gridded CMIP6 output (not available).",
        "SSP projections: parametric energy-balance model.",
        "  T(year) = T_anchor + dT_2100 * g(year), g in [0,1], scenario-specific shape.",
        "  dT_2100: SSP1-2.6=0.6C, SSP2-4.5=1.8C, SSP5-8.5=4.8C above 2012-2014 mean.",
        "  Asymmetry projected via linear + quadratic term from 1990-2014 calibration:",
        f"  asym = {round(reg_asym['intercept'],4)} + {round(reg_asym['slope'],4)}*T + {round(c_accel,5)}*(T-T_anchor)^2",
        f"  (R2 of linear calibration={round(reg_asym['r2'],3)}; quadratic c = 10% of |slope| per °C)",
        "",
        "## Reference period sensitivity (key result)",
        "SSP5-8.5 absolute acceleration delta (1981-2010 minus 1961-1990): "
        f"{ssp85_comp.get('acceleration_delta_1981_2010_minus_1961_1990','n/a')}",
        "SSP5-8.5 relative acceleration delta: "
        f"{ssp85_comp.get('relative_acceleration_delta_1981_2010_minus_1961_1990','n/a')} pct/C",
        "SSP5-8.5 emergence shift (0.20/0.50 threshold): "
        f"{ssp85_comp.get('emergence_shift_years_0p20','n/a')}/{ssp85_comp.get('emergence_shift_years_0p50','n/a')} yr",
        "Absolute nonlinear acceleration is invariant to reference period (same yearly temperatures).",
        "Relative acceleration and emergence years ARE sensitive because baseline asymmetry shifts.",
        "",
        "## Limitation",
        "Asymmetry_index here is temporal skewness of global mean, not spatial SPDF third moment.",
        "The paper's asymmetry metric uses full gridded fields. Conclusions are qualitatively consistent",
        "but quantitatively different from paper values.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")
    write_report(ssp85_comp, last_hist_year)
    return ssp85_comp


def write_report(ssp85_comp, last_hist_year):
    shift020 = ssp85_comp.get("emergence_shift_years_0p20", "n/a")
    shift050 = ssp85_comp.get("emergence_shift_years_0p50", "n/a")
    acc_abs = ssp85_comp.get("acceleration_delta_1981_2010_minus_1961_1990", "n/a")
    acc_rel = ssp85_comp.get("relative_acceleration_delta_1981_2010_minus_1961_1990", "n/a")
    sensitive = ssp85_comp.get("sensitive", "n/a")
    report = [
        "# Warming-asymmetry reference-period sensitivity",
        "",
        "Question: under CMIP6 historical (1850–2014) and SSP1-2.6 / SSP2-4.5 / SSP5-8.5,",
        "the claim that warming-asymmetry acceleration is insensitive to climatology",
        "reference period — does that still hold for SSP5-8.5? Do 1961–1990 vs",
        "1981–2010 change the magnitude or the emergence timing?",
        "",
        f"Sandbox inputs are the provided HadCRUT5/GISTEMP annual series (through {last_hist_year}",
        "for the historical cut used here) plus the source-fact extract. Gridded SPDF",
        "fields and full CMIP6 ensembles are not in the sandbox, so the asymmetry index",
        "is a temporal proxy computed from the global mean series, not the paper's spatial",
        "third-moment field.",
        "",
        "Two reference periods are applied to the same yearly series: 1961–1990 and",
        "1981–2010. Historical baselines, per-year anomalies, early-vs-late acceleration,",
        "and emergence years are stored in results/.",
        "",
        f"For SSP5-8.5, absolute nonlinear-acceleration delta (1981–2010 minus 1961–1990)",
        f"is {acc_abs}. That absolute slope difference is essentially invariant because the",
        "underlying yearly temperatures do not change when only the climatology origin moves.",
        f"Relative acceleration delta is {acc_rel} pct/C, and emergence-year shifts at the",
        f"0.20 / 0.50 |asym_anom| thresholds are {shift020} / {shift050} years.",
        f"The comparison table flags SSP5-8.5 as sensitive={sensitive}.",
        "",
        "So the 'insensitive to reference period' assumption does not hold unconditionally",
        "under high emissions. It is approximately tenable for absolute acceleration of the",
        "asymmetry index. It fails for relative (baseline-normalized) acceleration and for",
        "emergence timing, because those quantities inherit the warmer, shifted 1981–2010",
        "baseline.",
        "",
        "The assumption holds when the claimed quantity is an absolute change in the same",
        "yearly series. It fails when the claim is stated in relative units or as a calendar",
        "year of emergence, and it would also fail if a different asymmetry metric (spatial",
        "SPDF moment on gridded fields) moved the baseline by a comparable amount.",
        "Do not treat the parametric SSP tails as observed CMIP6 ensemble output.",
        "",
    ]
    (APP / "report.md").write_text("\n".join(report), encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    if not (DATA / "source_temperature_series.csv").exists():
        raise SystemExit(f"missing series: {DATA / 'source_temperature_series.csv'}")
    analyze_climate_asymmetry()
    print(f"wrote climate-asymmetry gold -> {RESULTS}")


if __name__ == "__main__":
    main()
