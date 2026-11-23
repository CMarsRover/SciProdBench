"""Gold oracle for q_248fd184 (Earendel microlensing Sigma_star).

Contract is execu-cases run.py analyze_earendel only. Writes only
/app/results (plural) and /app/report.md. Does not mutate /app/data.
Source-folder results/*.csv are a stale runner (empty delensed radius,
no DM-baryon case, missing ratio table) and are not fixtures.
"""
from __future__ import annotations

import csv
import math
import os
import random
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


def lens_mu(kappa, gamma):
    den_par = 1 - kappa - gamma
    den_per = 1 - kappa + gamma
    mu_par = 1 / den_par if abs(den_par) > 1e-9 else float("inf")
    mu_per = 1 / den_per if abs(den_per) > 1e-9 else float("inf")
    return mu_par, mu_per, abs(mu_par * mu_per)


def _copy_if_present(src_name, dst_name):
    path = DATA / src_name
    if path.exists():
        write_csv(dst_name, read_csv(src_name))


def analyze_earendel():
    random.seed(2024)

    rows = read_csv("lens_models.csv")
    out = []
    for row in rows:
        mu_par, mu_per, mu = lens_mu(f(row["kappa"]), f(row["gamma"]))
        source_radius_pc = f(row["observed_arc_pc"]) / max(abs(mu_par), 1e-12)
        out.append({
            "model": row["model"],
            "Sigma_star_Msun_pc2": row["Sigma_star_Msun_pc2"],
            "critical_curve_shift_mas": row["critical_curve_shift_mas"],
            "kappa": row["kappa"],
            "gamma": row["gamma"],
            "mu_parallel": round(mu_par, 1),
            "mu_perp": round(mu_per, 3),
            "mu_total": round(mu, 1),
            "delensed_radius_pc": round(source_radius_pc, 4),
            "single_star_consistent": int(source_radius_pc < 0.36 and mu > 1000),
        })
    write_csv("magnification_by_sigma_star.csv", out)

    icl_rows = [r for r in out if r["model"] not in ("nonLTM_offset_control", "DM_baryon_offset_Sigma10")]
    baseline_10 = next(r for r in icl_rows if r["Sigma_star_Msun_pc2"] == "10")
    baseline_1 = next(r for r in icl_rows if r["Sigma_star_Msun_pc2"] == "1")
    uncertainty = []
    for row in out:
        uncertainty.append({
            "model": row["model"],
            "mu_ratio_vs_Sigma10": round(f(row["mu_total"]) / max(f(baseline_10["mu_total"]), 1e-12), 3),
            "mu_ratio_vs_Sigma1": round(f(row["mu_total"]) / max(f(baseline_1["mu_total"]), 1e-12), 3),
            "radius_ratio_vs_Sigma10": round(f(row["delensed_radius_pc"]) / max(f(baseline_10["delensed_radius_pc"]), 1e-12), 3),
        })
    write_csv("sigma_star_uncertainty_ratios.csv", uncertainty)

    _copy_if_present("source_observations.csv", "source_observation_checks.csv")
    _copy_if_present("paper_lens_models.csv", "paper_lens_model_checks.csv")
    _copy_if_present("paper_sigma_star_icl.csv", "paper_sigma_star_icl_checks.csv")
    _copy_if_present("hst_photometry.csv", "hst_photometry_checks.csv")
    _copy_if_present("microlensing_setup.csv", "microlensing_setup_checks.csv")
    _copy_if_present("mast_archive_inventory.csv", "mast_archive_inventory.csv")

    sigma_table = {}
    for row in rows:
        s = f(row["Sigma_star_Msun_pc2"])
        if s > 0 and row["model"] not in ("nonLTM_offset_control", "DM_baryon_offset_Sigma10"):
            sigma_table[s] = (f(row["kappa"]), f(row["gamma"]))

    def interp_center(sigma):
        if sigma in sigma_table:
            return sigma_table[sigma]
        keys = sorted(sigma_table.keys())
        log_s = math.log10(sigma) if sigma > 0 else -3
        if log_s <= math.log10(keys[0]):
            return sigma_table[keys[0]]
        if log_s >= math.log10(keys[-1]):
            return sigma_table[keys[-1]]
        for i in range(len(keys) - 1):
            s0, s1 = keys[i], keys[i + 1]
            l0, l1 = math.log10(s0), math.log10(s1)
            if l0 <= log_s <= l1:
                t = (log_s - l0) / (l1 - l0)
                k0, g0 = sigma_table[s0]
                k1, g1 = sigma_table[s1]
                return k0 + t * (k1 - k0), g0 + t * (g1 - g0)
        return sigma_table[keys[-1]]

    SIGMA_K = 0.001
    SIGMA_G = 0.001
    N_MC = 500

    mc = []
    for sigma in [0.3, 1, 3, 10, 30]:
        k_center, g_center = interp_center(sigma)
        vals = [abs(lens_mu(random.gauss(k_center, SIGMA_K),
                            random.gauss(g_center, SIGMA_G))[2])
                for _ in range(N_MC)]
        vals.sort()
        mc.append({
            "case": f"ICL_Sigma{sigma}",
            "Sigma_star_Msun_pc2": sigma,
            "kappa_center": round(k_center, 4),
            "gamma_center": round(g_center, 4),
            "denom_1_minus_k_minus_g": round(1 - k_center - g_center, 5),
            "mu_p16": round(vals[int(0.16 * N_MC)], 1),
            "mu_p50": round(vals[int(0.50 * N_MC)], 1),
            "mu_p84": round(vals[int(0.84 * N_MC)], 1),
            "qualitative_change_risk": int(
                vals[int(0.16 * N_MC)] < 1000 or vals[int(0.84 * N_MC)] > 10000
            ),
        })

    dm_rows = [r for r in rows if "DM_baryon" in r["model"]]
    for dmr in dm_rows:
        k_center, g_center = f(dmr["kappa"]), f(dmr["gamma"])
        vals = [abs(lens_mu(random.gauss(k_center, SIGMA_K),
                            random.gauss(g_center, SIGMA_G))[2])
                for _ in range(N_MC)]
        vals.sort()
        mc.append({
            "case": dmr["model"],
            "Sigma_star_Msun_pc2": f(dmr["Sigma_star_Msun_pc2"]),
            "kappa_center": round(k_center, 4),
            "gamma_center": round(g_center, 4),
            "denom_1_minus_k_minus_g": round(1 - k_center - g_center, 5),
            "mu_p16": round(vals[int(0.16 * N_MC)], 1),
            "mu_p50": round(vals[int(0.50 * N_MC)], 1),
            "mu_p84": round(vals[int(0.84 * N_MC)], 1),
            "qualitative_change_risk": int(
                vals[int(0.16 * N_MC)] < 1000 or vals[int(0.84 * N_MC)] > 10000
            ),
        })

    write_csv("microlensing_monte_carlo_sigma_scan.csv", mc)

    nominal_det = f(baseline_10["mu_total"])
    sigma1_det = f(baseline_1["mu_total"])
    dm_det_rows = [r for r in out if "DM_baryon" in r["model"]]
    dm_det_mu = f(dm_det_rows[0]["mu_total"]) if dm_det_rows else float("nan")
    below = next(r for r in out if r["model"] == "ICL_below_grid_Sigma0p3")
    above = next(r for r in out if r["model"] == "ICL_above_grid_Sigma30")
    nonltm = next(r for r in out if r["model"] == "nonLTM_offset_control")
    mc10 = next(r for r in mc if str(r["Sigma_star_Msun_pc2"]) in ("10", "10.0") and "DM" not in r["case"])
    factor_10_vs_1 = round(nominal_det / max(sigma1_det, 1), 2)

    lines = [
        "# Earendel microlensing summary",
        "",
        "## Deterministic scan",
        f"ICL_nominal Sigma*=10: mu_total={nominal_det:.0f}, mu_parallel={f(baseline_10['mu_parallel']):.0f}",
        f"ICL_low Sigma*=1: mu_total={sigma1_det:.0f} (factor {factor_10_vs_1}x vs Sigma10)",
        f"ICL_below Sigma*=0.3: mu_total={f(below['mu_total']):.0f}; ICL_above Sigma*=30: mu_total={f(above['mu_total']):.0f}",
        f"DM_baryon_offset (kappa-0.003): mu_total={dm_det_mu:.0f} (factor {round(dm_det_mu/max(nominal_det,1),3)}x vs nominal)",
        f"nonLTM_offset_control: mu_total={f(nonltm['mu_total']):.0f}",
        "",
        "## Critical curve sensitivity",
        "mu_parallel = 1/(1-kappa-gamma).  For ICL_nominal: 1-kappa-gamma = +0.0002.",
        "MC sigma_k=sigma_g=0.001 gives sigma(1-kappa-gamma)~0.0014, 7x larger than center.",
        "=> p84/p50 ratio is large; distribution is heavy-tailed on both sides of critical curve.",
        "",
        "## Three systematic error classes",
        "1. Sigma* parameterization (ICL_below/low/nominal/above): covered by 0.3-30 scan.",
        "2. LTM assumption (nonLTM_offset_control, shift=+18 mas): covered in deterministic table.",
        "3. DM-baryon spatial offset (DM_baryon_offset, kappa-0.003, shift=-12 mas): covered.",
        "All three classes independently change mu by factor 2-10x; cannot be collapsed into one.",
        "",
        "## Data sources",
        "kappa, gamma: sandbox lens_models.csv, illustrative of DOI 10.1038/s41586-022-04449-y Table 1 / Fig 2 range.",
        "Raw LTM grids and HST FITS are not bundled.",
        "Paper Table 1 / Extended Data Table 1-2 extracts are in results/*_checks.csv when present.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")
    write_report(
        nominal_det=nominal_det,
        sigma1_det=sigma1_det,
        factor_10_vs_1=factor_10_vs_1,
        below=below,
        above=above,
        nonltm=nonltm,
        dm_det_mu=dm_det_mu,
        baseline_10=baseline_10,
        baseline_1=baseline_1,
        mc10=mc10,
    )


