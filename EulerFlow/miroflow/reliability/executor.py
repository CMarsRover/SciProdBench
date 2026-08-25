"""Uniform fail-closed execution with bounded, classified retries."""

from __future__ import annotations

import asyncio
import inspect
import random
from dataclasses import dataclass
from typing import Awaitable, Callable, Generic, TypeVar

from miroflow.reliability.circuit import is_shared_circuit_open
from miroflow.reliability.errors import (
    ErrorClassification,
    ErrorKind,
    StepExecutionError,
    StepValidationError,
    classify_exception,
)

T = TypeVar("T")
MaybeAwaitable = T | Awaitable[T]


@dataclass(frozen=True)
class RetryPolicy:
    """Attempt and backoff limits for one kind of execution step."""

    max_attempts: int = 3
    attempt_timeout_s: float | None = None
    base_delay_s: float = 0.5
    max_delay_s: float = 10.0

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        if self.attempt_timeout_s is not None and self.attempt_timeout_s <= 0:
            raise ValueError("attempt_timeout_s must be positive when set")
        if self.base_delay_s < 0 or self.max_delay_s < 0:
            raise ValueError("retry delays must be non-negative")
        if self.max_delay_s < self.base_delay_s:
            raise ValueError("max_delay_s must be >= base_delay_s")


class StepExecutor(Generic[T]):
    """Execute one required step and propagate a canonical terminal failure."""

    def __init__(
        self,
        *,
        policy: RetryPolicy,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        random_value: Callable[[], float] = random.random,
    ) -> None:
        self._policy = policy
        self._sleep = sleep
        self._random_value = random_value

    async def execute(
        self,
        step_name: str,
        operation: Callable[[], MaybeAwaitable[T]],
        *,
        resource: str | None = None,
        validator: Callable[[T], MaybeAwaitable[bool]] | None = None,
    ) -> T:
        """Run a step; retry only classified transient failures."""

        for attempt in range(1, self._policy.max_attempts + 1):
            if is_shared_circuit_open():
                raise StepExecutionError(
                    step_name=step_name,
                    resource=resource,
                    attempts=attempt - 1,
                    classification=ErrorClassification(
                        kind=ErrorKind.CANCELLED,
                        retryable=False,
                    ),
                )
            try:
                result = await self._run_operation(operation)
                if validator is not None:
                    valid = validator(result)
                    if inspect.isawaitable(valid):
                        valid = await valid
                    if not valid:
                        raise StepValidationError(
                            f"output contract failed for step {step_name!r}"
                        )
                return result
            except asyncio.CancelledError:
                raise
            except StepExecutionError:
                # Preserve the original boundary, attempts, and circuit policy.
                raise
            except Exception as exc:
                classification = classify_exception(exc)
                if not classification.retryable or attempt >= self._policy.max_attempts:
                    raise StepExecutionError(
                        step_name=step_name,
                        resource=resource,
                        attempts=attempt,
                        classification=classification,
                    ) from exc

                delay = self._retry_delay(attempt, classification.retry_after_s)
                if delay > 0:
                    await self._sleep(delay)

        raise AssertionError("unreachable")

    async def _run_operation(self, operation: Callable[[], MaybeAwaitable[T]]) -> T:
        value = operation()
        if not inspect.isawaitable(value):
            return value
        if self._policy.attempt_timeout_s is None:
            return await value
        return await asyncio.wait_for(value, timeout=self._policy.attempt_timeout_s)

    def _retry_delay(self, failed_attempt: int, retry_after_s: float | None) -> float:
        if retry_after_s is not None:
            return min(retry_after_s, self._policy.max_delay_s)
        cap = min(
            self._policy.max_delay_s,
            self._policy.base_delay_s * (2 ** (failed_attempt - 1)),
        )
        return cap * min(max(self._random_value(), 0.0), 1.0)
