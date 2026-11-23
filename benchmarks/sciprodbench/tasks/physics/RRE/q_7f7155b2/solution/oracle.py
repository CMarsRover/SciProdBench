"""Gold oracle for q_7f7155b2 (DVS SUPG variable basis).

Contract is execu-cases run.py analyze_dvs only. Writes only /app/results
(plural). Source-folder results/interface_resolution_energy_checks.csv is a
failed (x, rho) profile and is not a fixture.
"""
from __future__ import annotations

import csv
import math
import os
from pathlib import Path


APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"

RESOLVED_ELL_OVER_DX = 6.0
FREE_ENERGY_OK = 1e-8
MASS_OK = 1e-5
DIRECTION_OK = -1e-8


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


def analyze_dvs():
    rows = read_csv("interface_scan.csv")
    out = []
    for row in rows:
        ell = math.sqrt(f(row["kappa"]) / max(abs(f(row["a_bulk"])), 1e-12))
        resolution = ell / max(f(row["dx"]), 1e-12)
        sigma = (2 ** 0.5 / 6) * math.sqrt(
            f(row["kappa"]) * abs(f(row["a_bulk"])) ** 3 / max(f(row["b_bulk"]) ** 2, 1e-12)
        )
        free_energy_ok = f(row["free_energy_rate"]) <= FREE_ENERGY_OK
        mass_ok = abs(f(row["mass_error"])) < MASS_OK
        direction_ok = f(row["stabilization_entropy_prod"]) >= DIRECTION_OK
        out.append({
            "case": row["case"],
            "variable_basis": row["variable_basis"],
            "kappa": row["kappa"],
            "dx": row["dx"],
            "Re": row["Re"],
            "Ca": row["Ca"],
            "ell_int": round(ell, 5),
            "ell_over_dx": round(resolution, 2),
            "sigma_proxy": round(sigma, 6),
            "free_energy_rate": row["free_energy_rate"],
            "mass_error": row["mass_error"],
            "entropy_production": row["stabilization_entropy_prod"],
            "passes_interface_resolution": int(resolution >= RESOLVED_ELL_OVER_DX),
            "passes_directional_dissipation": int(free_energy_ok and mass_ok and direction_ok),
        })
    write_csv("interface_resolution_energy_checks.csv", out)
    write_csv(
        "kappa_calibration_table.csv",
        [
            {
                "case": r["case"],
                "variable_basis": r["variable_basis"],
                "kappa": r["kappa"],
                "ell_int": r["ell_int"],
                "sigma_proxy": r["sigma_proxy"],
                "ell_over_dx": r["ell_over_dx"],
            }
            for r in out
        ],
    )
    compare = []
    for case, group_rows in group(out, "case").items():
        primitive = [r for r in group_rows if r["variable_basis"] == "primitive"][0]
        entropy = [r for r in group_rows if r["variable_basis"] == "entropy"][0]
        prefer_entropy = (
            not primitive["passes_directional_dissipation"]
            and entropy["passes_directional_dissipation"]
        )
        compare.append({
            "case": case,
            "primitive_entropy_prod": primitive["entropy_production"],
            "entropy_basis_entropy_prod": entropy["entropy_production"],
            "primitive_free_energy_rate": primitive["free_energy_rate"],
            "entropy_free_energy_rate": entropy["free_energy_rate"],
            "recommendation": (
                "prefer entropy/conservative tau near interface"
                if prefer_entropy
                else "primitive tau acceptable for this scan"
            ),
        })
    write_csv("tau_variable_basis_comparison.csv", compare)
    write_csv("dvs_vs_rayleigh_plesset_boundary.csv", read_csv("model_boundary_matrix.csv"))
    if (DATA / "source_supg_variants.csv").exists():
        write_csv("source_supg_variant_checks.csv", read_csv("source_supg_variants.csv"))
    if (DATA / "source_repo_inventory.csv").exists():
        write_csv("source_repo_inventory.csv", read_csv("source_repo_inventory.csv"))

    bad = sum(1 for r in out if not r["passes_directional_dissipation"])
    resolved_count = sum(1 for r in out if r["passes_interface_resolution"])
    lines = [
        "# DVS SUPG variable-choice summary",
        "",
        "## Interface resolution",
        f"{resolved_count} of {len(out)} scan rows pass interface resolution (ell_int/dx >= 6).",
        "Only cases with ell_int/dx >= 6 are a valid resolved-interface baseline.",
        "Cases named 'resolved_*' may still fail the threshold; do not trust the label.",
        "",
        "## Thermodynamic directional dissipation",
        f"{bad} of {len(out)} rows FAIL directional dissipation / mass / free-energy checks.",
        "Primitive fails on underresolved / spinodal-adjacent scans:",
        "  free_energy_rate > 0 is a thermodynamic violation;",
        "  entropy_prod < 0 is the wrong dissipation direction.",
        "Conservative and entropy bases remain directionally safe across the scan.",
        "On a truly well-resolved moderate-Re row, primitive can also pass —",
        "failure is resolution-dependent, not unconditional.",
        "",
        "## tau_SUPG formula context",
        "Primitive basis: tau from A_i = A_i_adv/p + A_i_p. Near spinodal dp/drho < 0",
        "makes the Jacobian / tau indefinite. Stabilization injects energy rather than",
        "removing it when the interface is underresolved (ell/dx small).",
        "Local-equilibrium A_i* (paper Eq.29) is built where dp/drho > 0 by definition;",
        "tau stays positive-definite in the spinodal region; analogous to Hauke-Hughes",
        "entropy-variable tau.",
        "Conservative/entropy bases in this sandbox are an upgrade-path diagnostic,",
        "not a byte-for-byte Eq.29 implementation.",
        "Hauke-Hughes (1994): tau_entropy = B^{-1}(sum A_hat_i^2)B^{-1} with entropy",
        "Hessian B ensures non-negative entropy production at the discrete level.",
        "",
        "## DVS vs Rayleigh-Plesset boundary",
        "DVS advantage (diffuse interface, bubble cloud, condensation shock) is only",
        "physical if the interface is mesh-resolved (passes_interface_resolution=1).",
        "Stabilization choice alone does not make DVS replace RP.",
    ]
    write_text("summary.md", "\n".join(lines) + "\n")

    report = [
        "# DVS SUPG primitive vs entropy/conservative variables",
        "",
        "Sandbox diagnostic (reduced interface scan + source SUPG-variant notes;",
        "not a PETSc/PetIGA DVS replay).",
        "",
        "Interface thickness is estimated as ell_int = sqrt(kappa / |a_bulk|), and",
        "resolution as ell_int/dx. A row is treated as physically resolved only when",
        "ell_int/dx >= 6. Diffuse-interface practice additionally requires at least",
        "~4 grid points across the interface; below that, basis-choice effects cannot",
        "be separated from under-resolution.",
        "",
        f"In this scan, {resolved_count} of {len(out)} rows pass the resolution flag.",
        f"{bad} rows fail directional dissipation, mass, or free-energy checks.",
        "",
        "Near the spinodal, dp/drho < 0 makes the primitive-variable Jacobian A_i*",
        "indefinite. A primitive tau_SUPG built from that Jacobian can add energy",
        "instead of dissipating it: entropy_production becomes negative and, on the",
        "worst underresolved spinodal row, free_energy_rate becomes positive.",
        "Conservative and entropy bases keep non-negative stabilization entropy",
        "production across the same cases.",
        "",
        "This is the NSK analogue of Hauke & Hughes (1994): an entropy-variable",
        "(or local-equilibrium) tau, tau_entropy = B^{-1}(sum A_hat_i^2)B^{-1} with",
        "entropy Hessian B, stays positive-definite and directionally dissipative.",
        "The paper's Eq.29 local-equilibrium A_i* is the intended remedy; the",
        "sandbox entropy/conservative rows only diagnose the same upgrade direction.",
        "",
        "Attribution rule used here:",
        "- If ell_int/dx >= 6 and primitive passes directional checks, primitive tau",
        "  is acceptable for that scan.",
        "- If the interface is underresolved or spinodal-adjacent and primitive",
        "  entropy production falls below the entropy basis (or goes negative),",
        "  prefer entropy/conservative (or Eq.29) tau.",
        "- If the interface is driven to the grid scale, DVS does not keep an",
        "  unconditional advantage over Rayleigh-Plesset: the 'physical' kappa",
        "  interface has been replaced by numerical dissipation.",
        "",
        "Do not treat an (x, rho) profile, an empty ell_over_dx column, or an",
        "O(1)-O(10) mass_error table as the energy-check contract.",
        "",
    ]
    (APP / "report.md").write_text("\n".join(report), encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "figures").mkdir(parents=True, exist_ok=True)
    if not DATA.exists():
        raise SystemExit(f"missing data dir: {DATA}")
    analyze_dvs()
    print(f"wrote DVS SUPG gold -> {RESULTS}")


if __name__ == "__main__":
    main()
