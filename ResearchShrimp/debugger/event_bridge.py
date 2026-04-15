"""
debugger/event_bridge.py — Event bridge between ResearchShrimp pipeline and WebSocket clients.

Responsibilities:
  - collect events from recorder (sync write_event) and LLM calls (async call_llm)
  - broadcast to all connected WebSocket clients in real-time
  - pause/resume control via asyncio.Event
  - debug injection queue (user → next LLM call)
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global state — all initialised in setup() from within the event loop
# ---------------------------------------------------------------------------

_clients: Set[Any] = set()          # Set[WebSocket]
_event_queue: Optional[asyncio.Queue] = None
_pause_event: Optional[asyncio.Event] = None
_inject_queue: Optional[asyncio.Queue] = None
_is_paused: bool = False


# ---------------------------------------------------------------------------
# Setup / teardown
# ---------------------------------------------------------------------------

def setup() -> None:
    """Initialise async primitives. MUST be called from within a running event loop."""
    global _event_queue, _pause_event, _inject_queue
    _event_queue = asyncio.Queue()
    _pause_event = asyncio.Event()
    _pause_event.set()          # start unpaused (running)
    _inject_queue = asyncio.Queue()
    logger.info("event_bridge: setup complete.")


# ---------------------------------------------------------------------------
# WebSocket client management
# ---------------------------------------------------------------------------

def register_client(ws: Any) -> None:
    _clients.add(ws)


def unregister_client(ws: Any) -> None:
    _clients.discard(ws)


async def broadcast(msg: dict) -> None:
    """Send *msg* to all connected WS clients; silently remove dead connections."""
    if not _clients:
        return
    data = json.dumps(msg, ensure_ascii=False, default=str)
    dead: Set[Any] = set()
    for ws in list(_clients):
        try:
            await ws.send_text(data)
        except Exception:
            dead.add(ws)
    _clients.difference_update(dead)


# ---------------------------------------------------------------------------
# Event queue — thread-safe enqueueing from sync recorder
# ---------------------------------------------------------------------------

def enqueue(msg: dict) -> None:
    """Thread-safe: enqueue a message from synchronous code."""
    if _event_queue is None:
        return
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.call_soon_threadsafe(_event_queue.put_nowait, msg)
    except Exception as exc:
        logger.debug("enqueue failed: %s", exc)


async def aenqueue(msg: dict) -> None:
    """Async version — put directly into the queue from async code."""
    if _event_queue is not None:
        await _event_queue.put(msg)


# ---------------------------------------------------------------------------
# Background dispatch loop
# ---------------------------------------------------------------------------

async def dispatch_loop() -> None:
    """Drains the event queue and broadcasts to all WS clients indefinitely."""
    while True:
        if _event_queue is None:
            await asyncio.sleep(0.05)
            continue
        msg = await _event_queue.get()
        await broadcast(msg)
        _event_queue.task_done()


# ---------------------------------------------------------------------------
# Pause / resume
# ---------------------------------------------------------------------------

async def check_pause() -> None:
    """
    Coroutine called from pipeline code (after each LLM call / event).
    Blocks if pause has been requested; notifies clients while blocked.
    """
    global _is_paused
    if _pause_event is None or _pause_event.is_set():
        return
    _is_paused = True
    await broadcast({"type": "paused", "data": {"ts": _now()}})
    logger.info("event_bridge: pipeline paused.")
    await _pause_event.wait()
    _is_paused = False
    logger.info("event_bridge: pipeline resumed.")
    await broadcast({"type": "resumed", "data": {"ts": _now()}})


def request_pause() -> None:
    if _pause_event is not None:
        _pause_event.clear()


def request_resume() -> None:
    if _pause_event is not None:
        _pause_event.set()


def is_paused() -> bool:
    return _is_paused


# ---------------------------------------------------------------------------
# Debug injection
# ---------------------------------------------------------------------------

def inject(message: str) -> None:
    """Enqueue a debug message to be prepended to the next LLM call."""
    if _inject_queue is not None:
        _inject_queue.put_nowait(message)


def get_injection() -> Optional[str]:
    """Non-blocking: pop and return one injected message, or None."""
    if _inject_queue is None:
        return None
    try:
        return _inject_queue.get_nowait()
    except asyncio.QueueEmpty:
        return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
