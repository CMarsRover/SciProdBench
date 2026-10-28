"""Bounded, nonblocking execution notifications, distinct from durable traces."""

from __future__ import annotations

import asyncio
import json
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass

from .context import FrozenMapping


class EventStreamOverflow(RuntimeError):
    """The consumer must recover from artifacts; never replay the execution."""


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    execution_id: str
    service_seq: int
    kind: str
    payload: Mapping[str, object]
    trace_seq: int | None = None


class EventBuffer:
    """One destructive consumer per handle; overflow permanently disconnects it."""

    def __init__(self, execution_id: str, *, max_records: int, max_bytes: int):
        if any(
            isinstance(value, bool) or not isinstance(value, int) or value < 1
            for value in (max_records, max_bytes)
        ):
            raise ValueError("event limits must be positive")
        self.execution_id = execution_id
        self.max_records, self.max_bytes = max_records, max_bytes
        self._queue: deque[tuple[ExecutionEvent, int]] = deque()
        self._bytes = self._seq = 0
        self._closed = self._overflow = False
        self._ready = asyncio.Event()

    def publish(
        self,
        kind: str,
        payload: Mapping[str, object] | None = None,
        *,
        trace_seq: int | None = None,
    ) -> None:
        if self._closed or self._overflow:
            return

        encoded = json.dumps(dict(payload or {}), allow_nan=False, ensure_ascii=False)
        size = len(encoded.encode("utf-8")) + len(kind.encode("utf-8")) + 128
        if len(self._queue) >= self.max_records or self._bytes + size > self.max_bytes:
            self._overflow = True
            self._queue.clear()
            self._bytes = 0
        else:
            self._seq += 1
            event = ExecutionEvent(
                self.execution_id,
                self._seq,
                kind,
                FrozenMapping.from_mapping(json.loads(encoded)),
                trace_seq,
            )
            self._queue.append((event, size))
            self._bytes += size
        self._ready.set()

    def close(self) -> None:
        self._closed = True
        self._ready.set()

    def __aiter__(self):
        return self

    async def __anext__(self) -> ExecutionEvent:
        while True:
            if self._overflow:
                raise EventStreamOverflow(
                    "execution event stream overflowed; recover artifacts"
                )
            if self._queue:
                event, size = self._queue.popleft()
                self._bytes -= size
                return event
            if self._closed:
                raise StopAsyncIteration
            self._ready.clear()
            await self._ready.wait()
