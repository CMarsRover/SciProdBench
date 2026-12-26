# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
import json
import os
import uuid
from typing import Any, Dict, List

import httpx
import tiktoken
from omegaconf import DictConfig
from openai import AsyncOpenAI, OpenAI
from tenacity import (
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from miroflow.llm.base import (
    LLMClientBase,
    ContextLimitError,
    QuotaExhaustedError,
    is_quota_error,
)

from miroflow.llm.tool_protocol import (
    append_tool_results,
    as_blocks,
    block_text,
    flatten_tool_blocks,
    native_tool_specs,
    openai_tools,
    repair_tool_pairing,
    split_native_name,
    to_openai_messages,
    tool_results_message,
)
from miroflow.logging.task_tracer import get_tracer

logger = get_tracer()

_LLM_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES", "3"))


class GPT5OpenAIClient(LLMClientBase):
    """OpenAI-compatible chat completions (GPT, DeepSeek, Grok, Kimi, relays, ...).

    Only structured tool_calls trigger execution. Internal tool_use and
    tool_result blocks are converted to OpenAI messages before each request.
    """

    SUPPORTS_NATIVE_TOOLS = True

    def _create_client(self, config: DictConfig):
        """Create configured OpenAI client"""
        if self.async_client:
            return AsyncOpenAI(
                api_key=self.cfg.api_key,
                base_url=self.cfg.base_url,
                timeout=self.request_timeout,
                http_client=httpx.AsyncClient(
                    proxy=None,
                    trust_env=self.trust_env,
                    timeout=self.request_timeout,
                ),
            )
        else:
            return OpenAI(
                api_key=self.cfg.api_key,
                base_url=self.cfg.base_url,
                timeout=self.request_timeout,
                http_client=httpx.Client(
                    proxy=None,
                    trust_env=self.trust_env,
                    timeout=self.request_timeout,
                ),
            )

    @retry(
        wait=wait_exponential(multiplier=5, max=30),
        stop=stop_after_attempt(_LLM_MAX_RETRIES),
        retry=retry_if_not_exception_type((asyncio.CancelledError, ContextLimitError, QuotaExhaustedError)),
        reraise=True,
    )
    async def _create_message(
        self,
        system_prompt: str,
        messages: List[Dict[str, Any]],
        tools_definitions,
        keep_tool_result: int = -1,
    ):
        """
        Send message to OpenAI API.
        :param system_prompt: System prompt string.
        :param messages: Message history list.
        :return: OpenAI API response object or None (if error).
        """
        logger.debug(f" Calling LLM ({'async' if self.async_client else 'sync'})")
        # put the system prompt in the first message since OpenAI API does not support system prompt in
        if system_prompt:
            target_role = "system"

            # Check if there are already system or  messages
            if messages and messages[0]["role"] in ["system", "developer"]:
                # Replace existing message with correct role
                messages[0] = {
                    "role": target_role,
                    "content": [dict(type="text", text=system_prompt)],
                }
            else:
                # Insert new message
                messages.insert(
                    0,
                    {
                        "role": target_role,
                        "content": [dict(type="text", text=system_prompt)],
                    },
                )

        messages_copy = self._remove_tool_result_from_messages(
            messages, keep_tool_result
        )

        lead = 1 if messages_copy and messages_copy[0]["role"] in ("system", "developer") else 0
        body = repair_tool_pairing(messages_copy[lead:])
        specs, self._native_tool_map = native_tool_specs(
            tools_definitions if tools_definitions is not None else getattr(self, "tool_definitions", None)
        )
        tools = openai_tools(specs)
        if not tools:
            body = flatten_tool_blocks(body)
        messages_copy = messages_copy[:lead] + body

        # Apply cache control
        if self.disable_cache_control:
            processed_messages = messages_copy
        else:
            processed_messages = self._apply_cache_control(messages_copy)
        processed_messages = to_openai_messages(processed_messages)

        params = None
        try:
            temperature = self.temperature

            extra_body = {}

            # Add top_k and min_p through extra_body for OpenRouter
            if self.top_k != -1:
                extra_body["top_k"] = self.top_k
            if self.min_p != 0.0:
                extra_body["min_p"] = self.min_p
            if self.repetition_penalty != 1.0:
                extra_body["repetition_penalty"] = self.repetition_penalty

            params = {
                "model": self.model_name,
                "temperature": temperature,
                "max_completion_tokens": self.max_tokens,
                "messages": processed_messages,
                "stream": False,
                "extra_body": extra_body,
            }

            # Add optional parameters only if they have non-default values
            if self.top_p != 1.0:
                params["top_p"] = self.top_p
            if self.reasoning_effort is not None:
                params["reasoning_effort"] = self.reasoning_effort
            if tools:
                params["tools"] = tools

            response = await self._create_completion_with_service_tier_fallback(
                params, self.async_client
            )

            if (
                response is None
                or response.choices is None
                or len(response.choices) == 0
            ):
                logger.debug(f"LLM call failed: response = {response}")
                raise Exception(f"LLM call failed [rare case]: response = {response}")

            # finish_reason=length means the completion hit max_tokens (or the
            # remaining window), not that the prompt overflowed. Return the
            # truncated text so RollbackMiddleware can retry; only API errors
            # below should raise ContextLimitError.
            if response.choices and response.choices[0].finish_reason == "length":
                logger.info(
                    "LLM finish_reason is 'length' (truncated completion); "
                    "returning response for middleware retry instead of "
                    "treating it as a context-window overflow"
                )

            if (
                response.choices
                and response.choices[0].finish_reason == "stop"
                and (response.choices[0].message.content or "").strip() == ""
                and not getattr(response.choices[0].message, "tool_calls", None)
            ):
                logger.debug(
                    "LLM finish_reason is 'stop', but content is empty, triggering Error"
                )
                raise Exception("LLM finish_reason is 'stop', but content is empty")

            # Track token usage for proactive context limit management
            if hasattr(response, "usage") and response.usage:
                cached = 0
                details = getattr(response.usage, "prompt_tokens_details", None)
                if details:
                    cached = getattr(details, "cached_tokens", 0) or 0
                self.last_call_tokens = {
                    "prompt_tokens": getattr(response.usage, "prompt_tokens", 0) or 0,
                    "completion_tokens": getattr(response.usage, "completion_tokens", 0)
                    or 0,
                    "cached_tokens": cached,
                }

            logger.debug(
                f"LLM call finish_reason: {getattr(response.choices[0], 'finish_reason', 'N/A')}"
            )
            return response
        except asyncio.CancelledError:
            logger.debug("[WARNING] LLM API call was cancelled during execution")
            raise
        except Exception as e:
            error_str = str(e)
            if (
                "Input is too long for requested model" in error_str
                or "input length and `max_tokens` exceed context limit" in error_str
                or "maximum context length" in error_str
                or "prompt is too long" in error_str
                or "exceeds the maximum length" in error_str
                or "exceeds the maximum allowed length" in error_str
                or "Input tokens exceed the configured limit" in error_str
            ):
                logger.debug(f"OpenRouter LLM Context limit exceeded: {error_str}")
                raise ContextLimitError(f"Context limit exceeded: {error_str}")

            # Quota / balance exhausted: non-retriable, propagate to stop the batch.
            if is_quota_error(error_str):
                logger.error(f"GPT5 LLM quota/balance exhausted: {error_str}")
                raise QuotaExhaustedError("model", error_str)

            logger.error(
                f"GPT5 LLM call failed [{type(e).__name__}]: {str(e)}",
                exc_info=True,
            )
            raise e

    async def _create_completion_with_service_tier_fallback(
        self, params: Dict[str, Any], is_async: bool
    ):
        """Helper to create a completion, handling async and sync calls."""
        # if is_async:
        #     return await self.client.chat.completions.create(**params)
        # else:
        #     return self.client.chat.completions.create(**params)
        flex_params = dict(params)
        # flex_params["service_tier"] = "flex"

        try:
            logger.debug("LLM call (standard tier)")
            if is_async:
                return await self.client.chat.completions.create(**flex_params)
            else:
                return self.client.chat.completions.create(**flex_params)
        except Exception:
            if flex_params.get("service_tier") != "flex":
                raise
            # Fallback logic when flex mode fails
            logger.warning(
                "LLM call with service_tier='flex' failed, falling back to default tier",
                exc_info=True,
            )

            # Retry with normal mode (remove service_tier, let it use default/auto)
            normal_params = dict(params)
            normal_params.pop("service_tier", None)

            if is_async:
                return await self.client.chat.completions.create(**normal_params)
            else:
                return self.client.chat.completions.create(**normal_params)

    def _clean_user_content_from_response(self, text: str) -> str:
        """Discard a simulated user turn following the assistant's reply."""
        return text.split("\n\nUser:", 1)[0]

    def process_llm_response(self, llm_response) -> tuple[str, bool, dict]:
        """
        Process OpenAI LLM response

        Returns:
            tuple[str, bool, dict]: (response_text, is_invalid, assistant_message)
        """

        if not llm_response or not llm_response.choices:
            error_msg = "LLM did not return a valid response."
            logger.error(f"Should never happen: {error_msg}")
            return "", True, {}  # Exit loop

        native_calls = self._native_calls(llm_response)
        if native_calls:
            message = llm_response.choices[0].message
            assistant_response_text = self._clean_user_content_from_response(message.content or "")
            content = [{"type": "text", "text": assistant_response_text}] if assistant_response_text.strip() else []
            content += [
                {"type": "tool_use", "id": call["id"], "name": call["name"], "input": call["arguments"]}
                for call in native_calls
            ]
            assistant_message = {"role": "assistant", "content": content}
            # DeepSeek's thinking mode wants the reasoning of a tool-calling turn sent back.
            reasoning = getattr(message, "reasoning_content", None)
            if reasoning:
                assistant_message["reasoning_content"] = reasoning
            logger.debug(f"LLM Response: {assistant_response_text}")
            return assistant_response_text, False, assistant_message

        # Extract LLM response text
        if llm_response.choices[0].finish_reason == "stop":
            assistant_response_text = llm_response.choices[0].message.content or ""
            # remove user: {...} content
            assistant_response_text = self._clean_user_content_from_response(
                assistant_response_text
            )
            assistant_message = {
                "role": "assistant",
                "content": assistant_response_text,
            }
        elif llm_response.choices[0].finish_reason == "length":
            assistant_response_text = llm_response.choices[0].message.content or ""
            if assistant_response_text == "":
                assistant_response_text = "LLM response is empty. This is likely due to thinking block used up all tokens."
            else:
                assistant_response_text = self._clean_user_content_from_response(
                    assistant_response_text
                )
            assistant_message = {
                "role": "assistant",
                "content": assistant_response_text,
            }
        else:
            logger.error(
                f"Unsupported finish reason: {llm_response.choices[0].finish_reason}"
            )
            assistant_response_text = (
                "Successful response, but unsupported finish reason: "
                + llm_response.choices[0].finish_reason
            )
            assistant_message = {
                "role": "assistant",
                "content": assistant_response_text,
            }
        logger.debug(f"LLM Response: {assistant_response_text}")

        return assistant_response_text, False, assistant_message

    def _native_calls(self, llm_response) -> list[dict]:
        """The structured tool calls of a reply: [{id, name, arguments}] (native protocol only)."""
        if not llm_response or not llm_response.choices:
            return []
        cached = getattr(self, "_native_call_cache", None)
        if cached and cached[0] is llm_response:
            return cached[1]

        calls = []
        for call in getattr(llm_response.choices[0].message, "tool_calls", None) or []:
            function = getattr(call, "function", None)
            if function is None or not getattr(function, "name", None):
                continue
            raw = function.arguments
            try:
                arguments = raw if isinstance(raw, dict) else json.loads(raw)
            except (ValueError, TypeError):
                arguments = None
            valid = isinstance(arguments, dict) and getattr(call, "type", "function") == "function"
            calls.append(
                {
                    "id": getattr(call, "id", None) or f"call_{uuid.uuid4().hex[:24]}",
                    "name": function.name,
                    "arguments": arguments if valid else {},
                    "valid": valid,
                }
            )
        self._native_call_cache = (llm_response, calls)
        return calls

    def extract_tool_calls_info(self, llm_response, assistant_response_text):
        """Return executable calls and paired error results for malformed calls."""
        native, errors = [], []
        for call in self._native_calls(llm_response):
            if not call["valid"]:
                errors.append((call["id"], {
                    "type": "text",
                    "text": "Tool not executed. Retry the function call with a JSON object as arguments.",
                }))
                continue
            server, tool = split_native_name(call["name"], getattr(self, "_native_tool_map", None))
            native.append(
                {
                    "server_name": server,
                    "tool_name": tool,
                    "arguments": call["arguments"],
                    "id": call["id"],
                }
            )
        return native, errors

    def get_user_msg_from_tool_call(self, tool_call_info, tool_calls_exceeded=False):
        return tool_results_message(tool_call_info, tool_calls_exceeded)

    def update_message_history(
        self, message_history, tool_call_info, tool_calls_exceeded=False
    ):
        return append_tool_results(message_history, tool_call_info, tool_calls_exceeded)

    def parse_llm_response(self, llm_response) -> str:
        """Parse OpenAI LLM response to get text content"""
        if not llm_response or not llm_response.choices:
            raise ValueError("LLM did not return a valid response.")
        return llm_response.choices[0].message.content

    def _estimate_tokens(self, text: str) -> int:
        """Use tiktoken to estimate token count of text"""
        if not hasattr(self, "encoding"):
            # Initialize tiktoken encoder
            try:
                self.encoding = tiktoken.get_encoding("o200k_base")
            except Exception:
                # If o200k_base is not available, use cl100k_base as fallback
                self.encoding = tiktoken.get_encoding("cl100k_base")

        try:
            return len(self.encoding.encode(text))
        except Exception:
            # If encoding fails, use simple estimation: about 1 token per 4 characters
            return len(text) // 4

    def handle_max_turns_reached_summary_prompt(self, message_history, summary_prompt):
        """Handle max turns reached summary prompt"""
        if message_history[-1]["role"] == "user":
            last_user_message = message_history.pop()
            return (
                "\n".join(block_text(b) for b in as_blocks(last_user_message["content"]))
                + "\n\n-----------------\n\n"
                + summary_prompt
            )
        else:
            return summary_prompt

    def _apply_cache_control(self, messages):
        """Apply cache control to the last user message and system message (if applicable)"""
        cached_messages = []
        user_turns_processed = 0
        for turn in reversed(messages):
            if (turn["role"] == "user" and user_turns_processed < 1) or (
                turn["role"] == "system"
            ):
                # Add ephemeral cache control to the text part of the last user message
                new_content = []
                processed_text = False
                # Check if content is a list
                if isinstance(turn.get("content"), list):
                    # see example here
                    # https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching
                    for item in turn["content"]:
                        if (
                            item.get("type") == "text"
                            and len(item.get("text")) > 0
                            and not processed_text
                        ):
                            # Copy and add cache control
                            text_item = item.copy()
                            text_item["cache_control"] = {"type": "ephemeral"}
                            new_content.append(text_item)
                            processed_text = True
                        else:
                            # Other types of content (like image) copy directly
                            new_content.append(item.copy())
                    cached_messages.append(
                        {"role": turn["role"], "content": new_content}
                    )
                else:
                    # If content is not a list (e.g., plain text), add as is without cache control
                    # Or adjust logic as needed
                    logger.debug(
                        "Warning: User message content is not in expected list format, cache control not applied."
                    )
                    cached_messages.append(turn)
                user_turns_processed += 1
            else:
                # Other messages add directly
                cached_messages.append(turn)
        return list(reversed(cached_messages))
