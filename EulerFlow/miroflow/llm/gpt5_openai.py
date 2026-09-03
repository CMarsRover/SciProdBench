# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
import json
import os
import re
from io import StringIO
from types import SimpleNamespace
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

from miroflow.logging.task_tracer import get_tracer

logger = get_tracer()

_LLM_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES", "3"))


def _reject_non_json_constant(value: str):
    raise ValueError(f"non-JSON numeric constant: {value}")


class GPT5OpenAIClient(LLMClientBase):
    supports_native_tool_calls = True

    @property
    def uses_provider_native_tools(self) -> bool:
        return self.cfg.get("tool_mode") == "provider_native"

    @staticmethod
    def _native_tool_name_mapping(tools_definitions) -> dict[str, tuple[str, str]]:
        mapping: dict[str, tuple[str, str]] = {}
        for server in tools_definitions or []:
            server_name = server["name"]
            for tool in server.get("tools", []):
                tool_name = tool["name"]
                provider_name = f"{server_name}-{tool_name}"
                target = (server_name, tool_name)
                if provider_name in mapping and mapping[provider_name] != target:
                    raise ValueError(
                        f"native tool name collision: {provider_name!r}"
                    )
                mapping[provider_name] = target
        return mapping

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
        retry=retry_if_not_exception_type((ContextLimitError, QuotaExhaustedError)),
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
        # Apply cache control
        if self.disable_cache_control:
            processed_messages = messages_copy
        else:
            processed_messages = self._apply_cache_control(messages_copy)

        params = None
        try:
            temperature = self.temperature

            # build extra_body if self.openrouter_provider
            # provider_config = (self.openrouter_provider or "").strip().lower()
            # logger.info(f"provider_config: {provider_config}")
            # if provider_config == "google":
            #     extra_body = {
            #         "provider": {
            #             "only": [
            #                 "google-vertex/us",
            #                 "google-vertex/europe",
            #                 "google-vertex/global",
            #             ]
            #         }
            #     }
            # elif provider_config == "anthropic":
            #     extra_body = {"provider": {"only": ["anthropic"]}}
            #     # extra_body["provider"]["ignore"] = ["google-vertex/us", "google-vertex/europe", "google-vertex/global"]
            # elif provider_config == "amazon":
            #     extra_body = {"provider": {"only": ["amazon-bedrock"]}}
            # elif provider_config != "":
            #     extra_body = {"provider": {"only": [provider_config]}}
            # else:
            #     extra_body = {}

            extra_body = {}

            # Add top_k and min_p through extra_body for OpenRouter
            if self.top_k != -1:
                extra_body["top_k"] = self.top_k
            if self.min_p != 0.0:
                extra_body["min_p"] = self.min_p
            if self.repetition_penalty != 1.0:
                extra_body["repetition_penalty"] = self.repetition_penalty

            if self.uses_provider_native_tools:
                stream_response = False
            elif "stream" in self.cfg:
                # An explicit model/benchmark setting must override the legacy
                # environment fallback, including when configured as false.
                stream_response = _truthy(self.cfg.get("stream"))
            else:
                stream_response = _truthy(os.environ.get("LLM_STREAM", ""))
            params = {
                "model": self.model_name,
                "temperature": temperature,
                "max_completion_tokens": self.max_tokens,
                "messages": processed_messages,
                "stream": stream_response,
                "extra_body": extra_body,
                "reasoning_effort": self.reasoning_effort,
            }
            if stream_response:
                params["stream_options"] = {"include_usage": True}
            if self.uses_provider_native_tools:
                tool_list = await self.convert_tool_definition_to_tool_call(
                    tools_definitions
                )
                self._native_tool_name_map = self._native_tool_name_mapping(
                    tools_definitions
                )
                if tool_list:
                    params["tools"] = tool_list

            # Add optional parameters only if they have non-default values
            if self.top_p != 1.0:
                params["top_p"] = self.top_p

            response = await self._create_completion_with_service_tier_fallback(
                params, self.async_client
            )
            if stream_response:
                response = await self._collect_stream_response(response)

            if (
                response is None
                or response.choices is None
                or len(response.choices) == 0
            ):
                logger.debug(f"LLM call failed: response = {response}")
                raise Exception(f"LLM call failed [rare case]: response = {response}")

            if response.choices and response.choices[0].finish_reason == "length":
                logger.debug(
                    "LLM finish_reason is 'length', triggering ContextLimitError"
                )
                raise ContextLimitError(
                    "(finish_reason=length) Response truncated due to maximum context length"
                )

            if (
                response.choices
                and response.choices[0].finish_reason == "stop"
                and response.choices[0].message.content.strip() == ""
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
            raise Exception("LLM API call was cancelled during execution")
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

    async def _collect_stream_response(self, stream_response):
        """Collect chat stream chunks into the small response shape used below."""
        text_buffer = StringIO()
        finish_reason = None
        usage = None

        def collect_chunk(chunk) -> None:
            nonlocal finish_reason, usage
            chunk_usage = getattr(chunk, "usage", None)
            if chunk_usage is not None:
                usage = chunk_usage
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                return
            choice = choices[0]
            delta = getattr(choice, "delta", None)
            piece = getattr(delta, "content", None) if delta is not None else None
            if piece:
                text_buffer.write(piece)
            chunk_finish = getattr(choice, "finish_reason", None)
            if chunk_finish:
                finish_reason = chunk_finish

        if hasattr(stream_response, "__aiter__"):
            async for chunk in stream_response:
                collect_chunk(chunk)
        else:
            for chunk in stream_response:
                collect_chunk(chunk)

        message = SimpleNamespace(content=text_buffer.getvalue())
        choice = SimpleNamespace(message=message, finish_reason=finish_reason or "stop")
        return SimpleNamespace(choices=[choice], usage=usage)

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
        """Remove content between \\n\\nUser: and <use_mcp_tool> in assistant response (if no <use_mcp_tool>, remove to end)"""
        # Match content between \n\nUser: and <use_mcp_tool>, if no <use_mcp_tool> delete to text end
        pattern = r"\n\nUser:.*?(?=<use_mcp_tool>|$)"
        cleaned_text = re.sub(pattern, "", text, flags=re.MULTILINE | re.DOTALL)

        return cleaned_text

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

        choice = llm_response.choices[0]
        native_tool_calls = (
            getattr(choice.message, "tool_calls", None)
            if self.uses_provider_native_tools
            else None
        )

        # Extract LLM response text
        if native_tool_calls and choice.finish_reason != "length":
            assistant_response_text = choice.message.content or ""
            assistant_message = {
                "role": "assistant",
                "content": assistant_response_text,
                "tool_calls": [
                    {
                        "id": tool_call.id,
                        "type": "function",
                        "function": {
                            "name": tool_call.function.name,
                            "arguments": tool_call.function.arguments,
                        },
                    }
                    for tool_call in native_tool_calls
                ],
            }
        elif choice.finish_reason == "stop":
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

    def extract_tool_calls_info(self, llm_response, assistant_response_text):
        """Extract tool call information from OpenAI LLM response"""
        from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls

        if self.uses_provider_native_tools:
            if llm_response and llm_response.choices and getattr(
                llm_response.choices[0].message, "tool_calls", None
            ):
                valid_calls: list[dict] = []
                bad_calls: list[dict] = []
                configured_mapping = getattr(self, "_native_tool_name_map", None)
                for tool_call in llm_response.choices[0].message.tool_calls:
                    provider_name = getattr(tool_call.function, "name", "")
                    if configured_mapping is not None:
                        target = configured_mapping.get(provider_name)
                        if target is None:
                            bad_calls.append(
                                {
                                    "error_code": "UNKNOWN_NATIVE_TOOL",
                                    "server_name": None,
                                    "tool_name": None,
                                    "id": getattr(tool_call, "id", None),
                                }
                            )
                            continue
                    else:
                        try:
                            target = tuple(provider_name.rsplit("-", maxsplit=1))
                        except (AttributeError, ValueError):
                            target = ()
                        if len(target) != 2:
                            bad_calls.append(
                                {
                                    "error_code": "UNKNOWN_NATIVE_TOOL",
                                    "server_name": None,
                                    "tool_name": None,
                                    "id": getattr(tool_call, "id", None),
                                }
                            )
                            continue

                    arguments_value = getattr(tool_call.function, "arguments", None)
                    argument_error = None
                    if isinstance(arguments_value, dict):
                        arguments = arguments_value
                    elif isinstance(arguments_value, str):
                        try:
                            arguments = json.loads(
                                arguments_value,
                                parse_constant=_reject_non_json_constant,
                            )
                        except (json.JSONDecodeError, TypeError, ValueError):
                            arguments = None
                            argument_error = "ARGUMENTS_JSON_INVALID"
                    else:
                        arguments = None
                        argument_error = "ARGUMENTS_JSON_INVALID"

                    if argument_error:
                        bad_calls.append(
                            {
                                "error_code": argument_error,
                                "server_name": target[0],
                                "tool_name": target[1],
                                "id": getattr(tool_call, "id", None),
                            }
                        )
                        continue
                    if not isinstance(arguments, dict):
                        bad_calls.append(
                            {
                                "error_code": "ARGUMENTS_NOT_OBJECT",
                                "server_name": target[0],
                                "tool_name": target[1],
                                "id": getattr(tool_call, "id", None),
                            }
                        )
                        continue
                    valid_calls.append(
                        {
                            "server_name": target[0],
                            "tool_name": target[1],
                            "arguments": arguments,
                            "id": getattr(tool_call, "id", None),
                        }
                    )
                return valid_calls, bad_calls
            return [], []

        # Preserve the legacy text parser unless native mode is explicit.
        return parse_llm_response_for_tool_calls(assistant_response_text)

    def get_user_msg_from_tool_call(self, tool_call_info, tool_calls_exceeded=False):
        tool_call_info = [item for item in tool_call_info if item[1]["type"] == "text"]

        # Separate valid tool calls and bad tool calls
        valid_tool_calls = [
            (tool_id, content)
            for tool_id, content in tool_call_info
            if tool_id != "FAILED"
        ]
        bad_tool_calls = [
            (tool_id, content)
            for tool_id, content in tool_call_info
            if tool_id == "FAILED"
        ]

        total_calls = len(valid_tool_calls) + len(bad_tool_calls)

        # Build output text
        output_parts = []

        if total_calls > 1:
            # Handling for multiple tool calls
            # Add tool result description
            if tool_calls_exceeded:
                output_parts.append(
                    f"You made too many tool calls. I can only afford to process {len(valid_tool_calls)} valid tool calls in this turn."
                )
            else:
                output_parts.append(
                    f"I have processed {len(valid_tool_calls)} valid tool calls in this turn."
                )

            # Output each valid tool call result according to format
            for i, (tool_id, content) in enumerate(valid_tool_calls, 1):
                output_parts.append(f"Valid tool call {i} result:\n{content['text']}")

            # Output bad tool calls results
            for i, (tool_id, content) in enumerate(bad_tool_calls, 1):
                output_parts.append(f"Failed tool call {i} result:\n{content['text']}")
        else:
            # For single tool call, output result directly
            for tool_id, content in valid_tool_calls:
                output_parts.append(content["text"])
            for tool_id, content in bad_tool_calls:
                output_parts.append(content["text"])

        merged_text = "\n\n".join(output_parts)
        return {"role": "user", "content": [{"type": "text", "text": merged_text}]}

    def update_message_history(
        self, message_history, tool_call_info, tool_calls_exceeded=False
    ):
        """Update message history with tool calls data (llm client specific)"""

        if self.uses_provider_native_tools:
            assistant_calls = (
                message_history[-1].get("tool_calls", [])
                if message_history and message_history[-1].get("role") == "assistant"
                else []
            )
            returned_ids = set()
            for tool_call_id, tool_result in tool_call_info:
                if tool_call_id == "FAILED" or tool_result.get("type") != "text":
                    continue
                returned_ids.add(tool_call_id)
                message_history.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "content": tool_result["text"],
                    }
                )

            if tool_calls_exceeded:
                for call in assistant_calls:
                    call_id = call.get("id")
                    if call_id and call_id not in returned_ids:
                        message_history.append(
                            {
                                "role": "tool",
                                "tool_call_id": call_id,
                                "content": "Tool call was not executed because the per-turn tool-call limit was exceeded.",
                            }
                        )
            return message_history

        # Filter tool call results with type "text"
        tool_call_info = [item for item in tool_call_info if item[1]["type"] == "text"]

        # Separate valid tool calls and bad tool calls
        valid_tool_calls = [
            (tool_id, content)
            for tool_id, content in tool_call_info
            if tool_id != "FAILED"
        ]
        bad_tool_calls = [
            (tool_id, content)
            for tool_id, content in tool_call_info
            if tool_id == "FAILED"
        ]

        total_calls = len(valid_tool_calls) + len(bad_tool_calls)

        # Build output text
        output_parts = []

        if total_calls > 1:
            # Handling for multiple tool calls
            # Add tool result description
            if tool_calls_exceeded:
                output_parts.append(
                    f"You made too many tool calls. I can only afford to process {len(valid_tool_calls)} valid tool calls in this turn."
                )
            else:
                output_parts.append(
                    f"I have processed {len(valid_tool_calls)} valid tool calls in this turn."
                )

            # Output each valid tool call result according to format
            for i, (tool_id, content) in enumerate(valid_tool_calls, 1):
                output_parts.append(f"Valid tool call {i} result:\n{content['text']}")

            # Output bad tool calls results
            for i, (tool_id, content) in enumerate(bad_tool_calls, 1):
                output_parts.append(f"Failed tool call {i} result:\n{content['text']}")
        else:
            # For single tool call, output result directly
            for tool_id, content in valid_tool_calls:
                output_parts.append(content["text"])
            for tool_id, content in bad_tool_calls:
                output_parts.append(content["text"])

        merged_text = "\n\n".join(output_parts)

        message_history.append(
            {
                "role": "user",
                "content": [{"type": "text", "text": merged_text}],
            }
        )
        return message_history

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
                last_user_message["content"][0]["text"]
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


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}