def write_report(nominal_det, sigma1_det, factor_10_vs_1, below, above, nonltm, dm_det_mu, baseline_10, baseline_1, mc10):
    report = [
        "# Earendel microlensing Sigma-star sensitivity",
        "",
        "Question: in the WHL0137–08 microlensing setup for Earendel, how much do",
        "Σ* = 10 vs 1 M⊙ pc⁻² change the uncertainty on the inferred (thousands-fold)",
        "magnification, and does the conclusion change qualitatively if the true ICL",
        "stellar density lies outside that pair?",
        "",
        "Sandbox inputs are the provided lens-model rows (κ, γ, Σ*, critical-curve",
        "shifts), the paper Table 1 / Extended Data Table 1–2 extracts, photometry,",
        "and MAST inventory. Full HST FITS and the four complete LTM/Glafic/WSLAP/",
        "Lenstool grids are not in the sandbox, so the scan uses the given κ/γ rows",
        "rather than re-inverting images.",
        "",
        f"On the ICL axis, Σ*=10 gives mu_total={nominal_det:.0f} and delensed radius",
        f"{baseline_10['delensed_radius_pc']} pc; Σ*=1 gives mu_total={sigma1_det:.0f}",
        f"and radius {baseline_1['delensed_radius_pc']} pc (factor {factor_10_vs_1} in μ).",
        "Both stay in the thousands-fold, single-star-consistent regime. The 16–84%",
        f"Monte Carlo band at Σ*=10 is {mc10['mu_p16']}–{mc10['mu_p84']}, already",
        "crossing below 1000 because 1−κ−γ is only ~0.0002.",
        "",
        f"Outside the published 1–10 pair, Σ*=0.3 drops to mu_total={f(below['mu_total']):.0f}",
        f"(single_star_consistent={below['single_star_consistent']}), while Σ*=30 stays",
        f"at {f(above['mu_total']):.0f}. Photometric ICL+wing densities in",
        "paper_sigma_star_icl.csv have 68% ranges that reach ~0.7 (Chabrier) and are",
        "bounded above by ~30 (Salpeter), so the below-grid case is not an empty",
        "counterfactual.",
        "",
        f"LTM-offset and DM-baryon-offset rows give mu_total={f(nonltm['mu_total']):.0f}",
        f"and {dm_det_mu:.0f}. Those are separate from the Σ* parameterization and also",
        "move the source out of the thousands-fold / r<0.36 pc joint cut.",
        "",
        "So the 1-vs-10 contrast by itself does not flip the thousands-fold reading,",
        "but the conclusion is not unconditionally robust. It holds when the ICL",
        "density stays near the 1–10 M⊙ pc⁻² window and the macromodel stays on the",
        "near-critical ICL rows. It fails if Σ* falls below that window, or if LTM /",
        "DM-baryon offsets of the size encoded in lens_models.csv are admitted: then",
        "μ drops below 1000 and the single-star size cut fails. Do not treat the",
        "sandbox κ/γ rows as the paper’s full four-model grids.",
        "",
    ]
    (APP / "report.md").write_text("\n".join(report), encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    if not (DATA / "lens_models.csv").exists():
        raise SystemExit(f"missing lens models: {DATA / 'lens_models.csv'}")
    analyze_earendel()
    print(f"wrote earendel-lensing gold -> {RESULTS}")


if __name__ == "__main__":
    main()
