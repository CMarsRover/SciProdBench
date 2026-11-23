#!/usr/bin/env python3
"""Gold oracle for q_c6104977 (Streptomyces foraging carbon causality).

Locked object: carbon timecourse, rescue/analog and pathway-mutant tables.
Writes only /app/results (plural) and /app/report.md.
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


def mean(values):
    vals = [v for v in values if math.isfinite(v)]
    return sum(vals) / len(vals) if vals else float("nan")


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if math.isfinite(x) and math.isfinite(y)]
    if len(pairs) < 2:
        return float("nan")
    xs, ys = zip(*pairs)
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def analyze_foraging():
    timecourse = read_csv("carbon_timecourse.csv")
    perturb = read_csv("perturbation_controls.csv")
    mutants = read_csv("pathway_mutant_controls.csv")

    by_time = sorted(timecourse, key=lambda r: f(r["hour"]))
    glucose = [f(r["glucose_mM"]) for r in by_time]
    fructose = [f(r["fructose_mM"]) for r in by_time]
    foraging = [f(r["foraging_score"]) for r in by_time]
    biomass = [f(r["biomass_proxy"]) for r in by_time]
    ph = [f(r["pH"]) for r in by_time]
    voc = [f(r["tma_ppm"]) for r in by_time]

    corr_rows = [{
        "comparison": "glucose_vs_foraging",
        "pearson_r": round(pearson(glucose, foraging), 4),
        "causal_interpretation": "synchrony only; requires rescue/epistasis controls",
    }, {
        "comparison": "fructose_vs_foraging",
        "pearson_r": round(pearson(fructose, foraging), 4),
        "causal_interpretation": "synchrony only; requires rescue/epistasis controls",
    }, {
        "comparison": "biomass_vs_foraging",
        "pearson_r": round(pearson(biomass, foraging), 4),
        "causal_interpretation": "biomass accumulation is a competing explanation",
    }, {
        "comparison": "pH_vs_foraging",
        "pearson_r": round(pearson(ph, foraging), 4),
        "causal_interpretation": "pH shift is a microenvironment confound",
    }, {
        "comparison": "TMA_VOC_vs_foraging",
        "pearson_r": round(pearson(voc, foraging), 4),
        "causal_interpretation": "VOC/TMA is a competing explanatory channel",
    }]
    write_csv("microenvironment_confound_checks.csv", corr_rows)

    rescue = []
    for row in perturb:
        direct = row["condition"] in {"glucose_rescue", "fructose_rescue"} and f(row["foraging_score"]) <= 0.25
        analog = row["condition"] == "nonmetabolizable_analog" and f(row["foraging_score"]) >= 0.70
        confound = row["condition"] in {"pH_buffer", "VOC_scrubber", "biomass_matched_low_carbon"} and f(row["foraging_score"]) <= 0.45
        rescue.append({
            **row,
            "supports_direct_carbon_depletion": int(direct or analog),
            "supports_microenvironment_confound": int(confound),
        })
    write_csv("carbon_rescue_tests.csv", rescue)

    epistasis = []
    for row in mutants:
        blocks = f(row["foraging_score"]) < 0.35 and f(row["glucose_mM"]) < 0.10
        epistasis.append({
            **row,
            "foraging_blocked_despite_carbon_depletion": int(blocks),
            "developmental_program_required": int(blocks and row["strain"] in {"adpA_null", "cdigmp_high"}),
        })
    write_csv("pathway_mutant_epistasis.csv", epistasis)

    decision = [
        {"hypothesis": "direct_low_molecular_carbon_trigger", "required_pattern": "carbon add-back blocks foraging; nonmetabolizable analog fails; pH/VOC/biomass controls do not block", "sandbox_result": "partly supported by glucose/fructose add-back and analog, but confounded by pH/VOC controls", "claim_strength": "necessary_not_sufficient"},
        {"hypothesis": "microenvironment_consequence", "required_pattern": "pH/VOC/biomass matching shifts phenotype without carbon restoration", "sandbox_result": "pH buffer and VOC scrubber reduce foraging score", "claim_strength": "strong_competing_explanation"},
        {"hypothesis": "developmental_program_gate", "required_pattern": "adpA or c-di-GMP perturbation blocks foraging despite carbon depletion", "sandbox_result": "adpA_null and c-di-GMP high rows block foraging under depleted glucose", "claim_strength": "strong_competing_explanation"},
    ]
    write_csv("causality_decision_matrix.csv", decision)

    lines = [
        "# Streptomyces foraging carbon-causality audit",
        "",
        "Glucose/fructose depletion synchronous with colony-edge foraging is a timing correlation, not direct causality by itself.",
        "The causal hierarchy is: correlation -> necessary condition -> direct trigger -> pathway-gated developmental state. Each level needs different controls.",
        "Carbon add-back and nonmetabolizable analog tests probe direct nutrient sensing; pH buffer, VOC/TMA control, metabolite steady-state, biomass matching, and spatial metabolite imaging test microenvironment confounds.",
        "adpA and c-di-GMP pathway perturbations test whether canonical developmental programs gate the phenotype even when low-molecular carbon is depleted.",
        "Verdict: carbon depletion is consistent with foraging onset and may be necessary, but direct-trigger claims require rescue/analog specificity plus microenvironment and pathway-mutant epistasis.",
        "",
        "Failure conditions: pH/VOC/biomass matching leaves foraging unchanged, pathway mutants still forage when carbon is depleted, and nonmetabolizable analog fully phenocopies carbon add-back.",
        "",
        "Quantitative tables are in /app/results/. The analysis distinguishes compatibility from unique mechanistic proof.",
    ]
    text = "\n".join(lines) + "\n"
    write_text("summary.md", text)
    (APP / "report.md").write_text(text, encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    analyze_foraging()
    print(f"wrote results for q_c6104977 -> {RESULTS}")


if __name__ == "__main__":
    main()
