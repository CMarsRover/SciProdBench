"""Opt-in reliability primitives for fail-closed harness execution."""

from miroflow.reliability.errors import (
    ErrorClassification,
    ErrorKind,
    StepExecutionError,
    StepValidationError,
    classify_exception,
)
from miroflow.reliability.executor import RetryPolicy, StepExecutor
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
    "is_reliability_enabled",
    "iter_bounded_futures",
    "reliability_max_in_flight",
]
