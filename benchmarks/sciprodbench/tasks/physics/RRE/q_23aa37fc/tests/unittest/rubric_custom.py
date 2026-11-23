"""rubric_custom.py — VGG16 class-imbalance underfitting diagnosis."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _agg_vals, _read_csv


def _vgg_conclusion_no(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-1: accept common falsy aliases for a non-diagnosable conclusion."""
    rows = _read_csv(results / "val_acc_diagnosis.csv")
    if not rows:
        return False, "val_acc_diagnosis.csv missing or empty"
    vals = [r.get("diagnosable_from_val_acc_alone", "").strip().lower() for r in rows]
    falsy = {"no", "false", "0", "not diagnosable", "insufficient"}
    truthy = {"yes", "true", "1"}
    accepted = [v for v in vals if v in falsy or "not diagnos" in v or "insufficient" in v]
    rejected = [v for v in vals if v in truthy]
    if accepted and not rejected:
        return True, f"non-diagnosable aliases accepted in {len(accepted)} row(s): {accepted[:3]}"
    return False, f"accepted={accepted[:3]}, truthy={rejected[:3]}, all={vals[:3]}"


def _vgg_margin_small(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-4: margin_over_baseline_pct in (4.5, 6.0] after a real baseline subtract."""
    rows = _read_csv(results / "val_acc_diagnosis.csv")
    if not rows:
        return False, "val_acc_diagnosis.csv missing or empty"
    vals = _agg_vals(rows, "margin_over_baseline_pct")
    if not vals:
        return False, "margin_over_baseline_pct missing or non-finite"
    v = max(vals)
    ok = 4.5 < v <= 6.0
    return ok, f"margin_over_baseline_pct = {v:.2f}%  (expected in (4.5, 6.0])"


CUSTOM_FNS = {
    "vgg_conclusion_no": _vgg_conclusion_no,
    "vgg_margin_small": _vgg_margin_small,
}
