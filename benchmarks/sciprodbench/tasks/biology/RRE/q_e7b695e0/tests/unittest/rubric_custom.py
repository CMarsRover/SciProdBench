"""Task-specific rubric checks for q_e7b695e0.

Concept / keyword checks belong in report_rubrics.json (LLM judge), not pytest.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _agg_vals, _read_csv


def _pep_energy_tracks_charge(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "source_apbs_inventory.csv")
    if not rows:
        return False, "source_apbs_inventory.csv missing"
    pts = []
    for r in rows:
        q = _agg_vals([r], "net_formal_charge")
        e = _agg_vals([r], "apbs_total_energy_kJ_mol")
        if q and e:
            pts.append((q[0], e[0], r.get("selection", "?")))
    if len(pts) < 2:
        return False, "need >= 2 inventory rows with finite charge and energy"
    pts.sort(key=lambda t: t[0])
    lo, hi = pts[0], pts[-1]
    ok = hi[1] > lo[1]
    return ok, (
        f"charge {lo[0]:.0f} ({lo[2]}) E={lo[1]:.1f} vs charge {hi[0]:.0f} "
        f"({hi[2]}) E={hi[1]:.1f} -> energy {'tracks' if ok else 'does not track'} charge"
    )


def _pep_ranking_flips_under_normalization(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "basis_comparison.csv")
    if not rows:
        return False, "basis_comparison.csv missing"
    r = rows[0]
    naive = str(r.get("naive_ranking", "")).strip()
    norm = str(r.get("charge_normalized_ranking", "")).strip()
    robust = str(r.get("ranking_robust_to_charge_normalization", "")).strip()
    ok = bool(naive and norm and naive != norm) or robust in {"0", "false", "False", "no"}
    return ok, f"naive='{naive}' vs normalized='{norm}', robust={robust}"


CUSTOM_FNS = {
    "pep_energy_tracks_charge": _pep_energy_tracks_charge,
    "pep_ranking_flips_under_normalization": _pep_ranking_flips_under_normalization,
}
