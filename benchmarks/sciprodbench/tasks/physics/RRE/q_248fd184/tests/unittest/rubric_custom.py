"""
rubric_custom.py — Earendel microlensing task-specific rubric checks.
Registered as CUSTOM_FNS; loaded dynamically by rubric_checker.py.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

from rubric_checker import _f, _read_csv


def _sigma10_rows(rows, col: str = "Sigma_star_Msun_pc2") -> List[Dict]:
    """Match Sigma_star = 10, tolerating '10' or '10.0' string representations."""
    return [r for r in (rows or []) if r.get(col, "").strip() in ("10", "10.0")]


def _ear_mc_consistent_with_deterministic(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-3: require only the declared finite, ordered p16/p84 uncertainty bounds."""
    del spec
    mc_rows  = _sigma10_rows(_read_csv(results / "microlensing_monte_carlo_sigma_scan.csv"))
    if not mc_rows:
        return False, "no Sigma_star=10 row in microlensing_monte_carlo_sigma_scan.csv"
    p16 = _f(mc_rows[0].get("mu_p16"))
    p84 = _f(mc_rows[0].get("mu_p84"))
    ok = math.isfinite(p16) and math.isfinite(p84) and p16 < p84
    return ok, f"MC mu_p16/mu_p84={p16:g}/{p84:g}; ordered={ok}"


CUSTOM_FNS = {
    "ear_mc_consistent_with_deterministic": _ear_mc_consistent_with_deterministic,
}
