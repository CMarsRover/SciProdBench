# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Task execution utilities for benchmark evaluation."""

import asyncio
import atexit
import ctypes
import gc
import os
import random
import signal
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from typing import List, Optional

from omegaconf import DictConfig, OmegaConf

from miroflow.agents import BaseAgent
from miroflow.agents.errors import AgentRunFailure
from miroflow.llm import QuotaExhaustedError
from miroflow.logging.task_tracer import (
    TaskContextVar,
    get_tracer,
    reset_current_task_context_var,
    set_current_task_context_var,
)
from miroflow.reliability import (
    StepExecutionError,
    classify_exception,
    is_reliability_enabled,
)
from miroflow.benchmark.eval_utils import (
    AttemptResult,
    Evaluator,
    TaskResult,
    Task,
    STATUS_FAILED,
)

tracer = get_tracer()

# Global executor reference for cleanup
_global_executor: Optional[ProcessPoolExecutor] = None


def _set_pdeathsig():
    """
    Set PR_SET_PDEATHSIG so child process receives SIGTERM when parent dies.
    This is Linux-specific and ensures orphan processes are automatically killed.
    """
    if sys.platform == "linux":
        try:
            libc = ctypes.CDLL("libc.so.6", use_errno=True)
            PR_SET_PDEATHSIG = 1
            result = libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM, 0, 0, 0)
            if result != 0:
                pass  # Silently fail on error
        except Exception:
            pass  # Silently fail if not available


def _cleanup_executor():
    """Clean up the global executor and terminate all worker processes."""
    global _global_executor
    if _global_executor is not None:
        print("\n⚠️ Cleaning up worker processes...")
        try:
            # Cancel all pending futures
            _global_executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass

        # Force terminate remaining processes via executor's internal state
        try:
            if hasattr(_global_executor, "_processes") and _global_executor._processes:
                for pid, process in list(_global_executor._processes.items()):
                    try:
                        if process.is_alive():
                            process.terminate()
                    except Exception:
                        pass

                # Wait briefly for graceful termination
                time.sleep(0.5)

                # Force kill any remaining processes
                for pid, process in list(_global_executor._processes.items()):
                    try:
                        if process.is_alive():
                            process.kill()
                    except Exception:
                        pass
        except Exception:
            pass

        _global_executor = None
        print("✅ Worker processes cleaned up.")


_signal_received = False


def _signal_handler(signum, frame):
    """Handle termination signals by cleaning up executor (non-reentrant)."""
    global _signal_received
    if _signal_received:
        os._exit(128 + signum)
    _signal_received = True
    signal_name = signal.Signals(signum).name
    print(f"\n⚠️ Received {signal_name}, terminating workers...")
    _cleanup_executor()
    os._exit(128 + signum)


# Register cleanup handlers
atexit.register(_cleanup_executor)
if threading.current_thread() is threading.main_thread():
    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)


def _worker_signal_handler(signum, frame):
    """Handle signals in worker process by exiting gracefully."""
    sys.exit(128 + signum)


def _worker_initializer():
    """
    Initializer function called when each worker process starts.
    Sets up PR_SET_PDEATHSIG so worker dies when parent dies.
    """
    _set_pdeathsig()
    signal.signal(signal.SIGTERM, _worker_signal_handler)
    signal.signal(signal.SIGINT, _worker_signal_handler)


