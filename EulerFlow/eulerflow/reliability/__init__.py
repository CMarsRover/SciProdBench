"""Opt-in reliability primitives for fail-closed harness execution."""

from eulerflow.reliability.circuit import (
    install_shared_circuit,
    is_shared_circuit_open,
)
from eulerflow.reliability.errors import (
    ErrorClassification,
    ErrorKind,
    StepExecutionError,
    StepValidationError,
    classify_exception,
)
from eulerflow.reliability.executor import RetryPolicy, StepExecutor
from eulerflow.reliability.llm_boundary import install_reliable_llm_boundary
from eulerflow.reliability.scheduler import iter_bounded_futures
from eulerflow.reliability.settings import (
    is_reliability_enabled,
    reliability_max_in_flight,
)

__all__ = [
    "ErrorClassification",
    "ErrorKind",
    "RetryPolicy",
    "StepExecutionError",
    "StepExecutor",
    "StepValidationError",
    "classify_exception",
    "install_reliable_llm_boundary",
    "install_shared_circuit",
    "is_reliability_enabled",
    "is_shared_circuit_open",
    "iter_bounded_futures",
    "reliability_max_in_flight",
]
