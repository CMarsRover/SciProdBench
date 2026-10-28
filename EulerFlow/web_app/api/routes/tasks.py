# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Task management endpoints."""

import asyncio
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from ...core.session_manager import SessionManager
from ...core.task_executor import TaskExecutor
from ...core.trajectory import build_trajectory, synthesize_events_from_legacy
from ...models.task import (
    FileInfo,
    PlanItem,
    PlanResponse,
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskStatusUpdate,
)
from ...models.trajectory import Trajectory
from ..dependencies import get_session_manager, get_task_executor

# Terminal statuses — no more events will be produced once a task reaches one.
_TERMINAL = ("completed", "failed", "cancelled", "paused")

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


# --------------------------------------------------------------------------
# Layout-agnostic discovery — recognise both legacy flat (task_*.json /
# plan.json at log_path root) and Path B / RunLayout (traces/ subtree +
# workspace/plan/plan.json). All disk reads funnel through load_task_log.
# --------------------------------------------------------------------------


def _resolve_task_log_target(log_dir: Path) -> Path | None:
    """Path to hand to ``load_task_log`` for a task's log dir.

    Prefers the Path B ``traces/`` subtree; falls back to the legacy
    ``task_*.json`` monolith that actually carries content (events or
    agent_states), not the empty root-context file or a stale attempt."""
    # Path B: identified by traces/meta.json (always written; jsonl may be empty).
    traces = log_dir / "traces"
    if (traces / "meta.json").exists():
        return traces
    if (log_dir / "meta.json").exists():
        return log_dir

    log_files = sorted(
        [f for f in log_dir.glob("task_*.json") if not f.name.endswith(".tmp")],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if not log_files:
        return None
    for lf in log_files:
        try:
            with open(lf, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("events") or data.get("agent_states"):
                return lf
        except Exception:
            continue
    return log_files[0]


def _resolve_plan_file(log_dir: Path) -> Path | None:
    """Plan file across layouts: legacy ``plan.json`` at root, or RunLayout
    ``workspace/plan/plan.json``."""
    for candidate in (log_dir / "plan.json", log_dir / "workspace" / "plan" / "plan.json"):
        if candidate.exists():
            return candidate
    return None


def _resolve_billing_file(log_dir: Path, task_id: str) -> Path | None:
    """Billing summary across layouts: legacy root ``billing_<id>.txt`` or the
    RunLayout ``logs/`` subdir."""
    for candidate in (
        log_dir / f"billing_{task_id}.txt",
        log_dir / "logs" / f"billing_{task_id}.txt",
    ):
        if candidate.exists():
            return candidate
    return None


@router.post("", response_model=TaskResponse)
async def create_task(
    task: TaskCreate,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> TaskResponse:
    """Create and start a new task."""
    from ...core.config import config
    allowed = {'config/agent_baseline_search.yaml', 'config/agent_multi_deep_research.yaml',
               'config/agent_multi_deep_research_compute.yaml', 'config/euler_deep_research_compute_docker.yaml'}
    if task.config_path not in allowed or not (config.project_root / task.config_path).is_file():
        raise HTTPException(status_code=422, detail='Unknown research configuration')
    task_id = f"task_{uuid.uuid4().hex[:12]}"

    # Get file info if provided
    file_info = None
    if task.file_id:
        # Look up the uploaded file
        from ...core.config import config

        upload_dir = config.uploads_dir / task.file_id
        if upload_dir.exists():
            files = list(upload_dir.iterdir())
            if files:
                file_path = files[0]
                ext = file_path.suffix.lower()
                from .uploads import FILE_TYPE_MAP

                file_info = FileInfo(
                    file_id=task.file_id,
                    file_name=file_path.name,
                    file_type=FILE_TYPE_MAP.get(ext, "File"),
                    absolute_file_path=str(file_path.absolute()),
                )

    # Create session
    task_response = session_manager.create_task(
        task_id=task_id,
        task_description=task.task_description,
        config_path=task.config_path,
        file_info=file_info,
    )

    # Submit for background execution
    task_executor.submit_task(
        task_id=task_id,
        task_description=task.task_description,
        config_path=task.config_path,
        file_info=file_info,
    )

    return task_response


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session_manager: SessionManager = Depends(get_session_manager),
) -> TaskListResponse:
    """List all tasks with pagination."""
    tasks, total = session_manager.list_tasks(page, page_size)
    return TaskListResponse(
        tasks=tasks,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> TaskResponse:
    """Get task by ID with current progress."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # If running, get progress from executor
    if task.status == "running":
        progress = task_executor.get_task_progress(task_id)
        task = session_manager.update_task(task_id, progress)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")

    return task


@router.get("/{task_id}/status", response_model=TaskStatusUpdate)
async def get_task_status(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> TaskStatusUpdate:
    """Lightweight status endpoint for polling."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Slim status: counters + result only. Trajectory content now flows through
    # GET /trajectory and the /events SSE (single source of truth) — we no
    # longer flatten messages here or persist them onto the session.
    progress: dict = {}
    if task.status == "running":
        progress = task_executor.get_task_progress(task_id)
        session_manager.update_task(
            task_id,
            {
                "current_turn": progress.get("current_turn", 0),
                "step_count": progress.get("step_count", 0),
            },
        )

    return TaskStatusUpdate(
        id=task.id,
        status=task.status,
        current_turn=progress.get("current_turn", task.current_turn),
        step_count=progress.get("step_count", task.step_count),
        recent_logs=[],
        messages=[],
        final_answer=task.final_answer,
        summary=task.summary,
        error_message=task.error_message,
    )


@router.delete("/{task_id}")
async def delete_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> dict[str, str]:
    """Delete a task. Cancels if running."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # Cancel if running
    if task.status == "running":
        task_executor.cancel_task(task_id)

    # Delete session
    session_manager.delete_task(task_id)

    return {"message": "Task deleted", "id": task_id}


@router.post("/{task_id}/cancel")
async def cancel_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> dict[str, str]:
    """Cancel a running task without deleting its session."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status in ("running", "pending"):
        task_executor.cancel_task(task_id)

    return {"message": "Task cancelled", "id": task_id}


@router.post("/{task_id}/pause")
async def pause_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> dict[str, str]:
    """Pause a running task, preserving progress."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status not in ("running", "pending"):
        raise HTTPException(status_code=400, detail="Task is not running")

    if not task_executor.pause_task(task_id):
        raise HTTPException(status_code=409, detail='Task could not be paused')
    return {"message": "Task paused", "id": task_id}


@router.post("/{task_id}/resume")
async def resume_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> dict[str, str]:
    """Resume a paused task."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != "paused":
        raise HTTPException(status_code=400, detail="Task is not paused")

    success = task_executor.resume_task(
        task_id,
        task.task_description,
        task.config_path,
        task.file_info,
    )
    if not success:
        raise HTTPException(status_code=409, detail="Previous attempt is still stopping; retry shortly")

    return {"message": "Task resumed", "id": task_id}


@router.get("/{task_id}/plan", response_model=PlanResponse)
async def get_task_plan(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
) -> PlanResponse:
    """Get current research plan for a task."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if not task.log_path:
        return PlanResponse(items=[])

    plan_file = _resolve_plan_file(Path(task.log_path))
    if plan_file is None:
        return PlanResponse(items=[])

    try:
        with open(plan_file, encoding="utf-8") as f:
            data = json.load(f)
        items = [PlanItem(**item) for item in data.get("items", [])]
        return PlanResponse(items=items)
    except Exception:
        return PlanResponse(items=[])


@router.get("/{task_id}/billing")
async def get_task_billing(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
) -> dict:
    """Return the saved billing summary text for a task (MetricsPanel).

    Reads ``billing_{task_id}.txt`` from the task's log dir (written on
    completion when billing is enabled). ``{"available": false}`` when absent.
    """
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if not task.log_path:
        return {"available": False, "summary": ""}
    billing_file = _resolve_billing_file(Path(task.log_path), task_id)
    if billing_file is None:
        return {"available": False, "summary": ""}
    try:
        return {"available": True, "summary": billing_file.read_text(encoding="utf-8")}
    except Exception:
        return {"available": False, "summary": ""}




# --------------------------------------------------------------------------
# Trajectory — the single authoritative render model (live + persisted)
# --------------------------------------------------------------------------


def _read_plan_items(task) -> list[dict]:
    """Read plan.json items for a task (empty list when absent)."""
    if not task.log_path:
        return []
    plan_file = _resolve_plan_file(Path(task.log_path))
    if plan_file is None:
        return []
    try:
        with open(plan_file, encoding="utf-8") as f:
            return json.load(f).get("items", []) or []
    except Exception:
        return []


def _load_disk_events(task) -> list[dict]:
    """Load the canonical event stream for a finished task from disk.

    Resolves the task-log target across layouts (Path B ``traces/`` or legacy
    monolith) and, for legacy logs without ``events``, synthesizes a stream
    from ``agent_states`` so old tasks still render through the same builder."""
    if not task.log_path:
        return []
    chosen = _resolve_task_log_target(Path(task.log_path))
    if chosen is None:
        return []

    from eulerflow.logging.task_tracer import load_task_log

    try:
        data = load_task_log(chosen)
    except Exception:
        return []
    events = data.get("events") or []
    if events:
        return events
    # Legacy fallback: no events on disk → synthesize from agent_states.
    return synthesize_events_from_legacy(data.get("agent_states") or {})


def _build_task_trajectory(task, events: list[dict]) -> Trajectory:
    trajectory = build_trajectory(
        events,
        _read_plan_items(task),
        task_id=task.id,
        status=task.status,
        final_answer=task.final_answer,
        summary=task.summary,
        error=task.error_message,
        step_count=task.step_count,
    )
    trajectory.contexts = []
    return trajectory


@router.get("/{task_id}/trajectory", response_model=Trajectory)
async def get_task_trajectory(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> Trajectory:
    """The authoritative trajectory tree for a task.

    Running tasks read in-memory events; finished tasks read disk events. Both
    go through the same ``build_trajectory`` so live, refresh and export are
    identical.
    """
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    events: list[dict] | None = None
    if task.status in ("running", "pending"):
        events = task_executor.get_task_events(task_id)
    if events is None:
        events = _load_disk_events(task)
    return _build_task_trajectory(task, events)


@router.get("/{task_id}/events")
async def stream_task_events(
    task_id: str,
    since: int = Query(default=0, ge=0),
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> StreamingResponse:
    """Server-Sent Events: push canonical events with ``seq > since`` as they
    are appended (true incremental, thanks to the append-only stream), plus a
    ``status`` line and a terminal ``done``.

    A finished task replays its remaining disk events once then closes (so a
    reconnect with ``since`` catches up). Event types: ``event``/``status``/
    ``done``.
    """
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    def _sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"

    async def _gen():
        cursor = since
        # Finished task: replay remaining disk events once, then done.
        current = session_manager.get_task(task_id)
        if not current or current.status in _TERMINAL:
            for ev in _load_disk_events(current) if current else []:
                if (ev.get("seq") or 0) > cursor:
                    yield _sse("event", {"seq": ev.get("seq"), "kind": ev.get("kind")})
                    cursor = max(cursor, ev.get("seq") or 0)
            yield _sse("status", {"status": current.status if current else "failed"})
            yield _sse("done", {"last_seq": cursor})
            return

        last_status = None
        while True:
            current = session_manager.get_task(task_id)
            status = current.status if current else "failed"
            new_events = task_executor.get_task_events(task_id, since=cursor)
            for ev in new_events or []:
                yield _sse("event", {"seq": ev.get("seq"), "kind": ev.get("kind")})
                cursor = max(cursor, ev.get("seq") or 0)
            if status != last_status:
                yield _sse("status", {"status": status})
                last_status = status
            if status in _TERMINAL or current is None:
                yield _sse("done", {"last_seq": cursor})
                return
            await asyncio.sleep(0.5)

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get('/{task_id}/sandbox')
def get_sandbox(task_id: str, session_manager: SessionManager = Depends(get_session_manager)):
    from ...core.config import config
    from ...core.sandbox import sandbox_snapshot
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail='Task not found')
    if not task.log_path:
        return {'executions': [], 'files': [], 'truncated': False}
    try:
        return sandbox_snapshot(task.log_path, config.logs_dir)
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail='Sandbox records unavailable') from None


@router.get('/{task_id}/sandbox/file')
def get_sandbox_file(task_id: str, path: str = Query(max_length=1024), preview: bool = False,
                     session_manager: SessionManager = Depends(get_session_manager)):
    from urllib.parse import quote
    from starlette.responses import Response
    from ...core.config import config
    from ...core.sandbox import artifact_bytes
    task = session_manager.get_task(task_id)
    if not task or not task.log_path:
        raise HTTPException(status_code=404, detail='Artifact not found')
    try:
        data, mime = artifact_bytes(task.log_path, config.logs_dir, path, preview=preview)
    except (OSError, ValueError):
        raise HTTPException(status_code=404, detail='Artifact unavailable or download-only') from None
    disposition = 'inline' if preview else 'attachment'
    return Response(data, media_type=mime, headers={
        'Content-Disposition': disposition + "; filename*=UTF-8''" + quote(Path(path).name, safe=''),
        'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'no-store',
        'Content-Security-Policy': "sandbox; default-src 'none'",
    })
