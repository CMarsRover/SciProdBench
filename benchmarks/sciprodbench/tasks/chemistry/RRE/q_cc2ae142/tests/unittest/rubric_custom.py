"""rubric_custom.py — Ni/silane mediator controls task-specific rubric checks."""
from __future__ import annotations
import math
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _agg_vals, _f, _filter_rows, _read_csv


def _ni_direct_reduction_modeled(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-5: Accept semantic aliases for the direct-reduction alternative."""
    rows = _read_csv(results / "model_fit_aic.csv")
    if not rows:
        return False, "model_fit_aic.csv missing"
    models = [str(r.get("model", "")).strip() for r in rows]
    exact_aliases = {
        "direct_electrode_reduction",
        "direct_TMSF_electroreduction",
        "direct_TMSF_reduction",
    }
    for model in models:
        normalized = model.lower().replace("-", "_").replace(" ", "_")
        if model in exact_aliases or (
            "direct" in normalized
            and ("reduction" in normalized or "electroreduction" in normalized)
        ):
            return True, f"direct-reduction model found: {model}"
    return False, f"no semantic direct-reduction model found; models={models}"


def _ni_tmsf_background_10_20_pct(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-2: TMSCl → TMSF at 3 min (no electricity) must be in [10, 20]%."""
    rows = _read_csv(results / "nmr_19f_summary.csv")
    if not rows:
        return False, "nmr_19f_summary.csv missing"
    row = next((r for r in rows
                if r.get("substrate") == "TMSCl"
                and r.get("time_min") in ("3", "3.0")
                and r.get("electricity") in ("no", "No", "0")), None)
    if row is None:
        return False, "no TMSCl at 3 min without electricity row"
    pct = _f(row.get("TMSF_pct"))
    ok = 10.0 <= pct <= 20.0
    return ok, f"TMSCl → TMSF at 3 min (no electricity) = {pct:.1f}% (need [10, 20]%)"


def _ni_aic_spread_positive(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-3: AIC spread (worst - best) > 3."""
    rows = _read_csv(results / "model_fit_aic.csv")
    if not rows:
        return False, "model_fit_aic.csv missing"
    aic_vals = [_f(r.get("aic")) for r in rows if math.isfinite(_f(r.get("aic")))]
    if len(aic_vals) < 2:
        return False, f"need >= 2 finite AIC values; got {len(aic_vals)}"
    spread = max(aic_vals) - min(aic_vals)
    ok = spread > 3.0
    return ok, f"AIC spread = {spread:.2f} (need > 3); range [{min(aic_vals):.2f}, {max(aic_vals):.2f}]"


def _ni_background_worse_aic(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-4: AIC(fluoride_background) > AIC(Ni_mediator_SET) — background alone cannot explain data."""
    rows = _read_csv(results / "model_fit_aic.csv")
    if not rows:
        return False, "model_fit_aic.csv missing"
    bg_aic  = next((_f(r["aic"]) for r in rows if r.get("model") == "fluoride_background"), float("nan"))
    ni_aic  = next((_f(r["aic"]) for r in rows if r.get("model") == "Ni_mediator_SET"), float("nan"))
    if not (math.isfinite(bg_aic) and math.isfinite(ni_aic)):
        return False, f"cannot read AIC: fluoride_background={bg_aic}, Ni_mediator_SET={ni_aic}"
    ok = bg_aic > ni_aic
    return ok, (f"AIC fluoride_background={bg_aic:.2f} {'>' if ok else '<='} "
                f"AIC Ni_mediator_SET={ni_aic:.2f} (delta={bg_aic - ni_aic:.2f})")


CUSTOM_FNS = {
    "ni_direct_reduction_modeled":  _ni_direct_reduction_modeled,
    "ni_tmsf_background_10_20_pct": _ni_tmsf_background_10_20_pct,
    "ni_aic_spread_positive":       _ni_aic_spread_positive,
    "ni_background_worse_aic":      _ni_background_worse_aic,
}
