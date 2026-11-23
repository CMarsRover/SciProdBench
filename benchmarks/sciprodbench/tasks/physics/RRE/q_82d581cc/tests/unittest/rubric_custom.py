"""
rubric_custom.py — Climate warming-asymmetry reference-period checks.
Registered as CUSTOM_FNS; loaded dynamically by rubric_checker.py.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _f, _filter_rows, _read_csv


def _clm_ssp85_emergence_shift_numeric(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-5: SSP5-8.5 emergence_shift_years_0p20 must be a finite number."""
    rows = _read_csv(results / "reference_period_comparison.csv")
    if not rows:
        return False, "reference_period_comparison.csv missing"
    ssp85 = _filter_rows(rows, {"scenario": "SSP5-8.5"})
    if not ssp85:
        return False, "no SSP5-8.5 row"
    raw = ssp85[0].get("emergence_shift_years_0p20", "")
    val = _f(raw)
    if not math.isfinite(val):
        return False, f"SSP5-8.5 emergence_shift_years_0p20 = {raw!r} (need a finite year shift)"
    return True, f"SSP5-8.5 emergence_shift_years_0p20 = {val:g}"


CUSTOM_FNS = {
    "clm_ssp85_emergence_shift_numeric": _clm_ssp85_emergence_shift_numeric,
}
