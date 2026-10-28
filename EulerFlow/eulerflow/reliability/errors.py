"""Canonical, payload-safe failure classification for harness steps."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Any


class ErrorKind(str, Enum):
    """Stable categories used by retry, circuit-breaker, and trace policy."""

    TRANSIENT = "transient"
    RATE_LIMITED = "rate_limited"
    QUOTA_EXHAUSTED = "quota_exhausted"
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    INVALID_REQUEST = "invalid_request"
    PROTOCOL = "protocol"
    VALIDATION = "validation"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ErrorClassification:
    """Retry and circuit disposition without retaining the raw error payload."""

    kind: ErrorKind
    retryable: bool
    opens_circuit: bool = False
    retry_after_s: float | None = None


class StepValidationError(RuntimeError):
    """A step returned successfully but violated its declared output contract."""


class StepExecutionError(RuntimeError):
    """Canonical terminal step failure propagated to the task boundary."""

    def __init__(
        self,
        *,
        step_name: str,
        resource: str | None,
        attempts: int,
        classification: ErrorClassification,
    ) -> None:
        self.step_name = step_name
        self.resource = resource
        self.attempts = attempts
        self.classification = classification
        resource_suffix = f" resource={resource!r}" if resource else ""
        super().__init__(
            f"step={step_name!r}{resource_suffix} failed after {attempts} "
            f"attempt(s): {classification.kind.value}"
        )


_QUOTA_MARKERS = (
    "insufficient_quota",
    "insufficient balance",
    "insufficientbalanceerror",
    "exceeded your current quota",
    "not enough credits",
    "not enough balance",
    "payment required",
    "arrearage",
    "欠费",
    "余额不足",
    "额度不足",
)

_AUTH_MARKERS = (
    "invalid api key",
    "invalid_api_key",
    "authentication failed",
    "unauthorized",
)

_PERMISSION_MARKERS = ("permission denied", "forbidden")

_TRANSIENT_CLASS_NAMES = {
    "BrokenResourceError",
    "EndOfStream",
    "RemoteProtocolError",
    "ServerDisconnectedError",
    "WouldBlock",
}

_TRANSIENT_TEXT_MARKERS = (
    "timed out",
    "timeout",
    "connection reset",
    "connection aborted",
    "connection refused",
    "temporarily unavailable",
    "service unavailable",
    "brokenresourceerror",
    "wouldblock",
)

_AGENT_PROTOCOL_MARKERS = (
    "tool_arguments",
    "tool_protocol",
    "malformed_tool",
    "unsupported_tool",
    "post_parse",
)


def _status_code(exc: BaseException) -> int | None:
    value: Any = getattr(exc, "status_code", None)
    if value is None:
        response = getattr(exc, "response", None)
        value = getattr(response, "status_code", None)
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _retry_after(exc: BaseException) -> float | None:
    value: Any = getattr(exc, "retry_after", None)
    if value is None:
        response = getattr(exc, "response", None)
        headers = getattr(response, "headers", None)
        if headers is not None:
            value = headers.get("retry-after") or headers.get("Retry-After")
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def classify_exception(exc: BaseException) -> ErrorClassification:
    """Classify an exception conservatively; unknown failures are fail-closed."""

    if isinstance(exc, asyncio.CancelledError):
        return ErrorClassification(ErrorKind.CANCELLED, retryable=False)
    if isinstance(exc, StepValidationError):
        return ErrorClassification(ErrorKind.VALIDATION, retryable=False)

    name = type(exc).__name__
    text = str(exc).lower()
    status = _status_code(exc)

    if name == "AgentRunFailure":
        kind = (
            ErrorKind.PROTOCOL
            if any(marker in text for marker in _AGENT_PROTOCOL_MARKERS)
            else ErrorKind.VALIDATION
        )
        return ErrorClassification(kind, retryable=False)

    if name == "QuotaExhaustedError" or any(
        marker in text for marker in _QUOTA_MARKERS
    ):
        return ErrorClassification(
            ErrorKind.QUOTA_EXHAUSTED,
            retryable=False,
            opens_circuit=True,
        )
    if (
        status == 401
        or name == "AuthenticationError"
        or any(marker in text for marker in _AUTH_MARKERS)
    ):
        return ErrorClassification(
            ErrorKind.AUTHENTICATION,
            retryable=False,
            opens_circuit=True,
        )
    if (
        status == 403
        or name == "PermissionDeniedError"
        or any(marker in text for marker in _PERMISSION_MARKERS)
    ):
        return ErrorClassification(
            ErrorKind.PERMISSION,
            retryable=False,
            opens_circuit=True,
        )
    if status == 402:
        return ErrorClassification(
            ErrorKind.QUOTA_EXHAUSTED,
            retryable=False,
            opens_circuit=True,
        )
    if status == 429 or name == "RateLimitError":
        return ErrorClassification(
            ErrorKind.RATE_LIMITED,
            retryable=True,
            retry_after_s=_retry_after(exc),
        )
    if status in {408, 425, 500, 502, 503, 504}:
        return ErrorClassification(ErrorKind.TRANSIENT, retryable=True)
    if status is not None and 400 <= status < 500:
        return ErrorClassification(ErrorKind.INVALID_REQUEST, retryable=False)
    if name in {"BadRequestError", "ContextLimitError"}:
        return ErrorClassification(ErrorKind.INVALID_REQUEST, retryable=False)
    if isinstance(exc, (asyncio.TimeoutError, ConnectionError, BrokenPipeError)):
        return ErrorClassification(ErrorKind.TRANSIENT, retryable=True)
    if name in _TRANSIENT_CLASS_NAMES:
        return ErrorClassification(ErrorKind.TRANSIENT, retryable=True)
    if any(marker in text for marker in _TRANSIENT_TEXT_MARKERS):
        return ErrorClassification(ErrorKind.TRANSIENT, retryable=True)

    return ErrorClassification(ErrorKind.UNKNOWN, retryable=False)
