# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Agent execution inside a detached runner."""

import asyncio
import logging
import os
import traceback
import uuid
from datetime import datetime, timezone, timedelta

CST = timezone(timedelta(hours=8))
from typing import Any

from ..core.config import AppConfig
from ..core.session_manager import SessionManager
from ..models.task import FileInfo

logger = logging.getLogger(__name__)


def _session_result(task_result: Any) -> dict[str, Any]:
    response = task_result.model_response
    summary = (response.get("summary") or "") if isinstance(response, dict) else ""
    answer = task_result.model_boxed_answer or ""
    if not answer.strip():
        answer = summary
    error = task_result.error_message or None
    if not error and not answer.strip():
        error = "任务未返回最终答案或摘要，请检查运行日志。"
    if not error and task_result.status not in ("completed", "result_judged"):
        error = f"任务未成功完成（{task_result.status}），请检查运行日志。"
    return {
        "status": "failed" if error else "completed",
        "error_message": error,
        "final_answer": answer,
        "summary": summary,
    }


class TaskExecutor:
    """Own one agent, tracer and sandbox lifecycle per runner."""

    def __init__(self, config: AppConfig, session_manager: SessionManager):
        self.config = config
        self.session_manager = session_manager
        self._task_tracers: dict[str, Any] = {}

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
        sandbox_directory = None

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

            os.environ["EULERFLOW_RETRY_LOG"] = str(output_dir / "retries.jsonl")
            os.environ.setdefault("LLM_CALL_TIMEOUT", "300")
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
                sandbox_directory = output_dir
                task_description = await asyncio.to_thread(
                    sandbox_prep.prepare_run,
                    output_dir,
                    task_description,
                    file_info.absolute_file_path if file_info else None,
                )
                file_info = None

            from .checkpoint import Checkpoint
            checkpoint = Checkpoint(self.session_manager.sessions_dir / ".runtime" / task_id,
                                    output_dir, sandbox_directory is not None)
            await asyncio.to_thread(checkpoint.prepare)
            agent = build_agent_from_config(cfg=cfg)
            agent.turn_checkpoint = checkpoint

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

            if sandbox_directory:
                await asyncio.to_thread(sandbox_prep.finish_run, sandbox_directory)
                sandbox_directory = None
            # Guard: don't overwrite cancelled/paused status set from outside
            current = self.session_manager.get_task(task_id)
            if current and current.status not in ("cancelled", "paused"):
                result = _session_result(task_result)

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
                        status=result["status"],
                        full_answer=result["final_answer"],
                        model_info=model_info,
                        error_message=result["error_message"],
                    )
                    logger.info("Report saved: %s", output_dir / f"report_{task_id}.md")
                except Exception:
                    logger.debug("Failed to save report", exc_info=True)

                self.session_manager.update_task(task_id, result)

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
            if sandbox_directory:
                await asyncio.to_thread(sandbox_prep.finish_run, sandbox_directory)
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
            self._task_tracers.pop(task_id, None)

    def get_task_progress(self, task_id: str) -> dict[str, int]:
        tracer = self._task_tracers.get(task_id)
        if tracer:
            with tracer._data_lock:
                for log in tracer._active_tasks.values():
                    if log.task_meta.task_id == task_id:
                        turns = sum(1 for event in log.events
                                    if event.agent == "main_agent" and event.kind == "message"
                                    and (event.payload or {}).get("role") == "assistant")
                        return {"current_turn": turns, "step_count": len(log.step_logs)}
        return {"current_turn": 0, "step_count": 0}