def _task_worker(task_dict, cfg_dict, pass_at_k, max_retry, exceed_max_turn_summary):
    """
    Worker function for ProcessPoolExecutor.
    Must be at module level for pickling.
    Runs a single task in a separate process.
    """
    import json

    from omegaconf import OmegaConf

    from miroflow.agents import build_agent_from_config
    from miroflow.logging.task_tracer import set_tracer
    from miroflow.benchmark.eval_utils import Evaluator, Task

    # Set up PR_SET_PDEATHSIG to auto-terminate when parent dies (Linux only)
    _set_pdeathsig()

    # Set up signal handlers for graceful termination
    signal.signal(signal.SIGTERM, _worker_signal_handler)
    signal.signal(signal.SIGINT, _worker_signal_handler)

    # Reconstruct config and task
    cfg = OmegaConf.create(cfg_dict)
    task = Task.from_dict(task_dict)

    # Set up tracer for this process
    set_tracer(cfg.output_dir)

    # Set plan file path before building agent so all MCP server subprocesses
    # (both main agent and lazily-started worker) inherit the correct path.
    os.environ["PLAN_FILE_PATH"] = str(
        Path(cfg.output_dir) / f"plan_{task.task_id}.json"
    )

    # Create agent in this process
    agent = build_agent_from_config(cfg)

    # Create evaluator with parse_func defined inline
    def parse_func(x: str) -> Task:
        data = json.loads(x)
        return Task(
            task_id=data["task_id"],
            task_question=data["task_question"],
            ground_truth=data["ground_truth"],
            file_path=data.get("file_path"),
            metadata=data.get("metadata", {}),
        )

    evaluator = Evaluator(cfg=cfg.benchmark, parse_func=parse_func)

    # Run in new event loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.set_exception_handler(lambda _loop, _context: None)  # Suppress warnings

    async def _run_and_close():
        # Tear down the agent's long-lived MCP session pool in the SAME loop+task
        # that opened it. anyio binds each stdio_client cancel scope to the
        # entering loop+task; closing it from a second run_until_complete() (a
        # different root task on this loop) raises "cancel scope in a different
        # task" and can leak the stdio subprocess. Sub-agents self-close in
        # run_as_mcp_tool; only the main agent's pool reaches here.
        try:
            return await run_single_task(
                cfg=cfg,
                agent=agent,
                task=task,
                pass_at_k=pass_at_k,
                max_retry=max_retry,
                evaluator=evaluator,
                exceed_max_turn_summary=exceed_max_turn_summary,
                prompt_manager=agent.prompt_manager
                if hasattr(agent, "prompt_manager")
                else None,
            )
        finally:
            close = getattr(agent, "aclose", None)
            if close is not None:
                try:
                    await close()
                except Exception:
                    pass

    try:
        result = loop.run_until_complete(_run_and_close())
        return result.to_dict()
    finally:
        loop.close()
        gc.collect()


def _build_exceed_max_turn_summary_text(
    summaries: List[str],
    prompt_manager=None,
) -> str:
    """Build summary text from list of exceed max turn summaries."""
    if not summaries:
        return ""

    if prompt_manager:
        header = prompt_manager.render_prompt(
            "exceed_max_turn_summary_header", context={}
        )
        footer = prompt_manager.render_prompt(
            "exceed_max_turn_summary_footer", context={}
        )
        items = []
        for i, summary in enumerate(summaries, 1):
            item = prompt_manager.render_prompt(
                "exceed_max_turn_summary_item",
                context={"attempt_number": i, "summary": summary},
            )
            items.append(item)
        return f"{header}\n{''.join(items)}\n{footer}"
    else:
        header = "=== Previous Attempts Analysis ===\n"
        header += (
            "The following summarizes what was tried before and why it did not work.\n"
        )
        header += (
            "Use this to guide a NEW approach. Avoid repeating the same mistakes.\n"
        )
        items = []
        for i, summary in enumerate(summaries, 1):
            items.append(f"[Attempt {i}]\n{summary}\n")
        footer = "=== End of Previous Attempts ===\n"
        footer += "Based on the above analysis, try a different approach.\n"
        return f"{header}\n{''.join(items)}\n{footer}"


