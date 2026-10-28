"""Opt-in shared SDK lifetime with bounded task-owned cleanup registrations.

The backend owns ``LLMTransport`` and calls ``aclose`` after its runs finish.
Provider adapters borrow it via their constructor; their close methods never
close this owner. Use a separate adapter per AgentRun. SDK/provider/credentials
must match the injected adapter configuration; this is an explicit dependency,
not an implicit global connection pool. Objects belong to one event loop.
"""

from __future__ import annotations

import asyncio
import inspect
import math
import weakref
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from eulerflow.runtime.context import TaskRuntimeContext
from eulerflow.runtime.contracts import CleanupFailure, CleanupReport


class LLMTransportBusy(RuntimeError):
    """The bounded request admission or single AgentRun is already full."""


class LLMTransportCleanupError(CleanupFailure):
    """Response cleanup failed; retrying the paid request is unsafe."""


@dataclass
class _ResponseRecord:
    reference: Any
    weak: bool
    pending: asyncio.Task | None
    deadline: float
    binding: int | None
    failed: bool = False


class _OwnerCleanupCompletion:
    def __init__(self, owner: LLMTransport) -> None:
        self._owner = owner

    async def wait(self) -> CleanupReport:
        while self._owner._retained_cleanup:
            await asyncio.wait(set(self._owner._retained_cleanup))
        return self._owner.owner_cleanup_snapshot()


class ResponseCleanupScope:
    """One adapter's response lifetime; waiters never own the cleanup tasks."""

    def __init__(
        self, owner: LLMTransport, context: TaskRuntimeContext, agent_run_id: str
    ) -> None:
        self._owner = owner
        self.context = context
        self.agent_run_id = agent_run_id
        self._pending: dict[asyncio.Task, str] = {}
        self._errors: set[str] = set()
        self._unknown: set[str] = set()
        self._binding = owner._scope_serial
        self._sealed = False
        self._stopped = asyncio.Event()

    def _refresh(self) -> None:
        if self._sealed and not self._pending:
            self._stopped.set()
            if self._owner._scopes.get(self.key) is self:
                self._owner._scopes.pop(self.key)

    @property
    def key(self) -> tuple[str, str]:
        return self.context.identity.scope_key, self.agent_run_id

    def seal(self) -> None:
        self._sealed = True
        self._refresh()

    def snapshot(self) -> CleanupReport:
        return CleanupReport(
            errors=tuple(sorted(self._errors)),
            residuals=tuple(self._pending.values()) + tuple(sorted(self._unknown)),
            completion=self if self._pending else None,
        )

    async def wait(self) -> CleanupReport:
        if not self._sealed:
            raise RuntimeError("cleanup scope must be sealed before waiting")
        await self._stopped.wait()
        return self.snapshot()


