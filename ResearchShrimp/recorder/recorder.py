"""
recorder/recorder.py — SQLite append-only event log for ResearchShrimp.

Stores one DB file per query_id at:
    trajectories_dir(query_id) / "events.db"

Functions
---------
init_db(query_id)              → Path
write_event(event)             → bool
read_events(query_id, ksq_id)  → List[Event]
read_events_by_type(...)       → List[Event]
"""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

from config import FILE_ENCODING, trajectories_dir
from core.events import Event, EventType

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS events (
    event_id     TEXT PRIMARY KEY,
    event_type   TEXT NOT NULL,
    query_id     TEXT NOT NULL,
    ksq_id       TEXT,
    payload_json TEXT NOT NULL,
    timestamp    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_query_id
    ON events(query_id);
CREATE INDEX IF NOT EXISTS idx_events_ksq_id
    ON events(ksq_id) WHERE ksq_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_events_type
    ON events(query_id, event_type);
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _db_path(query_id: str) -> Path:
    return trajectories_dir(query_id) / "events.db"


def _row_to_event(row: tuple) -> Event:
    """Convert a DB row (event_id, event_type, query_id, ksq_id, payload_json, timestamp)
    back into an Event dataclass."""
    event_id, event_type, query_id, ksq_id, payload_json, timestamp = row
    return Event(
        event_id=event_id,
        event_type=EventType(event_type),
        query_id=query_id,
        ksq_id=ksq_id,
        payload=json.loads(payload_json),
        timestamp=timestamp,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def init_db(query_id: str) -> Path:
    """Create the trajectories directory and initialise the SQLite schema.

    Returns the Path to the events.db file.
    """
    db_path = _db_path(query_id)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.executescript(_DDL)
        conn.commit()

    logger.debug("init_db: created/verified %s", db_path)
    return db_path


def write_event(event: Event) -> bool:
    """INSERT one event into the DB.

    Failures are logged as warnings and do not propagate exceptions.
    Returns True on success, False on failure.
    """
    db_path = _db_path(event.query_id)

    # Auto-init if the DB doesn't exist yet (first write for this query_id).
    if not db_path.exists():
        try:
            init_db(event.query_id)
        except Exception as exc:
            logger.warning("write_event: failed to init_db for %s — %s", event.query_id, exc)
            return False

    try:
        with sqlite3.connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO events
                    (event_id, event_type, query_id, ksq_id, payload_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.event_type.value,
                    event.query_id,
                    event.ksq_id,
                    json.dumps(event.payload, ensure_ascii=False),
                    event.timestamp,
                ),
            )
            conn.commit()
        logger.debug("write_event: wrote %s (%s)", event.event_id, event.event_type.value)
        return True
    except Exception as exc:
        logger.warning(
            "write_event: failed to write event %s for query %s — %s",
            event.event_id,
            event.query_id,
            exc,
        )
        return False


def read_events(
    query_id: str,
    ksq_id: Optional[str] = None,
) -> List[Event]:
    """Return all events for *query_id*, optionally filtered by *ksq_id*.

    Events are ordered by rowid (insertion order).
    Returns an empty list when the DB does not exist yet.
    """
    db_path = _db_path(query_id)
    if not db_path.exists():
        return []

    try:
        with sqlite3.connect(db_path) as conn:
            if ksq_id is None:
                cursor = conn.execute(
                    "SELECT event_id, event_type, query_id, ksq_id, payload_json, timestamp "
                    "FROM events WHERE query_id = ? ORDER BY rowid",
                    (query_id,),
                )
            else:
                cursor = conn.execute(
                    "SELECT event_id, event_type, query_id, ksq_id, payload_json, timestamp "
                    "FROM events WHERE query_id = ? AND ksq_id = ? ORDER BY rowid",
                    (query_id, ksq_id),
                )
            return [_row_to_event(row) for row in cursor.fetchall()]
    except Exception as exc:
        logger.warning("read_events: failed for query %s — %s", query_id, exc)
        return []


def read_events_by_type(
    query_id: str,
    event_types: List[EventType],
) -> List[Event]:
    """Return events for *query_id* whose event_type is in *event_types*.

    Uses the composite (query_id, event_type) index for efficiency.
    Returns an empty list when the DB does not exist or *event_types* is empty.
    """
    if not event_types:
        return []

    db_path = _db_path(query_id)
    if not db_path.exists():
        return []

    placeholders = ", ".join("?" * len(event_types))
    params: list = [query_id] + [et.value for et in event_types]

    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.execute(
                f"SELECT event_id, event_type, query_id, ksq_id, payload_json, timestamp "
                f"FROM events "
                f"WHERE query_id = ? AND event_type IN ({placeholders}) "
                f"ORDER BY rowid",
                params,
            )
            return [_row_to_event(row) for row in cursor.fetchall()]
    except Exception as exc:
        logger.warning(
            "read_events_by_type: failed for query %s types %s — %s",
            query_id,
            [et.value for et in event_types],
            exc,
        )
        return []
