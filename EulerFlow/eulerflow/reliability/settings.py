"""Environment-backed opt-in settings shared by reliability boundaries."""

from __future__ import annotations

import os

_FALSE_VALUES = {"", "0", "false", "no", "off"}


def is_reliability_enabled() -> bool:
    """Return whether the opt-in reliability control plane is enabled."""

    value = os.environ.get("HARNESS_RELIABILITY_ENABLED", "0")
    return value.strip().lower() not in _FALSE_VALUES


def reliability_max_in_flight(requested_concurrency: int) -> int:
    """Resolve the conservative batch admission window for reliability mode."""

    if requested_concurrency < 1:
        raise ValueError("requested_concurrency must be at least 1")
    raw = os.environ.get("HARNESS_RELIABILITY_MAX_IN_FLIGHT", "8")
    try:
        configured = int(raw)
    except ValueError as exc:
        raise ValueError(
            "HARNESS_RELIABILITY_MAX_IN_FLIGHT must be an integer"
        ) from exc
    if configured < 1:
        raise ValueError("HARNESS_RELIABILITY_MAX_IN_FLIGHT must be at least 1")
    return min(requested_concurrency, configured)
