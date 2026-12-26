"""One detached runner per research task. The local web sandbox is exclusive."""

import fcntl
import os
import subprocess
import sys
import threading
from pathlib import Path

from .session_manager import SessionManager


def acquire(path: Path):
    handle = path.open("a+")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    return handle


class Runtime:
    def __init__(self, config, sessions: SessionManager):
        self.config = config
        self.sessions = sessions
        self.root = sessions.sessions_dir / ".runtime"
        self.root.mkdir(exist_ok=True)

    def reconcile(self, task):
        if not task or task.status not in ("pending", "running"):
            return task
        directory = self.root / task.id
        if not directory.is_dir():
            # A newly created session may be between creation and launch.
            return task
        handle = acquire(directory / "run.lock")
        if handle is None:
            return task
        with handle:
            current = self.sessions.get_task(task.id)
            if current and current.status in ("pending", "running"):
                return self.sessions.update_task(task.id, {
                    "status": "failed", "error_message": "执行进程已退出，可从最近的完整断点恢复。",
                })
            return current

    def launch(self, task_id: str, *, resume=False):
        directory = self.root / task_id
        directory.mkdir(mode=0o700, exist_ok=True)
        lease = acquire(directory / "run.lock")
        if lease is None:
            raise RuntimeError("该任务仍在运行或保存断点")
        with lease:
            sandbox = acquire(self.root / "sandbox.lock")
            if sandbox is None:
                raise RuntimeError("共享沙箱正在执行其他研究")
            with sandbox:
                task = self.sessions.get_task(task_id)
                if not task or task.status not in (("paused", "failed") if resume else ("pending",)):
                    raise RuntimeError("任务状态已变化，请刷新")
                (directory / "control").unlink(missing_ok=True)
                previous = list(task.previous_runs)
                if task.log_path:
                    previous.append(task.log_path)
                self.sessions.update_task(task_id, {
                    "previous_runs": previous,
                    "status": "pending", "error_message": None, "log_path": None,
                    "current_turn": 0, "step_count": 0, "summary": None, "final_answer": None,
                })
                # The inherited open descriptions hold both locks past Web exit.
                try:
                    with (directory / "runner.log").open("ab") as log:
                        proc = subprocess.Popen(
                            [sys.executable, "-m", "web_app.core.runner", task_id,
                             str(self.sessions.sessions_dir.resolve()), str(self.config.logs_dir.resolve())],
                            cwd=self.config.project_root, start_new_session=True,
                            pass_fds=(lease.fileno(), sandbox.fileno()), stdin=subprocess.DEVNULL,
                            stdout=log, stderr=subprocess.STDOUT,
                        )
                except OSError as exc:
                    self.sessions.update_task(task_id, {"status": "failed", "error_message": str(exc)})
                    raise RuntimeError("执行进程未能启动") from exc
                threading.Thread(target=proc.wait, daemon=True).start()

    def request(self, task_id, command):
        task = self.reconcile(self.sessions.get_task(task_id))
        if not task or task.status not in ("running", "pending"):
            return False
        path = self.root / task_id / "control"
        if not path.parent.is_dir():
            return False
        path.write_text(command)
        return True
