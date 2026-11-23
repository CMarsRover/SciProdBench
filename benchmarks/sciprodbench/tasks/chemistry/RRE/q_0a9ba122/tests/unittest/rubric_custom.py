"""rubric_custom.py — AgCu CO2RR causality task-specific rubric checks."""
from __future__ import annotations
import math
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _agg_vals, _f, _filter_rows, _read_csv


def _co2rr_partial_corr_reduced(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-1: |partial r(CO_cov, COCO | potential)| < |simple r(CO_cov, COCO)|.
    Controlling for potential weakens the CO-coverage/COCO correlation."""
    rows = _read_csv(results / "coverage_correlation.csv")
    if not rows:
        return False, "coverage_correlation.csv missing"
    simple  = next((_f(r["pearson_r"]) for r in rows
                    if r.get("comparison") == "co_coverage_proxy_vs_COCO_simple"), float("nan"))
    partial = next((_f(r["pearson_r"]) for r in rows
                    if r.get("comparison") == "partial_co_coverage_vs_COCO_controlling_potential"), float("nan"))
    if not (math.isfinite(simple) and math.isfinite(partial)):
        return False, f"cannot read correlations: simple={simple:.4f}, partial={partial:.4f}"
    ok = abs(partial) < abs(simple)
    return ok, (f"|partial r|={abs(partial):.4f} {'<' if ok else '>='} |simple r|={abs(simple):.4f}; "
                f"partial={'weakened' if ok else 'NOT weakened'} by potential control")


CUSTOM_FNS = {
    "co2rr_partial_corr_reduced": _co2rr_partial_corr_reduced,
}
