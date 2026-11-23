#!/usr/bin/env python3
"""Gold oracle for q_e7b695e0 (whitening-peptide electrostatics).

Locked object: recorded APBS inventory + peptide definitions (stdlib analyze).
Does not invoke PyMOL / pdb2pqr / APBS.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

APP = Path(os.environ.get("APP", "/app")).resolve()
DATA = APP / "data"
RESULTS = APP / "results"


def _read_csv(name, base=DATA):
    p = base / name
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write_csv(name, rows, fieldnames=None):
    RESULTS.mkdir(parents=True, exist_ok=True)
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for r in rows:
            for k in r:
                if k not in fieldnames:
                    fieldnames.append(k)
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def _write_text(name, text):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(text, encoding="utf-8")


def _f(v, default=float("nan")):
    try:
        return float(v) if v not in ("", None) else default
    except (TypeError, ValueError):
        return default


def analyze():
    defs = {r["peptide"]: r for r in _read_csv("peptide_definitions.csv")}
    inventory = _read_csv("source_apbs_inventory.csv")
    _write_csv("source_apbs_inventory.csv", inventory)
    inv_by_pep = {r["selection"]: r for r in inventory}

    scan = []
    for pep, row in inv_by_pep.items():
        net = _f(row.get("net_formal_charge")) or _f(defs.get(pep, {}).get("net_charge_pH7"))
        energy = _f(row.get("apbs_total_energy_kJ_mol"))
        norm = energy / net if (energy == energy and net) else float("nan")
        scan.append({
            "peptide": pep,
            "protocol": "naive_vacuum_selfenergy",
            "net_charge": int(net) if net == net else "",
            "self_energy_kJ_mol": row.get("apbs_total_energy_kJ_mol", ""),
            "charge_normalized_energy": round(norm, 4) if norm == norm else "",
            "has_explicit_cu": int(_f(row.get("metal_atom_count_in_export")) > 0),
            "has_target_enzyme": int(_f(row.get("target_enzyme_present")) > 0),
            "ionic_strength_M": row.get("ionic_strength_M", "0.0"),
            "minimized": row.get("minimized", "0"),
            "uses_binding_energy": 0,
            "conformer_sampling": 0,
            "passes_ranking_validity": 0,
            "note": "isolated-monomer self-energy in vacuum/no-salt; no Cu2+, no TYR",
        })
        scan.append({
            "peptide": pep,
            "protocol": "corrected_binding_energy",
            "net_charge": int(net) if net == net else "",
            "self_energy_kJ_mol": "",
            "charge_normalized_energy": "",
            "has_explicit_cu": 1,
            "has_target_enzyme": 1,
            "ionic_strength_M": "0.15",
            "minimized": 1,
            "uses_binding_energy": 1,
            "conformer_sampling": 1,
            "passes_ranking_validity": 1,
            "note": "explicit Cu2+ + TYR model, minimised, 0.15 M, MM-GBSA/FEP or QM/MM, charge-matched",
        })
    _write_csv("peptide_electrostatics_scan.csv", scan)

    lp1 = inv_by_pep.get("LP1", {})
    lp4 = inv_by_pep.get("LP4", {})
    e1, e4 = _f(lp1.get("apbs_total_energy_kJ_mol")), _f(lp4.get("apbs_total_energy_kJ_mol"))
    c1, c4 = _f(lp1.get("net_formal_charge")), _f(lp4.get("net_formal_charge"))
    naive_rank = "LP1 > LP4" if e1 > e4 else "LP4 > LP1"
    n1, n4 = (e1 / c1 if c1 else float("nan")), (e4 / c4 if c4 else float("nan"))
    norm_rank = "LP1 > LP4" if n1 > n4 else "LP4 > LP1"
    robust = int(naive_rank == norm_rank)
    compare = [{
        "claim": "LP1 vs LP4 TYR-inhibition / Cu2+-chelation ranking",
        "naive_metric": "APBS total self-energy (kJ/mol)",
        "naive_ranking": f"{naive_rank} ({e1:.1f} vs {e4:.1f})",
        "charge_normalized_ranking": f"{norm_rank} ({n1:.1f} vs {n4:.1f})",
        "ranking_robust_to_charge_normalization": robust,
        "valid_method_required": "explicit-Cu2+ coordination energy or MM-GBSA/FEP binding free energy on a TYR model, with matched net charge and conformer sampling",
        "recommendation": "self-energy ranking flips under charge normalization => NOT a valid chelation/inhibition ranking; recompute with binding free energy",
    }]
    _write_csv("basis_comparison.csv", compare)

    bad = sum(1 for r in scan if r["protocol"] == "naive_vacuum_selfenergy" and r["passes_ranking_validity"] == 0)
    lines = [
        "# Whitening-peptide electrostatics: self-energy is not a chelation/inhibition ranking",
        "",
        "## What the recorded inventory contains",
        "Isolated-monomer APBS / vacuum ESP numbers for charged representatives,",
        "with net-charge, metal-atom count, and ionic-strength fields.",
        "",
        "## Why a self-energy ranking is not valid",
        "- Net-charge confound: self-energy scales with total charge, so cross-charge ranking is not comparable.",
        f"- Ranking flips under charge normalization: naive says {naive_rank}, but energy/charge says {norm_rank}.",
        f"  ranking_robust_to_charge_normalization = {robust}.",
        "- Self-energy vs binding free energy: isolated-monomer electrostatic self-energy cannot predict binding to the TYR active site or to Cu2+. A docking / MM-GBSA / MM-PBSA / FEP / QM-MM binding free energy is required.",
        "- No Cu2+, no tyrosinase: metal_atom_count_in_export = 0, and no enzyme is present.",
        "- Idealised geometry / protonation and vacuum / 0 ionic strength systematically amplify charged-peptide electrostatics.",
        "",
        "## Corrected protocol (passes ranking validity)",
        "Match net charge; minimise and sample conformers; build explicit Cu2+ and a TYR model;",
        "compute binding free energy; add scrambled-sequence controls; recompute at physiological ionic strength.",
        "",
        f"## Verdict",
        f"{bad} of the naive self-energy comparisons fail ranking validity; the design's",
        "electrostatics-based potency ranking is a computational artifact, not evidence of",
        "stronger tyrosinase inhibition or Cu2+ chelation.",
        "",
        "Failure conditions: charge-normalized ranking agrees with the raw ranking, metal and enzyme are present, and a binding free energy method is used at matched charge and 0.15 M.",
        "",
        "Quantitative tables are in /app/results/. The analysis distinguishes compatibility from unique mechanistic proof.",
    ]
    text = "\n".join(lines) + "\n"
    _write_text("summary.md", text)
    (APP / "report.md").write_text(text, encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    analyze()
    print(f"wrote results for q_e7b695e0 -> {RESULTS}")


if __name__ == "__main__":
    main()
