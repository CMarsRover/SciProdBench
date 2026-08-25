"""Process-local handle for a parent-owned shared batch circuit event."""

from __future__ import annotations

from typing import Any

_shared_circuit_event: Any | None = None


def install_shared_circuit(event: Any | None) -> None:
    """Install the event inherited by a batch worker, or clear it in tests."""

    global _shared_circuit_event
    _shared_circuit_event = event


def is_shared_circuit_open() -> bool:
    """Return true when the parent stopped new work on a permanent failure."""

    if _shared_circuit_event is None:
        return False
    try:
        return bool(_shared_circuit_event.is_set())
    except Exception:
        # Losing the coordinator is unsafe: fail closed at the next boundary.
        return True
