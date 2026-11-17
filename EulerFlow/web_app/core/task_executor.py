# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Background task execution for agent runs."""

import asyncio
import logging
import os
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
from typing import Any

from ..core.config import AppConfig
from ..core.session_manager import SessionManager
from ..models.task import FileInfo

logger = logging.getLogger(__name__)


class TaskExecutor:
    """Executes agent tasks in background threads."""

    def __init__(self, config: AppConfig, session_manager: SessionManager):
        self.config = config
        self.session_manager = session_manager
        self.executor = ThreadPoolExecutor(max_workers=config.max_concurrent_tasks)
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
        self._running_tasks[task_id] = thread
        thread.start()

    def _run_task_sync(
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
            from miroflow.agents import build_agent_from_config
            from miroflow.logging.task_tracer import get_tracer

            self.session_manager.update_task(task_id, {"status": "running"})

            timestamp = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
            run_id = str(uuid.uuid4())[:8]
            output_dir = self.config.logs_dir / f"{timestamp}_{run_id}"
            output_dir.mkdir(parents=True, exist_ok=True)

            os.environ["PLAN_FILE_PATH"] = str(output_dir / "plan.json")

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

            # Review harness on the web app's local task container: give the task
            # a fresh /app with the uploaded data in /app/data (what Harbor does
            # for a trial). The data is then in the container, not a local path.
            from . import sandbox_prep

            if sandbox_prep.enabled(cfg):
                task_description = await asyncio.to_thread(
                    sandbox_prep.prepare,
                    task_description,
                    file_info.absolute_file_path if file_info else None,
                )
                file_info = None

            agent = build_agent_from_config(cfg=cfg)

            from miroflow.benchmark.task_runner import run_single_task as _run_single_task
            from miroflow.benchmark.eval_utils import Task as BenchmarkTask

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
                        from miroflow.billing.tracker import format_billing_summary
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
                    from miroflow.utils.report_utils import save_task_report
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
                error_msg = f"{e!s}\n{traceback.format_exc()}"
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
            # Tear down the agent's MCP session pool (no-op when
            # MCP_USE_SESSION_POOL is off). Sub-agents close their own pools
            # inside ``run_as_mcp_tool``; only the main agent's pool
            # outlives ``_run_single_task`` here.
            agent_local = locals().get("agent")
            if agent_local is not None:
                close = getattr(agent_local, "aclose", None)
                if close is not None:
                    try:
                        await close()
                    except Exception:
                        logger.debug("agent.aclose failed", exc_info=True)
            if task_id in self._running_tasks:
                del self._running_tasks[task_id]
            if task_id in self._task_tracers:
                del self._task_tracers[task_id]

    @staticmethod
    def _iter_agent_states(log_file: Any) -> list[tuple[str, dict]]:
        """Return [(agent_name, state_dict)] for a log file.

        Uses the in-memory ``agent_states`` when present (P0/P1 dual-write —
        zero overhead). Under event-sourced mode (P2) where ``agent_states`` is
        no longer materialised, derives it from the event stream so the live
        web view keeps working unchanged.
        """
        agent_states = getattr(log_file, "agent_states", None)
        if agent_states:
            out = []
            for name, entry in agent_states.items():
                state = entry.state if hasattr(entry, "state") else entry.get("state", {})
                out.append((name, state))
            return out
        events = getattr(log_file, "events", None)
        if events:
            from miroflow.logging.task_tracer import project_events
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
                    messages = []
                    for agent_name, state_data in agent_state_pairs:
                        message_history = state_data.get("message_history", [])
                        current_turn = max(
                            current_turn, (len(message_history) + 1) // 2
                        )
                        for msg in self._format_messages(message_history):
                            msg["agent_name"] = agent_name
                            messages.append(msg)

                    recent_logs = (
                        self._format_recent_logs(step_logs[-30:]) if step_logs else []
                    )

                    return {
                        "current_turn": current_turn,
                        "step_count": len(step_logs),
                        "recent_logs": recent_logs,
                        "messages": messages,
                    }
        except Exception:
            logger.debug("Failed to retrieve task progress", exc_info=True)

        return {"current_turn": 0, "step_count": 0, "recent_logs": [], "messages": []}

    def _format_recent_logs(self, logs: list[dict]) -> list[dict]:
        """Format and filter logs to show relevant tool call and LLM information."""
        formatted = []
        for log in logs:
            log_type = log.get("type", "")

            if (
                "tool" in log_type.lower()
                or log.get("tool_name")
                or log.get("server_name")
            ):
                formatted.append(
                    {
                        "type": "tool_call",
                        "tool_name": log.get("tool_name", ""),
                        "server_name": log.get("server_name", ""),
                        "input": self._truncate_output(
                            log.get("input") or log.get("arguments") or log.get("args")
                        ),
                        "output": self._truncate_output(
                            log.get("output") or log.get("result") or log.get("content")
                        ),
                    }
                )
            elif "llm" in log_type.lower() or log.get("model") or log.get("prompt"):
                formatted.append(
                    {
                        "type": "llm_call",
                        "model": log.get("model", ""),
                        "input": self._truncate_output(
                            log.get("prompt") or log.get("input") or log.get("messages")
                        ),
                        "output": self._truncate_output(
                            log.get("response")
                            or log.get("output")
                            or log.get("content")
                        ),
                    }
                )
            elif log_type in ("span_start", "span_end"):
                path = log.get("path", "")
                if any(
                    x in path.lower()
                    for x in ["tool", "search", "read", "llm", "agent", "mcp"]
                ):
                    formatted.append(
                        {
                            "type": log_type,
                            "path": path,
                            "name": path.split("/")[-1] if path else "",
                        }
                    )
            elif any(
                key in log
                for key in ["tool_name", "server_name", "tool_call", "model", "prompt"]
            ):
                formatted.append(log)

        return formatted[-15:]

    def _format_messages(self, messages: list[dict]) -> list[dict]:
        """Format message history for display."""
        formatted = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")

            if isinstance(content, list):
                text_parts = []
                for item in content:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                        elif item.get("type") == "thinking":
                            thinking_text = item.get("thinking", "")
                            if thinking_text:
                                text_parts.append(f"<think>{thinking_text}</think>")
                        elif item.get("type") == "tool_result":
                            tool_content = item.get("content", "")
                            if isinstance(tool_content, str):
                                text_parts.append(tool_content)
                            else:
                                text_parts.append(str(tool_content))
                        elif item.get("type") == "tool_use":
                            text_parts.append(f"[Tool Call: {item.get('name', '')}]")
                    elif isinstance(item, str):
                        text_parts.append(item)
                content = "\n".join(text_parts)
            elif not isinstance(content, str):
                content = str(content)

            formatted.append({"role": role, "content": content})

        return formatted

    def _truncate_output(self, output: Any) -> Any:
        """Truncate long output strings."""
        if output is None:
            return None
        if isinstance(output, str) and len(output) > 1000:
            return output[:1000] + "... (truncated)"
        return output

    def get_task_events(self, task_id: str, since: int = 0) -> list[dict] | None:
        """Return canonical events (seq > ``since``) from the in-memory tracer.

        Picks the active-task entry that actually has content (the real task
        entry, not the empty root-context one), mirroring ``get_task_logs_data``.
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

    def get_task_logs_data(self, task_id: str) -> dict | None:
        """Return live tracer data from memory for the debug view.

        Skips the root context entry (no agent_states) and returns the first
        real task entry.  Returns None if the tracer is not in memory.
        """
        tracer = self._task_tracers.get(task_id)
        if tracer is None:
            return None
        try:
            from miroflow.logging.task_tracer import ensure_legacy_shape

            with tracer._data_lock:
                # Prefer the entry that has content (the real task entry), whether
                # stored as legacy agent_states or as the canonical event stream.
                # Fall back to the first entry with any step_logs.
                fallback: dict | None = None
                for log_file in tracer._active_tasks.values():
                    if log_file.agent_states or log_file.events:
                        return ensure_legacy_shape(log_file.model_dump())
                    if log_file.step_logs and fallback is None:
                        fallback = log_file.model_dump()
                return ensure_legacy_shape(fallback) if fallback else None
        except Exception:
            logger.debug("Failed to get in-memory logs for task %s", task_id, exc_info=True)
        return None

    def cancel_task(self, task_id: str) -> bool:
        """Cancel a running task via asyncio cancellation."""
        in_loops = task_id in self._task_loops
        in_threads = task_id in self._running_tasks

        if in_loops or in_threads:
            self.session_manager.update_task(
                task_id,
                {
                    "status": "cancelled",
                    "error_message": "Task cancelled by user",
                },
            )

        if in_loops:
            loop, task = self._task_loops[task_id]
            loop.call_soon_threadsafe(task.cancel)
            return True

        return bool(in_threads)

    def pause_task(self, task_id: str) -> bool:
        """Pause a running task: save current progress then cancel execution."""
        if task_id not in self._task_loops:
            return False

        # Save current progress before cancelling (counters only; trajectory
        # content is derived from the on-disk event stream, not the session).
        progress = self.get_task_progress(task_id)
        self.session_manager.update_task(
            task_id,
            {
                "status": "paused",
                "current_turn": progress.get("current_turn", 0),
                "step_count": progress.get("step_count", 0),
            },
        )

        # Send cancellation signal — _run_task will re-raise CancelledError
        loop, task = self._task_loops[task_id]
        loop.call_soon_threadsafe(task.cancel)
        return True

    def resume_task(
        self,
        task_id: str,
        task_description: str,
        config_path: str,
        file_info: FileInfo | None = None,
    ) -> bool:
        """Resume a paused task by starting a new execution."""
        session = self.session_manager.get_task(task_id)
        if not session or session.status != "paused":
            return False

        self.session_manager.update_task(task_id, {"status": "pending"})
        self.submit_task(task_id, task_description, config_path, file_info)
        return True

    def is_task_running(self, task_id: str) -> bool:
        """Check if a task is currently running."""
        return task_id in self._running_tasks
