# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Agent base class module
"""

import json
from omegaconf import DictConfig, OmegaConf

from abc import ABC, abstractmethod


from miroflow.tool.manager import ToolManager
from miroflow.llm import build_llm_client
from typing import Optional, Any
from miroflow.logging.decorators import span
from miroflow.utils.prompt_utils import PromptManager
from miroflow.utils.tool_utils import expose_sub_agents_as_tools
from miroflow.skill.manager import SkillManager
from miroflow.agents.context import AgentContext
from miroflow.middleware import build_middleware_chain, BaseMiddleware
from miroflow.tool_protocol import build_tool_protocol_codec


def _llm_config_for_tool_protocol(llm_cfg, tool_protocol):
    """Return an isolated native-mode config only for the explicit native codec."""
    if not tool_protocol.requires_native_tools:
        return llm_cfg
    return OmegaConf.merge(llm_cfg, {"tool_mode": "provider_native"})


def _subtask_from_call(call: dict) -> str:
    """Derive the subtask text a sub-agent dispatch was/will be given.

    Shared by the live dispatch path and the resume-matching path (which
    compares this same text against the ``task_description`` recorded for a
    prior interrupted run) so the two never drift apart.
    """
    arguments = call.get("arguments", {})
    if isinstance(arguments, dict):
        return (
            arguments.get("subtask")
            or arguments.get("task_description")
            or json.dumps(arguments, ensure_ascii=False)
        )
    return str(arguments)


class BaseAgent(ABC):
    """Agent base class"""

    USE_PROPAGATE_MODULE_CONFIGS = ("llm", "tools", "prompt", "tool_protocol")
    _instance_counters = {}
    _SUB_AGENT_RUN_LIMIT_EXHAUSTED = (
        "{server_name} 的累计预算已耗尽；请基于已返回的 worker 结果进行汇总作答，"
        "不要再派发 worker。"
    )

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)

    @classmethod
    def get_instance_count(cls):
        return cls._instance_counters.get(cls.__name__, 0)

    @classmethod
    def get_instance_name(cls, cfg):
        if cfg is not None and "name" in cfg:
            return cfg["name"]
        else:
            return f"{cls.__name__}_call_{cls.get_instance_count()}"

    def create_sub_module(self, sub_agent_cfg: DictConfig | dict, name: str = None):
        from miroflow.agents.factory import build_agent

        sub_agent_cfg = OmegaConf.create(sub_agent_cfg)

        propagated = {
            k: self.cfg[k]
            for k in self.USE_PROPAGATE_MODULE_CONFIGS
            if k in self.cfg and k not in sub_agent_cfg
        }

        merged_cfg = OmegaConf.merge(sub_agent_cfg, propagated)
        return build_agent(merged_cfg)

    def __init__(self, cfg: Optional[DictConfig | dict] = None, parent=None):
        self._parent = parent
        self.name = self.get_instance_name(cfg)
        self.__class__._instance_counters[self.__class__.__name__] = (
            self.get_instance_count() + 1
        )

        if isinstance(cfg, dict):
            cfg = DictConfig(cfg)
        self.cfg = cfg

        # Resolve before constructing clients or tools so an unknown explicit
        # protocol fails fast without opening external resources.
        self.tool_protocol = build_tool_protocol_codec(self.cfg.get("tool_protocol"))

        # if hasattr(self.cfg, "llm") and not hasattr(self, "llm_client"):
        llm_cfg = _llm_config_for_tool_protocol(
            self.cfg.get("llm"), self.tool_protocol
        )
        self.llm_client = build_llm_client(cfg=llm_cfg)
        if self.tool_protocol.requires_native_tools and not getattr(
            self.llm_client, "supports_native_tool_calls", False
        ):
            raise ValueError(
                f"tool_protocol={self.tool_protocol.name!r} is not supported by "
                f"{type(self.llm_client).__name__}"
            )
        self.prompt_manager = PromptManager(config_path=self.cfg.get("prompt"))
        self.sub_agents = self.cfg.get("sub_agents")

        # Parse tool_blacklist from config
        tool_blacklist = self._parse_tool_blacklist(self.cfg.get("tool_blacklist"))
        # tool_execution.parallel: agent-level override; None → ToolManager falls back to env PARALLEL_TOOL_EXECUTION
        tool_exec_cfg = self.cfg.get("tool_execution") or {}
        parallel_execution = tool_exec_cfg.get("parallel") if tool_exec_cfg else None
        self.tool_manager = ToolManager(
            cfg=self.cfg.get("tools"),
            tool_blacklist=tool_blacklist,
            parallel_execution=parallel_execution,
        )
        self.skill_manager = SkillManager(skill_dirs=self.cfg.get("skills"))

        # Middleware chain — ordered list of interceptors configured per agent
        self.middleware: list[BaseMiddleware] = build_middleware_chain(
            self.cfg.get("middleware", [])
        )

        # Routing sets — derived from config, no string-pattern matching
        self._sub_agent_names: frozenset[str] = frozenset(
            (self.cfg.get("sub_agents") or {}).keys()
        )
        self._skill_server_names: frozenset[str] = self.skill_manager.server_names
        self._sub_agent_run_limits = self._parse_sub_agent_run_limits(
            self.cfg.get("sub_agent_run_limits")
        )
        self._sub_agent_run_reservations_by_attempt: dict[
            tuple[str, int], dict[str, int]
        ] = {}
        self._sub_agent_run_started_by_attempt: dict[
            tuple[str, int], dict[str, int]
        ] = {}

    @staticmethod
    def _parse_sub_agent_run_limits(limits_cfg) -> dict[str, int]:
        """Normalize opt-in task-scoped sub-agent run limits from config."""
        if not limits_cfg:
            return {}

        try:
            items = limits_cfg.items()
        except AttributeError as exc:
            raise TypeError("sub_agent_run_limits must be a mapping") from exc

        limits: dict[str, int] = {}
        for server_name, raw_limit in items:
            if isinstance(raw_limit, bool) or isinstance(raw_limit, float):
                raise ValueError(
                    f"sub_agent_run_limits[{server_name!r}] must be an integer"
                )
            try:
                limit = int(raw_limit)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"sub_agent_run_limits[{server_name!r}] must be an integer"
                ) from exc
            if limit < 0:
                raise ValueError(
                    f"sub_agent_run_limits[{server_name!r}] must be non-negative"
                )
            limits[str(server_name)] = limit
        return limits

    def _parse_tool_blacklist(self, blacklist_cfg) -> set:
        """
        Parse tool_blacklist config into a set of (server_name, tool_name) tuples.

        Config format:
            tool_blacklist:
              - server: "tool-code"
                tool: "create_sandbox"
              - server: "tool-search-and-scrape-webpage"
                tool: "sogou_search"

        Returns:
            Set of (server_name, tool_name) tuples
        """
        if not blacklist_cfg:
            return set()

        blacklist = set()
        for item in blacklist_cfg:
            # Handles both regular dict and OmegaConf DictConfig
            if hasattr(item, "get") and item.get("server") and item.get("tool"):
                blacklist.add((str(item.get("server")), str(item.get("tool"))))
        return blacklist

    @abstractmethod
    async def run_internal(self, ctx: AgentContext) -> AgentContext:
        pass

    @span()
    async def run(self, ctx: AgentContext) -> AgentContext:
        await self.post_initialize()
        ret = await self.run_internal(ctx)
        return ret

    async def run_as_mcp_tool(
        self, ctx: AgentContext, return_ctx_key: str
    ) -> AgentContext:
        try:
            ret = await self.run(ctx)
        finally:
            # Sub-agents are spawned on every parent tool call and own their
            # own ToolManager (with its own MCP session pool). Close it here
            # so the per-sub-agent MCP server subprocesses do not pile up.
            await self.aclose()
        if return_ctx_key in ret:
            return {
                "server_name": "AgentWorker",
                "tool_name": "execute_subtask",
                "result": ret[return_ctx_key],
            }
        else:
            raise ValueError(
                f"Return context key '{return_ctx_key}' not found in result"
            )

    async def aclose(self) -> None:
        """Cascade close to tool manager (and any other long-lived resources).

        Idempotent. Safe to call multiple times. Sub-agents call this in their
        own ``run_as_mcp_tool`` finally block; the top-level task runner calls
        it in ``scripts/run_single_task.py``'s finally block after the report
        is saved.
        """
        if self.tool_manager is not None:
            try:
                await self.tool_manager.aclose()
            except Exception as exc:  # noqa: BLE001
                # Closing should never break a task — log via tracer-aware
                # logger if available, otherwise swallow.
                try:
                    from miroflow.logging.task_tracer import get_tracer

                    get_tracer().log(f"ToolManager.aclose error: {exc}")
                except Exception:
                    pass

    async def post_initialize(self):
        await self.init_tool_definitions()

    @staticmethod
    def get_mcp_server_definitions_from_tool_definitions(
        tool_definitions: list[dict[str, Any]],
    ) -> str:
        mcp_server_definitions = ""
        if tool_definitions and len(tool_definitions) > 0:
            for server in tool_definitions:
                mcp_server_definitions += f"\n## Server name: {server['name']}\n"
                if "tools" in server and len(server["tools"]) > 0:
                    for tool in server["tools"]:
                        mcp_server_definitions += f"\n### Tool name: {tool['name']}\n"
                        mcp_server_definitions += (
                            f"Description: {tool['description']}\n"
                        )
                        mcp_server_definitions += (
                            f"\nInput JSON schema: {tool['schema']}\n"
                        )
        return mcp_server_definitions

    async def init_tool_definitions(self):
        if (
            hasattr(self.cfg, "tools")
            or hasattr(self.cfg, "sub_agents")
            or hasattr(self.cfg, "skills")
        ):
            if hasattr(self.cfg, "tools"):
                tool_definitions = await self.tool_manager.get_all_tool_definitions()
                tool_mcp_server_definitions = (
                    self.get_mcp_server_definitions_from_tool_definitions(
                        tool_definitions
                    )
                )
            else:
                tool_definitions, tool_mcp_server_definitions = [], ""
            if hasattr(self.cfg, "sub_agents") and len(self.cfg["sub_agents"]) > 0:
                sub_agent_names = self.cfg["sub_agents"].keys()
                subagent_as_tool_definitions = expose_sub_agents_as_tools(
                    sub_agent_names
                )
                sub_agent_mcp_server_definitions = (
                    self.get_mcp_server_definitions_from_tool_definitions(
                        subagent_as_tool_definitions
                    )
                )
            else:
                subagent_as_tool_definitions, sub_agent_mcp_server_definitions = [], ""
            if hasattr(self.cfg, "skills"):
                skills_as_tool_definitions = (
                    self.skill_manager.get_all_skills_definitions()
                )
                skills_mcp_server_definitions = (
                    self.get_mcp_server_definitions_from_tool_definitions(
                        skills_as_tool_definitions
                    )
                )
            else:
                skills_as_tool_definitions, skills_mcp_server_definitions = [], ""
            self.tool_definitions = (
                tool_definitions
                + subagent_as_tool_definitions
                + skills_as_tool_definitions
            )
            self.mcp_server_definitions = (
                tool_mcp_server_definitions
                + sub_agent_mcp_server_definitions
                + skills_mcp_server_definitions
            )
        else:
            self.tool_definitions = []
            self.mcp_server_definitions = []

    def _make_sub_agent_dispatch(self, resume_seeds: "dict[int, list] | None" = None):
        """Return an async callable that runs one sub-agent call and returns (id, result).

        ``resume_seeds`` maps ``id(call)`` (Python object identity, NOT
        ``call["id"]`` — the LLM-parsed calls all have ``id: None``, since the
        text-protocol parser never assigns real per-call ids and nothing in
        the normal dispatch path needs one) to a recovered message_history.
        Lets a resumed run seed specific calls with a sub-agent's own
        recovered partial progress instead of starting fresh — used when the
        parent was killed after dispatching but before this call returned
        (see ``_resume_dangling_sub_agent_calls`` in
        iterative_agent_with_rollback.py). Callers must pass the *same* call
        dict objects used to build ``resume_seeds`` — matching is by identity.
        """
        resume_seeds = resume_seeds or {}

        async def _dispatch(call: dict):
            subtask = _subtask_from_call(call)

            sub_agent_cfg = self.sub_agents[call["server_name"]]
            return_ctx_key = str(
                sub_agent_cfg.get("return_ctx_key", "summary")
                if hasattr(sub_agent_cfg, "get")
                else "summary"
            )
            sub_agent = self.create_sub_module(sub_agent_cfg, name="sub_agent")
            seed_history = resume_seeds.get(id(call))
            run_ctx = (
                AgentContext(task_description=subtask, message_history=seed_history)
                if seed_history
                else AgentContext(task_description=subtask)
            )
            try:
                self._record_sub_agent_run_started(call["server_name"])
                result = await sub_agent.run_as_mcp_tool(
                    run_ctx,
                    return_ctx_key=return_ctx_key,
                )
            except BaseException as child_error:
                try:
                    self._aggregate_sub_agent_stats(sub_agent)
                except BaseException as aggregate_error:
                    child_error.add_note(
                        "Sub-agent stats aggregation also failed: "
                        f"{type(aggregate_error).__name__}"
                    )
                raise
            else:
                self._aggregate_sub_agent_stats(sub_agent)
            return call["id"], result

        return _dispatch

    @staticmethod
    def _sub_agent_run_attempt_key() -> tuple[str, int]:
        """Return the task-attempt scope shared by all retries in an attempt."""
        try:
            from miroflow.logging.task_tracer import get_current_task_context_var

            task_context = get_current_task_context_var()
            return str(task_context.task_id), int(task_context.attempt_id)
        except Exception:
            # Direct framework use outside the benchmark runner still gets a
            # stable per-agent scope without depending on tracing setup.
            return "root", 0

    def _sub_agent_run_counts_for_attempt(
        self, attribute_name: str, attempt_key: tuple[str, int]
    ) -> dict[str, int]:
        counts_by_attempt = getattr(self, attribute_name, None)
        if counts_by_attempt is None:
            counts_by_attempt = {}
            setattr(self, attribute_name, counts_by_attempt)
        return counts_by_attempt.setdefault(attempt_key, {})

    def _log_sub_agent_run_budget(
        self,
        server_name: str,
        attempt_key: tuple[str, int],
        rejected_count: int,
        event: str,
    ) -> None:
        limits = getattr(self, "_sub_agent_run_limits", {})
        reservations = self._sub_agent_run_counts_for_attempt(
            "_sub_agent_run_reservations_by_attempt", attempt_key
        )
        started = self._sub_agent_run_counts_for_attempt(
            "_sub_agent_run_started_by_attempt", attempt_key
        )
        try:
            from miroflow.logging.task_tracer import get_tracer

            get_tracer().log(
                event,
                data={
                    "server_name": server_name,
                    "configured_limit": limits[server_name],
                    "reserved_runs": reservations.get(server_name, 0),
                    "started_runs": started.get(server_name, 0),
                    "rejected_count": rejected_count,
                },
            )
        except Exception:
            # Trace failures must not turn a rejected worker request into a
            # task failure or affect the physical run limit.
            pass

    def _reserve_sub_agent_run_budget(self, sub_agent_calls: list[dict]) -> list[bool]:
        """Atomically reserve task-scoped sub-agent run slots in input order.

        This method does not await, so a whole call batch is reserved before a
        parallel dispatcher can create any child agent. Reservations are never
        refunded: once a run is admitted it consumes one physical run slot even
        if its child later fails.
        """
        limits = getattr(self, "_sub_agent_run_limits", {})
        if not limits:
            return [True] * len(sub_agent_calls)

        attempt_key = self._sub_agent_run_attempt_key()
        reservations = self._sub_agent_run_counts_for_attempt(
            "_sub_agent_run_reservations_by_attempt", attempt_key
        )

        admitted: list[bool] = []
        rejected_per_server: dict[str, int] = {}
        touched_servers: list[str] = []
        for call in sub_agent_calls:
            server_name = call["server_name"]
            limit = limits.get(server_name)
            if limit is None:
                admitted.append(True)
                continue

            if server_name not in touched_servers:
                touched_servers.append(server_name)
            reserved = reservations.get(server_name, 0)
            if reserved < limit:
                reservations[server_name] = reserved + 1
                admitted.append(True)
            else:
                admitted.append(False)
                rejected_per_server[server_name] = (
                    rejected_per_server.get(server_name, 0) + 1
                )

        if touched_servers:
            for server_name in touched_servers:
                self._log_sub_agent_run_budget(
                    server_name,
                    attempt_key,
                    rejected_per_server.get(server_name, 0),
                    "Sub-agent run budget reservation",
                )

        return admitted

    def _record_sub_agent_run_started(self, server_name: str) -> None:
        """Record the physical child-run start after its slot was reserved."""
        limits = getattr(self, "_sub_agent_run_limits", {})
        if server_name not in limits:
            return

        attempt_key = self._sub_agent_run_attempt_key()
        started = self._sub_agent_run_counts_for_attempt(
            "_sub_agent_run_started_by_attempt", attempt_key
        )
        started[server_name] = started.get(server_name, 0) + 1
        self._log_sub_agent_run_budget(
            server_name,
            attempt_key,
            rejected_count=0,
            event="Sub-agent run started",
        )

    @classmethod
    def _sub_agent_run_limit_result(cls, call: dict) -> dict:
        server_name = call["server_name"]
        return {
            "server_name": server_name,
            "tool_name": call.get("tool_name", "execute_subtask"),
            "error": cls._SUB_AGENT_RUN_LIMIT_EXHAUSTED.format(server_name=server_name),
        }

    async def run_sub_agents_as_mcp_tools(
        self, sub_agent_calls: list[dict], resume_seeds: "dict[int, list] | None" = None
    ) -> list[tuple[str, dict]]:
        for call in sub_agent_calls:
            if call["server_name"] not in self.sub_agents:
                raise ValueError(
                    f"Sub-agent {call['server_name']} not found in sub-agents"
                )

        admitted = self._reserve_sub_agent_run_budget(sub_agent_calls)
        admitted_calls = [
            call for call, is_admitted in zip(sub_agent_calls, admitted) if is_admitted
        ]

        # Check if any middleware enables parallel dispatch
        from miroflow.middleware.parallel_worker import (
            ParallelWorkerMiddleware,
            run_sub_agents_parallel,
        )

        parallel_mw = next(
            (mw for mw in self.middleware if isinstance(mw, ParallelWorkerMiddleware)),
            None,
        )

        if parallel_mw and len(admitted_calls) > 1:
            dispatch = self._make_sub_agent_dispatch(resume_seeds)
            admitted_results = await run_sub_agents_parallel(
                admitted_calls, dispatch, parallel_mw.max_concurrency
            )
        else:
            # Serial fallback (default)
            dispatch = self._make_sub_agent_dispatch(resume_seeds)
            admitted_results = []
            for call in admitted_calls:
                call_id, result = await dispatch(call)
                admitted_results.append((call_id, result))

        admitted_result_iter = iter(admitted_results)
        return [
            next(admitted_result_iter)
            if is_admitted
            else (call["id"], self._sub_agent_run_limit_result(call))
            for call, is_admitted in zip(sub_agent_calls, admitted)
        ]

    def _aggregate_sub_agent_stats(self, sub_agent) -> None:
        """Hook to roll up sub-agent billing stats into this agent. Override in subclasses."""
        pass

    @classmethod
    def build(cls, cfg: DictConfig | dict):
        instance = cls(cfg)
        return instance

    def __repr__(self):
        container = OmegaConf.to_container(self.cfg, resolve=True)
        cfg_str = json.dumps(container, indent=2)
        return f"{self.__class__.__name__}(cfg={cfg_str})"
