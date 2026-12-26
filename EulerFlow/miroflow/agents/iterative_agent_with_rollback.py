# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Iterative Agent with tool calling and middleware-driven execution pipeline.

Rollback, duplicate detection, and dynamic context injection are handled by
the configurable middleware chain rather than being hardcoded in this loop.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Callable, Awaitable

from omegaconf import DictConfig, OmegaConf

from miroflow.logging.task_tracer import get_tracer
from miroflow.llm.base import ContextLimitError

from miroflow.registry import register, ComponentType
from miroflow.agents.base import BaseAgent
from miroflow.agents.context import AgentContext
from miroflow.agents.sequential_agent import SequentialAgent
from miroflow.plan.schema import plan_file_path

AgentCaller = Callable[[str, dict], Awaitable[str]]


async def _run_result_hooks(
    middleware: list, calls: list, results: list, session: dict
) -> list:
    """Run after_tool_call on each (call_id, result), then after_tool_calls_batch."""
    processed = []
    for call_id, result in results:
        call = next((c for c in calls if c.get("id") == call_id), {})
        for mw in middleware:
            result = await mw.after_tool_call(call, result, session)
        processed.append((call_id, result))
    for mw in middleware:
        await mw.after_tool_calls_batch(calls, processed, session)
    return processed


@register(ComponentType.AGENT, "IterativeAgentWithToolAndRollback")
class IterativeAgentWithToolAndRollback(BaseAgent):
    """Iterative agent with tool calling and pluggable middleware pipeline."""

    def __init__(self, cfg: DictConfig):
        super().__init__(cfg=cfg)

        self.input_processor = SequentialAgent(
            modules=[
                self.create_sub_module(module_cfg)
                for module_cfg in self.cfg.get("input_processor", [])
            ]
        )
        self.output_processor = SequentialAgent(
            modules=[
                self.create_sub_module(module_cfg)
                for module_cfg in self.cfg.get("output_processor", [])
            ]
        )

        self.verbose = self.cfg.get("verbose", False)

        # Tool call counts for billing summary {server::tool: count}
        self._tool_calls: dict[str, int] = {}

        # Backward compat: old yaml uses max_consecutive_rollbacks / max_duplicate_rollbacks
        # directly on the agent. If the `middleware:` key is entirely ABSENT, silently inject
        # the equivalent middleware so existing configs keep working without modification.
        # An EXPLICIT `middleware: []` (or any explicit list) is respected as-is — declaring an
        # empty list is the supported way to run with zero middleware (e.g. ablation baselines).
        if "middleware" not in cfg:
            from miroflow.middleware.rollback import RollbackMiddleware
            from miroflow.middleware.duplicate_detection import DuplicateDetectionMiddleware
            self.middleware = [
                RollbackMiddleware(OmegaConf.create({
                    "max_consecutive": int(cfg.get("max_consecutive_rollbacks", 5)),
                })),
                DuplicateDetectionMiddleware(OmegaConf.create({
                    "max_duplicate_rollbacks": int(cfg.get("max_duplicate_rollbacks", 3)),
                })),
            ]

    def _aggregate_sub_agent_stats(self, sub_agent) -> None:
        """Roll sub-agent LLM token counts and tool calls up into this agent."""
        if hasattr(sub_agent, "llm_client") and hasattr(self, "llm_client"):
            for key in ("prompt_tokens", "completion_tokens", "cached_tokens"):
                self.llm_client.total_tokens[key] += (
                    sub_agent.llm_client.total_tokens.get(key, 0)
                )
        if hasattr(sub_agent, "_tool_calls"):
            for tool_key, count in sub_agent._tool_calls.items():
                self._tool_calls[tool_key] = self._tool_calls.get(tool_key, 0) + count

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        tracer = get_tracer()
        tracer.save_agent_states(self.name, states={"input_ctx": ctx})
        # The framework's own copy of the task: what an independent reviewer of a
        # sub-agent's work is briefed with (never a delegating model's paraphrase).
        if ctx.get("message_history") is None:
            self._task_description = ctx.get("task_description")

        if ctx.get("message_history") is None:
            input_processor_output = await self.input_processor.run(
                AgentContext(
                    **ctx,
                    mcp_server_definitions=self.mcp_server_definitions,
                    worker_continuation=bool(self.cfg.get("worker_continuation", False)),
                )
            )
            initial_user_message = input_processor_output.get("initial_user_message")
            system_prompt = input_processor_output.get("system_prompt")
            if system_prompt is None or initial_user_message is None:
                raise ValueError("system_prompt and initial_user_message are required")
            message_history = [{"role": "user", "content": initial_user_message}]
        else:
            # Resumed run (e.g. continue_subtask): reuse the stored system prompt.
            message_history = ctx["message_history"]
            system_prompt = ctx.get("system_prompt") or ""
        self.last_system_prompt = system_prompt

        turn_count = 0
        max_turns = self.cfg.get("max_turns", -1)
        # Default True keeps existing yaml (max_turns is a hard stop). False:
        # log a warning at max_turns and keep going until the model stops
        # calling tools or the context budget trips.
        stop_on_max_turns = bool(self.cfg.get("stop_on_max_turns", True))
        warned_max_turns = False
        task_failed = False
        reached_limit = False

        # Pre-render summary prompt for proactive context limit checking
        _summary_prompt_for_context_check = ""
        if self.llm_client.max_context_length > 0:
            try:
                _summary_prompt_for_context_check = self.prompt_manager.render_prompt(
                    "summarize_prompt",
                    context=dict(
                        task_description=ctx.get("task_description", ""),
                        task_failed=False,
                    ),
                )
            except Exception:
                _summary_prompt_for_context_check = ""

        # plan_file is still needed by the output_processor (WorkerLastMessageExtractor)
        plan_file = plan_file_path(self.cfg.get("plan_file") or "")

        # Per-run middleware state — isolated between tasks.
        # Inject llm_client so MetricsMiddleware can read token counts and pricing.
        from miroflow.middleware.metrics import LLM_CLIENT_SESSION_KEY
        middleware_session: dict = {LLM_CLIENT_SESSION_KEY: self.llm_client}
        for mw in self.middleware:
            await mw.on_run_start(ctx, middleware_session)

        checkpoint = getattr(self, "turn_checkpoint", None)
        if checkpoint:
            turn_count = checkpoint.restore(self.middleware, middleware_session, message_history, self)
            if turn_count:
                tracer.save_agent_states(self.name, states={"message_history": message_history})

        finished_normally = False
        while True:
            if stop_on_max_turns and max_turns != -1 and turn_count >= max_turns:
                break
            turn_count += 1
            if (
                not stop_on_max_turns
                and max_turns != -1
                and turn_count == max_turns
                and not warned_max_turns
            ):
                warned_max_turns = True
                msg = (
                    f"[WARN] Reached max_turns={max_turns}; continuing "
                    "(stop_on_max_turns=false)"
                )
                tracer.log(msg)
                print(msg)

            if self.verbose:
                print(f"\n{'='*60}")
                cap = (
                    f"warn_at={max_turns}"
                    if (not stop_on_max_turns and max_turns != -1)
                    else f"max_turns={max_turns}"
                )
                print(f"[{self.name}] [Turn {turn_count}] Starting ({cap})")
                print(f"{'='*60}")

            # ── before_llm_call middleware chain ──────────────────────────────
            effective_system_prompt = system_prompt
            for mw in self.middleware:
                if self.verbose:
                    print(
                        f"[Turn {turn_count}] before_llm_call: "
                        f"{mw.__class__.__name__}"
                    )
                effective_system_prompt = await mw.before_llm_call(
                    effective_system_prompt, message_history, middleware_session
                )

            # ── LLM call ──────────────────────────────────────────────────────
            try:
                timeout_s = float(
                    os.environ.get(
                        "LLM_CALL_TIMEOUT",
                        self.cfg.get("llm_call_timeout", "0"),
                    )
                )
                if self.verbose:
                    print(
                        f"[Turn {turn_count}] Calling LLM: "
                        f"{self.llm_client.model_name} "
                        f"(request_timeout={self.llm_client.request_timeout:g}s, "
                        f"total_timeout={timeout_s:g}s)"
                    )
                tracer.log(
                    f"Turn {turn_count}: calling LLM "
                    f"{self.llm_client.__class__.__name__}({self.llm_client.model_name})"
                )
                tracer.flush()
                async def request():
                    call = self.llm_client.create_message(
                        system_prompt=effective_system_prompt,
                        message_history=message_history,
                        tool_definitions=self.tool_definitions,
                    )
                    return await asyncio.wait_for(call, timeout_s) if timeout_s > 0 else await call

                if self.name.endswith("-worker") and os.getenv("EULERFLOW_RETRY_LOG"):
                    from .worker_retry import retry_request
                    llm_output = await retry_request(request, self.name, turn_count)
                else:
                    llm_output = await request()
            except ContextLimitError:
                tracer.log(
                    f"ContextLimitError caught at turn {turn_count}, "
                    f"breaking to generate summary"
                )
                reached_limit = True
                break
            except asyncio.TimeoutError:
                tracer.log(
                    f"LLM call timed out at turn {turn_count}",
                    level="ERROR",
                    data={"timeout_s": timeout_s},
                )
                tracer.flush()
                raise

            if self.verbose:
                # usage lives on the raw SDK response, not on LLMOutput itself.
                # (Reading llm_output.usage always returned None → misleading
                # "no usage info" even though tokens were being accounted.)
                _raw = getattr(llm_output, "raw_response", None)
                usage = getattr(_raw, "usage", None)
                if usage:
                    print(
                        f"[Turn {turn_count}] LLM returned | "
                        f"prompt_tokens={getattr(usage, 'prompt_tokens', '?')}, "
                        f"completion_tokens={getattr(usage, 'completion_tokens', '?')}"
                    )
                else:
                    print(f"[Turn {turn_count}] LLM returned (no usage info)")
                resp_preview = (llm_output.response_text or "")[:200]
                print(f"[Turn {turn_count}] Response preview: {resp_preview}")

            if llm_output.is_invalid:
                task_failed = True
                break

            message_history.append(llm_output.assistant_message)
            tracer.save_agent_states(
                self.name, states={"input_ctx": ctx, "message_history": message_history}
            )

            parsed = self.llm_client.extract_tool_calls_info(
                llm_output.raw_response, llm_output.response_text
            )
            tool_and_sub_agent_calls = parsed[0]
            argument_errors = parsed[1] if len(parsed) > 1 else []
            if argument_errors and not tool_and_sub_agent_calls:
                # A malformed tool turn is not a final answer. Charge the turn
                # and let the model correct the arguments without dispatching.
                self.llm_client.update_message_history(message_history, argument_errors)
                continue

            if self.verbose and tool_and_sub_agent_calls:
                print(f"[Turn {turn_count}] Tool calls ({len(tool_and_sub_agent_calls)}):")
                for i, call in enumerate(tool_and_sub_agent_calls):
                    args_preview = json.dumps(
                        call.get("arguments", {}), ensure_ascii=False
                    )[:150]
                    print(
                        f"  [{i+1}] {call.get('server_name', '?')}::{call.get('tool_name', '?')} "
                        f"args={args_preview}"
                    )

            # ── after_model middleware chain ───────────────────────────────────
            retry_triggered = False
            for mw in self.middleware:
                result = await mw.after_model(
                    llm_output, tool_and_sub_agent_calls,
                    llm_output.response_text, middleware_session,
                )
                if result.should_retry:
                    tracer.log(f"Middleware retry: {result.retry_reason}")
                    if self.verbose:
                        print(f"[Turn {turn_count}] RETRY: {result.retry_reason}")
                    if result.pop_assistant or not result.inject_message:
                        message_history.pop()
                        turn_count -= 1
                    if result.inject_message:
                        message_history.append(
                            {"role": "user", "content": result.inject_message}
                        )
                    retry_triggered = True
                    break

            if retry_triggered:
                continue

            # No tool calls → normal completion
            if not tool_and_sub_agent_calls:
                finished_normally = True
                break

            # ── Config-driven call routing (P2) ───────────────────────────────
            sub_names = self._sub_agent_names
            skill_names = self._skill_server_names
            all_server_names = sub_names | skill_names

            tool_calls = [
                c for c in tool_and_sub_agent_calls
                if c["server_name"] not in all_server_names
            ]
            sub_agent_calls = [
                c for c in tool_and_sub_agent_calls
                if c["server_name"] in sub_names
            ]
            skill_calls = [
                c for c in tool_and_sub_agent_calls
                if c["server_name"] in skill_names
            ]

            # ── before_tool_calls middleware chain ────────────────────────────
            for mw in self.middleware:
                tool_calls = await mw.before_tool_calls(tool_calls, middleware_session)

            # ── Execute tools ─────────────────────────────────────────────────
            tool_results, tool_calls_exceeded = (
                await self.tool_manager.execute_tool_calls_batch(tool_calls)
            )

            for call in tool_calls:
                key = f"{call['server_name']}::{call['tool_name']}"
                self._tool_calls[key] = self._tool_calls.get(key, 0) + 1

            # ── after_tool_call (per result) + after_tool_calls_batch chains ───
            processed_tool_results = await _run_result_hooks(
                self.middleware, tool_calls, tool_results, middleware_session
            )

            skill_results, _skill_calls_exceeded = (
                await self.skill_manager.execute_skill_calls_batch(skill_calls)
            )

            # Sub-agent calls get the same pre-dispatch hook as tool calls, as their
            # own batch (e.g. the framework injecting the sandbox into a worker call).
            if sub_agent_calls:
                for mw in self.middleware:
                    sub_agent_calls = await mw.before_tool_calls(
                        sub_agent_calls, middleware_session
                    )
            sub_agent_results = await self.run_sub_agents_as_mcp_tools(sub_agent_calls)
            # A worker report is a tool result too: it goes through the same hooks
            # (truncation, quota guard, duplicate recording, metrics) as its own batch.
            if sub_agent_calls:
                sub_agent_results = await _run_result_hooks(
                    self.middleware, sub_agent_calls, sub_agent_results, middleware_session
                )

            all_call_results = self.tool_manager.format_tool_results(
                processed_tool_results + sub_agent_results + skill_results
            )

            if self.verbose:
                print(
                    f"[Turn {turn_count}] Tool results: "
                    f"{len(tool_results)} tool, "
                    f"{len(sub_agent_results)} sub-agent, "
                    f"{len(skill_results)} skill"
                )
                for _, r in processed_tool_results:
                    result_preview = (
                        str(r.get("result", ""))[:200]
                        if isinstance(r, dict)
                        else str(r)[:200]
                    )
                    print(f"  -> {result_preview}")

            all_call_results.extend(argument_errors)
            get_user_msg = getattr(
                self.llm_client, "get_user_msg_from_tool_call", None
            )
            if callable(get_user_msg):
                user_msg = get_user_msg(all_call_results, tool_calls_exceeded)
                message_history.append(user_msg)
            else:
                message_history = self.llm_client.update_message_history(
                    message_history, all_call_results, tool_calls_exceeded
                )
            tracer.save_agent_states(
                self.name, states={"input_ctx": ctx, "message_history": message_history}
            )

            # ── after_turn middleware chain ────────────────────────────────────
            for mw in self.middleware:
                await mw.after_turn(turn_count, message_history, middleware_session)

            if checkpoint:
                await asyncio.to_thread(checkpoint.save, turn_count, message_history,
                                        self.middleware, middleware_session, self)

            # Proactive context limit check
            if _summary_prompt_for_context_check:
                can_continue, message_history = self.llm_client.ensure_summary_context(
                    message_history, _summary_prompt_for_context_check
                )
                if not can_continue:
                    tracer.log(
                        f"Context limit approaching at turn {turn_count}, "
                        f"breaking to generate summary"
                    )
                    reached_limit = True
                    break

        # A final answer given in the very last turn is a completed run, not a cut-off one.
        if stop_on_max_turns and max_turns != -1 and turn_count >= max_turns and not finished_normally:
            reached_limit = True

        # ── on_run_end middleware chain ────────────────────────────────────────
        for mw in self.middleware:
            await mw.on_run_end(reached_limit, task_failed, middleware_session)

        output_processor_result = await self.output_processor.run(
            # Merge (not kwargs) — a resumed ctx already carries message_history.
            AgentContext(
                **{
                    **ctx,
                    "message_history": message_history,
                    "task_failed": task_failed,
                    "reached_limit": reached_limit,
                    "plan_file": plan_file,
                }
            )
        )
        tracer.save_agent_states(
            self.name,
            states={
                "message_history": message_history,
                "summary_prompt": output_processor_result.get("summary_prompt"),
                "summary": output_processor_result.get("summary"),
            },
        )
        if self.verbose:
            final_answer = output_processor_result.get("final_boxed_answer")
            print(f"\n{'='*60}")
            print(
                f"[DONE] Total turns: {turn_count} | "
                f"task_failed={task_failed} | reached_limit={reached_limit}"
            )
            print(f"[DONE] Final answer: {str(final_answer)[:300]}")
            print(f"{'='*60}\n")

        return AgentContext(
            message_history=message_history,
            reached_limit=reached_limit,
            task_failed=task_failed,
            summary=output_processor_result.get("summary"),
            final_boxed_answer=output_processor_result.get("final_boxed_answer"),
            exceed_max_turn_summary=output_processor_result.get("exceed_max_turn_summary"),
        )
