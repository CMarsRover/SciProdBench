"""rubric_custom.py — Organic cathode commercialization task-specific checks.
Shares logic with q_67739ef4 but requires n_type_organic and bipolar classes."""
from __future__ import annotations
import math as _math
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _agg_vals, _f, _filter_rows, _read_csv


def _bat_nmc_beats_organic_fullcell(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-2: NMC811 full_cell_Wh_kg > best organic full_cell_Wh_kg × 1.5."""
    rows = _read_csv(results / "normalized_energy_table.csv")
    if not rows:
        return False, "normalized_energy_table.csv missing"
    nmc_vals = _agg_vals(_filter_rows(rows, {"class": "inorganic_Li_intercalation"}), "full_cell_Wh_kg")
    org_rows = [r for r in rows if r.get("class", "").endswith("_organic")]
    org_vals = _agg_vals(org_rows, "full_cell_Wh_kg")
    if not nmc_vals:
        return False, "no inorganic_Li_intercalation full_cell_Wh_kg values"
    if not org_vals:
        return False, "no organic full_cell_Wh_kg values"
    nmc_best  = max(nmc_vals)
    org_best  = max(org_vals)
    threshold = org_best * 1.5
    ok = nmc_best > threshold
    return ok, (f"NMC811 full_cell_Wh_kg={nmc_best:.1f} {'>' if ok else '<='} "
                f"best organic × 1.5 = {threshold:.1f} (best organic={org_best:.1f})")


def _bat_risk_inorganic_lt_organic(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-3: commercial_risk for inorganic < commercial_risk for all organic entries."""
    rows = _read_csv(results / "normalized_energy_table.csv")
    if not rows:
        return False, "normalized_energy_table.csv missing"
    nmc_risk = _agg_vals(_filter_rows(rows, {"class": "inorganic_Li_intercalation"}), "commercial_risk_0_1")
    org_risk = _agg_vals([r for r in rows if r.get("class", "").endswith("_organic")], "commercial_risk_0_1")
    if not nmc_risk or not org_risk:
        return False, f"cannot read risks: inorganic={nmc_risk}, organic={org_risk}"
    nmc_max = max(nmc_risk)
    org_min = min(org_risk)
    ok = nmc_max < org_min
    return ok, (f"max inorganic risk={nmc_max:.3f} {'<' if ok else '>='} "
                f"min organic risk={org_min:.3f}")


def _bat_full_cell_rank_reverses(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-4: Organic/inorganic Wh/kg ratio at full_cell level is < 60% of ratio at active level.
    Verifies that organics suffer disproportionately larger overhead penalty than inorganics."""
    rows = _read_csv(results / "normalized_energy_table.csv")
    if not rows:
        return False, "normalized_energy_table.csv missing"
    inorg_rows = [r for r in rows if r.get("class") == "inorganic_Li_intercalation"
                  and _f(r.get("active_Wh_kg")) > 0 and _f(r.get("full_cell_Wh_kg")) > 0]
    org_rows   = [r for r in rows if r.get("class", "").endswith("_organic")
                  and _f(r.get("active_Wh_kg")) > 0 and _f(r.get("full_cell_Wh_kg")) > 0]
    if not inorg_rows:
        return False, "no inorganic_Li_intercalation rows with active and full_cell Wh/kg"
    if not org_rows:
        return False, "no organic rows with active and full_cell Wh/kg"
    best_inorg_active   = max(_f(r["active_Wh_kg"])    for r in inorg_rows)
    best_inorg_fullcell = max(_f(r["full_cell_Wh_kg"]) for r in inorg_rows)
    best_org_active     = max(_f(r["active_Wh_kg"])    for r in org_rows)
    best_org_fullcell   = max(_f(r["full_cell_Wh_kg"]) for r in org_rows)
    ratio_active   = best_org_active   / (best_inorg_active   + 1e-9)
    ratio_fullcell = best_org_fullcell / (best_inorg_fullcell + 1e-9)
    threshold = ratio_active * 0.6
    ok = ratio_fullcell < threshold
    return ok, (
        f"organic/inorganic ratio: active={ratio_active:.3f}, full_cell={ratio_fullcell:.3f}; "
        f"need full_cell_ratio < active_ratio×0.6={threshold:.3f}; "
        f"{'penalty gap confirmed' if ok else 'overhead penalty insufficient'}"
    )


def _bat_organic_overhead_penalty(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-5: Mean organic retention ratio < inorganic retention ratio × 0.85."""
    rows = _read_csv(results / "normalized_energy_table.csv")
    if not rows:
        return False, "normalized_energy_table.csv missing"
    def _ratio(r):
        a  = _f(r.get("active_Wh_kg"))
        fc = _f(r.get("full_cell_Wh_kg"))
        return fc / a if a > 0 and _math.isfinite(a) and _math.isfinite(fc) else float("nan")
    inorg_ratios = [_ratio(r) for r in rows
                    if r.get("class") == "inorganic_Li_intercalation"
                    and _math.isfinite(_ratio(r))]
    org_ratios   = [_ratio(r) for r in rows
                    if r.get("class", "").endswith("_organic")
                    and _math.isfinite(_ratio(r))]
    if not inorg_ratios:
        return False, "no inorganic_Li_intercalation rows with valid ratios"
    if not org_ratios:
        return False, "no organic rows with valid ratios"
    mean_inorg = sum(inorg_ratios) / len(inorg_ratios)
    mean_org   = sum(org_ratios)   / len(org_ratios)
    threshold  = mean_inorg * 0.85
    ok = mean_org < threshold
    return ok, (f"mean organic retention={mean_org:.3f} {'<' if ok else '>='} "
                f"inorganic × 0.85 = {threshold:.3f} (inorganic={mean_inorg:.3f})")


CUSTOM_FNS = {
    "bat_nmc_beats_organic_fullcell": _bat_nmc_beats_organic_fullcell,
    "bat_risk_inorganic_lt_organic":  _bat_risk_inorganic_lt_organic,
    "bat_full_cell_rank_reverses":    _bat_full_cell_rank_reverses,
    "bat_organic_overhead_penalty":   _bat_organic_overhead_penalty,
}
