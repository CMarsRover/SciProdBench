"""
debugger/server.py — FastAPI server for ResearchShrimp real-time debugger.

Endpoints:
  GET  /                     → serve index.html
  GET  /api/papers           → list papers from output_new/
  POST /api/run              → start run_query(...)
  POST /api/pause            → pause the pipeline
  POST /api/resume           → resume the pipeline
  POST /api/inject           → inject a debug message into next LLM call
  POST /api/stop             → cancel the current run
  WS   /ws                   → WebSocket for real-time event stream

On startup, monkey-patches:
  - recorder.recorder.write_event   → also broadcasts via bridge
  - agents.base.call_llm            → wraps with pre/post broadcast + pause check
  - re-patches in each agent module that imported call_llm at module level
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

# Ensure ResearchShrimp root is on sys.path
_HERE = Path(__file__).parent
_RS_ROOT = _HERE.parent
if str(_RS_ROOT) not in sys.path:
    sys.path.insert(0, str(_RS_ROOT))

from debugger import event_bridge as bridge  # noqa: E402

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="ResearchShrimp Debugger", version="1.0.0")

_STATIC = _HERE / "static"
if _STATIC.exists():
    app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")

_current_run: Optional[asyncio.Task] = None
_run_meta: dict = {}


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup() -> None:
    bridge.setup()
    asyncio.create_task(bridge.dispatch_loop())
    _install_patches()
    logger.info("ResearchShrimp Debugger ready on http://0.0.0.0:8765")


def _install_patches() -> None:
    """Monkey-patch write_event and call_llm to broadcast via the bridge."""

    # ---- patch recorder.write_event ----------------------------------------
    try:
        import recorder.recorder as rec_mod  # type: ignore

        _orig_write = rec_mod.write_event

        def _patched_write(event):  # type: ignore
            _orig_write(event)
            bridge.enqueue({"type": "event", "data": event.to_dict()})

        rec_mod.write_event = _patched_write

        # Also patch the name that main_loop imported at module level.
        try:
            import loop.main_loop as ml_mod  # type: ignore
            ml_mod.write_event = _patched_write
        except Exception:
            pass

        logger.info("Patched recorder.write_event.")
    except Exception as exc:
        logger.warning("Could not patch write_event: %s", exc)

    # ---- patch agents.base.call_llm ----------------------------------------
    try:
        import agents.base as base_mod  # type: ignore

        _orig_call_llm = base_mod.call_llm

        async def _patched_call_llm(
            model: str,
            messages: List[Dict[str, Any]],
            tools: Optional[List[dict]] = None,
            temperature: float = 0.5,
            max_tokens: int = 2048,
        ) -> dict:
            ts = datetime.now(timezone.utc).isoformat()
            # Determine which agent is calling based on model
            agent_label = _infer_agent(model)

            # Broadcast: LLM call starting
            start_payload = {
                "agent": agent_label,
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "message_count": len(messages),
                "last_user_msg": _preview(messages, role="user"),
                "system_msg": _preview(messages, role="system"),
                "messages_summary": _messages_summary(messages),
                "has_tools": bool(tools),
                "tool_names": [t["function"]["name"] for t in (tools or [])],
                "ts": ts,
            }
            await bridge.aenqueue({"type": "llm_call_start", "data": start_payload})
            _write_llm_event_to_sidecar({"type": "llm_call_start", "data": start_payload})

            # Respect pause before calling the LLM
            await bridge.check_pause()

            # Apply pending injection (prepend as debug system message)
            injection = bridge.get_injection()
            if injection:
                messages = list(messages)
                messages.insert(0, {
                    "role": "system",
                    "content": f"[DEBUG NOTE from researcher]: {injection}",
                })
                await bridge.aenqueue({
                    "type": "injection_applied",
                    "data": {"message": injection, "ts": ts},
                })

            result = await _orig_call_llm(model, messages, tools, temperature, max_tokens)

            # Broadcast: LLM call done
            content = result.get("content", "") or ""
            tc = result.get("tool_calls", [])
            done_ts = datetime.now(timezone.utc).isoformat()
            done_payload = {
                "agent": agent_label,
                "model": model,
                "finish_reason": result.get("finish_reason"),
                "content_full": content,
                "tool_calls": [
                    {
                        "name": c["function"]["name"],
                        "args_full": c["function"]["arguments"],
                    }
                    for c in tc
                ],
                "error": result.get("error"),
                "ts": done_ts,
            }
            await bridge.aenqueue({"type": "llm_call_done", "data": done_payload})
            _write_llm_event_to_sidecar({"type": "llm_call_done", "data": done_payload})

            # Respect pause after LLM response
            await bridge.check_pause()

            return result

        base_mod.call_llm = _patched_call_llm

        # Re-patch every agent module that imported call_llm at module load time.
        for mod_name in [
            "agents.planning",
            "agents.search",
            "agents.read",
            "agents.supervisor",
        ]:
            try:
                mod = importlib.import_module(mod_name)
                if hasattr(mod, "call_llm"):
                    mod.call_llm = _patched_call_llm
            except Exception:
                pass

        logger.info("Patched agents.base.call_llm.")
    except Exception as exc:
        logger.warning("Could not patch call_llm: %s", exc)


def _write_llm_event_to_sidecar(event: dict) -> None:
    """Append one LLM event to the per-query JSONL sidecar for session replay.

    The sidecar lives alongside events.db:
        .research/trajectories/{query_id}/llm_events.jsonl
    It is written only when a run is active (_run_meta has a query_id).
    """
    query_id = _run_meta.get("query_id")
    if not query_id:
        return
    try:
        from config import trajectories_dir  # type: ignore
        path = trajectories_dir(query_id) / "llm_events.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception as exc:
        logger.debug("_write_llm_event_to_sidecar failed: %s", exc)


def _infer_agent(model: str) -> str:
    """Guess which agent is calling based on model name heuristics."""
    m = model.lower()
    if "haiku" in m:
        return "supervisor"
    if "opus" in m:
        return "supervisor"
    if "claude" in m:
        return "supervisor"
    return "explorer"


def _preview(messages: List[dict], role: str = "user") -> str:
    """Return the FULL content of the last message with *role* (no truncation)."""
    for msg in reversed(messages):
        if msg.get("role") == role:
            content = msg.get("content", "")
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "text":
                        return part.get("text") or ""
                return ""
            return str(content)
    return ""


def _messages_summary(messages: List[dict]) -> List[dict]:
    """Return a compact list of {role, length, tool_call_id?} for context breadcrumb."""
    summary = []
    for m in messages:
        role = m.get("role", "?")
        content = m.get("content", "")
        length = len(content) if isinstance(content, str) else sum(
            len(p.get("text", "")) for p in content if isinstance(p, dict)
        )
        entry: dict = {"role": role, "len": length}
        if role == "tool":
            entry["tool_call_id"] = m.get("tool_call_id", "")
        if m.get("tool_calls"):
            entry["tool_calls"] = [tc["function"]["name"] for tc in m["tool_calls"]]
        summary.append(entry)
    return summary


# ---------------------------------------------------------------------------
# REST endpoints
# ---------------------------------------------------------------------------

@app.get("/")
async def root() -> Any:
    index = _STATIC / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return HTMLResponse(
        "<h1>ResearchShrimp Debugger</h1><p>index.html not found in debugger/static/.</p>"
    )


@app.get("/api/queries")
async def list_queries(paper_id: str = "") -> dict:
    """Return passed questions for *paper_id* from e2e_passed_questions_*.json in ResearchShrimp root."""
    if not paper_id:
        return {"queries": []}
    try:
        for f in sorted(_RS_ROOT.glob("e2e_passed_questions_*.json"), reverse=True):
            data = json.loads(f.read_text(encoding="utf-8"))
            if data.get("paper_id") != paper_id:
                continue
            queries = []
            for q in data.get("passed_questions", []):
                text = q.get("text", "").strip()
                if text:
                    queries.append({
                        "query_id": q.get("question_id", f"q_{len(queries)+1}"),
                        "question": text,
                        "score": q.get("overall_score"),
                    })
            return {"queries": queries}
        return {"queries": []}
    except Exception as exc:
        logger.warning("list_queries failed for %s: %s", paper_id, exc)
        return {"queries": []}


@app.get("/api/papers")
async def list_papers() -> dict:
    """List paper directories in output_new/ with basic metadata."""
    output_dir = _RS_ROOT / "output_new"
    papers: List[dict] = []
    if output_dir.exists():
        for paper_dir in sorted(output_dir.iterdir()):
            if not paper_dir.is_dir():
                continue
            hierarchy_files = list(paper_dir.glob("*_hierarchy.json"))
            if hierarchy_files:
                try:
                    data = json.loads(hierarchy_files[0].read_text(encoding="utf-8"))
                    stats = data.get("statistics", {})
                    papers.append({
                        "id": paper_dir.name,
                        "paper_id": data.get("paper_id", paper_dir.name),
                        "title": paper_dir.name.replace("_", " "),
                        "total_units": stats.get("total_units", "?"),
                        "units_by_dimension": stats.get("units_by_dimension", {}),
                    })
                except Exception:
                    papers.append({
                        "id": paper_dir.name,
                        "paper_id": paper_dir.name,
                        "title": paper_dir.name,
                    })
    return {"papers": papers}


def _next_run_id(base_id: str) -> str:
    """Derive the next run ID so every new run gets an isolated directory.

    Strategy:
      - Strip any existing ``_rN`` suffix to get the canonical base.
      - Scan both .research/ksqs/ and .research/trajectories/ for directories
        matching the base or ``{base}_rN``.
      - If the bare base directory does not yet exist, use it as-is.
      - Otherwise increment N starting from 2 until a free slot is found.

    Examples:
      q_abc123      (first run)  → q_abc123
      q_abc123      (re-run)     → q_abc123_r2
      q_abc123_r2   (re-run)     → q_abc123_r3
    """
    import re as _re
    from pathlib import Path as _Path
    from config import RESEARCH_DIR as _RD

    m = _re.match(r'^(.+)_r(\d+)$', base_id)
    canonical = m.group(1) if m else base_id

    # Collect all existing run IDs for this canonical base.
    existing: set = set()
    for sub in ("ksqs", "trajectories"):
        root = _Path(_RD) / sub
        if not root.exists():
            continue
        for d in root.iterdir():
            n = d.name
            if n == canonical or _re.fullmatch(rf'{_re.escape(canonical)}_r\d+', n):
                existing.add(n)

    if canonical not in existing:
        return canonical

    n = 2
    while f"{canonical}_r{n}" in existing:
        n += 1
    return f"{canonical}_r{n}"


@app.post("/api/run")
async def start_run(body: dict) -> dict:
    """Start run_query in a background asyncio task.

    Parameters (JSON body):
      query           str   — research question (required)
      seed_paper_ids  list  — paper IDs to load as seed context
      query_id        str   — base ID; used as-is or as the base for a new run
      new_run         bool  — default true; when true a fresh isolated query_id
                              is derived so old data is never overwritten
    """
    global _current_run, _run_meta

    if _current_run and not _current_run.done():
        return {"error": "A run is already in progress — call /api/stop first."}

    base_query_id: str = body.get("query_id") or f"debug_{datetime.now(timezone.utc).strftime('%H%M%S')}"
    query: str = body.get("query", "").strip()
    seed_paper_ids: List[str] = body.get("seed_paper_ids", [])
    new_run: bool = bool(body.get("new_run", True))

    if not query:
        return {"error": "query field is required"}

    query_id = _next_run_id(base_query_id) if new_run else base_query_id

    bridge.request_resume()  # ensure not paused from a previous run

    _run_meta = {
        "query_id": query_id,
        "query": query,
        "seed_paper_ids": seed_paper_ids,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }

    async def _run_task() -> None:
        await bridge.aenqueue({
            "type": "run_started",
            "data": _run_meta,
        })
        try:
            from loop.main_loop import run_query  # type: ignore
            result = await run_query(query_id, query, seed_paper_ids)
            await bridge.aenqueue({"type": "run_done", "data": result})
        except asyncio.CancelledError:
            await bridge.aenqueue({"type": "run_cancelled", "data": {}})
        except Exception as exc:
            logger.exception("run_task error")
            await bridge.aenqueue({"type": "run_error", "data": {"error": str(exc)}})

    _current_run = asyncio.create_task(_run_task())
    return {"ok": True, "query_id": query_id}


@app.post("/api/pause")
async def pause() -> dict:
    bridge.request_pause()
    return {"ok": True, "paused": True}


@app.post("/api/resume")
async def resume() -> dict:
    bridge.request_resume()
    return {"ok": True, "paused": False}


@app.post("/api/inject")
async def inject(body: dict) -> dict:
    message: str = body.get("message", "").strip()
    if not message:
        return {"error": "message field is required"}
    bridge.inject(message)
    return {"ok": True}


@app.post("/api/stop")
async def stop() -> dict:
    global _current_run
    if _current_run and not _current_run.done():
        bridge.request_resume()   # unblock if currently paused
        _current_run.cancel()
        return {"ok": True, "stopped": True}
    return {"error": "No run currently in progress"}


@app.get("/api/status")
async def status() -> dict:
    running = bool(_current_run and not _current_run.done())
    return {
        "running": running,
        "paused": bridge.is_paused(),
        "meta": _run_meta if running else {},
    }


@app.get("/api/sessions")
async def list_sessions() -> dict:
    """List all stored research sessions (query_ids) with metadata.

    Scans .research/trajectories/ for events.db files (SQLite, written by
    recorder.recorder.write_event).  Also reads .research/ksqs/ to count KSQs.
    """
    import sqlite3
    from config import RESEARCH_DIR, trajectories_dir, ksq_dir

    traj_root = Path(RESEARCH_DIR) / "trajectories"
    ksqs_root = Path(RESEARCH_DIR) / "ksqs"
    sessions: List[dict] = []

    if not traj_root.exists():
        return {"sessions": []}

    for d in sorted(traj_root.iterdir(), reverse=True):
        if not d.is_dir():
            continue
        query_id = d.name
        db_path = d / "events.db"
        if not db_path.exists():
            continue

        # Count events and find last timestamp from SQLite.
        event_count = 0
        last_ts = ""
        try:
            with sqlite3.connect(db_path) as conn:
                row = conn.execute(
                    "SELECT COUNT(*), MAX(timestamp) FROM events WHERE query_id = ?",
                    (query_id,),
                ).fetchone()
                if row:
                    event_count = row[0] or 0
                    last_ts = row[1] or ""
        except Exception:
            pass

        # Count KSQs from disk.
        ksq_count = 0
        ksq_d = ksqs_root / query_id
        if ksq_d.exists():
            ksq_count = sum(1 for _ in ksq_d.glob("ksq_*.json"))

        # Check for gold trajectory.
        has_gold = (d / "gold.json").exists()

        sessions.append({
            "query_id": query_id,
            "event_count": event_count,
            "ksq_count": ksq_count,
            "has_gold": has_gold,
            "last_ts": last_ts,
        })

    return {"sessions": sessions}


@app.delete("/api/sessions/{query_id}")
async def delete_session(query_id: str) -> dict:
    """Hard-delete all data for a research session (KSQs + events DB + gold trajectory)."""
    import shutil
    import re
    if not re.match(r'^[a-zA-Z0-9_\-]{3,64}$', query_id):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="Invalid query_id")
    from config import RESEARCH_DIR
    deleted: List[str] = []
    for sub in ("trajectories", "ksqs"):
        p = Path(RESEARCH_DIR) / sub / query_id
        if p.exists():
            shutil.rmtree(p)
            deleted.append(str(p))
    return {"success": True, "query_id": query_id, "deleted": deleted}


@app.get("/api/sessions/{query_id}/events")
async def session_events(query_id: str) -> dict:
    """Load all events (pipeline + LLM) for an existing session.

    Pipeline events come from SQLite (events.db).
    LLM call events come from the JSONL sidecar (llm_events.jsonl) written by
    the call_llm monkey-patch.  Both are merged and sorted by timestamp.
    """
    from recorder.recorder import read_events  # type: ignore
    from config import trajectories_dir        # type: ignore

    try:
        pipeline_events = read_events(query_id)
    except Exception as exc:
        return {"error": str(exc), "events": []}

    if not pipeline_events:
        return {"error": f"Session '{query_id}' not found or has no events", "events": []}

    all_events: List[dict] = [ev.to_dict() for ev in pipeline_events]

    # Merge LLM sidecar events (llm_call_start / llm_call_done)
    llm_path = trajectories_dir(query_id) / "llm_events.jsonl"
    if llm_path.exists():
        try:
            for line in llm_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line:
                    all_events.append(json.loads(line))
        except Exception as exc:
            logger.warning("session_events: failed to read llm_events.jsonl for %s: %s", query_id, exc)

    # Sort by timestamp (pipeline events use "timestamp"; LLM events use data.ts)
    def _ts_key(ev: dict) -> str:
        return (ev.get("timestamp") or
                ev.get("data", {}).get("ts") or
                "")

    all_events.sort(key=_ts_key)

    return {
        "query_id": query_id,
        "events": all_events,
    }


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------

@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    bridge.register_client(websocket)

    # Send current status immediately on connect
    running = bool(_current_run and not _current_run.done())
    await websocket.send_text(json.dumps({
        "type": "connected",
        "data": {
            "running": running,
            "paused": bridge.is_paused(),
            "meta": _run_meta if running else {},
        },
    }))

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
                cmd = msg.get("type")
                if cmd == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except Exception:
                pass
    except WebSocketDisconnect:
        pass
    finally:
        bridge.unregister_client(websocket)
