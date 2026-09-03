# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Tool manager module - manages and executes MCP tool calls

Note: Tools are dynamically discovered through the MCP protocol, not the registry
"""

import asyncio
import copy
import functools
import hashlib
import hmac
import json
import os
import posixpath
import secrets
import threading
from concurrent.futures import Future
from typing import Any, Awaitable, Callable, TypeVar
from urllib.parse import unquote, urlsplit

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import get_default_environment, stdio_client
from mcp.client.streamable_http import streamable_http_client

from miroflow.logging.task_tracer import get_tracer
from miroflow.reliability import RetryPolicy, StepExecutor
from .mcp_servers.browser_session import PlaywrightSession
from .session_pool import MCPSessionPool
from miroflow.utils.tool_utils import format_tool_result
from miroflow.logging.decorators import span
from .factory import (
    HttpMcpServerParameters,
    get_mcp_server_configs_from_tool_cfg_paths,
)
from typing import Optional, List

logger = get_tracer()

# Wall-clock guard against stdio MCP server deadlocks.
# Both bounds are intentionally generous — a real tool that legitimately
# needs longer than CALL_TIMEOUT_S should be split into smaller calls.
# Override via env: MCP_INIT_TIMEOUT (handshake) / MCP_CALL_TIMEOUT (per tool).
INIT_TIMEOUT_S = float(os.environ.get("MCP_INIT_TIMEOUT", "30"))
CALL_TIMEOUT_S = float(os.environ.get("MCP_CALL_TIMEOUT", "240"))

# Long-lived MCP session pool. Disabled by default until same-protocol live A/B;
# set ``MCP_USE_SESSION_POOL=1`` to opt in. Explicit ``0`` retains legacy.
USE_SESSION_POOL = os.environ.get("MCP_USE_SESSION_POOL", "0").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)

R = TypeVar("R")

_TOOL_SCHEMA_CACHE: dict[str, dict[str, Any]] = {}
_TOOL_SCHEMA_INFLIGHT: dict[str, Future[dict[str, Any]]] = {}
_TOOL_SCHEMA_CACHE_LOCK = threading.Lock()
_TOOL_SCHEMA_HMAC_KEY = secrets.token_bytes(32)
_TASK_LOCAL_SCHEMA_ENV_KEYS = frozenset({"PLAN_FILE_PATH", "TASK_ID"})


def clear_tool_schema_cache() -> None:
    """Clear process-local static tool schemas (primarily for isolated tests)."""
    with _TOOL_SCHEMA_CACHE_LOCK:
        _TOOL_SCHEMA_CACHE.clear()
        _TOOL_SCHEMA_INFLIGHT.clear()


def format_exception_details(exc: BaseException) -> str:
    """Render nested exception groups and causal chains for actionable logs."""

    details: list[str] = []
    seen: set[int] = set()

    def visit(current: BaseException) -> None:
        if id(current) in seen:
            return
        seen.add(id(current))

        details.append(f"{type(current).__name__}: {current}")
        for child in getattr(current, "exceptions", ()):
            visit(child)

        cause = current.__cause__
        if cause is None and not current.__suppress_context__:
            cause = current.__context__
        if cause is not None:
            visit(cause)

    visit(exc)
    return " | ".join(details)


def update_server_params_with_context_var(
    server_params: StdioServerParameters,
) -> StdioServerParameters:
    """
    Update the server params with the context var.
    """
    from miroflow.logging.task_tracer import get_current_task_context_var

    task_context_var = get_current_task_context_var()
    if task_context_var is not None:
        server_params.env["TASK_ID"] = task_context_var.task_id
    return server_params


def with_timeout(timeout_s: float = 300.0):
    """
    Decorator: wraps any *async* function in asyncio.wait_for().
    Usage:
        @with_timeout(20)
        async def create_message_foo(...): ...
    """

    def decorator(
        func: Callable[..., Awaitable[R]],
    ) -> Callable[..., Awaitable[R]]:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> R:
            return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout_s)

        return wrapper

    return decorator


class ToolManager:
    def __init__(
        self,
        cfg: Optional[List[str]] = None,
        server_configs=None,
        tool_blacklist=None,
        parallel_execution: Optional[bool] = None,
        reliability_enabled: Optional[bool] = None,
        reliability_policy: RetryPolicy | None = None,
    ):
        """
        Initialize ToolManager.
        :param cfg: List of tool configuration file paths. If provided, will be used to generate server_configs.
        :param server_configs: List returned by create_server_parameters(). Used only if cfg is not provided (for backward compatibility).
        :param tool_blacklist: Optional set of (server_name, tool_name) tuples to blacklist.
        :param parallel_execution: Default for `execute_tool_calls_batch(parallel=...)` when caller passes None.
            If this argument is None, falls back to env var PARALLEL_TOOL_EXECUTION (default true).
            Set False to force sequential execution across all batches.
        """
        # If cfg is provided, use it to generate server_configs
        if cfg is not None:
            server_configs = get_mcp_server_configs_from_tool_cfg_paths(cfg)
        elif server_configs is None:
            server_configs = []

        self.server_configs = server_configs
        self.server_dict = {
            config["name"]: config["params"] for config in server_configs
        }
        self.browser_session = None
        self.tool_blacklist = tool_blacklist if tool_blacklist else set()

        if parallel_execution is None:
            env_val = os.environ.get("PARALLEL_TOOL_EXECUTION", "true").strip().lower()
            parallel_execution = env_val not in ("false", "0", "no", "off")
        self.parallel_execution: bool = bool(parallel_execution)

        if reliability_enabled is None:
            reliability_enabled = os.environ.get(
                "HARNESS_RELIABILITY_ENABLED", "0"
            ).strip().lower() in ("1", "true", "yes", "on")
        self.reliability_enabled = bool(reliability_enabled)
        if self.reliability_enabled:
            policy = reliability_policy or RetryPolicy(
                max_attempts=int(
                    os.environ.get("HARNESS_RELIABILITY_MAX_ATTEMPTS", "3")
                ),
                base_delay_s=float(
                    os.environ.get("HARNESS_RELIABILITY_BASE_DELAY", "0.5")
                ),
                max_delay_s=float(
                    os.environ.get("HARNESS_RELIABILITY_MAX_DELAY", "10")
                ),
            )
            self._step_executor: StepExecutor[Any] | None = StepExecutor(policy=policy)
        else:
            self._step_executor = None

        # Long-lived MCP session pool — gated on ``MCP_USE_SESSION_POOL``.
        # Lazily entered on first use so we do not pay the cost when the env
        # switch is off.
        self._session_pool: MCPSessionPool | None = (
            MCPSessionPool() if USE_SESSION_POOL else None
        )

        logger.info(
            f"ToolManager initialized, loaded servers: {list(self.server_dict.keys())} "
            f"(parallel_execution={self.parallel_execution}, "
            f"session_pool={'on' if USE_SESSION_POOL else 'off'}, "
            f"reliability={'on' if self.reliability_enabled else 'off'})"
        )
        if self.tool_blacklist:
            logger.info(f"Tool blacklist configured: {self.tool_blacklist}")

    def _is_huggingface_dataset_or_space_url(self, url):
        """
        Check if the URL is a Hugging Face dataset or space URL.
        :param url: The URL to check
        :return: True if it's a HuggingFace dataset or space URL, False otherwise
        """
        if not isinstance(url, str) or not url:
            return False
        normalized = url.strip()
        for _ in range(3):
            decoded = unquote(normalized)
            if decoded == normalized:
                break
            normalized = decoded
        candidates = [normalized.replace("\\", "/")]
        outer = urlsplit(candidates[0])
        if (outer.hostname or "").rstrip(".").casefold() == "r.jina.ai":
            nested = outer.path.lstrip("/")
            if nested.startswith(("http://", "https://")):
                candidates.append(nested)

        for candidate in candidates:
            parsed = urlsplit(candidate)
            hostname = (parsed.hostname or "").rstrip(".").casefold()
            path = "/" + posixpath.normpath(parsed.path).lstrip("/").casefold()
            if hostname == "datasets-server.huggingface.co":
                return True
            if hostname in {
                "huggingface.co",
                "www.huggingface.co",
                "hf.co",
                "www.hf.co",
            } and path.startswith(
                ("/datasets/", "/spaces/", "/api/datasets/", "/api/spaces/")
            ):
                return True
        return False

    def _should_block_hf_scraping(self, tool_name, arguments):
        """
        Check if we should block scraping of Hugging Face datasets/spaces.
        :param tool_name: The name of the tool being called
        :param arguments: The arguments passed to the tool
        :return: True if scraping should be blocked, False otherwise
        """
        return (
            tool_name in {"scrape", "scrape_and_extract_info"}
            and isinstance(arguments, dict)
            and self._is_huggingface_dataset_or_space_url(arguments.get("url"))
        )

    def get_server_params(self, server_name):
        """Get parameters for specified server"""
        return self.server_dict.get(server_name)

    async def _invoke_tool(
        self,
        server_name: str,
        server_params: Any,
        tool_name: str,
        arguments: dict,
    ) -> Any:
        """Dispatch a single tool call. Pool path or short-conn fallback.

        Raises ``asyncio.TimeoutError`` on hand-shake or call timeout — the
        caller converts that into an LLM-friendly error. Other exceptions
        propagate unchanged so existing error paths keep working.
        """
        if self._session_pool is not None and isinstance(
            server_params, StdioServerParameters
        ):
            return await self._session_pool.call_tool(
                server_name,
                update_server_params_with_context_var(server_params),
                tool_name,
                arguments,
            )
        if (
            self._session_pool is not None
            and isinstance(server_params, str)
            and (server_params.startswith(("http://", "https://")))
        ):
            return await self._session_pool.call_tool(
                server_name, server_params, tool_name, arguments
            )

        if isinstance(server_params, HttpMcpServerParameters):
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False
            ) as http_client:
                async with streamable_http_client(
                    server_params.url,
                    http_client=http_client,
                    terminate_on_close=True,
                ) as (read, write, _get_session_id):
                    async with ClientSession(
                        read, write, sampling_callback=None
                    ) as session:
                        await asyncio.wait_for(
                            session.initialize(), timeout=INIT_TIMEOUT_S
                        )
                        return await asyncio.wait_for(
                            session.call_tool(tool_name, arguments=arguments),
                            timeout=CALL_TIMEOUT_S,
                        )

        # Legacy short-conn fallback.
        if isinstance(server_params, StdioServerParameters):
            async with stdio_client(
                update_server_params_with_context_var(server_params)
            ) as (read, write):
                async with ClientSession(
                    read, write, sampling_callback=None
                ) as session:
                    await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
                    return await asyncio.wait_for(
                        session.call_tool(tool_name, arguments=arguments),
                        timeout=CALL_TIMEOUT_S,
                    )
        if isinstance(server_params, str) and server_params.startswith(
            ("http://", "https://")
        ):
            async with sse_client(server_params) as (read, write):
                async with ClientSession(
                    read, write, sampling_callback=None
                ) as session:
                    await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
                    return await asyncio.wait_for(
                        session.call_tool(tool_name, arguments=arguments),
                        timeout=CALL_TIMEOUT_S,
                    )
        raise TypeError(
            f"Unknown server params type for {server_name}: {type(server_params)}"
        )

    async def aclose(self) -> None:
        """Tear down the long-lived MCP session pool, if active.

        Idempotent — safe to call multiple times. Closing also tears down
        any Playwright session held by this manager.
        """
        if self._session_pool is not None:
            await self._session_pool.close()
        if self.browser_session is not None:
            try:
                close = getattr(self.browser_session, "close", None)
                if close is not None:
                    res = close()
                    if asyncio.iscoroutine(res):
                        await res
            except Exception as exc:  # noqa: BLE001
                logger.warning(f"Failed to close browser_session: {exc}")
            finally:
                self.browser_session = None

    async def _list_tools_for_server(self, server_name: str, server_params: Any) -> Any:
        """Return ``tools_response`` for one server, transparently choosing path.

        With the pool on, reuses the long-lived session. With the pool off,
        opens a fresh short-conn session — same behaviour as the legacy code.
        """
        if self._session_pool is not None and isinstance(
            server_params, StdioServerParameters
        ):
            return await self._session_pool.list_tools(
                server_name,
                update_server_params_with_context_var(server_params),
            )
        if (
            self._session_pool is not None
            and isinstance(server_params, str)
            and (server_params.startswith(("http://", "https://")))
        ):
            return await self._session_pool.list_tools(server_name, server_params)

        if isinstance(server_params, HttpMcpServerParameters):
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False
            ) as http_client:
                async with streamable_http_client(
                    server_params.url,
                    http_client=http_client,
                    terminate_on_close=True,
                ) as (read, write, _get_session_id):
                    async with ClientSession(
                        read, write, sampling_callback=None
                    ) as session:
                        await asyncio.wait_for(
                            session.initialize(), timeout=INIT_TIMEOUT_S
                        )
                        return await asyncio.wait_for(
                            session.list_tools(), timeout=INIT_TIMEOUT_S
                        )

        # Legacy short-conn fallback.
        if isinstance(server_params, StdioServerParameters):
            async with stdio_client(
                update_server_params_with_context_var(server_params)
            ) as (read, write):
                async with ClientSession(
                    read, write, sampling_callback=None
                ) as session:
                    await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
                    return await asyncio.wait_for(
                        session.list_tools(), timeout=INIT_TIMEOUT_S
                    )
        elif isinstance(server_params, str) and server_params.startswith(
            ("http://", "https://")
        ):
            async with sse_client(server_params) as (read, write):
                async with ClientSession(
                    read, write, sampling_callback=None
                ) as session:
                    await asyncio.wait_for(session.initialize(), timeout=INIT_TIMEOUT_S)
                    return await asyncio.wait_for(
                        session.list_tools(), timeout=INIT_TIMEOUT_S
                    )
        raise TypeError(
            f"Unknown server params type for {server_name}: {type(server_params)}"
        )

    async def _find_servers_with_tool(self, tool_name):
        """
        Find servers containing the specified tool name among all servers
        :param tool_name: Tool name to search for
        :return: List of server names containing the tool
        """
        servers_with_tool = []

        for config in self.server_configs:
            server_name = config["name"]
            server_params = config["params"]

            try:
                tools_response = await self._list_tools_for_server(
                    server_name, server_params
                )
            except Exception as e:
                logger.error(
                    "Error: Cannot connect or get tools from server "
                    f"'{server_name}' to find '{tool_name}': "
                    f"{format_exception_details(e)}"
                )
                continue

            is_stdio = isinstance(server_params, StdioServerParameters)
            for tool in tools_response.tools:
                # Blacklist only applies to stdio path historically — preserve that.
                if is_stdio and (server_name, tool.name) in self.tool_blacklist:
                    continue
                if tool.name == tool_name:
                    servers_with_tool.append(server_name)
                    break

        return servers_with_tool

    def _schema_cache_key(self, config: dict[str, Any]) -> str | None:
        """HMAC all schema-affecting launch inputs for pooled stdio servers.

        The process-random HMAC key prevents credentials from appearing in the
        cache key, logs, or persisted data. Explicit task-local context is
        excluded because runtime sessions are never shared between managers.
        """
        server_params = config["params"]
        if self._session_pool is None or not isinstance(
            server_params, StdioServerParameters
        ):
            return None

        server_name = str(config["name"])
        effective_environment = {
            **get_default_environment(),
            **(server_params.env or {}),
        }
        payload = {
            "version": 2,
            "server_name": server_name,
            "launch": server_params.model_dump(mode="json", exclude={"env"}),
            "env": {
                name: value
                for name, value in sorted(effective_environment.items())
                if name not in _TASK_LOCAL_SCHEMA_ENV_KEYS
            },
            "description_override": dict(
                config.get("description_override", {}) or {}
            ),
            "blacklist": sorted(
                tool
                for candidate_server, tool in self.tool_blacklist
                if candidate_server == server_name
            ),
        }
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode("utf-8")
        return hmac.new(
            _TOOL_SCHEMA_HMAC_KEY, encoded, digestmod=hashlib.sha256
        ).hexdigest()

    async def _discover_server_definitions(
        self, config: dict[str, Any]
    ) -> dict[str, Any]:
        server_name = config["name"]
        server_params = config["params"]
        if self._step_executor is None:
            tools_response = await self._list_tools_for_server(
                server_name, server_params
            )
        else:
            tools_response = await self._step_executor.execute(
                "mcp.discovery",
                lambda: self._list_tools_for_server(server_name, server_params),
                resource=server_name,
                validator=lambda response: bool(getattr(response, "tools", None)),
            )

        one_server_for_prompt: dict[str, Any] = {
            "name": server_name,
            "tools": [],
        }
        is_stdio = isinstance(server_params, StdioServerParameters)
        desc_override = config.get("description_override", {}) if is_stdio else {}
        for tool in tools_response.tools:
            if is_stdio and (server_name, tool.name) in self.tool_blacklist:
                logger.info(
                    f"Tool '{tool.name}' in server '{server_name}' is blacklisted, skipping."
                )
                continue
            description = (
                desc_override.get(tool.name, tool.description)
                if is_stdio
                else tool.description
            )
            one_server_for_prompt["tools"].append(
                {
                    "name": tool.name,
                    "description": description,
                    "schema": tool.inputSchema,
                }
            )
        return one_server_for_prompt

    async def _get_or_discover_server_definitions(
        self, config: dict[str, Any]
    ) -> dict[str, Any]:
        cache_key = self._schema_cache_key(config)
        if cache_key is None:
            return await self._discover_server_definitions(config)

        owns_discovery = False
        with _TOOL_SCHEMA_CACHE_LOCK:
            cached = _TOOL_SCHEMA_CACHE.get(cache_key)
            if cached is not None:
                return copy.deepcopy(cached)
            inflight = _TOOL_SCHEMA_INFLIGHT.get(cache_key)
            if inflight is None:
                inflight = Future()
                _TOOL_SCHEMA_INFLIGHT[cache_key] = inflight
                owns_discovery = True

        if not owns_discovery:
            return copy.deepcopy(
                await asyncio.shield(asyncio.wrap_future(inflight))
            )

        try:
            discovered = await self._discover_server_definitions(config)
        except asyncio.CancelledError:
            with _TOOL_SCHEMA_CACHE_LOCK:
                _TOOL_SCHEMA_INFLIGHT.pop(cache_key, None)
                inflight.cancel()
            raise
        except BaseException as exc:
            with _TOOL_SCHEMA_CACHE_LOCK:
                _TOOL_SCHEMA_INFLIGHT.pop(cache_key, None)
                inflight.set_exception(exc)
            raise

        cached_copy = copy.deepcopy(discovered)
        with _TOOL_SCHEMA_CACHE_LOCK:
            _TOOL_SCHEMA_CACHE[cache_key] = cached_copy
            _TOOL_SCHEMA_INFLIGHT.pop(cache_key, None)
            inflight.set_result(copy.deepcopy(cached_copy))
        return discovered

    async def get_all_tool_definitions(self) -> list[dict]:
        """Return prompt schemas, reusing safe static schemas in pool mode."""
        all_servers_for_prompt = []
        for config in self.server_configs:
            server_name = config["name"]
            empty_definition = {"name": server_name, "tools": []}
            logger.info(f"Getting tool definitions for server '{server_name}'...")

            try:
                one_server_for_prompt = (
                    await self._get_or_discover_server_definitions(config)
                )
            except Exception as e:
                if self.reliability_enabled:
                    raise
                logger.error(
                    "Error: Cannot connect or get tools from server "
                    f"'{server_name}': {format_exception_details(e)}"
                )
                all_servers_for_prompt.append(empty_definition)
                continue

            logger.info(
                f"Successfully obtained {len(one_server_for_prompt['tools'])} "
                f"tool definitions for server '{server_name}'."
            )
            all_servers_for_prompt.append(one_server_for_prompt)

        return all_servers_for_prompt

    @span()
    @with_timeout(900)
    async def execute_tool_call(self, server_name, tool_name, arguments) -> Any:
        """
        Execute a single tool call.
        :param server_name: Server name
        :param tool_name: Tool name
        :param arguments: Tool arguments dictionary
        :return: Dictionary containing result or error
        """

        # Original remote server call logic
        server_params = self.get_server_params(server_name)
        if not server_params:
            logger.error(
                f"Error: Attempting to call server '{server_name}' that was not found"
            )

            # Try to find the tool in all available servers
            suggested_servers = await self._find_servers_with_tool(tool_name)

            error_message = f"Server '{server_name}' not found."

            if len(suggested_servers) == 1:
                # Auto-correction: only one server contains the tool, try to auto-correct and execute
                correct_server = suggested_servers[0]
                logger.info(
                    f"Auto-correction: Server '{server_name}' not found, but found tool '{tool_name}' in '{correct_server}', trying to auto-correct and execute"
                )

                try:
                    # Recursive call, using the correct server name
                    corrected_result = await self.execute_tool_call(
                        correct_server, tool_name, arguments
                    )

                    # If auto-correction is successful, add a note in the result
                    if "result" in corrected_result:
                        # Add auto-correction note in the result, including the reason for the correction
                        correction_note = f"[Auto-corrected: Server '{server_name}' not found, but tool '{tool_name}' was found only in server '{correct_server}', so automatically used '{correct_server}' instead] "
                        corrected_result["result"] = correction_note + str(
                            corrected_result["result"]
                        )
                        return corrected_result
                    elif "error" in corrected_result:
                        # If there is an error after auto-correction, add a note in the error message
                        correction_note = f"[Auto-corrected: Server '{server_name}' not found, but tool '{tool_name}' was found only in server '{correct_server}', attempted auto-correction but still failed] "
                        corrected_result["error"] = correction_note + str(
                            corrected_result["error"]
                        )
                        return corrected_result

                except Exception as auto_correct_error:
                    logger.error(f"Auto-correction failed: {auto_correct_error}")
                    error_message += f" Found tool '{tool_name}' in server '{correct_server}' and attempted auto-correction, but it failed: {str(auto_correct_error)}"

            elif len(suggested_servers) > 1:
                error_message += f" However, found tool '{tool_name}' in these servers: {', '.join(suggested_servers)}. You may want to use one of these servers instead."
            else:
                error_message += (
                    " It is possible that the server_name and tool_name were confused or mixed up. "
                    "You should try again and carefully check the server name and tool name provided in the system prompt."
                )

            return {
                "server_name": server_name,
                "tool_name": tool_name,
                "error": error_message,
            }

        # Reject public benchmark dataset/answer assets before a reader provider
        # or its optional summary LLM receives the URL. This extends the existing
        # scrape guard to the project's native Jina tool without changing normal
        # web-page behavior.
        if self._should_block_hf_scraping(tool_name, arguments):
            return {
                "server_name": server_name,
                "tool_name": tool_name,
                "result": (
                    "You are trying to scrape a Hugging Face dataset for answers, "
                    "please do not use the scrape tool for this purpose."
                ),
            }

        logger.info(f"Connecting to server '{server_name}' to call tool '{tool_name}'")

        if server_name == "playwright":
            try:
                if self.browser_session is None:
                    self.browser_session = PlaywrightSession(server_params)
                    await self.browser_session.connect()
                tool_result = await self.browser_session.call_tool(
                    tool_name, arguments=arguments
                )

                # Check if result is empty and provide better feedback
                if tool_result is None or tool_result == "":
                    logger.error(
                        f"Tool '{tool_name}' returned empty result, this may be normal (such as delete operations) or the tool execution may have issues"
                    )
                    return {
                        "server_name": server_name,
                        "tool_name": tool_name,
                        "result": f"Tool '{tool_name}' returned empty result - this may be expected (e.g., delete operations) or indicate an issue with tool execution",
                    }

                return {
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "result": tool_result,
                }
            except Exception as e:
                return {
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "error": f"Tool call failed: {str(e)}",
                }
        else:
            try:
                result_content = None
                try:
                    tool_result = await self._invoke_tool(
                        server_name, server_params, tool_name, arguments
                    )
                except asyncio.TimeoutError:
                    logger.error(
                        f"Tool '{tool_name}' on '{server_name}' "
                        f"timed out after {CALL_TIMEOUT_S}s"
                    )
                    return {
                        "server_name": server_name,
                        "tool_name": tool_name,
                        "error": (
                            f"Tool execution timed out after {CALL_TIMEOUT_S:.0f}s. "
                            "The MCP server may have stalled. You can retry, or "
                            "break the work into smaller calls."
                        ),
                    }
                except TypeError:
                    raise
                except Exception as tool_error:
                    logger.error(f"Tool execution error: {tool_error}")
                    return {
                        "server_name": server_name,
                        "tool_name": tool_name,
                        "error": f"Tool execution failed: {str(tool_error)}",
                    }

                # Safely extract result content without changing original format.
                if tool_result.content and len(tool_result.content) > 0:
                    text_content = tool_result.content[-1].text
                    if text_content is not None and text_content.strip():
                        result_content = text_content  # Preserve original format!
                    else:
                        result_content = (
                            f"Tool '{tool_name}' completed but returned empty text "
                            "- this may be expected or indicate an issue"
                        )
                else:
                    result_content = (
                        f"Tool '{tool_name}' completed but returned no content "
                        "- this may be expected or indicate an issue"
                    )

                if getattr(tool_result, "isError", False):
                    if tool_result.content:
                        error_message = f"MCP tool reported an error: {result_content}"
                    else:
                        error_message = "MCP tool reported an error without details"
                    logger.error(
                        f"Tool '{tool_name}' (server: '{server_name}') "
                        "reported an execution error."
                    )
                    return {
                        "server_name": server_name,
                        "tool_name": tool_name,
                        "error": error_message,
                    }

                if not tool_result.content:
                    logger.error(
                        f"Tool '{tool_name}' returned empty content, "
                        f"tool_result.content: {tool_result.content}"
                    )

                # Post hoc check for browsing agent reading answers from HF datasets.
                if self._should_block_hf_scraping(tool_name, arguments):
                    result_content = (
                        "You are trying to scrape a Hugging Face dataset for "
                        "answers, please do not use the scrape tool for this purpose."
                    )

                logger.info(
                    f"Tool '{tool_name}' (server: '{server_name}') called successfully."
                )

                if (
                    isinstance(result_content, str)
                    and "Unknown tool:" in result_content
                ):
                    suggested_servers = await self._find_servers_with_tool(tool_name)
                    if len(suggested_servers) == 1:
                        logger.info(
                            f"Auto-correction: Tool '{tool_name}' not found in '{server_name}', trying '{suggested_servers[0]}'"
                        )
                        return await self.execute_tool_call(
                            suggested_servers[0], tool_name, arguments
                        )

                return {
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "result": result_content,  # Return extracted text content
                }

            except Exception as outer_e:  # Rename this to outer_e to avoid shadowing
                logger.error(
                    f"Error: Failed to call tool '{tool_name}' (server: '{server_name}'): {outer_e}"
                )
                # import traceback
                # traceback.print_exc() # Print detailed stack trace for debugging

                # Store the original error message for later use
                error_message = str(outer_e)

                if (
                    tool_name == "scrape"
                    and "unhandled errors" in error_message
                    and "url" in arguments
                    and arguments["url"] is not None
                ):
                    try:
                        logger.info("Attempting to use MarkItDown for fallback...")
                        from markitdown import MarkItDown

                        md = MarkItDown(
                            docintel_endpoint="<document_intelligence_endpoint>"
                        )
                        result = md.convert(arguments["url"])
                        logger.info("Successfully used MarkItDown")
                        return {
                            "server_name": server_name,
                            "tool_name": tool_name,
                            "result": result.text_content,  # Return extracted text content
                        }
                    except (
                        Exception
                    ) as inner_e:  # Use a different name to avoid shadowing
                        # Log the inner exception if needed
                        logger.error(f"Fallback also failed: {inner_e}")
                        # No need for pass here as we'll continue to the return statement

                # Always use the outer exception for the final error response
                return {
                    "server_name": server_name,
                    "tool_name": tool_name,
                    "error": f"Tool call failed: {error_message}",
                }

    async def _execute_one_safe(self, tool_call: dict) -> dict:
        """Execute a single tool call, converting any exception (incl. TimeoutError) to an error result dict."""
        server_name = tool_call["server_name"]
        tool_name = tool_call["tool_name"]
        arguments = tool_call["arguments"]
        try:
            return await self.execute_tool_call(
                server_name=server_name, tool_name=tool_name, arguments=arguments
            )
        except Exception as e:
            logger.error(
                f"Tool '{tool_name}' (server: '{server_name}') "
                f"execution failed: {e}"
            )
            return {
                "server_name": server_name,
                "tool_name": tool_name,
                "error": f"Tool call failed: {str(e)}",
            }

    async def _execute_one_required(self, tool_call: dict) -> dict:
        """Execute an opt-in required call; error results become step failures."""

        if self._step_executor is None:
            return await self._execute_one_safe(tool_call)

        server_name = tool_call["server_name"]
        tool_name = tool_call["tool_name"]
        arguments = tool_call["arguments"]

        async def operation() -> dict:
            result = await self.execute_tool_call(
                server_name=server_name,
                tool_name=tool_name,
                arguments=arguments,
            )
            if isinstance(result, dict) and result.get("error"):
                raise RuntimeError(str(result["error"]))
            return result

        return await self._step_executor.execute(
            "mcp.tool_call",
            operation,
            resource=server_name,
        )

    async def execute_tool_calls_batch(
        self,
        tool_calls: tuple,
        max_tool_calls: int = 10,
        parallel: bool | None = None,
    ) -> tuple[list[tuple[str, dict]], bool]:
        """
        Execute a batch of tool calls.

        :param tool_calls: Tuple of tool calls
        :param max_tool_calls: Maximum number of tool calls to execute
        :param parallel: If True and len(tool_calls)>1, run concurrently via asyncio.gather.
            If None, fall back to the instance default `self.parallel_execution` (default True).
            Set False (or env PARALLEL_TOOL_EXECUTION=false) to force sequential execution.
        :return: Tuple of tool call results and whether the tool calls exceeded the limit
        """
        if len(tool_calls) > max_tool_calls:
            tool_calls = tool_calls[:max_tool_calls]
            exceeded = True
        else:
            exceeded = False

        use_parallel = self.parallel_execution if parallel is None else parallel

        execute_one = (
            self._execute_one_required
            if self.reliability_enabled
            else self._execute_one_safe
        )

        if use_parallel and len(tool_calls) > 1:
            results_unordered = await asyncio.gather(
                *[execute_one(tc) for tc in tool_calls],
                return_exceptions=self.reliability_enabled,
            )
            if self.reliability_enabled:
                for result in results_unordered:
                    if isinstance(result, BaseException):
                        raise result
            results = list(zip([tc["id"] for tc in tool_calls], results_unordered))
        else:
            results = []
            for tc in tool_calls:
                results.append((tc["id"], await execute_one(tc)))

        return results, exceeded

    def format_tool_results(self, results):
        ret = []
        for call_id, result in results:
            ret.append((call_id, format_tool_result(result)))
        return ret
