"""Locked coverage-cost checks for q_05e3d05d."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _f, _read_csv


def _tracer_banking77_alpha1_coverage(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "coverage_cost_curve.csv")
    if not rows:
        return False, "coverage_cost_curve.csv missing"
    hits = [
        r
        for r in rows
        if r.get("dataset") == "Banking77" and abs(_f(r.get("alpha")) - 1.0) < 1e-9
    ]
    if not hits:
        return False, "no Banking77 alpha=1.0 row"
    cov = _f(hits[0].get("TRACER_coverage"))
    ok = abs(cov - 0.61) < 1e-6
    return ok, f"Banking77 alpha=1.0 TRACER_coverage={cov}"


CUSTOM_FNS = {
    "tracer_banking77_alpha1_coverage": _tracer_banking77_alpha1_coverage,
}
