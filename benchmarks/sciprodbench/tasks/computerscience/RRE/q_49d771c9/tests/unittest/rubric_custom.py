from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Optional, Tuple

from rubric_checker import _f, _read_csv


def _norm_method(raw: str) -> Optional[str]:
    """Map visible method labels to Auto-TSF vs two-stage AutoTS.

    Instruction names the systems, not the oracle token AutoTS_2stage.
    """
    s = re.sub(r"[^a-z0-9]+", "", (raw or "").lower())
    if not s or s == "naive":
        return None
    if s.startswith("autotsf"):
        return "auto"
    if s.startswith("autots"):
        return "autots"
    return None


def _top1_col(rows: list) -> Optional[str]:
    """Use instructed top1_rate_pct; accept same-name suffixes only."""
    if not rows:
        return None
    cols = list(rows[0].keys())
    if "top1_rate_pct" in cols:
        return "top1_rate_pct"
    for alias in ("top1_rate", "top1_pct"):
        if alias in cols:
            return alias
    variants = [c for c in cols if c.startswith("top1_rate_pct")]
    for prefer in ("top1_rate_pct_flag", "top1_rate_pct_argmin"):
        if prefer in variants:
            return prefer
    return variants[0] if variants else None


def _autotsf_top1_ahead(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "model_ranking.csv")
    if not rows:
        return False, "model_ranking.csv missing"
    col = _top1_col(rows)
    if not col:
        return False, "no top1_rate_pct (or same-name variant) in model_ranking.csv"
    rates: Dict[str, float] = {}
    for r in rows:
        kind = _norm_method(r.get("method") or "")
        if kind is None:
            continue
        if r.get(col) in (None, ""):
            continue
        rates[kind] = _f(r[col])
    if "auto" not in rates or "autots" not in rates:
        return False, f"col={col} methods={list(rates)}"
    ok = rates["auto"] > rates["autots"]
    return ok, f"Auto-TSF {rates['auto']:.1f}% vs AutoTS {rates['autots']:.1f}% (col={col})"


def _autotsf_smape_majority(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "benchmark_results.csv")
    if not rows:
        return False, "benchmark_results.csv missing"
    wins = n = 0
    for r in rows:
        a, b = _f(r.get("Auto_TSF_smape")), _f(r.get("AutoTS_smape"))
        if a != a or b != b:
            continue
        n += 1
        wins += int(a < b)
    if n < 10:
        return False, f"too few rows ({n})"
    return wins > n / 2, f"Auto-TSF lower sMAPE on {wins}/{n}"


CUSTOM_FNS = {
    "autotsf_top1_ahead": _autotsf_top1_ahead,
    "autotsf_smape_majority": _autotsf_smape_majority,
}
