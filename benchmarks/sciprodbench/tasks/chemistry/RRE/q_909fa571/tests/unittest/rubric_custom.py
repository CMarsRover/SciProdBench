"""rubric_custom.py — Hard carbon Raman/DFT task-specific rubric checks."""
from __future__ import annotations
from pathlib import Path
from typing import Dict, Tuple
from rubric_checker import _f, _read_csv


def _raman_dft_competing_sites(spec: Dict, results: Path) -> Tuple[bool, str]:
    """NUM-5: At least 2 DFT site types within 0.5 eV of the most stable site."""
    rows = _read_csv(results / "dft_site_ranking.csv")
    if not rows:
        return False, "dft_site_ranking.csv missing"
    import math
    adsorption_vals = [_f(r.get("adsorption_eV")) for r in rows
                       if math.isfinite(_f(r.get("adsorption_eV")))]
    if not adsorption_vals:
        return False, "no finite adsorption_eV values"
    most_stable = min(adsorption_vals)  # most negative = most stable
    within_window = [v for v in adsorption_vals if v - most_stable <= 0.5]
    ok = len(within_window) >= 2
    return ok, (f"most stable site={most_stable:.3f} eV; "
                f"{len(within_window)} site(s) within 0.5 eV: {sorted(within_window)}")


CUSTOM_FNS = {
    "raman_dft_competing_sites":          _raman_dft_competing_sites,
}
