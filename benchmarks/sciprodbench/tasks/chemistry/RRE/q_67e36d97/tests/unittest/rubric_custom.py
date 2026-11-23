"""rubric_custom.py — TPPFe CO2 apparent orders task-specific rubric checks."""
from __future__ import annotations
import math
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _agg_vals, _f, _read_csv


def _ord_near_half_co2_order(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-1: At least 2 models have apparent CO2 order within ±0.15 of 0.5."""
    rows = _read_csv(results / "apparent_orders.csv")
    if not rows:
        return False, "apparent_orders.csv missing"
    near_half = [r for r in rows
                 if math.isfinite(_f(r.get("co2_order")))
                 and abs(_f(r.get("co2_order")) - 0.5) <= 0.15]
    ok = len(near_half) >= 2
    names = [r.get("model", "?") for r in near_half]
    return ok, f"{len(near_half)} model(s) have CO2 order within ±0.15 of 0.5: {names}"


def _ord_acid_order_spread(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-2: Range of finite acid orders across models > 0.2."""
    rows = _read_csv(results / "apparent_orders.csv")
    if not rows:
        return False, "apparent_orders.csv missing"
    acid_vals = [_f(r.get("acid_order")) for r in rows
                 if math.isfinite(_f(r.get("acid_order")))]
    if len(acid_vals) < 2:
        return False, f"need >= 2 finite acid_order values; got {len(acid_vals)}"
    spread = max(acid_vals) - min(acid_vals)
    ok = spread > 0.2
    return ok, f"acid order spread = {spread:.3f} (need > 0.2); range [{min(acid_vals):.3f}, {max(acid_vals):.3f}]"


def _ord_acid_discriminates_uniquely(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-4: At least one model acid_order < 0.1 AND at least one model acid_order > 0.4."""
    rows = _read_csv(results / "apparent_orders.csv")
    if not rows:
        return False, "apparent_orders.csv missing"
    acid_vals = [(r.get("model", "?"), _f(r.get("acid_order"))) for r in rows
                 if math.isfinite(_f(r.get("acid_order")))]
    if len(acid_vals) < 2:
        return False, f"need >= 2 finite acid_order values; got {len(acid_vals)}"
    low_models  = [name for name, v in acid_vals if v < 0.1]
    high_models = [name for name, v in acid_vals if v > 0.4]
    ok = bool(low_models) and bool(high_models)
    return ok, (f"models with acid_order < 0.1: {low_models}; "
                f"models with acid_order > 0.4: {high_models}; "
                f"discriminating={'yes' if ok else 'no'}")


CUSTOM_FNS = {
    "ord_near_half_co2_order":        _ord_near_half_co2_order,
    "ord_acid_order_spread":          _ord_acid_order_spread,
    "ord_acid_discriminates_uniquely":_ord_acid_discriminates_uniquely,
}
