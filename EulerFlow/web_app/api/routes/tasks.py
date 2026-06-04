# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Task management endpoints."""

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from ...core.session_manager import SessionManager
from ...core.task_executor import TaskExecutor
from ...models.task import (
    FileInfo,
    Message,
    PlanItem,
    PlanResponse,
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskStatusUpdate,
)
from ..dependencies import get_session_manager, get_task_executor

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("", response_model=TaskResponse)
async def create_task(
    task: TaskCreate,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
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

    progress: dict = {}
    stored_messages: list = []

    if task.status == "running":
        progress = task_executor.get_task_progress(task_id)
        # Update session with progress including messages for history persistence
        session_manager.update_task(
            task_id,
            {
                "current_turn": progress.get("current_turn", 0),
                "step_count": progress.get("step_count", 0),
                "messages": progress.get("messages", []),
            },
        )
    else:
        # For completed/failed/cancelled tasks, get stored messages from session
        session_data = session_manager._read_session(task_id)
        if session_data:
            stored_messages = session_data.get("messages", [])

    # Convert messages to Message objects - use progress messages for running, stored for completed
    raw_messages = progress.get("messages", []) if progress else stored_messages
    messages = [Message(**m) for m in raw_messages]

    return TaskStatusUpdate(
        id=task.id,
        status=task.status,
        current_turn=progress.get("current_turn", task.current_turn),
        step_count=progress.get("step_count", task.step_count),
        recent_logs=progress.get("recent_logs", []),
        messages=messages,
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

    task_executor.pause_task(task_id)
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
        raise HTTPException(status_code=500, detail="Failed to resume task")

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

    plan_file = Path(task.log_path) / "plan.json"
    if not plan_file.exists():
        return PlanResponse(items=[])

    try:
        with open(plan_file, encoding="utf-8") as f:
            data = json.load(f)
        items = [PlanItem(**item) for item in data.get("items", [])]
        return PlanResponse(items=items)
    except Exception:
        return PlanResponse(items=[])


@router.get("/{task_id}/logs")
async def get_task_logs(
    task_id: str,
    session_manager: SessionManager = Depends(get_session_manager),
    task_executor: TaskExecutor = Depends(get_task_executor),
) -> dict:
    """Get structured tracer log for a task (for debug view).

    For running tasks, reads directly from the in-memory tracer so we never
    race with the atomic .tmp→.json rename on disk.  For completed/other
    tasks, reads from disk but selects the file that actually has agent_states
    rather than blindly picking the most-recently-modified one (which could be
    the empty root-context file).
    """
    task = session_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    # --- Running task: serve from memory (no file-system races) ---
    if task.status in ("running", "pending"):
        data = task_executor.get_task_logs_data(task_id)
        if data is not None:
            return data
        # Tracer not ready yet — fall through to disk

    # --- Disk fallback (completed / paused / failed / tracer not in memory) ---
    if not task.log_path:
        raise HTTPException(status_code=404, detail="No log directory for this task")

    log_dir = Path(task.log_path)
    log_files = sorted(
        [f for f in log_dir.glob("task_*.json") if not f.name.endswith(".tmp")],
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    if not log_files:
        raise HTTPException(status_code=404, detail="Log file not found")

    # Prefer the file that has content — legacy agent_states or the canonical
    # event stream (the real task entry, not the empty root-context file).
    from miroflow.logging.task_tracer import load_task_log

    chosen = log_files[0]
    for lf in log_files:
        try:
            with open(lf, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("agent_states") or data.get("events"):
                chosen = lf
                break
        except Exception:
            continue

    try:
        # load_task_log derives agent_states/worker_runs from events when the
        # file was written in event-sourced (P2) form.
        return load_task_log(chosen)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read log: {exc}") from exc
