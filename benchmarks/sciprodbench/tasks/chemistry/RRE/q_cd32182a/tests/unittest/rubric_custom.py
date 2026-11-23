"""rubric_custom.py — Cobalt cross-coupling selectivity task-specific rubric checks."""
from __future__ import annotations
import json
import math
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _agg_vals, _contains_any, _f, _read_csv


def _read_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _cob_hammett_in_evidence(spec: Dict, results: Path) -> Tuple[bool, str]:
    """DIM-6: evidence_needed for at least one model must mention 'Hammett'."""
    rows = _read_csv(results / "model_fit_aic.csv")
    if not rows:
        return False, "model_fit_aic.csv missing"
    for r in rows:
        if _contains_any(r.get("evidence_needed", ""), ["hammett", "sigma", "lfer"]):
            return True, f"Hammett/LFER referenced in evidence_needed for '{r.get('model')}'"
    return False, "no model evidence_needed mentions Hammett sigma or LFER"


def _cob_reductive_step_not_unique(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-5: |AIC(cobalt_reduction_gate) - AIC(substrate_halide_ratio)| < 4."""
    rows = _read_csv(results / "model_fit_aic.csv")
    if not rows:
        return False, "model_fit_aic.csv missing"
    cob_aic = next((_f(r["aic"]) for r in rows if r.get("model") == "cobalt_reduction_gate"), float("nan"))
    sub_aic = next((_f(r["aic"]) for r in rows if r.get("model") == "substrate_halide_ratio"), float("nan"))
    if not (math.isfinite(cob_aic) and math.isfinite(sub_aic)):
        return False, f"cannot read AIC: cobalt_reduction_gate={cob_aic}, substrate_halide_ratio={sub_aic}"
    delta = abs(cob_aic - sub_aic)
    ok = delta < 4.0
    return ok, (f"|AIC cobalt_reduction_gate - AIC substrate_halide_ratio| = {delta:.3f} "
                f"({'<' if ok else '>='} 4.0; substrate model {'cannot be ruled out' if ok else 'ruled out'})")


def _mk_figure_count(spec: Dict, results: Path) -> Tuple[bool, str]:
    """MK-DIM-5: at least three fig*.png outputs."""
    figs = sorted(results.glob("fig*.png"))
    ok = len(figs) >= 3
    return ok, f"{len(figs)} figure PNG(s) (need >= 3)"


def _mk_mc_sample_sufficient(spec: Dict, results: Path) -> Tuple[bool, str]:
    """MK-NUM-1: Monte Carlo sample count >= 500."""
    data = _read_json(results / "mc_summary.json")
    if not isinstance(data, dict):
        return False, "mc_summary.json missing or invalid"
    n = int(data.get("total_valid") or 0)
    ok = n >= 500
    return ok, f"total_valid = {n} (need >= 500)"


def _mk_regime_indistinguishable(spec: Dict, results: Path) -> Tuple[bool, str]:
    """MK-NUM-2: same-E0 and reduction-diff both frequently reach >=20:1."""
    data = _read_json(results / "mc_summary.json")
    if not isinstance(data, dict):
        return False, "mc_summary.json missing or invalid"
    same = _f(data.get("same_E0_gt20_pct"))
    diff = _f(data.get("red_diff_gt20_pct") or data.get("reduction_diff_gt20_pct"))
    if not (math.isfinite(same) and math.isfinite(diff)):
        return False, f"cannot read regime fractions: same_E0={same}, red_diff={diff}"
    delta = abs(same - diff)
    ok = same >= 30.0 and diff >= 30.0 and delta <= 10.0
    return ok, (
        f"same_E0_gt20_pct={same:.1f}%, red_diff_gt20_pct={diff:.1f}%, "
        f"|Δ|={delta:.1f}pp ({'indistinguishable' if ok else 'regimes differ materially'})"
    )


def _mk_coupling_sensitivity_dominant(spec: Dict, results: Path) -> Tuple[bool, str]:
    """MK-NUM-3: coupling-step parameters dominate reduction parameters."""
    data = _read_json(results / "sensitivity.json")
    if not isinstance(data, list) or not data:
        return False, "sensitivity.json missing or empty"
    ranked = sorted(
        data,
        key=lambda row: max(abs(_f(row.get("sens_up"))), abs(_f(row.get("sens_dn")))),
        reverse=True,
    )
    top = ranked[0].get("param", "")
    red_keys = {"E_app", "E0_1", "E0_2", "E0_2 - E0_1", "k_red", "e1", "e2"}
    coupling_keys = {"k_cross", "k_homo", "k_cross12", "k_cross21", "k_homo1", "k_homo2"}
    top_l = str(top).lower()
    ok = any(k in top_l for k in coupling_keys) and not any(k.lower() in top_l for k in red_keys)
    return ok, f"top sensitivity driver = {top} ({'coupling-dominated' if ok else 'not coupling-dominated'})"


CUSTOM_FNS = {
    "cob_hammett_in_evidence":      _cob_hammett_in_evidence,
    "cob_reductive_step_not_unique":_cob_reductive_step_not_unique,
    "mk_figure_count":              _mk_figure_count,
    "mk_mc_sample_sufficient":      _mk_mc_sample_sufficient,
    "mk_regime_indistinguishable":  _mk_regime_indistinguishable,
    "mk_coupling_sensitivity_dominant": _mk_coupling_sensitivity_dominant,
}