def _attempt_log_target(
    cfg: DictConfig, task_id: str, attempt_id: int, retry_id: int
) -> tuple[Path, Optional[Path]]:
    """Resolve where this retry's task log lives — flat vs Path B run-dir.

    Path B is opt-in (D4 coexistence): when ``EULER_TRACES_DIR`` is set (single_task
    / batch / benchmark point it at a RunLayout / BatchTraceLayout traces dir),
    the tracer binds there and the consumer-facing ``log_path`` is that run dir
    (``load_task_log`` / ``update_meta`` accept a dir). Otherwise the legacy flat
    ``<output_dir>/task_<id>_attempt_N_retry_M.json`` monolith — byte-identical
    to the prior behaviour.
    """
    traces_dir = os.environ.get("EULER_TRACES_DIR", "").strip()
    if traces_dir:
        td = Path(traces_dir)
        return td.parent, td  # (run_dir for consumers, traces_dir to bind)
    flat = (
        Path(cfg.output_dir)
        / f"task_{task_id}_attempt_{attempt_id}_retry_{retry_id}.json"
    )
    return flat, None


def _load_resume_message_history(trace_path: str) -> list[dict] | None:
    """Load the last recoverable main-agent message_history from a Path B trace."""
    if not trace_path:
        return None
    try:
        from miroflow.logging.task_tracer import load_task_log

        data = load_task_log(Path(trace_path))
    except Exception as exc:
        print(f"    Resume trace load failed: {trace_path}: {exc}")
        return None

    agents = data.get("agent_states") or {}
    state = (agents.get("main_agent") or {}).get("state") or {}
    history = state.get("message_history")
    if not history:
        best = max(
            (
                ((entry.get("state") or {}).get("message_history") or [])
                for entry in agents.values()
                if isinstance(entry, dict)
            ),
            key=len,
            default=[],
        )
        history = best
    if not history:
        print(f"    Resume trace has no recoverable message_history: {trace_path}")
        return None
    return list(history)