class LLMTransport:
    """Own a reusable async SDK, bound active calls, and drain before close.

    Closing rejects new/queued calls without cancelling active calls. Cancelling
    an aclose waiter does not cancel the retained cleanup task. Retry policy and
    stream consumption stay inside the provider's request lease.
    """

    def __init__(
        self,
        client: Any,
        *,
        max_concurrency: int = 100,
        max_pending: int = 100,
        cleanup_timeout: float = 5.0,
        max_cleanup_scopes: int = 1024,
        max_response_records: int = 4096,
    ) -> None:
        if (
            isinstance(max_concurrency, bool)
            or not isinstance(max_concurrency, int)
            or max_concurrency < 1
        ):
            raise ValueError("max_concurrency must be a positive integer")
        if (
            isinstance(max_pending, bool)
            or not isinstance(max_pending, int)
            or max_pending < 0
        ):
            raise ValueError("max_pending must be a non-negative integer")
        if (
            isinstance(cleanup_timeout, bool)
            or not isinstance(cleanup_timeout, (int, float))
            or not math.isfinite(cleanup_timeout)
            or cleanup_timeout <= 0
        ):
            raise ValueError("cleanup_timeout must be positive and finite")
        self.client = client
        for name, value in (
            ("max_cleanup_scopes", max_cleanup_scopes),
            ("max_response_records", max_response_records),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        self._max_cleanup_scopes = max_cleanup_scopes
        self._max_response_records = max_response_records
        self._scopes: dict[tuple[str, str], ResponseCleanupScope] = {}
        self._responses: dict[int, _ResponseRecord] = {}
        self._scope_serial = 0
        self._unknown_cleanup: set[str] = set()
        self._response_serial = 0
        self._cleanup_timeout = float(cleanup_timeout)
        self._cleanup_error: LLMTransportCleanupError | None = None
        self._retained_cleanup: set[asyncio.Task[None]] = set()
        self._capacity = max_concurrency + max_pending
        self._admitted = 0
        self._slots = asyncio.Semaphore(max_concurrency)
        self._active = 0
        self._idle = asyncio.Event()
        self._idle.set()
        self._closing = False
        self._close_task: asyncio.Task[None] | None = None

    @asynccontextmanager
    async def request(self, context: TaskRuntimeContext):
        if self._closing:
            raise RuntimeError("LLM transport is closed")
        if (
            context.deadline is not None
            and context.deadline <= asyncio.get_running_loop().time()
        ):
            raise TimeoutError("LLM request deadline expired")
        if self._admitted >= self._capacity:
            raise LLMTransportBusy("LLM transport request capacity is full")
        if context.cancellation_scope is not None:
            context.cancellation_scope.raise_if_cancelled()
        self._admitted += 1
        try:
            async with asyncio.timeout_at(context.deadline):
                async with self._slots:
                    if self._closing:
                        raise RuntimeError("LLM transport is closed")
                    if context.cancellation_scope is not None:
                        context.cancellation_scope.raise_if_cancelled()
                    self._active += 1
                    self._idle.clear()
                    try:
                        yield self.client
                    finally:
                        self._active -= 1
                        if self._active == 0:
                            self._idle.set()
        finally:
            self._admitted -= 1

    def register_cleanup_scope(
        self, context: TaskRuntimeContext, agent_run_id: str
    ) -> ResponseCleanupScope:
        """Register before sending requests; retain the scope for final queries.

        Sealed scopes retire once actual activity stops. Looking up a retired
        or unknown key is deliberately inconclusive; its retained scope object
        is the authoritative final snapshot, including historical errors.
        """
        if not isinstance(context, TaskRuntimeContext):
            raise TypeError("context must be a TaskRuntimeContext")
        if not isinstance(agent_run_id, str) or not agent_run_id.strip():
            raise ValueError("agent_run_id must be non-empty")
        if self._closing:
            raise RuntimeError("LLM transport is closed")
        key = context.identity.scope_key, agent_run_id
        if key in self._scopes:
            raise ValueError("cleanup scope already registered")
        if len(self._scopes) >= self._max_cleanup_scopes:
            raise LLMTransportBusy("cleanup scope capacity is full")
        self._scope_serial += 1
        scope = ResponseCleanupScope(self, context, agent_run_id)
        self._scopes[key] = scope
        return scope

    @property
    def registered_cleanup_scope_count(self) -> int:
        return len(self._scopes)

    def cleanup_snapshot(
        self, context: TaskRuntimeContext, agent_run_id: str
    ) -> CleanupReport:
        scope = self._scopes.get((context.identity.scope_key, agent_run_id))
        if scope is None or scope.context is not context:
            return CleanupReport(residuals=("LLMResponseScopeUnknown",))
        return scope.snapshot()

    async def close_response(
        self,
        response: Any,
        *,
        context: TaskRuntimeContext | None = None,
        agent_run_id: str | None = None,
    ) -> None:
        """Wait for request-owned response cleanup up to a hard wait deadline.

        On timeout the transport stops admitting work; other active requests
        finish normally. Non-cooperative cleanup is retained, not awaited past
        the deadline. Python cannot forcibly terminate a coroutine or thread:
        actual resource release still requires a cooperative SDK implementation.
        Cleanup failures bypass provider retry and are reported again to owner.
        """
        scope = None
        if context is not None or agent_run_id is not None:
            scope = (
                self._scopes.get((context.identity.scope_key, agent_run_id))
                if isinstance(context, TaskRuntimeContext)
                else None
            )
            if scope is None or scope.context is not context or scope._sealed:
                error = LLMTransportCleanupError(
                    "response cleanup scope is unknown or sealed"
                )
                self._fail_cleanup(error)
                self._unknown_cleanup.add("LLMResponseScopeUnknown")
                raise error
        record = self._responses.get(id(response))
        if record is not None:
            if (record.reference() if record.weak else record.reference) is response:
                if record.binding != (scope._binding if scope else None):
                    error = LLMTransportCleanupError("response cleanup scope mismatch")
                    self._fail_cleanup(error)
                    raise error
                if record.pending is None:
                    if record.failed:
                        raise LLMTransportCleanupError("LLM response close failed")
                    return
                return await self._wait_cleanup(
                    record.pending, record.deadline, "LLM response", scope
                )
        close = getattr(response, "aclose", None) or getattr(response, "close", None)
        if close is None:
            return
        if len(self._responses) >= self._max_response_records:
            error = LLMTransportCleanupError(
                "response cleanup identity capacity is full"
            )
            self._fail_cleanup(error)
            self._unknown_cleanup.add("LLMResponseCleanupUntracked")
            if scope is not None:
                scope._unknown.add("LLMResponseCleanupUntracked")
            raise error
        pending = self._start_cleanup(close, scope)
        deadline = asyncio.get_running_loop().time() + self._cleanup_timeout
        identity = id(response)
        try:
            reference = weakref.ref(
                response, lambda _: self._responses.pop(identity, None)
            )
            weak = True
        except TypeError:
            reference, weak = response, False
        record = _ResponseRecord(
            reference, weak, pending, deadline, scope._binding if scope else None
        )
        self._responses[identity] = record

        def release_task(task):
            record.failed = task.cancelled() or task.exception() is not None
            record.pending = None

        pending.add_done_callback(release_task)
        await self._wait_cleanup(pending, deadline, "LLM response", scope)

    @property
    def pending_cleanup_count(self) -> int:
        """Quarantined or active cleanup still awaiting SDK cooperation."""
        return len(self._retained_cleanup) + len(self._unknown_cleanup)

    def owner_cleanup_snapshot(self) -> CleanupReport:
        """Owner-only unknown residuals must never be attributed to healthy peers."""
        return CleanupReport(
            errors=("LLMTransportCleanupError",) if self._cleanup_error else (),
            residuals=tuple(sorted(self._unknown_cleanup))
            + tuple(f"LLMOwnerCleanup:{id(task)}" for task in self._retained_cleanup),
            completion=_OwnerCleanupCompletion(self)
            if self._retained_cleanup
            else None,
        )

    def _cleanup_done(self, pending: asyncio.Task[None]) -> None:
        self._retained_cleanup.discard(pending)
        if not pending.cancelled():
            pending.exception()

    def _fail_cleanup(self, error: LLMTransportCleanupError) -> None:
        self._closing = True
        if self._cleanup_error is None:
            self._cleanup_error = LLMTransportCleanupError(str(error))

    def _start_cleanup(
        self, close: Any, scope: ResponseCleanupScope | None = None
    ) -> asyncio.Task[None]:
        async def cleanup() -> None:
            if inspect.iscoroutinefunction(close):
                await close()
            else:
                result = await asyncio.to_thread(close)
                if inspect.isawaitable(result):
                    await result

        pending = asyncio.create_task(cleanup(), name="llm-resource-close")
        self._retained_cleanup.add(pending)
        pending.add_done_callback(self._cleanup_done)
        if scope is not None:
            self._response_serial += 1
            scope._pending[pending] = (
                f"LLMResponse:{scope.agent_run_id}:{self._response_serial}"
            )

            def finished(task):
                scope._pending.pop(task, None)
                if task.cancelled() or task.exception() is not None:
                    scope._errors.add("LLMResponseCloseFailed")
                    self._fail_cleanup(
                        LLMTransportCleanupError("LLM response close failed")
                    )
                scope._refresh()

            pending.add_done_callback(finished)
        return pending

    async def _bounded_cleanup(self, close: Any, *, label: str) -> None:
        pending = self._start_cleanup(close)
        deadline = asyncio.get_running_loop().time() + self._cleanup_timeout
        await self._wait_cleanup(pending, deadline, label)

    async def _wait_cleanup(
        self,
        pending: asyncio.Task[None],
        deadline: float,
        label: str,
        scope: ResponseCleanupScope | None = None,
    ) -> None:
        cancelled = False
        while not pending.done():
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                error = LLMTransportCleanupError(f"{label} cleanup deadline exceeded")
                self._fail_cleanup(error)
                if scope is not None:
                    scope._errors.add("LLMResponseCleanupDeadlineExceeded")
                raise error
            try:
                await asyncio.wait({pending}, timeout=remaining)
            except asyncio.CancelledError:
                cancelled = True
        try:
            pending.result()
        except (Exception, asyncio.CancelledError) as exc:
            error = LLMTransportCleanupError(f"{label} close failed")
            self._fail_cleanup(error)
            raise error from exc
        if cancelled:
            raise asyncio.CancelledError

    async def _close(self) -> None:
        await self._idle.wait()
        close = getattr(self.client, "aclose", None) or getattr(
            self.client, "close", None
        )
        if close is not None:
            await self._bounded_cleanup(close, label="LLM SDK")

        if self._cleanup_error is not None:
            raise self._cleanup_error

    async def aclose(self) -> None:
        if self._close_task is None:
            self._closing = True
            self._close_task = asyncio.create_task(
                self._close(), name="llm-transport-close"
            )
        try:
            await asyncio.shield(self._close_task)
        except LLMTransportCleanupError as exc:
            raise LLMTransportCleanupError(
                str(exc), cleanup_report=self.owner_cleanup_snapshot()
            ) from exc


class TaskLLMUsage:
    """AgentRun-local counters, emitting to the canonical task BillingScope.

    Only provider-reported successful-call usage is recorded, matching the
    legacy counters. Missing usage is zero, never a previous response's usage.
    No implicit estimates are invented for interrupted requests without usage.
    """

    def __init__(self, context: TaskRuntimeContext, agent_run_id: str) -> None:
        if not isinstance(context, TaskRuntimeContext):
            raise TypeError("context must be a TaskRuntimeContext")
        if not isinstance(agent_run_id, str) or not agent_run_id.strip():
            raise ValueError("agent_run_id must be non-empty")
        self.context = context
        self.agent_run_id = agent_run_id
        self.total_tokens = dict(prompt_tokens=0, completion_tokens=0, cached_tokens=0)

    def record(
        self, tokens: dict, *, model_name: str, prices: tuple[float, float, float]
    ) -> None:
        counts = {key: int(tokens.get(key, 0) or 0) for key in self.total_tokens}
        for key, value in counts.items():
            self.total_tokens[key] += value
        identity = self.context.identity
        input_price, cached_price, output_price = prices
        cost = (
            max(0, counts["prompt_tokens"] - counts["cached_tokens"]) * input_price
            + counts["cached_tokens"] * cached_price
            + counts["completion_tokens"] * output_price
        ) / 1_000_000
        if self.context.billing_scope is not None:
            self.context.billing_scope.record_usage(
                {
                    "source": "llm",
                    "scope_key": identity.scope_key,
                    "task_id": identity.task_id,
                    "run_id": identity.run_id,
                    "attempt_id": identity.attempt_id,
                    "retry_id": identity.retry_id,
                    "agent_run_id": self.agent_run_id,
                    "model_name": model_name,
                    **counts,
                    "cost_usd": cost,
                }
            )
