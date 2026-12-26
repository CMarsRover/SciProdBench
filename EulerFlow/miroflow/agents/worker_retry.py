"""Retry transient inference failures only, never a tool or whole task."""
import asyncio
import json
import os
from datetime import datetime, timezone


async def retry_request(call, agent, turn):
    for attempt in range(3):
        try:
            return await call()
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            transient = (isinstance(exc, (TimeoutError, ConnectionError))
                         or type(exc).__name__ in ("APIConnectionError", "APITimeoutError")
                         or status in (408, 500, 502, 503, 504))
            if attempt == 2 or not transient or status in (401, 402, 403):
                raise
            entry = dict(ts=datetime.now(timezone.utc).isoformat(), agent=agent,
                         turn=turn, retry=attempt + 1, reason=type(exc).__name__)
            with open(os.environ["EULERFLOW_RETRY_LOG"], "a", encoding="utf-8") as log:
                log.write(json.dumps(entry) + "\n")
            await asyncio.sleep(2 ** (attempt + 1))