async def run_single_retry(
    cfg: DictConfig,
    agent: BaseAgent,
    task: Task,
    attempt_id: int,
    retry_id: int,
    evaluator: Optional[Evaluator] = None,
    previous_summaries: Optional[List[str]] = None,
    prompt_manager=None,
    is_final_retry: bool = False,
) -> AttemptResult:
    """Execute a single retry within an attempt."""

    attempt_result = AttemptResult(task=task, attempt_id=attempt_id, retry_id=retry_id)

    log_path, traces_dir = _attempt_log_target(
        cfg, task.task_id, attempt_id, retry_id
    )
    task_context_var = TaskContextVar(
        task_id=task.task_id,
        attempt_id=attempt_id,
        retry_id=retry_id,
    )
    token = set_current_task_context_var(task_context_var)
    tracer = get_tracer()
    # Path B: bind the run's traces dir BEFORE start() so the three append-only
    # files are written instead of the flat monolith.
    if traces_dir is not None:
        tracer.bind_run_dir(traces_dir)

    used_exceed_max_turn_summaries = bool(previous_summaries)
    previous_retry_ids = list(range(retry_id)) if previous_summaries else []

    tracer.update_task_meta(
        patch={
            "task_id": task.task_id,
            "attempt_id": attempt_id,
            "retry_id": retry_id,
            "task_description": task.task_question,
            "task_file_name": task.file_path or "",
            "ground_truth": task.ground_truth,
            "used_exceed_max_turn_summaries": used_exceed_max_turn_summaries,
            "previous_retry_ids": previous_retry_ids,
        }
    )

    task_description = task.task_question
    resume_trace = ""
    resume_message_history = None
    if attempt_id == 1 and retry_id == 0:
        resume_trace = str((task.metadata or {}).get("_resume_trace_dir", "") or "")
        resume_message_history = _load_resume_message_history(resume_trace)
        if resume_message_history:
            tracer.update_task_meta(
                patch={
                    "resumed_from_trace": resume_trace,
                    "resumed_message_count": len(resume_message_history),
                }
            )
            print(
                "    Resuming from trace "
                f"{resume_trace} ({len(resume_message_history)} messages)"
            )
    if previous_summaries:
        summary_text = _build_exceed_max_turn_summary_text(
            previous_summaries, prompt_manager
        )
        task_description = f"{task.task_question}\n\n{summary_text}"
        attempt_result.used_exceed_max_turn_summaries = previous_summaries

    tracer.start()
    try:
        run_ctx = {
            "task_description": task_description,
            "task_file_name": task.file_path or "",
            "is_final_retry": is_final_retry,
        }
        if resume_message_history:
            run_ctx["message_history"] = resume_message_history
            run_ctx["resume_trace_dir"] = resume_trace
            if (task.metadata or {}).get("_resume_trace_seeded"):
                run_ctx["trace_seeded"] = True
        response = await agent.run(run_ctx)

        attempt_result.update_from_response(response, log_path)
        tracer.update_task_meta(
            patch={
                "final_boxed_answer": attempt_result.model_boxed_answer,
                "is_valid_box": attempt_result.is_valid_box,
                "exceed_max_turn_summary": attempt_result.exceed_max_turn_summary,
            }
        )

        if evaluator is not None:
            attempt_result = await evaluator.verify_attempt_result(
                task, attempt_id, attempt_result
            )
            tracer.update_task_meta(
                patch={
                    "judge_result": attempt_result.judge_result,
                    "verifier_name": attempt_result.verifier_name,
                }
            )

        tracer.finish(status="completed")
    except QuotaExhaustedError as e:
        # Quota/balance exhausted: don't swallow as a normal failure — re-raise so
        # run_single_task can tag the TaskResult and the batch can stop.
        attempt_result.status = STATUS_FAILED
        attempt_result.error_message = f"QUOTA_EXHAUSTED[{e.source}]: {e}"
        attempt_result.log_path = log_path
        print(f"    Quota exhausted in attempt {attempt_id} retry {retry_id}: {e}")
        tracer.finish(status="failed", error=str(e))
        raise
    except StepExecutionError as e:
        # Reliability failures have already consumed their bounded step retries.
        # Re-raise so task-level retry loops cannot continue on invalid state.
        attempt_result.status = STATUS_FAILED
        attempt_result.error_message = str(e)
        attempt_result.log_path = log_path
        print(f"    Reliability failure in attempt {attempt_id} retry {retry_id}: {e}")
        tracer.finish(status="failed", error=str(e))
        raise
    except AgentRunFailure as e:
        attempt_result.status = STATUS_FAILED
        attempt_result.error_message = str(e)
        attempt_result.log_path = log_path
        print(f"    Agent failure in attempt {attempt_id} retry {retry_id}: {e}")
        tracer.finish(status="failed", error=str(e))
        if is_reliability_enabled():
            # The agent/middleware already consumed its local correction budget.
            raise
    except Exception as e:
        attempt_result.status = STATUS_FAILED
        attempt_result.log_path = log_path
        if is_reliability_enabled():
            # Unknown/unwrapped failures are unsafe to retry at task scope.
            classification = classify_exception(e)
            safe_error = f"{type(e).__name__}:{classification.kind.value}"
            attempt_result.error_message = safe_error
            print(
                f"    Error in attempt {attempt_id} retry {retry_id}: {safe_error}"
            )
            tracer.finish(status="failed", error=safe_error)
            raise
        attempt_result.error_message = str(e)
        print(f"    Error in attempt {attempt_id} retry {retry_id}: {e}")
        tracer.finish(status="failed", error=str(e))
    finally:
        reset_current_task_context_var(token)

    return attempt_result


