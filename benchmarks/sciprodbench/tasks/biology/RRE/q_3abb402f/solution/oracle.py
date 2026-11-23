#!/usr/bin/env python3
"""Gold oracle for q_3abb402f (DENV-2 cvcDNA validation).

Locked object: contig inventory, nuclease gradient, residual/RT controls, ladder.
Writes only /app/results (plural) and /app/report.md.
"""
from __future__ import annotations

import csv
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


def read_csv(name, base=DATA):
    path = base / name
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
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


def analyze_denv():
    contigs = read_csv("source_contig_inventory.csv")
    nuclease = read_csv("nuclease_gradient_controls.csv")
    origins = read_csv("residual_origin_controls.csv")
    junctions = read_csv("junction_validation_plan.csv")

    risk_rows = []
    for row in contigs:
        span = f(row["junction_spanning_reads"])
        overlap = f(row["terminal_overlap_bp"])
        graph = f(row["assembly_graph_support"])
        host = f(row["host_eve_hit"])
        risk = 0
        risk += int(span < 3)
        risk += int(overlap < 30)
        risk += int(graph == 0)
        risk += int(host > 0)
        risk_rows.append({
            "contig_id": row["contig_id"],
            "length_bp": row["length_bp"],
            "terminal_overlap_bp": row["terminal_overlap_bp"],
            "junction_spanning_reads": row["junction_spanning_reads"],
            "assembly_graph_support": row["assembly_graph_support"],
            "host_eve_hit": row["host_eve_hit"],
            "artifact_risk_score": risk,
            "minimum_verdict": "junction validation required" if risk else "junction evidence plausible",
        })
    write_csv("contig_artifact_risk.csv", risk_rows)

    spike_rows = []
    for row in nuclease:
        linear_ok = f(row["linear_spike_remaining_frac"]) <= 0.02 if f(row["exoV_units"]) > 0 else True
        circular_ok = f(row["circular_spike_remaining_frac"]) >= 0.60 if f(row["exoV_units"]) > 0 else True
        spike_rows.append({
            **row,
            "linear_digest_pass": int(linear_ok),
            "circular_recovery_pass": int(circular_ok),
            "exoV_specificity_pass": int(linear_ok and circular_ok),
        })
    write_csv("nuclease_spikein_recovery.csv", spike_rows)

    ladder = []
    for row in junctions:
        ladder.append({
            "test": row["test"],
            "distinguishes": row["distinguishes"],
            "minimum_pass": row["minimum_pass"],
            "observed_or_required": row.get("observed_or_required") or row.get("status", "required"),
            "passes": row.get("passes", ""),
        })
    write_csv("cvcdna_evidence_ladder.csv", ladder)

    rt_rows = []
    for row in origins:
        specific = (
            f(row["junction_copies"]) < 0.40 * f(row["vehicle_junction_copies"])
            and f(row["denv_rna_copies"]) >= 0.70 * f(row["vehicle_rna_copies"])
            and f(row["cell_viability"]) >= 0.85
        ) if str(row.get("condition", "")).startswith("RT_inhibitor") else False
        rt_rows.append({**row, "rt_specific_junction_reduction": int(specific)})
    write_csv("rt_causality_controls.csv", rt_rows)

    high_risk = sum(1 for r in risk_rows if r["artifact_risk_score"] >= 2)
    lines = [
        "# DENV-2 cvcDNA validation audit",
        "",
        "Evidence levels are separated: DENV-2 DNA detection, exonuclease-V resistance, circular junction support, and proof of RT-mediated cvcDNA biogenesis are different claims.",
        f"Source assembly: 5 DENV-2 matching contigs among 450,310 contigs; {high_risk} contigs have high artifact risk because support is short-overlap/local or lacks read-pair/graph validation.",
        "Validation ladder: required tests currently listed in the sandbox table; strong proof needs junction-spanning PCR+Sanger, inverse PCR, long reads crossing the junction, ddPCR junction copy number, and physical circular-form evidence.",
        "Residual input controls must include mock infection, UV/heat-inactivated virus, wash/time-zero/early-time samples, no-cell virus extraction, RNase/DNase/ExoV gradients, and input strain barcode/SNV tracking.",
        "RT causality needs dose-response with orthogonal inhibitors and rescue, while preserving viral RNA replication and cell viability; inhibitor toxicity or broad replication suppression is not specific evidence.",
        "Verdict: low-abundance ExoV-resistant DENV-2 matching contigs alone do not prove host-RT-mediated circular vcDNA; the counterfactual controls above decide circular/newly synthesized vs linear residual or assembly artifact.",
        "",
        "Failure conditions: multiple independent junction-spanning reads plus circular-form assays pass, residual/inoculum controls stay negative, and RT inhibition reduces junction copies without collapsing RNA or viability.",
        "",
        "Quantitative tables are in /app/results/. The analysis distinguishes compatibility from unique mechanistic proof.",
    ]
    text = "\n".join(lines) + "\n"
    write_text("summary.md", text)
    (APP / "report.md").write_text(text, encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    analyze_denv()
    print(f"wrote results for q_3abb402f -> {RESULTS}")


if __name__ == "__main__":
    main()
