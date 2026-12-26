# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Task management endpoints."""

import asyncio
import json
import uuid
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from urllib.parse import quote


from ...core.session_manager import SessionManager
from ...core.runtime import Runtime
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


def _resolve_task_log_target(log_dir: Path, task_id: str | None = None) -> Path | None:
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
    fallback = None
    for lf in log_files:
        try:
            with open(lf, encoding="utf-8") as f:
                data = json.load(f)
            if task_id:
                recorded = (data.get("task_meta") or {}).get("task_id")
                if recorded and recorded != task_id:
                    continue
                if not recorded and lf.name.startswith("task_task_") and not lf.name.startswith(f"task_{task_id}_"):
                    continue
            fallback = fallback or lf
            if data.get("events") or data.get("agent_states"):
                return lf
        except Exception:
            continue
    return fallback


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
    task_executor: Runtime = Depends(get_task_executor),
) -> TaskResponse:
    """Create and start a new task."""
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

    try:
        task_executor.launch(task_id)
    except RuntimeError as exc:
        session_manager.delete_task(task_id)
        raise HTTPException(409, str(exc)) from exc
    return task_response


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session_manager: SessionManager = Depends(get_session_manager),
) -> TaskListResponse:
    """List all tasks with pagination."""
    tasks, total = session_manager.list_tasks(page, page_size)
    tasks = [get_task_executor().reconcile(t) for t in tasks]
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
    task_executor: Runtime = Depends(get_task_executor),
) -> TaskResponse:
    """Get task by ID with current progress."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return task_executor.reconcile(task)


@router.get("/{task_id}/status", response_model=TaskStatusUpdate)
async def get_task_status(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: Runtime = Depends(get_task_executor),
) -> TaskStatusUpdate:
    """Lightweight status endpoint for polling."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task = task_executor.reconcile(task)
    return TaskStatusUpdate(
        id=task.id,
        status=task.status,
        current_turn=task.current_turn,
        step_count=task.step_count,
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
    task_executor: Runtime = Depends(get_task_executor),
) -> dict[str, str]:
    """Delete a task. Cancels if running."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    task = task_executor.reconcile(task)
    if task.status in ("running", "pending"):
        task_executor.request(task_id, "cancel")
        for _ in range(100):
            await asyncio.sleep(0.1)
            task = task_executor.reconcile(session_manager.get_task(task_id))
            if not task or task.status not in ("running", "pending"):
                break
        else:
            raise HTTPException(409, "正在停止并归档，请稍后删除")

    # Delete session
    session_manager.delete_task(task_id)

    return {"message": "Task deleted", "id": task_id}


@router.post("/{task_id}/cancel")
async def cancel_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: Runtime = Depends(get_task_executor),
) -> dict[str, str]:
    """Cancel a running task without deleting its session."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status in ("running", "pending"):
        task_executor.request(task_id, "cancel")

    return {"message": "Task cancelled", "id": task_id}


@router.post("/{task_id}/pause")
async def pause_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: Runtime = Depends(get_task_executor),
) -> dict[str, str]:
    """Pause a running task, preserving progress."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status not in ("running", "pending"):
        raise HTTPException(status_code=400, detail="Task is not running")

    if not task_executor.request(task_id, "pause"):
        raise HTTPException(409, "任务已结束")
    return {"message": "Task paused", "id": task_id}


@router.post("/{task_id}/resume")
async def resume_task(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: Runtime = Depends(get_task_executor),
) -> dict[str, str]:
    """Resume a paused task."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    try:
        task_executor.launch(task_id, resume=True)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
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


