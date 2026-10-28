# SPDX-FileCopyrightText: 2025 MiromindAI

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

from eulerflow.llm.base import (
    LLMClientBase,
    ContextLimitError,
    QuotaExhaustedError,
    is_quota_error,
)
from eulerflow.llm.transport import LLMTransportCleanupError

from eulerflow.logging.task_tracer import get_tracer

logger = get_tracer()

_LLM_MAX_RETRIES = int(os.environ.get("LLM_MAX_RETRIES", "3"))


def _reject_non_json_constant(value: str):
    raise ValueError(f"non-JSON numeric constant: {value}")


class GPT5OpenAIClient(LLMClientBase):
    supports_native_tool_calls = True
    supports_shared_transport = True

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
                    raise ValueError(f"native tool name collision: {provider_name!r}")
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
        retry=retry_if_not_exception_type(
            (
                ContextLimitError,
                QuotaExhaustedError,
                asyncio.CancelledError,
                LLMTransportCleanupError,
            )
        ),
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
        if getattr(self, "_transport", None) is None:
            logger.debug(f" Calling LLM ({'async' if self.async_client else 'sync'})")

        if system_prompt:
            target_role = "system"

            if messages and messages[0]["role"] in ["system", "developer"]:
                messages[0] = {
                    "role": target_role,
                    "content": [dict(type="text", text=system_prompt)],
                }
            else:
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

        if self.disable_cache_control:
            processed_messages = messages_copy
        else:
            processed_messages = self._apply_cache_control(messages_copy)

        params = None
        try:
            temperature = self.temperature

            extra_body = {}

            if self.top_k != -1:
                extra_body["top_k"] = self.top_k
            if self.min_p != 0.0:
                extra_body["min_p"] = self.min_p
            if self.repetition_penalty != 1.0:
                extra_body["repetition_penalty"] = self.repetition_penalty

            if self.uses_provider_native_tools:
                stream_response = False
            elif "stream" in self.cfg:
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

            if self.top_p != 1.0:
                params["top_p"] = self.top_p

            response = await self._create_completion_with_service_tier_fallback(
                params, self.async_client
            )
            if stream_response:
                stream = response
                try:
                    response = await self._collect_stream_response(stream)
                finally:
                    if getattr(self, "_transport", None) is not None:
                        await self._transport.close_response(
                            stream,
                            context=self._usage.context,
                            agent_run_id=self._usage.agent_run_id,
                        )

            if (
                response is None
                or response.choices is None
                or len(response.choices) == 0
            ):
                if getattr(self, "_transport", None) is None:
                    logger.debug(f"LLM call failed: response = {response}")
                raise Exception(f"LLM call failed [rare case]: response = {response}")

            response_model = getattr(response, "model", None)
            if response_model:
                if not hasattr(self, "service_response_models"):
                    self.service_response_models = []
                if str(response_model) not in self.service_response_models:
                    self.service_response_models.append(str(response_model))

            if response.choices and response.choices[0].finish_reason == "length":
                if getattr(self, "_transport", None) is None:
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
                if getattr(self, "_transport", None) is None:
                    logger.debug(
                        "LLM finish_reason is 'stop', but content is empty, triggering Error"
                    )
                raise Exception("LLM finish_reason is 'stop', but content is empty")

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

            if getattr(self, "_transport", None) is None:
                logger.debug(
                    f"LLM call finish_reason: {getattr(response.choices[0], 'finish_reason', 'N/A')}"
                )
            return response
        except asyncio.CancelledError:
            if getattr(self, "_transport", None) is None:
                logger.debug("[WARNING] LLM API call was cancelled during execution")
            if getattr(self, "_transport", None) is not None:
                raise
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
                if getattr(self, "_transport", None) is None:
                    logger.debug(f"OpenRouter LLM Context limit exceeded: {error_str}")
                raise ContextLimitError(f"Context limit exceeded: {error_str}")

            if is_quota_error(error_str):
                if getattr(self, "_transport", None) is None:
                    logger.error(f"GPT5 LLM quota/balance exhausted: {error_str}")
                raise QuotaExhaustedError("model", error_str)

            if getattr(self, "_transport", None) is None:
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

        flex_params = dict(params)

        try:
            if getattr(self, "_transport", None) is None:
                logger.debug("LLM call (standard tier)")
            if is_async:
                return await self.client.chat.completions.create(**flex_params)
            else:
                return self.client.chat.completions.create(**flex_params)
        except Exception:
            if getattr(self, "_transport", None) is None:
                logger.warning(
                    "LLM call with service_tier='flex' failed, falling back to default tier",
                    exc_info=True,
                )

            normal_params = dict(params)
            normal_params.pop("service_tier", None)

            if is_async:
                return await self.client.chat.completions.create(**normal_params)
            else:
                return self.client.chat.completions.create(**normal_params)

    def _clean_user_content_from_response(self, text: str) -> str:
        """Remove content between \\n\\nUser: and <use_mcp_tool> in assistant response (if no <use_mcp_tool>, remove to end)"""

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
            if getattr(self, "_transport", None) is None:
                logger.error(f"Should never happen: {error_msg}")
            return "", True, {}

        choice = llm_response.choices[0]
        native_tool_calls = (
            getattr(choice.message, "tool_calls", None)
            if self.uses_provider_native_tools
            else None
        )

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
            if getattr(self, "_transport", None) is None:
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
        if getattr(self, "_transport", None) is None:
            logger.debug(f"LLM Response: {assistant_response_text}")

        return assistant_response_text, False, assistant_message

    def extract_tool_calls_info(self, llm_response, assistant_response_text):
        """Extract tool call information from OpenAI LLM response"""
        from eulerflow.utils.parsing_utils import parse_llm_response_for_tool_calls

        if self.uses_provider_native_tools:
            if (
                llm_response
                and llm_response.choices
                and getattr(llm_response.choices[0].message, "tool_calls", None)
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

        return parse_llm_response_for_tool_calls(assistant_response_text)

    def get_user_msg_from_tool_call(self, tool_call_info, tool_calls_exceeded=False):
        tool_call_info = [item for item in tool_call_info if item[1]["type"] == "text"]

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

        output_parts = []

        if total_calls > 1:
            if tool_calls_exceeded:
                output_parts.append(
                    f"You made too many tool calls. I can only afford to process {len(valid_tool_calls)} valid tool calls in this turn."
                )
            else:
                output_parts.append(
                    f"I have processed {len(valid_tool_calls)} valid tool calls in this turn."
                )

            for i, (tool_id, content) in enumerate(valid_tool_calls, 1):
                output_parts.append(f"Valid tool call {i} result:\n{content['text']}")

            for i, (tool_id, content) in enumerate(bad_tool_calls, 1):
                output_parts.append(f"Failed tool call {i} result:\n{content['text']}")
        else:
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

        tool_call_info = [item for item in tool_call_info if item[1]["type"] == "text"]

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

        output_parts = []

        if total_calls > 1:
            if tool_calls_exceeded:
                output_parts.append(
                    f"You made too many tool calls. I can only afford to process {len(valid_tool_calls)} valid tool calls in this turn."
                )
            else:
                output_parts.append(
                    f"I have processed {len(valid_tool_calls)} valid tool calls in this turn."
                )

            for i, (tool_id, content) in enumerate(valid_tool_calls, 1):
                output_parts.append(f"Valid tool call {i} result:\n{content['text']}")

            for i, (tool_id, content) in enumerate(bad_tool_calls, 1):
                output_parts.append(f"Failed tool call {i} result:\n{content['text']}")
        else:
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
            try:
                self.encoding = tiktoken.get_encoding("o200k_base")
            except Exception:
                self.encoding = tiktoken.get_encoding("cl100k_base")

        try:
            return len(self.encoding.encode(text))
        except Exception:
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
                new_content = []
                processed_text = False

                if isinstance(turn.get("content"), list):
                    for item in turn["content"]:
                        if (
                            item.get("type") == "text"
                            and len(item.get("text")) > 0
                            and not processed_text
                        ):
                            text_item = item.copy()
                            text_item["cache_control"] = {"type": "ephemeral"}
                            new_content.append(text_item)
                            processed_text = True
                        else:
                            new_content.append(item.copy())
                    cached_messages.append(
                        {"role": turn["role"], "content": new_content}
                    )
                else:
                    if getattr(self, "_transport", None) is None:
                        logger.debug(
                            "Warning: User message content is not in expected list format, cache control not applied."
                        )
                    cached_messages.append(turn)
                user_turns_processed += 1
            else:
                cached_messages.append(turn)
        return list(reversed(cached_messages))


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}
