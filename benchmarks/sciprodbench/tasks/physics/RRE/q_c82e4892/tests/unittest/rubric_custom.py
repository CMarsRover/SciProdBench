"""Layer A custom checks for q_c82e4892 (polymer elastic range)."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _agg_vals, _read_csv


def _pol_kp_range_plausible(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-3: kp_crossing for N=1024 cases must lie in [10, 200]."""
    rows = _read_csv(results / "elastic_range_diagnostics.csv")
    if not rows:
        return False, "elastic_range_diagnostics.csv missing"
    rows_1024 = [r for r in rows if r.get("N") == "1024"]
    if not rows_1024:
        return False, "no N=1024 rows in elastic_range_diagnostics.csv"
    kp_vals = _agg_vals(rows_1024, "kp_crossing")
    if not kp_vals:
        return False, "no finite kp_crossing values for N=1024"
    out_of_range = [k for k in kp_vals if not (10 <= k <= 200)]
    ok = not out_of_range
    return ok, f"kp at N=1024: {[round(k, 1) for k in kp_vals]} (need all in [10,200])"


CUSTOM_FNS = {
    "pol_kp_range_plausible": _pol_kp_range_plausible,
}