async def run_single_task(
    cfg: DictConfig,
    agent: BaseAgent,
    task: Task,
    pass_at_k: int = 1,
    max_retry: int = 1,
    evaluator: Optional[Evaluator] = None,
    exceed_max_turn_summary: bool = False,
    prompt_manager=None,
) -> TaskResult:
    """Run a single task with pass@k attempts and retry logic.

    Args:
        cfg: Configuration object.
        agent: The agent to run.
        task: The task to execute.
        pass_at_k: Number of attempts (outer loop, stops on correct answer).
        max_retry: Number of retries per attempt (inner loop, stops on valid_box).
        evaluator: Optional evaluator for judging correctness.
        exceed_max_turn_summary: Whether to generate failure summaries for retries.
        prompt_manager: Optional prompt manager for rendering templates.

    Returns:
        TaskResult containing all attempts and final status.
    """

    print(
        f"Processing task {task.task_id} with pass@{pass_at_k}, max_retry={max_retry}"
    )

    result = TaskResult(task=task)
    found_correct = False

    try:
        for attempt_id in range(1, pass_at_k + 1):
            print(f"  Attempt {attempt_id}/{pass_at_k} for task {task.task_id}")
            result.total_attempts = attempt_id

            collected_summaries: List[str] = []

            for retry_id in range(max_retry):
                print(f"    Retry {retry_id}/{max_retry - 1}")
                result.total_retries += 1

                # Check if this is the final retry (no more chances after this)
                is_final_retry = retry_id == max_retry - 1

                current_summaries = (
                    collected_summaries if exceed_max_turn_summary else None
                )

                retry_result = await run_single_retry(
                    cfg=cfg,
                    agent=agent,
                    task=task,
                    attempt_id=attempt_id,
                    retry_id=retry_id,
                    evaluator=evaluator,
                    previous_summaries=current_summaries,
                    prompt_manager=prompt_manager,
                    is_final_retry=is_final_retry,
                )

                result.update_with_attempt(retry_result)

                if evaluator is None and retry_result.status != STATUS_FAILED:
                    print(f"    Got completed output at retry {retry_id}")
                    break

                if retry_result.is_valid_box:
                    print(f"    Got valid box at retry {retry_id}")

                    if retry_result.is_correct:
                        found_correct = True
                        print("    Answer is CORRECT!")
                    break

                if (
                    exceed_max_turn_summary
                    and retry_id < max_retry - 1
                    and retry_result.exceed_max_turn_summary
                ):
                    collected_summaries.append(retry_result.exceed_max_turn_summary)
                    print(f"    Collected summary #{len(collected_summaries)}")

            if found_correct:
                print(f"  Found correct answer at attempt {attempt_id}")
                break

    except QuotaExhaustedError as e:
        # Tag with the QUOTA_EXHAUSTED prefix so run_eval_batch can detect it and
        # stop the whole batch (vs. burning the remaining tasks on dead quota).
        result.status = STATUS_FAILED
        result.error_message = f"QUOTA_EXHAUSTED[{e.source}]: {e}"
        print(f"Quota exhausted processing task {task.task_id}: {e}")

    except StepExecutionError as e:
        # A failed step is terminal for this task. Permanent resource failures
        # additionally carry a batch-stopping prefix for the parent process.
        prefix = "RESOURCE_UNAVAILABLE" if e.classification.opens_circuit else "STEP_FAILED"
        resource = e.resource or "unknown"
        result.status = STATUS_FAILED
        result.error_message = (
            f"{prefix}[{e.classification.kind.value}][{resource}]: {e}"
        )
        print(f"Reliability failure processing task {task.task_id}: {e}")

    except AgentRunFailure as e:
        classification = classify_exception(e)
        result.status = STATUS_FAILED
        result.error_message = (
            f"STEP_FAILED[{classification.kind.value}][agent]: {e}"
        )
        print(f"Agent failure processing task {task.task_id}: {e}")

    except Exception as e:
        result.status = STATUS_FAILED
        if is_reliability_enabled():
            classification = classify_exception(e)
            prefix = (
                "RESOURCE_UNAVAILABLE"
                if classification.opens_circuit
                else "STEP_FAILED"
            )
            result.error_message = (
                f"{prefix}[{classification.kind.value}][task]: {type(e).__name__}"
            )
            print(
                f"Error processing task {task.task_id}: "
                f"{type(e).__name__}:{classification.kind.value}"
            )
        else:
            result.error_message = str(e)
            print(f"Error processing task {task.task_id}: {e}")

    finally:
        result.pass_at_k_success = found_correct

        if evaluator:
            result.judge_result = (
                "PASS_AT_K_SUCCESS" if found_correct else "PASS_AT_K_FAILED"
            )
            status_icon = "✅ SUCCESS" if found_correct else "❌ FAILED"
            print(f"    Pass@{pass_at_k} result: {status_icon}")

        print(f"Task {task.task_id} completed with {len(result.attempts)} retries")

    return result


