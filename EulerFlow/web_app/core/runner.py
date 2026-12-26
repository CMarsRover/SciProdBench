"""Process entry point. Only this process runs agents and owns the sandbox."""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from .config import AppConfig
from .session_manager import SessionManager
from .task_executor import TaskExecutor


async def run(executor, task):
    sessions = executor.session_manager
    control = sessions.sessions_dir / ".runtime" / task.id / "control"
    job = asyncio.create_task(executor._run_task(
        task.id, task.task_description, task.config_path, task.file_info,
    ))
    previous = None
    while not job.done():
        await asyncio.wait([job], timeout=1)
        if job.done():
            break
        if control.exists():
            command = control.read_text().strip()
            if command in ("pause", "cancel"):
                job.cancel()
                result = await asyncio.gather(job, return_exceptions=True)
                if isinstance(result[0], asyncio.CancelledError):
                    sessions.update_task(task.id, {
                        "status": "paused" if command == "pause" else "cancelled",
                    })
                return
        progress = executor.get_task_progress(task.id)
        counters = {k: progress[k] for k in ("current_turn", "step_count")}
        if counters != previous:
            sessions.update_task(task.id, counters)
            previous = counters
    await job


def main(task_id, sessions_dir, logs_dir):
    load_dotenv(os.getenv("EULERFLOW_ENV") or ".env")
    config = AppConfig(sessions_dir=Path(sessions_dir), logs_dir=Path(logs_dir))
    sessions = SessionManager(config.sessions_dir)
    task = sessions.get_task(task_id)
    if task and task.status == "pending":
        asyncio.run(run(TaskExecutor(config, sessions), task))


if __name__ == "__main__":
    main(*sys.argv[1:])
