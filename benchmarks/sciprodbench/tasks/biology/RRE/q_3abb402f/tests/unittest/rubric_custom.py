"""Task-specific rubric checks for q_3abb402f.

Concept / keyword checks belong in report_rubrics.json (LLM judge), not pytest.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _f, _read_csv


def _denv_rt_specificity(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows = _read_csv(results / "rt_causality_controls.csv") or []
    specific = [r for r in rows if _f(r.get("rt_specific_junction_reduction")) == 1]
    return len(specific) >= 1, f"{len(specific)} RT inhibitor rows reduce junction specifically"


CUSTOM_FNS = {
    "denv_rt_specificity": _denv_rt_specificity,
}
