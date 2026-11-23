"""Locked LSG table checks for q_1bb54c1a."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _f, _read_csv


def _lsg_tiny5m_hnsw_recall(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "knn_results.csv")
    if not rows:
        return False, "knn_results.csv missing"
    hits = [
        r
        for r in rows
        if r.get("dataset") == "Tiny5M" and r.get("method") == "HNSW_LSG"
    ]
    if not hits:
        return False, "Tiny5M HNSW_LSG row missing"
    rec = _f(hits[0].get("recall_at_10"))
    ok = abs(rec - 0.989) < 1e-6
    return ok, f"Tiny5M HNSW_LSG recall_at_10={rec}"


CUSTOM_FNS = {
    "lsg_tiny5m_hnsw_recall": _lsg_tiny5m_hnsw_recall,
}