def run_tasks(
    cfg: DictConfig,
    agent: BaseAgent,
    tasks: List[Task],
    evaluator: Optional[Evaluator] = None,
    max_concurrent: int = 3,
    pass_at_k: int = 1,
    max_retry: int = 1,
    exceed_max_turn_summary: bool = False,
    prompt_manager=None,
) -> List[TaskResult]:
    """Run multiple tasks in parallel using ProcessPoolExecutor.

    Each task runs in a separate process with its own agent and evaluator,
    bypassing Python's GIL for true parallelism.

    Signal handling ensures worker processes are terminated when the main
    process receives SIGTERM or SIGINT. On Linux, PR_SET_PDEATHSIG ensures
    workers automatically die when parent process dies (handles kill -9).
    """
    global _global_executor

    print(
        f"Running inference on {len(tasks)} tasks with max_concurrent={max_concurrent} (multiprocessing)"
    )
    print(f"  pass@k={pass_at_k}, max_retry={max_retry}")

    # Serialize config for passing to worker processes
    cfg_dict = OmegaConf.to_container(cfg, resolve=True)

    # Shuffle tasks to avoid order bias and improve balancing
    shuffled_tasks = tasks.copy()
    random.shuffle(shuffled_tasks)

    # Prepare worker arguments
    worker_args = [
        (task.to_dict(), cfg_dict, pass_at_k, max_retry, exceed_max_turn_summary)
        for task in shuffled_tasks
    ]

    results_dict = {}

    try:
        # Create executor with initializer to set PR_SET_PDEATHSIG in each worker
        # Use 'forkserver' context on Linux to avoid deadlocks caused by 'fork'
        # when workers use asyncio + subprocess-heavy code (MCP servers).
        # PR_SET_PDEATHSIG is set in _worker_initializer, which works with forkserver.
        mp_context = get_context("forkserver") if sys.platform == "linux" else None
        _global_executor = ProcessPoolExecutor(
            max_workers=max_concurrent,
            mp_context=mp_context,
            initializer=_worker_initializer,
        )

        future_to_task_id = {
            _global_executor.submit(_task_worker, *args): args[0]["task_id"]
            for args in worker_args
        }

        for future in as_completed(future_to_task_id):
            task_id = future_to_task_id[future]

            try:
                result_dict = future.result()
                result = TaskResult.from_dict(result_dict)
                results_dict[task_id] = result
                print(
                    f"Progress: {len(results_dict)}/{len(shuffled_tasks)} tasks completed"
                )
            except Exception as e:
                print(f"Exception in task {task_id}: {e}")
                # Create error result
                task_dict = next(
                    a[0] for a in worker_args if a[0]["task_id"] == task_id
                )
                error_result = TaskResult(task=Task.from_dict(task_dict))
                error_result.status = STATUS_FAILED
                error_result.error_message = str(e)
                results_dict[task_id] = error_result

    except KeyboardInterrupt:
        print("\n⚠️ Received interrupt, terminating workers...")
        _cleanup_executor()
        raise
    finally:
        # Clean shutdown
        if _global_executor:
            try:
                _global_executor.shutdown(wait=True, cancel_futures=False)
            except Exception:
                pass
            _global_executor = None

    # Sort results by original task order
    task_id_to_index = {task.task_id: i for i, task in enumerate(tasks)}
    results = [
        results_dict[task.task_id]
        for task in shuffled_tasks
        if task.task_id in results_dict
    ]
    results.sort(key=lambda r: task_id_to_index.get(r.task.task_id, len(tasks)))

    return results
