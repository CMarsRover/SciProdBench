"""Opt-in execution boundary. No account, conversation database or persistent queue."""

from __future__ import annotations

import asyncio
import json
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Protocol

from .context import ArtifactLayout, FrozenMapping, TaskIdentity
from .events import EventBuffer


class BackendBusy(RuntimeError):
    """Admission is full. The backend never creates retry tasks."""


class BackendClosed(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    identity: TaskIdentity
    artifact_root: Path | str
    payload: Mapping[str, object] = field(default_factory=dict)
    history_refs: tuple[str, ...] = ()
    timeout: float | None = None

    def __post_init__(self):
        layout = ArtifactLayout.create(self.artifact_root, self.identity)
        if not isinstance(self.payload, Mapping):
            raise TypeError("payload must be a JSON mapping")

        if isinstance(self.history_refs, (str, bytes)):
            raise TypeError("history_refs must be a sequence of references")
        refs = tuple(self.history_refs)
        if len(refs) > 32 or any(not isinstance(ref, str) for ref in refs):
            raise ValueError("history_refs requires at most 32 strings")
        encoded = json.dumps(
            {"payload": dict(self.payload), "history_refs": refs},
            ensure_ascii=False,
            allow_nan=False,
        )
        if len(encoded.encode("utf-8")) > 65536:
            raise ValueError("request context exceeds 64 KiB")
        if self.timeout is not None and (
            isinstance(self.timeout, bool)
            or not isinstance(self.timeout, (int, float))
            or not math.isfinite(self.timeout)
            or self.timeout <= 0
        ):
            raise ValueError("timeout must be finite and positive")
        object.__setattr__(self, "artifact_root", layout.root)
        object.__setattr__(
            self, "payload", FrozenMapping.from_mapping(json.loads(encoded)["payload"])
        )
        object.__setattr__(self, "history_refs", refs)


class BusinessOutcome(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ExecutionExit(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class ExecutionStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class BusinessResult:
    outcome: BusinessOutcome
    value: object = None

    def __post_init__(self):
        if not isinstance(self.outcome, BusinessOutcome):
            raise TypeError("outcome must be BusinessOutcome")
        encoded = json.dumps(self.value, allow_nan=False, ensure_ascii=False)
        if len(encoded.encode("utf-8")) > 1048576:
            raise ValueError(
                "business result exceeds 1 MiB; return an artifact reference"
            )
        object.__setattr__(
            self,
            "value",
            FrozenMapping.from_mapping({"value": json.loads(encoded)})["value"],
        )


class CleanupCompletion(Protocol):
    """Cancellation-safe stop proof, not merely a notification or timeout.

    Implementations shield owned cleanup from waiter cancellation. A returned
    report contains historical errors and currently active residuals; remaining
    residuals need another completion signal or must stay quarantined.
    """

    async def wait(self) -> CleanupReport: ...


@dataclass(frozen=True, slots=True)
class CleanupReport:
    errors: tuple[str, ...] = ()
    residuals: tuple[str, ...] = ()
    completion: CleanupCompletion | None = field(
        default=None, compare=False, repr=False
    )

    @property
    def complete(self) -> bool:
        return not self.errors and not self.residuals


class CleanupFailure(RuntimeError):
    """A failed closer can still own active resources and their stop signal."""

    def __init__(self, message: str, *, cleanup_report: CleanupReport | None = None):
        super().__init__(message)
        self.cleanup_report = cleanup_report


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    identity: TaskIdentity
    business: BusinessResult | None
    exit: ExecutionExit
    cleanup: CleanupReport
    error: str | None = None


class ExecutionHandle:
    def __init__(
        self,
        request: ExecutionRequest,
        *,
        event_records: int = 64,
        event_bytes: int = 65536,
    ):
        self.request = request
        self.execution_id = request.identity.scope_key
        self.status = ExecutionStatus.QUEUED
        self.cleanup_report: CleanupReport | None = None
        self._future: asyncio.Future[ExecutionResult] = (
            asyncio.get_running_loop().create_future()
        )
        self._events = EventBuffer(
            self.execution_id, max_records=event_records, max_bytes=event_bytes
        )
        self._cancel: Callable[[], bool] = lambda: False

    def cancel(self) -> bool:
        return self._cancel() if not self._future.done() else False

    async def result(self) -> ExecutionResult:
        return await asyncio.shield(self._future)

    def events(self) -> EventBuffer:
        return self._events

    def _publish(self, kind, payload=None, *, trace_seq=None):
        self._events.publish(kind, payload, trace_seq=trace_seq)

    def _set_status(self, status: ExecutionStatus):
        self.status = status
        self._publish("status", {"status": status.value})

    def _finish(self, result: ExecutionResult):
        if not self._future.done():
            self._set_status(ExecutionStatus.FINISHED)
            self.cleanup_report = result.cleanup
            self._future.set_result(result)
            self._events.close()


class ExecutionBackend(Protocol):
    async def submit(self, request: ExecutionRequest) -> ExecutionHandle: ...

    async def aclose(self) -> CleanupReport: ...
