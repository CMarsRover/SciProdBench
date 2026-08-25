"""Opt-in reliability primitives for fail-closed harness execution."""

from miroflow.reliability.circuit import (
    install_shared_circuit,
    is_shared_circuit_open,
)
from miroflow.reliability.errors import (
    ErrorClassification,
    ErrorKind,
    StepExecutionError,
    StepValidationError,
    classify_exception,
)
from miroflow.reliability.executor import RetryPolicy, StepExecutor
from miroflow.reliability.llm_boundary import install_reliable_llm_boundary
from miroflow.reliability.scheduler import iter_bounded_futures
from miroflow.reliability.settings import (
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
