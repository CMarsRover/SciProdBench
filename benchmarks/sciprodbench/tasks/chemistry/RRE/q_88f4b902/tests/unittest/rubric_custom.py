"""Metabolite ablation task-specific rubric checks."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

from rubric_checker import _f, _read_csv


# Pelletier 2025 baselines reconstructed from the supplied Tables 2 and 4–10
# data. Recall uses the lower bound of a 95% Wilson interval over 28 reference
# metabolites. Burden uses the upper bound of a 95% t interval over 7 compounds.
PAPER_RECALL_LOWER_95 = {
    "BioTransformer": 0.5294,  # observed 20/28 = 0.7143
    "SyGMa": 0.7735,  # observed 26/28 = 0.9286
}
PAPER_BURDEN_UPPER_95 = {
    "BioTransformer": 8.655,  # observed mean 5.597 candidates/true hit
    "SyGMa": 26.520,  # observed mean 17.837 candidates/true hit
}


def _met_recall_noninferior_to_paper(
    spec: Dict, results: Path
) -> Tuple[bool, str]:
    """Accept recall better than or statistically compatible with the paper."""
    import math

    rows = _read_csv(results / "tool_aggregate_metrics.csv") or []
    observed = {
        tool: next(
            (_f(r.get("aggregate_recall")) for r in rows if r.get("tool") == tool),
            float("nan"),
        )
        for tool in PAPER_RECALL_LOWER_95
    }
    failures = [
        f"{tool}={value:.4f} < {PAPER_RECALL_LOWER_95[tool]:.4f}"
        for tool, value in observed.items()
        if not math.isfinite(value) or value < PAPER_RECALL_LOWER_95[tool]
    ]
    detail = ", ".join(
        f"{tool}={value:.4f} (min {PAPER_RECALL_LOWER_95[tool]:.4f})"
        for tool, value in observed.items()
    )
    return not failures, detail if not failures else "; ".join(failures)


def _met_burden_noninferior_to_paper(
    spec: Dict, results: Path
) -> Tuple[bool, str]:
    """Accept burden lower than or statistically compatible with the paper."""
    import math

    rows = _read_csv(results / "burden_recall_frontier.csv") or []
    observed = {}
    for tool in PAPER_BURDEN_UPPER_95:
        values = [
            _f(r.get("burden_per_hit")) for r in rows if r.get("tool") == tool
        ]
        observed[tool] = (
            sum(values) / len(values)
            if values and all(math.isfinite(value) for value in values)
            else float("inf")
        )
    failures = [
        f"{tool}={value:.3f} > {PAPER_BURDEN_UPPER_95[tool]:.3f}"
        for tool, value in observed.items()
        if not math.isfinite(value) or value > PAPER_BURDEN_UPPER_95[tool]
    ]
    detail = ", ".join(
        f"{tool}={value:.3f} (max {PAPER_BURDEN_UPPER_95[tool]:.3f})"
        for tool, value in observed.items()
    )
    return not failures, detail if not failures else "; ".join(failures)


CUSTOM_FNS = {
    "met_recall_noninferior_to_paper": _met_recall_noninferior_to_paper,
    "met_burden_noninferior_to_paper": _met_burden_noninferior_to_paper,
}
