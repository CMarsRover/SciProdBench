"""
rubric_custom.py — DVS SUPG task-specific rubric checks.
Registered as CUSTOM_FNS; loaded dynamically by rubric_checker.py.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _contains_any, _read_csv, _read_text


def _explanation_corpus(results: Path) -> str:
    parts = [
        _read_text(results / "summary.md"),
        _read_text(results / "report.md"),
        _read_text(results.parent / "report.md"),
    ]
    return "\n".join(parts)


def _dvs_spinodal_explained(spec: Dict, results: Path) -> Tuple[bool, str]:
    """DIM-10: τ_SUPG indefiniteness in spinodal region must be explained."""
    kws = ["spinodal", "dp/drho", "dp_drho", "indefinite"]
    if _contains_any(_explanation_corpus(results), kws):
        return True, "spinodal / τ indefiniteness explained in report.md or summary.md"
    rows = _read_csv(results / "source_supg_variant_checks.csv")
    if rows:
        combined = " ".join(
            r.get("tau_supg_formula_note", "") + " " + r.get("sandbox_implication", "")
            for r in rows
        )
        if _contains_any(combined, kws):
            return True, "spinodal / τ indefiniteness in source_supg_variant_checks.csv"
    return False, "no spinodal/dp_drho/indefinite explanation in report.md, summary.md, or source_supg_variant_checks.csv"


def _dvs_hauke_referenced(spec: Dict, results: Path) -> Tuple[bool, str]:
    """DIM-11: Hauke-Hughes entropy-variable τ must be referenced."""
    kws = ["hauke", "entropy variable", "entropy-variable"]
    if _contains_any(_explanation_corpus(results), kws):
        return True, "Hauke-Hughes / entropy-variable τ in report.md or summary.md"
    rows = _read_csv(results / "source_supg_variant_checks.csv")
    if rows:
        combined = " ".join(
            r.get("tau_supg_formula_note", "")
            + " "
            + r.get("source_variant", "")
            + " "
            + r.get("paper_operator", "")
            for r in rows
        )
        if _contains_any(combined, kws):
            return True, "Hauke-Hughes / entropy-variable τ in source_supg_variant_checks.csv"
    return False, "Hauke-Hughes or entropy-variable τ not referenced in report.md or results"


CUSTOM_FNS = {
    "dvs_spinodal_explained": _dvs_spinodal_explained,
    "dvs_hauke_referenced": _dvs_hauke_referenced,
}