@router.get("/{task_id}/artifacts")
def sandbox_artifacts(
    task_id: str,
    name: str | None = None,
    preview: bool = False,
    attempt: int | None = None,
    session_manager: SessionManager = Depends(get_session_manager),
):
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    previous = getattr(task, "previous_runs", [])
    if attempt is not None and not 0 <= attempt < len(previous):
        raise HTTPException(404, "Attempt not found")
    directory = Path(task.log_path) if task.log_path else None
    if attempt is not None:
        directory = Path(previous[attempt])
    runs = [Path(path).name for path in previous]
    live = bool(directory and attempt is None and task.status == "running"
                and (directory / "snapshot.live").exists())
    source = directory / "sandbox.zip" if directory else None
    if directory and not live and (directory / "sandbox.recovered.zip").is_file():
        if source.is_file():
            with zipfile.ZipFile(source) as original:
                if not original.namelist():
                    source = directory / "sandbox.recovered.zip"
        else:
            source = directory / "sandbox.recovered.zip"
    if source and source.is_file():
        with zipfile.ZipFile(source) as archive:
            if name is None:
                return {
                    "state": "live" if live else ("recovered" if source.name == "sandbox.recovered.zip" else "saved"),
                    "runs": runs,
                    "partial": bool(archive.comment) or (directory / "sandbox.failed").exists(),
                    "files": [{"name": i.filename, "size": i.file_size, "crc": i.CRC}
                              for i in archive.infolist()],
                }
            if name in archive.namelist():
                headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}
                if preview:
                    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                            ".gif": "image/gif", ".webp": "image/webp"}.get(Path(name).suffix.lower())
                    if mime:
                        return Response(archive.read(name), media_type=mime, headers=headers)
                    with archive.open(name) as f:
                        return Response(f.read(65536), media_type="text/plain", headers=headers)
                headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(Path(name).name)
                return Response(archive.read(name), media_type="application/octet-stream", headers=headers)
    if name is not None:
        raise HTTPException(404, "File not found")
    if directory and (directory / "sandbox.failed").exists():
        raise HTTPException(503, "沙箱归档失败")
    return {"state": "unavailable", "files": [], "partial": False, "runs": runs}


@router.get("/{task_id}/logs")
async def get_task_logs(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
) -> dict:
    """Read the worker's atomically published log."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if not task.log_path:
        raise HTTPException(status_code=404, detail="No log directory for this task")

    chosen = _resolve_task_log_target(Path(task.log_path), task.id)
    if chosen is None:
        raise HTTPException(status_code=404, detail="Log file not found")

    # load_task_log derives agent_states/worker_runs from events for both the
    # Path B traces/ layout and event-sourced (P2) monoliths.
    from miroflow.logging.task_tracer import load_task_log

    try:
        return load_task_log(chosen)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read log: {exc}") from exc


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
    chosen = _resolve_task_log_target(Path(task.log_path), task.id)
    if chosen is None:
        return []

    from miroflow.logging.task_tracer import load_task_log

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
    if task.log_path:
        root = Path(task.log_path)
        retry_log = root / "retries.jsonl"
        if retry_log.exists():
            trajectory.worker_retries = len(retry_log.read_text().splitlines())
        trajectory.checkpoint_failed = (root / "checkpoint.failed").exists()
    return trajectory


@router.get("/{task_id}/trajectory", response_model=Trajectory)
async def get_task_trajectory(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
) -> Trajectory:
    """Build both active and historical views from the durable trace."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    response = await asyncio.to_thread(lambda: _build_task_trajectory(task, _load_disk_events(task)))
    response.run_id = Path(task.log_path).name if task.log_path else None
    return response


def _revision(task):
    """One change token for traces, plan, counters, retries and artifact snapshots."""
    if not task or not task.log_path:
        return {}
    root = Path(task.log_path)
    def stamp(path):
        try:
            return str(path.stat().st_mtime_ns)
        except FileNotFoundError:
            return ""
    return {
        "run": root.name, "step": task.step_count,
        "trace": max((stamp(p) for p in root.glob("task_*.json")), default=""),
        "events": stamp(root / "traces/events.jsonl"),
        "plan": stamp(_resolve_plan_file(root) or root / "plan.json"),
        "artifacts": stamp(root / "sandbox.zip"),
        "retry": stamp(root / "retries.jsonl"),
    }


@router.get("/{task_id}/events")
async def stream_task_events(
    task_id: str,
    since: int = Query(default=0, ge=0),
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: Runtime = Depends(get_task_executor),
) -> StreamingResponse:
    """Replay events after the cursor and signal changes to all projections."""
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    def _sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"

    async def _gen():
        cursor = since
        last_status = None
        revision = None
        while True:
            current = task_executor.reconcile(session_manager.get_task(task_id))
            status = current.status if current else "failed"
            changes = _revision(current)
            new_events = []
            if changes != revision or status != last_status:
                if revision and revision.get("run") != changes.get("run"):
                    cursor = 0
                if current:
                    new_events = await asyncio.to_thread(_load_disk_events, current)
                yield _sse("update", {"status": status, "revision": changes})
                revision = changes
            for ev in new_events:
                if (ev.get("seq") or 0) <= cursor:
                    continue
                yield _sse("event", ev)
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
