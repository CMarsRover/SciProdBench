"""Phase-specific QC hook registry.

Validators are keyed by phase name.  The runtime calls
``QC_HOOKS.run(phase, rubrics)`` at specific pipeline stages; results are
written as trace events so every QC finding is reproducible and inspectable.

Phase names
-----------
"EC"  / "SI"  : after dimension worker returns (directionality, coverage)
"RC"           : after RC dimension worker returns (numeric provenance)
"post_gen"     : after all dimension candidates are collected (orthogonality)
"final"        : before final output (schema consistency)
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from ..harnessruntime.contracts import EvalIssue


ValidatorFn = Callable[..., List[EvalIssue]]


class QCHookRegistry:
    """Lightweight phase → [validator] registry."""

    def __init__(self) -> None:
        self._hooks: Dict[str, List[ValidatorFn]] = {}

    def register(self, phase: str, validator: ValidatorFn) -> None:
        self._hooks.setdefault(phase, []).append(validator)

    def run(self, phase: str, rubrics: Any, context: Any = None) -> List[EvalIssue]:
        issues: List[EvalIssue] = []
        for fn in self._hooks.get(phase, []):
            try:
                if context is not None:
                    result = fn(rubrics, context)
                else:
                    result = fn(rubrics)
            except TypeError:
                result = fn(rubrics)
            issues.extend(result)
        return issues

    def phases(self) -> List[str]:
        return list(self._hooks.keys())


# ── default registry ─────────────────────────────────────────────────────────
# Import here (not at module top) to avoid circular imports at package init.

def _build_default_registry() -> QCHookRegistry:
    from ..evaluators.scientific_directionality_validator import validate_scientific_directionality
    from ..evaluators.numeric_provenance_validator import validate_numeric_provenance
    from ..evaluators.redundancy_checker import check_redundancy
    from ..evaluators.schema_validator import validate_schema
    from ..evaluators.rc_rubric_validator import validate_rc_rubric

    reg = QCHookRegistry()

    # EC / SI dimension workers: check directional assertions
    reg.register("EC", validate_scientific_directionality)
    reg.register("SI", validate_scientific_directionality)

    # RC dimension worker: numeric provenance + citation/boundary/node-ID checks
    reg.register("RC", validate_numeric_provenance)
    reg.register("RC", validate_rc_rubric)

    # After all dimension candidates collected: orthogonality / redundancy
    reg.register("post_gen", check_redundancy)

    # Before final output: schema / openness consistency
    reg.register("final", validate_schema)

    return reg


QC_HOOKS: QCHookRegistry = _build_default_registry()
