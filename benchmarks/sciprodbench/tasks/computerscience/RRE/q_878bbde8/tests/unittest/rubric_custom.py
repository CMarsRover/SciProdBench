from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

from rubric_checker import _f, _read_csv


def _row_reduction_pct(r: Dict) -> float:
    """Memory reduction vs CSR from instructed MB columns, else oracle percent col.

    Instruction requires csr_memory_MB and hvi_memory_MB. Do not require
    memory_reduction_pct. Values in (0, 1] on a percent-named column are fractions.
    """
    csr = _f(r.get("csr_memory_MB"))
    hvi = _f(r.get("hvi_memory_MB"))
    if math.isfinite(csr) and math.isfinite(hvi) and csr > 0:
        return (csr - hvi) / csr * 100.0
    pct = _f(r.get("memory_reduction_pct"))
    if not math.isfinite(pct):
        return float("nan")
    if 0 <= pct <= 1:
        return pct * 100.0
    return pct


def _hvi_memory_reduction(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "memory_comparison.csv")
    if not rows:
        return False, "memory_comparison.csv missing"
    vals: List[float] = []
    for r in rows:
        v = _row_reduction_pct(r)
        if math.isfinite(v):
            vals.append(v)
    if not vals:
        return False, "could not compute reduction from csr_memory_MB/hvi_memory_MB"
    lo = float(spec.get("min", 20.0))
    observed = min(vals)
    ok = observed >= lo
    return ok, f"min memory reduction {observed:.1f}% over {len(vals)} rows (need >= {lo:g})"


CUSTOM_FNS = {
    "hvi_memory_reduction": _hvi_memory_reduction,
}
