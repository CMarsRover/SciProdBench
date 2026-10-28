# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Background task execution for agent runs."""

import asyncio
import logging
import os
import threading
import uuid
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
from typing import Any

from ..core.config import AppConfig
from ..core.session_manager import SessionManager
from ..models.task import FileInfo
from .execution_scope import execution_slot

logger = logging.getLogger(__name__)

class TaskExecutor:
    """Executes agent tasks in background threads."""

    def __init__(self, config: AppConfig, session_manager: SessionManager):
        self.config = config
        self.session_manager = session_manager
        self._control_lock = threading.RLock()
        self._running_tasks: dict[str, threading.Thread] = {}
        self._task_tracers: dict[str, Any] = {}
        # Maps task_id → (event_loop, asyncio.Task) for real cancellation
        self._task_loops: dict[str, tuple[Any, Any]] = {}

    def submit_task(
        self,
        task_id: str,
        task_description: str,
        config_path: str,
        file_info: FileInfo | None = None,
    ) -> None:
        """Submit a task for background execution."""
        thread = threading.Thread(
            target=self._run_task_sync,
            args=(task_id, task_description, config_path, file_info),
            daemon=True,
        )
        with self._control_lock:
            previous = self._running_tasks.get(task_id)
            if previous is not None and previous.is_alive():
                raise RuntimeError('Task is still stopping')
            self._running_tasks[task_id] = thread
            thread.start()

    def _run_task_sync(self, task_id, task_description, config_path, file_info):
        def cancelled():
            task = self.session_manager.get_task(task_id)
            return task is None or task.status in ('cancelled', 'paused')
        try:
            with execution_slot(cancelled) as acquired:
                if acquired:
                    self._execute_task_sync(task_id, task_description, config_path, file_info)
        finally:
            with self._control_lock:
                if self._running_tasks.get(task_id) is threading.current_thread():
                    self._running_tasks.pop(task_id, None)

    def _execute_task_sync(
        self,
        task_id: str,
        task_description: str,
        config_path: str,
        file_info: FileInfo | None,
    ) -> None:
        """Synchronous wrapper: creates a dedicated event loop per task."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            coro_task = loop.create_task(
                self._run_task(task_id, task_description, config_path, file_info)
            )
            self._task_loops[task_id] = (loop, coro_task)
            loop.run_until_complete(coro_task)
        except asyncio.CancelledError:
            pass  # Expected on stop/pause
        except Exception as e:
            logger.error("Task %s failed in sync wrapper: %s", task_id, e)
        finally:
            with self._control_lock:
                if self._task_loops.get(task_id, (None,))[0] is loop:
                    self._task_loops.pop(task_id, None)
            try:
                loop.close()
            except Exception:
                pass

    async def _run_task(
        self,
        task_id: str,
        task_description: str,
        config_path: str,
        file_info: FileInfo | None,
    ) -> None:
        """Execute agent task asynchronously."""
        os.chdir(self.config.project_root)

        tracer = None

        try:
            # Early-exit if already cancelled before we even start
            current = self.session_manager.get_task(task_id)
            if current and current.status in ("cancelled", "paused"):
                return

            from config import load_config
            from eulerflow.agents import build_agent_from_config
            from eulerflow.logging.task_tracer import get_tracer

            self.session_manager.update_task(task_id, {"status": "running"})

            timestamp = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
            run_id = str(uuid.uuid4())[:8]
            output_dir = self.config.logs_dir / f"{timestamp}_{run_id}"
            output_dir.mkdir(parents=True, exist_ok=True)

            paths = {
                'PLAN_FILE_PATH': output_dir / 'workspace' / 'plan' / 'plan.json',
                'EULER_TRACES_DIR': output_dir / 'traces',
                'EULER_SANDBOX_EXEC_JSONL': output_dir / 'traces' / 'sandbox_exec.jsonl',
                'EULER_CONSOLE_MD': output_dir / 'workspace' / 'console' / 'console.md',
                'SANDBOX_REGISTRY_DIR': output_dir / 'sandbox_registry',
                'SANDBOX_ARCHIVE_DIR': output_dir / 'sandbox_archives',
                'SANDBOX_TMPFILES_DIR': output_dir / 'tmpfiles',
            }
            for key, path in paths.items():
                (path.parent if path.suffix else path).mkdir(parents=True, exist_ok=True)
                os.environ[key] = str(path)

            cfg = load_config(config_path, f"output_dir={output_dir}")

            max_turns = 30
            if hasattr(cfg, "main_agent") and hasattr(cfg.main_agent, "max_turns"):
                max_turns = cfg.main_agent.max_turns

            self.session_manager.update_task(
                task_id,
                {
                    "log_path": str(output_dir),
                    "max_turns": max_turns,
                },
            )

            tracer = get_tracer()
            tracer.set_log_path(cfg.output_dir)
            self._task_tracers[task_id] = tracer

            agent = build_agent_from_config(cfg=cfg)

            from eulerflow.benchmark.task_runner import run_single_task as _run_single_task
            from eulerflow.benchmark.eval_utils import Task as BenchmarkTask

            task_obj = BenchmarkTask(
                task_id=task_id,
                task_question=task_description,
                ground_truth="",
                file_path=file_info.absolute_file_path if file_info else None,
                metadata={},
            )

            benchmark_cfg = getattr(cfg, "benchmark", None)
            execution_cfg = getattr(benchmark_cfg, "execution", {}) if benchmark_cfg else {}
            max_retry = execution_cfg.get("max_retry", 1) if hasattr(execution_cfg, "get") else 1
            exceed_max_turn_summary = (
                execution_cfg.get("exceed_max_turn_summary", False)
                if hasattr(execution_cfg, "get")
                else False
            )

            task_result = await _run_single_task(
                cfg=cfg,
                agent=agent,
                task=task_obj,
                pass_at_k=1,
                max_retry=max_retry,
                evaluator=None,
                exceed_max_turn_summary=exceed_max_turn_summary,
                prompt_manager=agent.prompt_manager if hasattr(agent, "prompt_manager") else None,
            )

            # Guard: don't overwrite cancelled/paused status set from outside
            current = self.session_manager.get_task(task_id)
            if current and current.status not in ("cancelled", "paused"):
                model_response = (
                    task_result.model_response
                    if isinstance(task_result.model_response, dict)
                    else {}
                )
                summary_text = model_response.get("summary", "")
                full_answer = task_result.model_boxed_answer or summary_text or ""

                # Save billing log (only when billing_enabled: true in LLM config)
                llm_client = getattr(agent, "llm_client", None)
                if llm_client and getattr(llm_client, "billing_enabled", False):
                    try:
                        from eulerflow.billing.tracker import format_billing_summary
                        tool_calls = getattr(agent, "_tool_calls", {})
                        billing_summary = format_billing_summary(llm_client, tool_calls)
                        if billing_summary:
                            billing_path = output_dir / f"billing_{task_id}.txt"
                            billing_path.write_text(billing_summary, encoding="utf-8")
                            logger.info("Billing log saved: %s", billing_path)
                    except Exception:
                        logger.debug("Failed to save billing log", exc_info=True)

                # Save markdown report
                try:
                    from eulerflow.utils.report_utils import save_task_report
                    model_info = llm_client.model_name if llm_client else "unknown"
                    save_task_report(
                        output_dir=output_dir,
                        task_id=task_id,
                        status=task_result.status,
                        full_answer=full_answer,
                        model_info=model_info,
                        error_message=task_result.error_message or None,
                    )
                    logger.info("Report saved: %s", output_dir / f"report_{task_id}.md")
                except Exception:
                    logger.debug("Failed to save report", exc_info=True)

                self.session_manager.update_task(
                    task_id,
                    {
                        "status": "completed",
                        "final_answer": full_answer,
                        "summary": summary_text,
                    },
                )

        except asyncio.CancelledError:
            # Stop or pause was triggered — session already updated by the caller
            if tracer:
                try:
                    tracer.finish(status="cancelled")
                except Exception:
                    pass
            raise  # Re-raise so the event loop knows the task was cancelled

        except Exception as e:
            current = self.session_manager.get_task(task_id)
            if current and current.status not in ("cancelled", "paused"):
                error_msg = "研究执行失败，请检查本机运行日志。"
                logger.error("Task %s failed: %s", task_id, type(e).__name__)
                self.session_manager.update_task(
                    task_id,
                    {
                        "status": "failed",
                        "error_message": error_msg,
                    },
                )
            if tracer:
                try:
                    tracer.finish(status="failed", error=str(e))
                except Exception:
                    pass

        finally:
            cleanup = asyncio.create_task(self._finish_resources(
                task_id, locals().get('agent'), locals().get('output_dir')))
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    continue
            cleanup.result()
            self._task_tracers.pop(task_id, None)

    async def _finish_resources(self, task_id, agent, run_dir):
        if agent is not None and getattr(agent, 'aclose', None) is not None:
            try:
                await agent.aclose()
            except Exception:
                logger.warning('Agent cleanup failed for task %s', task_id)
        if run_dir is not None:
            registry = run_dir / 'sandbox_registry' / 'registry.json'
            if registry.exists():
                try:
                    from eulerflow.workspace.backend import DockerBackend
                    backend = DockerBackend(
                        artifacts_dir=run_dir / 'workspace' / 'artifacts',
                        traces_dir=run_dir / 'traces',
                        plan_file=run_dir / 'workspace' / 'plan' / 'plan.json',
                        registry_path=registry,
                        pre_run_ids=set(),
                    )
                    await asyncio.to_thread(backend.finalize)
                except Exception:
                    logger.warning('Sandbox artifact collection failed for task %s', task_id)

    @staticmethod
    def _iter_agent_states(log_file: Any) -> list[tuple[str, dict]]:
        """Read saved agent states or derive them from canonical trace events."""
        agent_states = getattr(log_file, "agent_states", None)
        if agent_states:
            out = []
            for name, entry in agent_states.items():
                state = entry.state if hasattr(entry, "state") else entry.get("state", {})
                out.append((name, state))
            return out
        events = getattr(log_file, "events", None)
        if events:
            from eulerflow.logging.task_tracer import project_events
            ev = [e.model_dump() if hasattr(e, "model_dump") else e for e in events]
            derived = project_events(ev, None)
            return [(name, entry["state"]) for name, entry in derived["agent_states"].items()]
        return []

    def get_task_progress(self, task_id: str) -> dict[str, Any]:
        """Get current progress from tracer."""
        tracer = self._task_tracers.get(task_id)
        if tracer is None:
            return {
                "current_turn": 0,
                "step_count": 0,
                "recent_logs": [],
                "messages": [],
            }

        try:
            with tracer._data_lock:
                for key, log_file in tracer._active_tasks.items():
                    step_logs = log_file.step_logs
                    agent_state_pairs = self._iter_agent_states(log_file)

                    # Skip root context entry which has step_logs but no agent_states
                    if not agent_state_pairs:
                        continue

                    current_turn = 0
                    for agent_name, state_data in agent_state_pairs:
                        message_history = state_data.get("message_history", [])
                        current_turn = max(
                            current_turn, (len(message_history) + 1) // 2
                        )

                    return {
                        "current_turn": current_turn,
                        "step_count": len(step_logs),
                        "recent_logs": [],
                        "messages": [],
                    }
        except Exception:
            logger.debug("Failed to retrieve task progress", exc_info=True)

        return {"current_turn": 0, "step_count": 0, "recent_logs": [], "messages": []}

    def get_task_events(self, task_id: str, since: int = 0) -> list[dict] | None:
        """Return canonical events (seq > ``since``) from the in-memory tracer.

        Picks the active-task entry that actually has content (the real task
        entry, not the empty root-context one), for live trajectory rendering.
        Returns ``None`` when the tracer is not in memory (caller falls back to
        disk). Used by ``GET /trajectory`` (since=0) and the ``/events`` SSE.
        """
        tracer = self._task_tracers.get(task_id)
        if tracer is None:
            return None
        try:
            with tracer._data_lock:
                chosen = None
                fallback = None
                for log_file in tracer._active_tasks.values():
                    if log_file.events or log_file.agent_states:
                        chosen = log_file
                        break
                    if log_file.step_logs and fallback is None:
                        fallback = log_file
                target = chosen or fallback
                if target is None:
                    return []
                out: list[dict] = []
                for e in target.events:
                    ev = e.model_dump() if hasattr(e, "model_dump") else dict(e)
                    if (ev.get("seq") or 0) > since:
                        out.append(ev)
                return out
        except Exception:
            logger.debug("Failed to get in-memory events for task %s", task_id, exc_info=True)
        return None

    def cancel_task(self, task_id: str) -> bool:
        """Cancel once; cleanup retains the execution slot until it finishes."""
        with self._control_lock:
            session = self.session_manager.get_task(task_id)
            if session is None:
                return False
            if session.status == 'cancelled':
                return True
            if session.status not in ('running', 'pending', 'paused'):
                return False
            self.session_manager.update_task(task_id, {
                'status': 'cancelled', 'error_message': 'Task cancelled by user'})
            active = self._task_loops.get(task_id)
            if active is not None and session.status != 'paused':
                loop, task = active
                loop.call_soon_threadsafe(task.cancel)
            return True

    def pause_task(self, task_id: str) -> bool:
        """Stop the current attempt or prevent a queued attempt from starting."""
        with self._control_lock:
            session = self.session_manager.get_task(task_id)
            if session is None or session.status not in ('running', 'pending', 'paused'):
                return False
            if session.status == 'paused':
                return True
            progress = self.get_task_progress(task_id)
            self.session_manager.update_task(task_id, {
                'status': 'paused', 'current_turn': progress.get('current_turn', 0),
                'step_count': progress.get('step_count', 0)})
            active = self._task_loops.get(task_id)
            if active is not None:
                loop, task = active
                loop.call_soon_threadsafe(task.cancel)
            return True

    def resume_task(self, task_id: str, task_description: str, config_path: str,
                    file_info: FileInfo | None = None) -> bool:
        """Restart a paused task only after its previous attempt has cleaned up."""
        with self._control_lock:
            session = self.session_manager.get_task(task_id)
            thread = self._running_tasks.get(task_id)
            if session is None or session.status != 'paused' or (thread is not None and thread.is_alive()):
                return False
            self.session_manager.update_task(task_id, {'status': 'pending'})
            self.submit_task(task_id, task_description, config_path, file_info)
            return True

    def is_task_running(self, task_id: str) -> bool:
        """Check if a task is currently running."""
        return task_id in self._running_tasks
