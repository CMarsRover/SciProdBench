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
from miroflow.llm.base import QuotaExhaustedError
from typing import Optional, Any
from miroflow.logging.decorators import span
from miroflow.utils.prompt_utils import PromptManager
from miroflow.utils.tool_utils import expose_sub_agents_as_tools
from miroflow.skill.manager import SkillManager
from miroflow.agents.context import AgentContext
from miroflow.agents import subtask_contract
from miroflow.agents import subtask_review
from miroflow.logging.progress import progress
from miroflow.plan.schema import load_plan, plan_file_path
from miroflow.middleware import build_middleware_chain, BaseMiddleware


class BaseAgent(ABC):
    """Agent base class"""

    USE_PROPAGATE_MODULE_CONFIGS = ("llm", "tools", "prompt")
    _instance_counters = {}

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

        # if hasattr(self.cfg, "llm") and not hasattr(self, "llm_client"):
        self.llm_client = build_llm_client(cfg=self.cfg.get("llm"))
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
            # Final context (incl. message_history) for callers that resume this run.
            self.last_run_ctx = ret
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
                    sub_agent_names,
                    worker_continuation=bool(self.cfg.get("worker_continuation", False)),
                    contract=subtask_contract.ContractConfig.from_cfg(
                        self.cfg.get("subtask_contract")
                    ),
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

        # Expose the resolved tool schemas to the LLM client so text-protocol
        # response parsers (e.g. Claude-Code-style <invoke>/<parameter> tags)
        # can resolve a bare tool name to its server and coerce parameter
        # values against the tool's JSON schema. Optional on the client side
        # (parsers that don't need it just ignore the attribute).
        if self.llm_client is not None:
            self.llm_client.tool_definitions = self.tool_definitions

    def _make_sub_agent_dispatch(self, agent_call: dict):
        """Return an async callable that runs one sub-agent call and returns (id, result)."""
        async def _dispatch(call: dict):
            arguments = call.get("arguments", {})
            if isinstance(arguments, dict):
                subtask = (
                    arguments.get("subtask")
                    or arguments.get("task_description")
                    or json.dumps(arguments, ensure_ascii=False)
                )
            else:
                subtask = str(arguments)

            sub_agent_cfg = self.sub_agents[call["server_name"]]
            return_ctx_key = str(
                sub_agent_cfg.get("return_ctx_key", "summary")
                if hasattr(sub_agent_cfg, "get") else "summary"
            )
            sessions = self.__dict__.setdefault("_worker_sessions", {})
            session_id, session = None, None
            agent_cfg = getattr(self, "cfg", None) or {}
            contract_cfg = subtask_contract.ContractConfig.from_cfg(
                agent_cfg.get("subtask_contract")
            )
            contract, status, missing, resumes = None, "aborted", None, 0
            review_cfg = subtask_review.ReviewConfig.from_cfg(agent_cfg.get("subtask_review"))
            review = None
            if call.get("tool_name") == "continue_subtask":
                session_id = str(arguments.get("session_id", "")).strip() if isinstance(arguments, dict) else ""
                session = sessions.get(session_id)
                instruction = (
                    str(arguments.get("instruction", "")).strip()
                    if isinstance(arguments, dict) else ""
                )
                if session is None or session["server_name"] != call["server_name"]:
                    known = ", ".join(k for k, v in sessions.items() if v["server_name"] == call["server_name"]) or "none"
                    return call["id"], {
                        "server_name": call["server_name"],
                        "tool_name": "continue_subtask",
                        "result": f"[ERROR] Unknown worker_session_id '{session_id}' for {call['server_name']}. Known sessions: {known}.",
                    }
                if session.get("busy"):
                    return call["id"], {
                        "server_name": call["server_name"],
                        "tool_name": "continue_subtask",
                        "result": f"[ERROR] Worker session '{session_id}' is already running a follow-up.",
                    }
                session["busy"] = True
                contract = session.get("contract")
                if session.get("unresolved"):
                    # Blocking findings of the independent review travel with every
                    # revision, verbatim — the coordinator's instruction cannot drop them.
                    instruction = f"{instruction}\n\n{session['unresolved']}"
                run_ctx = AgentContext(
                    task_description=f"{session['subtask']}\n\nFollow-up instruction:\n{instruction}",
                    message_history=session["message_history"]
                    + [{"role": "user", "content": f"Follow-up instruction from the orchestrator:\n{instruction}"}],
                    system_prompt=session["system_prompt"],
                )
            else:
                if contract_cfg is not None:
                    # Typed delegation: validate before any worker runs.
                    contract, problems = subtask_contract.parse(
                        arguments, contract_cfg, call["server_name"],
                        plan_file=plan_file_path(agent_cfg.get("plan_file") or ""),
                    )
                    if problems:
                        progress(f"dispatch → {call['server_name']} REJECTED before run: {problems[0][:200]}")
                        return call["id"], subtask_contract.rejected(call, problems)
                    subtask = subtask_contract.render_task(contract)
                    # Ownership ledger: which worker call owns which files, per plan
                    # item. An independent reviewer needs it to tell "missing from this
                    # item" from "belongs to another item".
                    self.__dict__.setdefault("_contracts_by_item", {}).setdefault(
                        contract.plan_item_id, []
                    ).append(
                        {"server_name": call["server_name"], "deliverables": list(contract.deliverables)}
                    )
                # Reserve the id at dispatch: parallel calls to the same worker type
                # all start before any finishes, so counting stored sessions here
                # would hand every one of them the same id.
                counters = self.__dict__.setdefault("_worker_session_counters", {})
                n = counters[call["server_name"]] = counters.get(call["server_name"], 0) + 1
                session_id = f"{call['server_name']}#{n}"
                run_ctx = AgentContext(task_description=subtask)
            base_subtask = session["subtask"] if session else subtask
            who = f"{call['server_name']} [{session_id}]"
            if session is not None:
                progress(
                    f"continue → {who}"
                    + (" (+ unresolved review findings, verbatim)" if session.get("unresolved") else "")
                )
            elif contract is not None:
                progress(
                    f"dispatch → {who} item={contract.plan_item_id} "
                    f"deliverables={len(contract.deliverables)} acceptance={len(contract.acceptance)}"
                )
            else:
                progress(f"dispatch → {who}")
            sub_agent = self.create_sub_module(sub_agent_cfg, name="sub_agent")
            try:
                while True:
                    try:
                        result = await sub_agent.run_as_mcp_tool(
                            run_ctx,
                            return_ctx_key=return_ctx_key,
                        )
                    finally:
                        self._aggregate_sub_agent_stats(sub_agent)
                    last = getattr(sub_agent, "last_run_ctx", None) or {}
                    system_prompt = (
                        getattr(sub_agent, "last_system_prompt", "")
                        or (session or {}).get("system_prompt", "")
                    )
                    status = subtask_contract.run_status(last)
                    progress(f"{who} finished: status={status}")
                    if contract is None or contract_cfg is None:
                        break
                    # Mechanical acceptance: the framework checks the files itself and
                    # sends a miss straight back to the same worker, so it never
                    # costs the coordinator a review or a revision call.
                    missing = await subtask_contract.missing_deliverables(
                        contract.deliverables, contract_cfg.check
                    )
                    if contract.deliverables:
                        progress(
                            f"file check {who}: "
                            + (
                                "not verifiable (sandbox unreachable)" if missing is None
                                else f"all {len(contract.deliverables)} deliverables present" if not missing
                                else f"{len(missing)}/{len(contract.deliverables)} missing or empty: {', '.join(missing)[:200]}"
                            )
                        )
                    # A worker stopped at its turn limit still handed in a (forced)
                    # report. With every file present it can be reviewed like any
                    # other submission; with files missing it goes to the coordinator.
                    cut_off = status == "reached_limit"
                    reviewable_cut_off = (
                        cut_off and not missing and review_cfg is not None
                        and review_cfg.on_turn_limit and review_cfg.applies_to(call["server_name"])
                    )
                    if not last.get("message_history") or (status != "completed" and not reviewable_cut_off):
                        break
                    if missing:
                        if resumes >= contract_cfg.auto_resume:
                            break
                        resumes += 1
                        progress(f"file check {who}: missing list sent back to the same worker ({resumes}/{contract_cfg.auto_resume})")
                        note = subtask_contract.missing_followup(missing)
                    else:
                        # Independent review: a fresh reviewer, briefed by the framework,
                        # judges a frozen copy of the delivery. Its blocking findings go
                        # back to the same worker verbatim; the coordinator is not on
                        # this path and only receives the conclusion.
                        if review_cfg is None or not review_cfg.applies_to(call["server_name"]):
                            break
                        progress(
                            f"review {who}: starting independent reviewer "
                            f"({'re-check after fix' if review is not None else 'first pass'})"
                            + (" — worker was stopped at its turn limit" if cut_off else "")
                        )
                        report = result.get("result", "") if isinstance(result, dict) else ""
                        if cut_off:
                            report = (
                                "[Framework note: the worker was stopped at its turn limit. The report "
                                "below is the summary it was asked for at that point, not a report it "
                                "chose to hand in; work may be unfinished.]\n\n" + str(report)
                            )
                        reviewers = []

                        def make_reviewer():
                            reviewers.append(self.create_sub_module(review_cfg.agent, name="reviewer"))
                            return reviewers[-1]

                        try:
                            review = await subtask_review.run_review(
                                make_reviewer, review_cfg, contract_cfg.check,
                                str(getattr(self, "_task_description", "") or ""),
                                contract, call["server_name"],
                                report,
                                review,
                                breakdown=subtask_review.render_breakdown(
                                    [
                                        item
                                        for item in load_plan(
                                            plan_file_path(agent_cfg.get("plan_file") or "")
                                        ).get("items", [])
                                        if not item.get("parent_id")
                                    ],
                                    self.__dict__.get("_contracts_by_item", {}),
                                    contract.plan_item_id,
                                ),
                            )
                        finally:
                            for reviewer in reviewers:
                                self._aggregate_sub_agent_stats(reviewer)
                        progress(
                            f"review {who}: {review.status} — blocking={len(review.blocking)} "
                            f"notes={len(review.notes)} req_gaps={len(review.req_gaps)}"
                            + (f" snapshot={review.snapshot.path}" if review.snapshot else "")
                            + (f" ({review.detail})" if review.detail else "")
                        )
                        for finding in review.blocking:
                            progress(f"review {who}:   blocking [{finding.get('id')}] {finding.get('problem', '')[:180]}")
                        if review.status != "revise" or review.fix_rounds >= review_cfg.rounds:
                            break
                        progress(
                            f"review {who}: blocking findings sent verbatim to the same worker "
                            f"(fix round {review.fix_rounds + 1}/{review_cfg.rounds})"
                        )
                        note = review.followup()
                    run_ctx = AgentContext(
                        task_description=f"{base_subtask}\n\nFollow-up instruction:\n{note}",
                        message_history=last["message_history"] + [{"role": "user", "content": note}],
                        system_prompt=system_prompt,
                    )
                    sub_agent = self.create_sub_module(sub_agent_cfg, name="sub_agent")
                result = subtask_contract.attach_outcome(
                    result, contract, status, missing, resumes, review
                )
                # Keep the worker's conversation so continue_subtask can resume it.
                if agent_cfg.get("worker_continuation", False) and last.get("message_history"):
                    sessions[session_id] = {
                        "server_name": call["server_name"],
                        "subtask": base_subtask,
                        "system_prompt": system_prompt,
                        "message_history": last["message_history"],
                        "contract": contract,
                        "unresolved": review.followup() if review and review.blocking else None,
                    }
                    if isinstance(result, dict) and isinstance(result.get("result"), str):
                        result["result"] = (
                            f"[worker_session_id: {session_id}] (send fixes with "
                            f"{call['server_name']}::continue_subtask)\n\n" + result["result"]
                        )
            except QuotaExhaustedError:
                raise
            except Exception as exc:  # noqa: BLE001
                progress(f"{who} ABORTED: {type(exc).__name__}: {str(exc)[:200]}", level="ERROR")
                # A worker that dies after the LLM client's own retries (timeouts,
                # connection errors) must not take the whole task down: hand the
                # failure back so the coordinator can review and reassign.
                result = {
                    "server_name": call["server_name"],
                    "tool_name": "execute_subtask",
                    "result": (
                        f"[ERROR] {call['server_name']} aborted before finishing: "
                        f"{type(exc).__name__}: {str(exc)[:500]}\n"
                        "No worker report was produced. Files it already saved under "
                        "/app/results/ and /app/coding/ are kept; inspect them before "
                        "reassigning the remaining work."
                    ),
                }
                result = subtask_contract.attach_outcome(result, contract, "aborted", None, resumes)
            finally:
                if session is not None:
                    session.pop("busy", None)
            return call["id"], result

        return _dispatch

    async def run_sub_agents_as_mcp_tools(
        self, sub_agent_calls: list[dict]
    ) -> list[tuple[str, dict]]:
        for call in sub_agent_calls:
            if call["server_name"] not in self.sub_agents:
                raise ValueError(
                    f"Sub-agent {call['server_name']} not found in sub-agents"
                )

        # Check if any middleware enables parallel dispatch
        from miroflow.middleware.parallel_worker import (
            ParallelWorkerMiddleware,
            run_sub_agents_parallel,
        )
        parallel_mw = next(
            (mw for mw in self.middleware if isinstance(mw, ParallelWorkerMiddleware)),
            None,
        )

        if parallel_mw and len(sub_agent_calls) > 1:
            dispatch = self._make_sub_agent_dispatch(None)
            return await run_sub_agents_parallel(
                sub_agent_calls, dispatch, parallel_mw.max_concurrency
            )

        # Serial fallback (default)
        results = []
        for call in sub_agent_calls:
            call_id, result = await self._make_sub_agent_dispatch(call)(call)
            results.append((call_id, result))
        return results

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
