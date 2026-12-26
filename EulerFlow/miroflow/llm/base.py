# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
LLM client base class module
"""

import asyncio
import dataclasses
import json
import os
import re
from abc import ABC, abstractmethod
from typing import (
    Any,
    Dict,
    List,
    Optional,
)

from omegaconf import DictConfig

from miroflow.logging.task_tracer import get_tracer
from miroflow.logging.decorators import span
import uuid

logger = get_tracer()


class ContextLimitError(Exception):
    """Context limit exceeded - non-retriable."""

    pass


class QuotaExhaustedError(Exception):
    """Model balance / search API quota exhausted - non-retriable, stops the batch.

    Unlike a transient error, an exhausted quota will not recover within the run,
    so retrying just burns time. Raising this propagates out of agent.run and is
    turned into a batch-level stop signal (see run_eval_batch).
    """

    def __init__(self, source: str, message: str = "") -> None:
        # source: "model" | "jina" | "serper" | other tool name
        self.source = source
        super().__init__(f"[{source}] {message}" if message else f"[{source}]")


# Default markers that indicate an exhausted quota / balance (not auth/rate-limit).
# Lowercased substring match against the error text. 401/auth failures are NOT
# included on purpose (bad key != no money, should fail normally not stop batch).
_DEFAULT_QUOTA_MARKERS = (
    "insufficient_quota",
    "insufficient balance",
    "insufficientbalanceerror",
    "exceeded your current quota",
    "not enough credits",
    "not enough balance",
    "payment required",
    "arrearage",
    "欠费",
    "余额不足",
    "额度不足",
)


def is_quota_error(text: str) -> bool:
    """True if `text` looks like a quota/balance-exhaustion error.

    Marker set can be overridden via env ``QUOTA_ERROR_MARKERS`` (comma-separated,
    case-insensitive) so serper/jina wording changes can be hot-patched without a
    code change.
    """
    if not text:
        return False
    override = os.environ.get("QUOTA_ERROR_MARKERS", "").strip()
    if override:
        markers = tuple(
            m.strip().lower() for m in override.split(",") if m.strip()
        )
    else:
        markers = _DEFAULT_QUOTA_MARKERS
    low = text.lower()
    return any(m in low for m in markers)


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off"}


@dataclasses.dataclass
class LLMOutput(ABC):
    """LLM output data class"""

    response_text: str
    is_invalid: bool
    assistant_message: dict
    raw_response: Any


class LLMClientBase(ABC):
    """LLM client base class"""

    # Whether this client implements the `native` tool protocol (declares tools to
    # the API and exchanges structured calls). See miroflow/llm/tool_protocol.py.
    SUPPORTS_NATIVE_TOOLS = False

    @property
    def tool_protocol(self):
        """The tool protocol this client's LLM config selects (`tool_protocol:`)."""
        from miroflow.llm.tool_protocol import resolve_tool_protocol

        return resolve_tool_protocol(getattr(self, "cfg", None))

    @property
    def native_tool_calls(self) -> bool:
        """Declare tools to the API and keep calls as tool_use / tool_result blocks."""
        return self.tool_protocol.native

    def __init__(self, cfg: DictConfig):
        self.cfg = cfg
        if cfg.get("tool_protocol") is not None and not self.SUPPORTS_NATIVE_TOOLS:
            raise ValueError(
                f"{self.__class__.__name__} does not implement native tool calls. "
                "Use GPT5OpenAIClient for OpenAI function calls."
            )
        if self.SUPPORTS_NATIVE_TOOLS:
            from miroflow.llm.tool_protocol import resolve_tool_protocol

            resolve_tool_protocol(cfg)

        # Explicitly assign from cfg object
        self.provider_class: str = self.cfg.provider_class
        self.model_name: str = self.cfg.model_name
        self.temperature: float = self.cfg.temperature
        self.top_p: float = self.cfg.top_p
        self.min_p: float = self.cfg.min_p
        self.top_k: int = self.cfg.top_k
        self.reasoning_effort: str = self.cfg.reasoning_effort
        self.repetition_penalty: float = self.cfg.repetition_penalty
        self.max_tokens: int = self.cfg.max_tokens
        self.max_context_length: int = self.cfg.max_context_length
        self.async_client: bool = self.cfg.async_client
        request_timeout = self.cfg.get("request_timeout", None)
        if request_timeout is None:
            request_timeout = os.environ.get("LLM_REQUEST_TIMEOUT", "300")
        self.request_timeout: float = float(request_timeout)
        trust_env = self.cfg.get("trust_env", None)
        if trust_env is None:
            trust_env = os.environ.get("LLM_TRUST_ENV", "true")
        self.trust_env: bool = _as_bool(trust_env, True)

        # Token usage tracking for proactive context limit management
        self.last_call_tokens: dict = {}

        # Cumulative token usage across all calls (for billing summary)
        self.total_tokens: dict = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "cached_tokens": 0,
        }

        # Billing prices (USD per million tokens); 0.0 = not configured
        self.billing_enabled: bool = bool(self.cfg.get("billing_enabled", False))
        self.billing_price_input: float = float(
            self.cfg.get("billing_price_input", 0.0)
        )
        self.billing_price_cached_input: float = float(
            self.cfg.get("billing_price_cached_input", 0.0)
        )
        self.billing_price_output: float = float(
            self.cfg.get("billing_price_output", 0.0)
        )

        self.use_tool_calls: Optional[bool] = self.cfg.get("use_tool_calls", True)
        self.disable_cache_control: bool = self.cfg.disable_cache_control
        self.keep_tool_result: int = self.cfg.get("keep_tool_result", -1)
        # Old results are dropped this many at a time (1 = one per turn).
        self.keep_tool_result_batch: int = self.cfg.get("keep_tool_result_batch", 1)
        self.strip_think_from_history: bool = self.cfg.get(
            "strip_think_from_history", False
        )

        self.client = self._create_client(self.cfg)

        logger.info(
            f"LLMClient (class={self.__class__.__name__},provider={self.provider_class},model_name={self.model_name}) initialized"
        )

    @abstractmethod
    def _create_client(self, config: DictConfig) -> Any:
        """Create specific LLM client"""
        raise NotImplementedError("must override in subclass")

    @abstractmethod
    async def _create_message(
        self,
        system_prompt: str,
        messages: List[Dict],
        tools_definitions: List[Dict],
        keep_tool_result: int = -1,
    ) -> Any:
        """Create provider-specific message - implemented by subclass"""
        raise NotImplementedError("subclass must implement this")

    @abstractmethod
    def process_llm_response(self, llm_response) -> tuple[str, bool, dict]:
        """
        Process LLM response - implemented by subclass

        Returns:
            tuple[str, bool, dict]: (response_text, is_invalid, assistant_message)
            - response_text: The text content of the response
            - is_invalid: Whether the response is invalid and should break the loop
            - assistant_message: The message dict to append to message_history

        Note:
            This method no longer modifies message_history in-place.
            The caller is responsible for appending assistant_message to message_history.
        """
        pass

    @abstractmethod
    def extract_tool_calls_info(
        self, llm_response, assistant_response_text
    ) -> tuple[list, list]:
        """Extract tool call information - implemented by subclass"""
        pass

    def _strip_think_from_messages(self, messages: List[Dict]) -> List[Dict]:
        """Strip <think>...</think> blocks from assistant messages."""
        think_pattern = re.compile(r"<think>.*?</think>\s*", re.DOTALL)
        for msg in messages:
            if msg.get("role") == "assistant":
                content = msg.get("content", "")
                if isinstance(content, str):
                    msg["content"] = think_pattern.sub("", content)
        return messages

    def _remove_tool_result_from_messages(
        self, messages, keep_tool_result, strip_think=False
    ):
        """Remove tool results from messages and optionally strip think blocks."""
        messages_copy = [m.copy() for m in messages]

        if strip_think:
            messages_copy = self._strip_think_from_messages(messages_copy)

        if keep_tool_result >= 0:
            # Find indices of all user messages
            user_indices = [
                i
                for i, msg in enumerate(messages_copy)
                if msg.get("role") == "user" or msg.get("role") == "tool"
            ]

            if (
                len(user_indices) > 1
            ):  # Only proceed if there are more than one user message
                first_user_idx = user_indices[0]  # Always keep the first user message

                # Calculate how many messages to keep from the end
                # If keep_tool_result is 0, we only keep the first message
                num_to_keep = (
                    0
                    if keep_tool_result == 0
                    else min(keep_tool_result, len(user_indices) - 1)
                )
                # Dropping one more result every turn rewrites the middle of the
                # history on every request, so a provider's prompt cache never
                # matches past that point. With a batch the cut-off only moves
                # once per `batch` turns and the prefix is stable in between;
                # the window then holds keep_tool_result .. +batch-1 results.
                batch = int(getattr(self, "keep_tool_result_batch", 1) or 1)
                if batch > 1 and keep_tool_result > 0:
                    trimmable = len(user_indices) - 1
                    omitted = max(0, trimmable - keep_tool_result) // batch * batch
                    num_to_keep = trimmable - omitted

                # Get indices of messages to keep from the end
                last_indices_to_keep = (
                    user_indices[-num_to_keep:] if num_to_keep > 0 else []
                )

                # Combine first message and last k messages
                indices_to_keep = [first_user_idx] + last_indices_to_keep

                logger.debug("\n=======>>>>>> Message retention summary:")
                logger.debug(f"Total user messages: {len(user_indices)}")
                logger.debug(f"Keeping first message at index: {first_user_idx}")
                logger.debug(
                    f"Keeping last {num_to_keep} messages at indices: {last_indices_to_keep}"
                )
                logger.debug(f"Total messages to keep: {len(indices_to_keep)}")

                for i, msg in enumerate(messages_copy):
                    if (
                        msg.get("role") == "user" or msg.get("role") == "tool"
                    ) and i not in indices_to_keep:
                        logger.debug(f"Omitting content for user message at index {i}")
                        msg["content"] = "Tool result is omitted to save tokens."
            elif user_indices:  # This means only 1 user message exists
                logger.debug(
                    "\n=======>>>>>> Only 1 user message found. Keeping it as is."
                )
            else:  # No user messages at all
                logger.debug("\n=======>>>>>> No user messages found in the history.")

            logger.debug(
                f"\n\n=======>>>>>> Messages after potential content omission: {json.dumps(messages_copy, indent=4, ensure_ascii=False)}\n\n"
            )
        elif keep_tool_result == -1:
            # No processing
            pass

        return messages_copy

    @span()
    async def create_message(
        self,
        message_text: str = None,
        system_prompt: str = None,
        message_history: List[Dict] = None,
        tool_definitions: List[Dict] = None,
        keep_tool_result: int = None,
    ):
        """
        Call LLM to generate response, supports tool calls - unified implementation
        """
        assert (
            message_text is not None or message_history is not None
        ), "Either message_text or message_history must be provided"
        assert (
            message_text is None or message_history is None
        ), "Only one of message_text or message_history can be provided"

        # Use config value if not explicitly provided
        if keep_tool_result is None:
            keep_tool_result = self.keep_tool_result

        if message_history is None:
            message_history = []
        if message_text is not None:
            message_history.append(
                {"role": "user", "content": [{"type": "text", "text": message_text}]}
            )

        response = None

        # Unified LLM call handling
        response = await self._create_message(
            system_prompt=system_prompt,
            messages=message_history,
            tools_definitions=tool_definitions,
            keep_tool_result=keep_tool_result,
        )
        for key in ("prompt_tokens", "completion_tokens", "cached_tokens"):
            self.total_tokens[key] += self.last_call_tokens.get(key, 0)
        response_text, is_invalid, assistant_message = self.process_llm_response(
            response
        )
        return LLMOutput(
            response_text=response_text,
            is_invalid=is_invalid,
            assistant_message=assistant_message,
            raw_response=response,
        )

    @staticmethod
    async def convert_tool_definition_to_tool_call(tools_definitions):
        tool_list = []
        # Handle None case (when SummaryGenerator or other components don't provide tools)
        if tools_definitions is None:
            return tool_list

        for server in tools_definitions:
            if "tools" in server and len(server["tools"]) > 0:
                for tool in server["tools"]:
                    tool_def = dict(
                        type="function",
                        function=dict(
                            name=f"{server['name']}-{tool['name']}",
                            description=tool["description"],
                            parameters=tool["schema"],
                        ),
                    )
                    tool_list.append(tool_def)
        return tool_list

    def close(self):
        """Close client connection"""
        if hasattr(self.client, "close"):
            if asyncio.iscoroutinefunction(self.client.close):
                # For async clients, we can't directly call close here
                # Need to call it in an async function
                logger.debug(
                    "Skipping async client close — must be called from async context"
                )
            else:
                self.client.close()
        elif hasattr(self.client, "_client") and hasattr(self.client._client, "close"):
            # Some clients may have an internal _client attribute
            self.client._client.close()
        else:
            # If the client doesn't have a close method, or is async, we skip
            logger.debug("Client has no close method, skipping cleanup")

    def _format_response_for_log(self, response) -> Dict:
        """Format response for logging"""
        if not response:
            return {}

        # Basic response information
        formatted: dict[str, Any] = {
            "response_type": type(response).__name__,
        }

        # Anthropic response
        if hasattr(response, "content"):
            formatted["content"] = []
            for block in response.content:
                if hasattr(block, "type"):
                    if block.type == "text":
                        formatted["content"].append(
                            {
                                "type": "text",
                                "text": block.text[:500] + "..."
                                if len(block.text) > 500
                                else block.text,
                            }
                        )
                    elif block.type == "tool_use":
                        formatted["content"].append(
                            {
                                "type": "tool_use",
                                "id": block.id,
                                "name": block.name,
                                "input": str(block.input)[:200] + "..."
                                if len(str(block.input)) > 200
                                else str(block.input),
                            }
                        )

        # OpenAI response
        if hasattr(response, "choices"):
            formatted["choices"] = []
            for choice in response.choices:
                choice_data = {"finish_reason": choice.finish_reason}
                if hasattr(choice, "message"):
                    message = choice.message
                    choice_data["message"] = {
                        "role": message.role,
                        "content": message.content[:500] + "..."
                        if message.content and len(message.content) > 500
                        else message.content,
                    }
                    if hasattr(message, "tool_calls") and message.tool_calls:
                        choice_data["message"]["tool_calls_count"] = len(
                            message.tool_calls
                        )
                formatted["choices"].append(choice_data)

        return formatted

    @abstractmethod
    def update_message_history(
        self,
        message_history: list[dict[str, Any]],
        tool_call_info: list[Any],
        tool_calls_exceeded: bool = False,
    ):
        raise NotImplementedError("must implement in subclass")

    @abstractmethod
    def handle_max_turns_reached_summary_prompt(
        self, message_history: list[dict[str, Any]], summary_prompt: str
    ):
        raise NotImplementedError("must implement in subclass")

    def _inject_message_ids(self, message_history: list[dict]) -> None:
        """Inject unique message IDs to user messages to avoid cache hits"""

        def _generate_message_id() -> str:
            """Generate random message ID using common LLM format"""
            # Use 8-character random hex string, similar to OpenAI API format, avoid cross-conversation cache hits
            return f"msg_{uuid.uuid4().hex[:8]}"

        for message in message_history:
            if message.get("role") != "user":
                continue
            content = message.get("content")
            if isinstance(content, list):
                for item in content:
                    if item.get("type") == "text" and not item["text"].startswith(
                        "[msg_"
                    ):
                        item["text"] = f"[{_generate_message_id()}] {item['text']}"
            elif isinstance(content, str) and not content.startswith("[msg_"):
                message["content"] = f"[{_generate_message_id()}] {content}"

    def _estimate_tokens(self, text: str) -> int:
        """Default token estimation. Subclasses can override with tiktoken."""
        return len(text) // 4

    def ensure_summary_context(
        self, message_history: list, summary_prompt: str
    ) -> tuple[bool, list]:
        """
        Check if the context still has room for a summary call.
        If not, remove the last assistant-user pair from message_history.

        Returns:
            (can_continue, message_history):
              - can_continue=True means there is still room, continue the loop
              - can_continue=False means context is near limit, break the loop
        """
        # If max_context_length is not set (<=0), skip the check entirely
        if self.max_context_length <= 0:
            return True, message_history

        # If no token usage recorded yet (first call), skip the check
        last_prompt_tokens = self.last_call_tokens.get("prompt_tokens", 0)
        last_completion_tokens = self.last_call_tokens.get("completion_tokens", 0)
        if last_prompt_tokens == 0:
            return True, message_history

        buffer_factor = 1.5

        # Estimate tokens for the summary prompt
        summary_tokens = int(self._estimate_tokens(summary_prompt) * buffer_factor)

        # Estimate tokens for the last user message (most recent tool result)
        last_user_content = ""
        if message_history and message_history[-1].get("role") == "user":
            content = message_history[-1].get("content", "")
            if isinstance(content, list):
                last_user_content = " ".join(
                    item.get("text", "")
                    for item in content
                    if isinstance(item, dict) and item.get("type") == "text"
                )
            elif isinstance(content, str):
                last_user_content = content
        last_user_tokens = int(self._estimate_tokens(last_user_content) * buffer_factor)

        # Estimate total: previous context + new completion + summary ability
        estimated_total = (
            last_prompt_tokens
            + last_completion_tokens
            + last_user_tokens
            + summary_tokens
            + self.max_tokens
            + 1000  # safety buffer
        )

        logger.info(f"Context check: {estimated_total}/{self.max_context_length}")

        if estimated_total >= self.max_context_length:
            # Not enough room -- remove last assistant+user pair
            if message_history and message_history[-1].get("role") == "user":
                message_history.pop()
            if message_history and message_history[-1].get("role") == "assistant":
                message_history.pop()
            logger.info("Context limit reached, removed last assistant-user pair")
            return False, message_history

        return True, message_history

    def __repr__(self):
        return f"LLMClientBase(provider_class={self.provider_class}, model_name={self.model_name})"


# Backward compatible alias
LLMProviderClientBase = LLMClientBase
