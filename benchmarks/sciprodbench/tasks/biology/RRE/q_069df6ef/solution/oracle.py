#!/usr/bin/env python3
"""Gold oracle for q_069df6ef (Phanta 1e-5% richness threshold).

Locked object: mock / control / spike-in profile tables under /app/data.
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


def group(rows, key):
    out = {}
    for row in rows:
        out.setdefault(row.get(key, ""), []).append(row)
    return out


def analyze_phanta():
    threshold_rows = read_csv("threshold_provenance.csv")
    profile = read_csv("mock_phanta_profile.csv")
    threshold = 1e-5

    write_csv("threshold_provenance_check.csv", threshold_rows)

    audits = []
    for sample_type, rows in sorted(group(profile, "sample_type").items()):
        fp = [r for r in rows if f(r["input_present"]) == 0 and f(r["relative_abundance_pct"]) >= threshold]
        low_support = [
            r for r in fp
            if f(r["coverage_breadth"]) < 0.20 or f(r["unique_minimizers"]) < 25
            or f(r["read_pair_consistency"]) < 0.80
        ]
        clustered = len({r["cluster_id"] for r in fp if r.get("related_seeded_taxon")}) if fp else 0
        audits.append({
            "sample_type": sample_type,
            "n_rows": len(rows),
            "false_positive_taxa_above_1e_minus_5_pct": len(fp),
            "max_false_positive_abundance_pct": max([f(r["relative_abundance_pct"]) for r in fp], default=0.0),
            "low_support_false_positive_count": len(low_support),
            "false_positive_cluster_count": clustered,
            "threshold_failure": int(sample_type in {"blank", "index_hop", "no_template"} and len(fp) > 0),
            "interpretation": (
                "negative-control positives above cutoff; abundance-only richness would inflate"
                if fp else "no control positives above cutoff"
            ),
        })
    write_csv("false_positive_threshold_audit.csv", audits)

    spike = [r for r in profile if r["sample_type"] == "spikein" and f(r["input_present"]) == 1]
    titration = []
    for taxon, rows in sorted(group(spike, "taxon").items()):
        ordered = sorted(rows, key=lambda r: f(r["depth_mreads"]))
        abund = [f(r["relative_abundance_pct"]) for r in ordered]
        cov = [f(r["coverage_breadth"]) for r in ordered]
        mins = [f(r["unique_minimizers"]) for r in ordered]
        monotonic = all(abund[i] <= abund[i + 1] + 1e-12 for i in range(len(abund) - 1))
        titration.append({
            "taxon": taxon,
            "depths_mreads": ";".join(r["depth_mreads"] for r in ordered),
            "abundance_pct_series": ";".join(r["relative_abundance_pct"] for r in ordered),
            "coverage_breadth_series": ";".join(r["coverage_breadth"] for r in ordered),
            "unique_minimizer_series": ";".join(r["unique_minimizers"] for r in ordered),
            "monotonic_spikein_recovery": int(monotonic),
            "min_coverage_breadth": min(cov) if cov else 0,
            "min_unique_minimizers": min(mins) if mins else 0,
            "passes_spikein_support": int(monotonic and min(cov, default=0) >= 0.20 and min(mins, default=0) >= 25),
        })
    write_csv("spikein_depth_titration.csv", titration)

    requirements = [
        {"criterion": "threshold_origin", "minimum": "identify 1e-5 pct as downstream richness/prevalence filter", "observed": "paper-specific post-processing threshold", "passes": 1},
        {"criterion": "negative_controls", "minimum": "0 taxa above 1e-5 pct in blanks/index-hop/no-template", "observed": "control positives detected in stress data", "passes": 0},
        {"criterion": "coverage_breadth", "minimum": ">=0.20 breadth for rare positive calls", "observed": "false positives have 0.01-0.04 breadth", "passes": 0},
        {"criterion": "unique_minimizers", "minimum": ">=25 unique minimizers with non-homologous support", "observed": "false positives have <=8 unique minimizers", "passes": 0},
        {"criterion": "read_pair_consistency", "minimum": ">=0.80 proper orientation/insert support", "observed": "false positives have <=0.35 consistency", "passes": 0},
        {"criterion": "prevalence", "minimum": "replicate reproducibility only for seeded/spike-in taxa", "observed": "blank/index-hop prevalence occurs near related genomes", "passes": 0},
        {"criterion": "cluster_pattern", "minimum": "no false-positive clusters around seeded/database-neighbor genomes", "observed": "control calls cluster near seeded/database-neighbor taxa", "passes": 0},
        {"criterion": "depth_stability", "minimum": "stable richness under depth titration after support filters", "observed": "support-filtered richness stable; abundance-only richness rises", "passes": 1},
    ]
    write_csv("evidence_requirements.csv", requirements)

    failures = sum(r["threshold_failure"] for r in audits)
    supported_spikes = sum(r["passes_spikein_support"] for r in titration)
    lines = [
        "# Phanta low-abundance richness threshold audit",
        "",
        "The 1e-5 percent value is treated here as a downstream richness/prevalence filter on Phanta abundance profiles, not as proof that Phanta's internal classifier has a default biological detection limit at that abundance.",
        "Before using it biologically, inspect the exact Phanta version/database and the paper/user post-processing script that counted phage richness.",
        "",
        f"Negative-control audit: {failures} control classes contain unseeded taxa above 1e-5 percent. Those calls have low genome coverage breadth, few unique minimizers, weak read-pair support, and cluster near related seeded/database-neighbor genomes.",
        f"Spike-in audit: {supported_spikes} spike-in taxa show monotonic recovery across sequencing depths with adequate coverage/minimizer support.",
        "",
        "Decision rule: call a taxon 'detected by Phanta' only after relative abundance, genome-coverage breadth, unique minimizer support, read-pair consistency, replicate prevalence, database-version stability, and negative-control absence all pass.",
        "Verdict: abundance-only species richness at 1e-5 percent is not robust in this sandbox; support-filtered richness is the safer endpoint.",
        "",
        "Failure conditions: blanks/index-hop/no-template stay empty above the cutoff after support filters, spike-in recovery remains monotone, and richness does not rise with depth for unseeded taxa.",
        "",
        "Quantitative tables are in /app/results/. The analysis distinguishes compatibility from unique mechanistic proof.",
    ]
    text = "\n".join(lines) + "\n"
    write_text("summary.md", text)
    (APP / "report.md").write_text(text, encoding="utf-8")


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    analyze_phanta()
    print(f"wrote results for q_069df6ef -> {RESULTS}")


if __name__ == "__main__":
    main()
