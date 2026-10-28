"""Bounded submission primitives for fail-fast batch scheduling."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, wait
from typing import TypeVar

ItemT = TypeVar("ItemT")
ResultT = TypeVar("ResultT")


def iter_bounded_futures(
    items: Iterable[ItemT],
    submit: Callable[[ItemT], Future[ResultT]],
    *,
    max_in_flight: int,
) -> Iterator[tuple[Future[ResultT], ItemT]]:
    """Yield completed futures while keeping a bounded admission window.

    A replacement item is submitted only after the consumer resumes iteration.
    Therefore a caller can inspect a terminal result and break without admitting
    any additional buffered work.
    """

    if max_in_flight < 1:
        raise ValueError("max_in_flight must be at least 1")

    remaining = iter(items)
    in_flight: dict[Future[ResultT], ItemT] = {}

    def admit_one() -> bool:
        try:
            item = next(remaining)
        except StopIteration:
            return False
        in_flight[submit(item)] = item
        return True

    while len(in_flight) < max_in_flight and admit_one():
        pass

    while in_flight:
        done, _pending = wait(tuple(in_flight), return_when=FIRST_COMPLETED)
        for future in done:
            item = in_flight.pop(future)
            yield future, item
            admit_one()
