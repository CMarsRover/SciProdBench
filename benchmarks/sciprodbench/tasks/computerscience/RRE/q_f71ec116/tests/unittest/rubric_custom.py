
from __future__ import annotations
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _f, _read_csv

def _est_has_wn18rr(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = (_read_csv(results / "mining_performance.csv") or []) + (_read_csv(results / "kg_statistics.csv") or [])
    names = " ".join(str(r.get("dataset") or r.get("name") or "") for r in rows)
    ok = "WN18RR" in names
    return ok, f"WN18RR present={ok}"

def _est_quality_close(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "rule_quality.csv") or _read_csv(results / "mining_performance.csv")
    if not rows:
        return False, "quality table missing"
    drops = []
    for r in rows:
        if r.get("aPCA_drop") not in (None, ""):
            drops.append(_f(r.get("aPCA_drop")))
        else:
            a, b = _f(r.get("SInC_aPCA")), _f(r.get("EST_aPCA"))
            if a == a and b == b:
                drops.append(a - b)
    drops = [v for v in drops if v == v]
    if not drops:
        return False, "no aPCA pairs"
    mean_abs = sum(abs(v) for v in drops) / len(drops)
    return mean_abs < 0.01, f"mean |aPCA_drop|={mean_abs:.5f}"

CUSTOM_FNS = {
    "est_has_wn18rr": _est_has_wn18rr,
    "est_quality_close": _est_quality_close,
}
