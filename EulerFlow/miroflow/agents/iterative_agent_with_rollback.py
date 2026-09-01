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
from miroflow.agents.errors import AgentRunFailure
from miroflow.agents.sequential_agent import SequentialAgent
from miroflow.middleware.base import ParseAction

AgentCaller = Callable[[str, dict], Awaitable[str]]

_TOOL_CALL_STAT_STAGES = (
    "attempted",
    "arguments_valid",
    "dispatched",
    "succeeded",
)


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
            from miroflow.middleware.duplicate_detection import (
                DuplicateDetectionMiddleware,
            )

            self.middleware = [
                RollbackMiddleware(
                    OmegaConf.create(
                        {
                            "max_consecutive": int(
                                cfg.get("max_consecutive_rollbacks", 5)
                            ),
                        }
                    )
                ),
                DuplicateDetectionMiddleware(
                    OmegaConf.create(
                        {
                            "max_duplicate_rollbacks": int(
                                cfg.get("max_duplicate_rollbacks", 3)
                            ),
                        }
                    )
                ),
            ]

        from miroflow.middleware.metrics import MetricsMiddleware

        self._metrics_enabled = any(
            isinstance(mw, MetricsMiddleware) for mw in self.middleware
        )
        self._tool_call_stats: dict[str, dict[str, int]] | None = (
            {stage: {} for stage in _TOOL_CALL_STAT_STAGES}
            if self._metrics_enabled
            else None
        )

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
        child_stats = getattr(sub_agent, "_tool_call_stats", None)
        if self._tool_call_stats is not None and child_stats:
            for stage, stage_counts in child_stats.items():
                target = self._tool_call_stats.setdefault(stage, {})
                for tool_key, count in stage_counts.items():
                    target[tool_key] = target.get(tool_key, 0) + count

    def _is_external_tool_call(self, call: dict) -> bool:
        server_name = call.get("server_name")
        return server_name not in self._sub_agent_names | self._skill_server_names

    def _extract_tool_calls(self, raw_response, response_text):
        codec = getattr(self, "tool_protocol", None)
        if codec is None:
            # Backward compatibility for lightweight tests and integrations
            # that construct this agent without running BaseAgent.__init__.
            return self.llm_client.extract_tool_calls_info(raw_response, response_text)
        return codec.extract_tool_calls(self.llm_client, raw_response, response_text)

    def _accept_tool_call_stat(self, stage: str, key: str, count: int = 1) -> None:
        """Expose MetricsMiddleware counters to legacy billing consumers."""
        if self._tool_call_stats is None:
            return
        stage_counts = self._tool_call_stats.setdefault(stage, {})
        stage_counts[key] = stage_counts.get(key, 0) + count
        if stage == "attempted":
            self._tool_calls[key] = self._tool_calls.get(key, 0) + count

    def _record_legacy_tool_batch_without_metrics(self, tool_calls: list[dict]) -> None:
        """Preserve legacy billing for configs that intentionally omit Metrics."""
        if self._metrics_enabled:
            return
        for call in tool_calls:
            server_name = call.get("server_name") or "<unknown>"
            tool_name = call.get("tool_name") or "<unknown>"
            key = f"{server_name}::{tool_name}"
            self._tool_calls[key] = self._tool_calls.get(key, 0) + 1

    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        lifecycle = {"session": None, "started": [], "ended": False}
        try:
            return await self._run_internal_impl(ctx, lifecycle)
        except BaseException as run_error:
            try:
                await self._finish_middleware_run(lifecycle, False, True)
            except BaseException as cleanup_error:
                # Cleanup failures must not replace the original run failure.
                run_error.add_note(
                    "Middleware cleanup also failed: " f"{type(cleanup_error).__name__}"
                )
            raise

    async def _finish_middleware_run(
        self,
        lifecycle: dict,
        reached_limit: bool,
        task_failed: bool,
    ) -> None:
        """Finish each successfully started middleware exactly once."""
        if lifecycle["ended"]:
            return
        lifecycle["ended"] = True
        session = lifecycle["session"]
        first_error: BaseException | None = None
        for mw in lifecycle["started"]:
            try:
                await mw.on_run_end(reached_limit, task_failed, session)
            except BaseException as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error

    async def _run_internal_impl(
        self, ctx: AgentContext, lifecycle: dict
    ) -> AgentContext:
        tracer = get_tracer()
        trace_seeded = bool(ctx.get("trace_seeded"))
        if not trace_seeded:
            tracer.save_agent_states(self.name, states={"input_ctx": ctx})

        input_processor_output = None
        if ctx.get("message_history") is None:
            input_processor_output = await self.input_processor.run(
                AgentContext(
                    **dict(
                        ctx,
                        mcp_server_definitions=self.mcp_server_definitions,
                        tool_protocol_instructions=getattr(
                            getattr(self, "tool_protocol", None),
                            "prompt_instructions",
                            None,
                        ),
                    )
                )
            )
            initial_user_message = input_processor_output.get("initial_user_message")
            system_prompt = input_processor_output.get("system_prompt")
            if system_prompt is None or initial_user_message is None:
                raise ValueError("system_prompt and initial_user_message are required")
            message_history = [{"role": "user", "content": initial_user_message}]
        else:
            message_history = ctx["message_history"]
            system_prompt = ctx.get("system_prompt")
            if system_prompt is None:
                input_processor_output = await self.input_processor.run(
                    AgentContext(
                        **dict(
                            ctx,
                            mcp_server_definitions=self.mcp_server_definitions,
                            tool_protocol_instructions=getattr(
                                getattr(self, "tool_protocol", None),
                                "prompt_instructions",
                                None,
                            ),
                        )
                    )
                )
                system_prompt = input_processor_output.get("system_prompt")
            if system_prompt is None:
                raise ValueError(
                    "system_prompt is required when resuming message_history"
                )

        if trace_seeded:
            prime = getattr(tracer, "prime_agent_message_history", None)
            if callable(prime):
                prime(self.name, message_history)
        else:
            tracer.save_agent_states(
                self.name, states={"input_ctx": ctx, "message_history": message_history}
            )

        # max_turns is a lifetime budget across resumes, not a per-attempt one:
        # turn_count tracks 1:1 with retained assistant messages (the only
        # branch that decrements it — a retry with no inject_message — also
        # pops the matching assistant message), so restored history already
        # encodes how many turns were spent before an earlier interruption.
        turn_count = 0
        if ctx.get("message_history") is not None:
            turn_count = sum(1 for m in message_history if m.get("role") == "assistant")
        max_turns = self.cfg.get("max_turns", -1)
        task_failed = False
        failure_reason = None
        run_failure: AgentRunFailure | None = None
        reached_limit = False

        # Per-run middleware state — isolated between tasks. Metrics writes the
        # public compatibility snapshots through an injected sink; the runner
        # owns neither counting policy nor malformed-call retry state.
        from miroflow.middleware.metrics import (
            EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY,
            LLM_CLIENT_SESSION_KEY,
            TOOL_CALL_STATS_SINK_SESSION_KEY,
        )
        from miroflow.tool_protocol import TOOL_PROTOCOL_CODEC_SESSION_KEY

        middleware_session: dict = {
            LLM_CLIENT_SESSION_KEY: self.llm_client,
            TOOL_CALL_STATS_SINK_SESSION_KEY: self._accept_tool_call_stat,
            EXTERNAL_TOOL_CALL_PREDICATE_SESSION_KEY: self._is_external_tool_call,
            TOOL_PROTOCOL_CODEC_SESSION_KEY: getattr(self, "tool_protocol", None),
        }
        lifecycle["session"] = middleware_session
        for mw in self.middleware:
            await mw.on_run_start(ctx, middleware_session)
            lifecycle["started"].append(mw)

        # Resuming into a turn that was cut off mid tool-execution: the last
        # message may be an assistant call to a sub-agent that never returned
        # (process killed before it finished). Finish those calls now, seeded
        # with each sub-agent's own recovered partial progress, before the
        # main loop starts its next turn.
        resume_trace_dir = str(ctx.get("resume_trace_dir") or "")
        if message_history and resume_trace_dir:
            message_history = await self._resume_dangling_sub_agent_calls(
                message_history, resume_trace_dir
            )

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
        plan_file = str(self.cfg.get("plan_file") or "")

        while max_turns == -1 or turn_count < max_turns:
            turn_count += 1

            if self.verbose:
                print(f"\n{'='*60}")
                print(f"[Turn {turn_count}] Starting (max_turns={max_turns})")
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
                llm_coro = self.llm_client.create_message(
                    system_prompt=effective_system_prompt,
                    message_history=message_history,
                    tool_definitions=self.tool_definitions,
                )
                if timeout_s > 0:
                    llm_output = await asyncio.wait_for(llm_coro, timeout=timeout_s)
                else:
                    llm_output = await llm_coro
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
                response_chars = len(llm_output.response_text or "")
                print(f"[Turn {turn_count}] Response received: chars={response_chars}")

            if llm_output.is_invalid:
                task_failed = True
                failure_reason = "invalid_llm_output"
                break

            (
                tool_and_sub_agent_calls,
                bad_tool_calls,
            ) = self._extract_tool_calls(
                llm_output.raw_response, llm_output.response_text
            )

            # Broadcast the parsed batch to every middleware. Observation hooks
            # (notably Metrics) must still run when an earlier policy middleware
            # asks to retry or abort. The first control decision wins.
            parse_decision = None
            for mw in self.middleware:
                result = await mw.after_parse(
                    llm_output,
                    tool_and_sub_agent_calls,
                    bad_tool_calls,
                    llm_output.response_text,
                    middleware_session,
                )
                if parse_decision is None and result.action is not ParseAction.CONTINUE:
                    parse_decision = result

            if parse_decision is not None:
                reason = (
                    parse_decision.retry_reason
                    if parse_decision.action is ParseAction.RETRY
                    else parse_decision.failure_reason
                )
                event_data = dict(parse_decision.metadata)
                event_data["reason"] = reason
                if parse_decision.action is ParseAction.RETRY:
                    if max_turns != -1 and turn_count >= max_turns:
                        task_failed = True
                        failure_reason = "post_parse_retry_exhausted"
                        run_failure = AgentRunFailure(failure_reason)
                        tracer.log(
                            "Post-parse retry exhausted the turn budget",
                            level="ERROR",
                            data=event_data,
                        )
                        tracer.save_agent_states(
                            self.name,
                            states={
                                "input_ctx": ctx,
                                "message_history": message_history,
                                "task_failed": True,
                                "failure_reason": failure_reason,
                            },
                        )
                        break
                    tracer.log(
                        "Post-parse middleware requested retry",
                        level="WARNING",
                        data=event_data,
                    )
                    if parse_decision.inject_message:
                        message_history.append(
                            {"role": "user", "content": parse_decision.inject_message}
                        )
                    tracer.save_agent_states(
                        self.name,
                        states={"input_ctx": ctx, "message_history": message_history},
                    )
                    continue

                task_failed = True
                failure_reason = reason or "post_parse_aborted"
                run_failure = AgentRunFailure(failure_reason)
                tracer.log(
                    "Post-parse middleware aborted the run",
                    level="ERROR",
                    data=event_data,
                )
                tracer.save_agent_states(
                    self.name,
                    states={
                        "input_ctx": ctx,
                        "message_history": message_history,
                        "task_failed": True,
                        "failure_reason": failure_reason,
                    },
                )
                break

            message_history.append(llm_output.assistant_message)
            tracer.save_agent_states(
                self.name, states={"input_ctx": ctx, "message_history": message_history}
            )

            if self.verbose and tool_and_sub_agent_calls:
                print(
                    f"[Turn {turn_count}] Tool calls ({len(tool_and_sub_agent_calls)}):"
                )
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
                    llm_output,
                    tool_and_sub_agent_calls,
                    llm_output.response_text,
                    middleware_session,
                )
                if result.should_retry:
                    tracer.log(f"Middleware retry: {result.retry_reason}")
                    if self.verbose:
                        print(f"[Turn {turn_count}] RETRY: {result.retry_reason}")
                    if result.inject_message:
                        rolled_back_native_batch = False
                        if (
                            getattr(
                                self.llm_client,
                                "uses_provider_native_tools",
                                False,
                            )
                            and message_history[-1].get("role") == "assistant"
                            and message_history[-1].get("tool_calls")
                        ):
                            rejected_call_count = len(
                                message_history[-1]["tool_calls"]
                            )
                            message_history.pop()
                            rolled_back_native_batch = True
                            tracer.log(
                                "Rolled back unexecuted provider-native tool batch",
                                data={"call_count": rejected_call_count},
                            )
                        message_history.append(
                            {"role": "user", "content": result.inject_message}
                        )
                        if rolled_back_native_batch:
                            tracer.save_agent_states(
                                self.name,
                                states={
                                    "input_ctx": ctx,
                                    "message_history": message_history,
                                },
                            )
                    else:
                        message_history.pop()
                        turn_count -= 1
                    retry_triggered = True
                    break

            if retry_triggered:
                continue

            # No tool calls → normal completion
            if not tool_and_sub_agent_calls:
                break

            # ── Config-driven call routing (P2) ───────────────────────────────
            sub_names = self._sub_agent_names
            skill_names = self._skill_server_names
            all_server_names = sub_names | skill_names

            tool_calls = [
                c
                for c in tool_and_sub_agent_calls
                if c["server_name"] not in all_server_names
            ]
            sub_agent_calls = [
                c for c in tool_and_sub_agent_calls if c["server_name"] in sub_names
            ]
            skill_calls = [
                c for c in tool_and_sub_agent_calls if c["server_name"] in skill_names
            ]

            # ── before_tool_calls middleware chain ────────────────────────────
            for mw in self.middleware:
                tool_calls = await mw.before_tool_calls(tool_calls, middleware_session)

            # ── Execute tools ─────────────────────────────────────────────────
            (
                tool_results,
                tool_calls_exceeded,
            ) = await self.tool_manager.execute_tool_calls_batch(tool_calls)

            self._record_legacy_tool_batch_without_metrics(tool_calls)

            dispatch_hook_error: BaseException | None = None
            for mw in self.middleware:
                try:
                    await mw.after_tool_dispatch_batch(
                        tool_calls, tool_results, middleware_session
                    )
                except BaseException as exc:
                    if dispatch_hook_error is None:
                        dispatch_hook_error = exc
            if dispatch_hook_error is not None:
                raise dispatch_hook_error

            # ── after_tool_call middleware chain (per tool result) ─────────────
            processed_tool_results = []
            for call_id, result in tool_results:
                call = next((c for c in tool_calls if c.get("id") == call_id), {})
                for mw in self.middleware:
                    result = await mw.after_tool_call(call, result, middleware_session)
                processed_tool_results.append((call_id, result))

            # ── after_tool_calls_batch hook (record executed queries etc.) ─────
            for mw in self.middleware:
                await mw.after_tool_calls_batch(
                    tool_calls, processed_tool_results, middleware_session
                )

            (
                skill_results,
                _skill_calls_exceeded,
            ) = await self.skill_manager.execute_skill_calls_batch(skill_calls)

            try:
                sub_agent_results = await self.run_sub_agents_as_mcp_tools(
                    sub_agent_calls
                )
            except AgentRunFailure as exc:
                task_failed = True
                failure_reason = exc.reason
                run_failure = exc
                tracer.log(
                    "Sub-agent run failed",
                    level="ERROR",
                    data={"reason": failure_reason},
                )
                break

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

            message_history = self._append_call_results(
                message_history, all_call_results, tool_calls_exceeded
            )
            tracer.save_agent_states(
                self.name, states={"input_ctx": ctx, "message_history": message_history}
            )

            # ── after_turn middleware chain ────────────────────────────────────
            for mw in self.middleware:
                await mw.after_turn(turn_count, message_history, middleware_session)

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

        if max_turns != -1 and turn_count >= max_turns:
            reached_limit = True

        # ── on_run_end middleware chain ────────────────────────────────────────
        if run_failure is not None:
            try:
                await self._finish_middleware_run(
                    lifecycle,
                    reached_limit=reached_limit,
                    task_failed=task_failed,
                )
            except BaseException as cleanup_error:
                run_failure.add_note(
                    "Middleware cleanup also failed: " f"{type(cleanup_error).__name__}"
                )
            raise run_failure

        await self._finish_middleware_run(
            lifecycle, reached_limit=reached_limit, task_failed=task_failed
        )

        output_ctx = dict(ctx)
        output_ctx.update(
            message_history=message_history,
            task_failed=task_failed,
            failure_reason=failure_reason,
            reached_limit=reached_limit,
            plan_file=plan_file,
        )
        output_processor_result = await self.output_processor.run(
            AgentContext(**output_ctx)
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
            summary=output_processor_result.get("summary"),
            final_boxed_answer=output_processor_result.get("final_boxed_answer"),
            exceed_max_turn_summary=output_processor_result.get(
                "exceed_max_turn_summary"
            ),
            task_failed=task_failed,
            failure_reason=failure_reason,
        )

    def _append_call_results(
        self, message_history: list, all_call_results, tool_calls_exceeded: bool = False
    ) -> list:
        """Append one turn's formatted tool/sub-agent/skill results as the next
        message. Shared by the main loop and dangling-call resume repair so the
        two never drift on how a result batch gets turned into a message."""
        if getattr(self.llm_client, "uses_provider_native_tools", False):
            return self.llm_client.update_message_history(
                message_history, all_call_results, tool_calls_exceeded
            )
        get_user_msg = getattr(self.llm_client, "get_user_msg_from_tool_call", None)
        if callable(get_user_msg):
            message_history.append(get_user_msg(all_call_results, tool_calls_exceeded))
            return message_history
        return self.llm_client.update_message_history(
            message_history, all_call_results, tool_calls_exceeded
        )

    async def _resume_dangling_sub_agent_calls(
        self, message_history: list, resume_trace_dir: str
    ) -> list:
        """Finish sub-agent calls that were dispatched but never returned before
        an earlier interruption (last restored message is the dangling call).

        Re-dispatches just those calls through the normal sub-agent path, seeded
        with each sub-agent's own recovered partial message_history where a
        match can be found (by exact subtask-text match against that trace's
        recorded runs, falling back to positional pairing) so the sub-agent
        continues its own remaining turns instead of starting over. Unmatched
        calls are dispatched fresh rather than left dangling. No-op if the
        last message isn't an assistant call to a sub-agent.
        """
        last = message_history[-1] if message_history else None
        if not last or last.get("role") != "assistant":
            return message_history

        content = last.get("content", "")
        if isinstance(content, list):
            text = "".join(
                block.get("text", "")
                for block in content
                if isinstance(block, dict) and block.get("type") == "text"
            )
        else:
            text = content or ""
        if not text:
            return message_history

        calls = self._extract_tool_calls(None, text)[0]
        dangling_sub_calls = [
            c for c in calls if c.get("server_name") in self._sub_agent_names
        ]
        if not dangling_sub_calls:
            return message_history

        from miroflow.agents.base import _subtask_from_call
        from miroflow.logging.task_tracer import load_agent_runs

        # Keyed by id(call) (object identity), not call["id"] — the text
        # protocol parser never assigns real per-call ids (they're always
        # None), so that field can't disambiguate multiple dangling calls in
        # the same turn. dangling_sub_calls's own objects get passed straight
        # through to run_sub_agents_as_mcp_tools below, so identity holds.
        resume_seeds: dict[int, list] = {}
        used_by_server: dict[str, set] = {}
        candidates_by_server: dict[str, list] = {}
        for call in dangling_sub_calls:
            server_name = call["server_name"]
            if server_name not in candidates_by_server:
                candidates_by_server[server_name] = load_agent_runs(
                    resume_trace_dir, server_name
                )
            candidates = candidates_by_server[server_name]
            used = used_by_server.setdefault(server_name, set())

            subtask = _subtask_from_call(call)
            match = next(
                (
                    r
                    for r in candidates
                    if r["run_index"] not in used and r["task_description"] == subtask
                ),
                None,
            )
            if match is None:
                match = next(
                    (r for r in candidates if r["run_index"] not in used), None
                )
            if match and match["message_history"]:
                used.add(match["run_index"])
                resume_seeds[id(call)] = match["message_history"]

        if self.verbose:
            print(
                f"[resume] finishing {len(dangling_sub_calls)} dangling sub-agent "
                f"call(s), {len(resume_seeds)} seeded from recovered progress"
            )

        sub_agent_results = await self.run_sub_agents_as_mcp_tools(
            dangling_sub_calls, resume_seeds=resume_seeds
        )
        all_call_results = self.tool_manager.format_tool_results(sub_agent_results)
        message_history = self._append_call_results(message_history, all_call_results)

        tracer = get_tracer()
        tracer.save_agent_states(self.name, states={"message_history": message_history})
        return message_history
