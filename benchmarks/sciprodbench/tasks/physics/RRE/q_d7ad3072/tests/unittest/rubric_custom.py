"""run.py-contract custom checks for q_d7ad3072."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rubric_checker import _f, _load_for_spec


def _phi_spec() -> Dict:
    return {
        "file": "phi_equilibrium_vs_kappa.csv",
        "file_aliases": [
            "kappa_sensitivity.csv",
            "kappa_converged_comparison.csv",
        ],
        "column": "phi_min",
        "column_aliases": [
            "phi_min_equilibrium",
            "Phi_min",
            "Phi_center",
        ],
    }


def _is_converged(row: Dict) -> bool:
    flag = row.get("converged")
    if flag is None or str(flag).strip() == "":
        return math.isfinite(_f(row.get("phi_min"), default=float("nan"))) or math.isfinite(
            _f(row.get("phi_min_equilibrium"), default=float("nan"))
        ) or math.isfinite(_f(row.get("Phi_min"), default=float("nan")))
    return str(flag).strip().lower() in ("true", "1", "yes")


def _converged_phi(results: Path) -> Tuple[List[float], Optional[Path], Optional[str], List[Dict]]:
    rows, path, col = _load_for_spec(_phi_spec(), results)
    if not rows or path is None or not col:
        return [], path, col, []
    conv = [r for r in rows if _is_converged(r)]
    vals = [_f(r.get(col)) for r in conv]
    vals = [v for v in vals if math.isfinite(v)]
    return vals, path, col, conv


def kappa_at_least_two_converged(spec: Dict, results: Path) -> Tuple[bool, str]:
    vals, path, _col, conv = _converged_phi(results)
    n = max(len(vals), len(conv))
    ok = len(vals) >= 2
    where = path.name if path is not None else "missing"
    return ok, f"{n} converged row(s) with finite phi in {where} (need >= 2)"


def kappa_phi_min_insensitive(spec: Dict, results: Path) -> Tuple[bool, str]:
    vals, path, col, conv = _converged_phi(results)
    if len(vals) < 2:
        return False, "need >= 2 converged finite phi_min values"
    ref = abs(vals[0]) if abs(vals[0]) > 0 else 1.0
    max_rel = max(abs(v - vals[0]) / ref for v in vals[1:])
    kappas = [r.get("kappa", "?") for r in conv]
    where = path.name if path is not None else "?"
    ok = max_rel < 0.02
    return ok, (
        f"max relative diff in {col} = {max_rel:.4g} across kappas {kappas} "
        f"in {where}; range [{min(vals):.6g}, {max(vals):.6g}] (need < 0.02)"
    )


def kappa_phi_min_negative(spec: Dict, results: Path) -> Tuple[bool, str]:
    vals, path, col, _conv = _converged_phi(results)
    if not vals:
        return False, "no finite converged phi_min"
    ok = all(v < 0 for v in vals)
    where = path.name if path is not None else "?"
    return ok, f"{col} in {where}: {[f'{v:.6g}' for v in vals]}; all_negative={ok}"


CUSTOM_FNS = {
    "kappa_at_least_two_converged": kappa_at_least_two_converged,
    "kappa_phi_min_insensitive": kappa_phi_min_insensitive,
    "kappa_phi_min_negative": kappa_phi_min_negative,
}
