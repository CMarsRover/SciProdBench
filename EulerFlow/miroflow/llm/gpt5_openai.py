# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
import os
import re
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

    Tool calls follow the LLM config's `tool_protocol` (config/tool_protocol/):
    `text` — nothing is declared, the model writes <use_mcp_tool> blocks;
    `native` — tools are declared and `tool_calls` / `tool` messages are exchanged.
    In native mode the history holds tool_use / tool_result blocks and is turned
    into the wire format only when a request is sent.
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

        tools = None
        if self.native_tool_calls:
            lead = 1 if messages_copy and messages_copy[0]["role"] in ("system", "developer") else 0
            body = repair_tool_pairing(messages_copy[lead:])
            specs, self._native_tool_map = native_tool_specs(
                tools_definitions or getattr(self, "tool_definitions", None)
            )
            if specs:
                tools = openai_tools(specs)
            else:
                # e.g. a summary call made without tool definitions
                body = flatten_tool_blocks(body)
            messages_copy = messages_copy[:lead] + body

        # Apply cache control
        if self.disable_cache_control:
            processed_messages = messages_copy
        else:
            processed_messages = self._apply_cache_control(messages_copy)
        if self.native_tool_calls:
            processed_messages = to_openai_messages(processed_messages)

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

            params = {
                "model": self.model_name,
                "temperature": temperature,
                "max_completion_tokens": self.max_tokens,
                "messages": processed_messages,
                "stream": False,
                "extra_body": extra_body,
                "reasoning_effort": self.reasoning_effort,
            }

            # Add optional parameters only if they have non-default values
            if self.top_p != 1.0:
                params["top_p"] = self.top_p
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
        """Remove content between \\n\\nUser: and the next tool-call opener
        (<use_mcp_tool> or Claude-Code-style <invoke>) in assistant response
        (if neither opener follows, remove to end)"""
        pattern = r"\n\nUser:.*?(?=<use_mcp_tool>|<invoke |<invoke\n|$)"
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
        if not self.native_tool_calls or not llm_response or not llm_response.choices:
            return []
        cached = getattr(self, "_native_call_cache", None)
        if cached and cached[0] is llm_response:
            return cached[1]
        from miroflow.utils.parsing_utils import loads_tool_arguments

        calls = []
        for call in getattr(llm_response.choices[0].message, "tool_calls", None) or []:
            function = getattr(call, "function", None)
            if function is None or not getattr(function, "name", None):
                continue
            raw = function.arguments
            arguments = raw if isinstance(raw, dict) else loads_tool_arguments(raw or "")
            calls.append(
                {
                    "id": getattr(call, "id", None) or f"call_{uuid.uuid4().hex[:24]}",
                    "name": function.name,
                    "arguments": arguments if isinstance(arguments, dict) else {},
                }
            )
        self._native_call_cache = (llm_response, calls)
        return calls

    def extract_tool_calls_info(self, llm_response, assistant_response_text):
        """Extract tool call information from OpenAI LLM response"""
        from miroflow.utils.parsing_utils import (
            coerce_write_report_arguments,
            parse_llm_response_for_tool_calls,
        )

        # Text protocol (also a fallback in native mode, if the model writes XML).
        calls, bad_calls = parse_llm_response_for_tool_calls(
            assistant_response_text, getattr(self, "tool_definitions", None)
        )
        native = []
        for call in self._native_calls(llm_response):
            server, tool = split_native_name(call["name"], getattr(self, "_native_tool_map", None))
            native.append(
                {
                    "server_name": server,
                    "tool_name": tool,
                    "arguments": coerce_write_report_arguments(tool, call["arguments"]),
                    "id": call["id"],
                }
            )
        return native + calls, bad_calls

    def get_user_msg_from_tool_call(self, tool_call_info, tool_calls_exceeded=False):
        if self.native_tool_calls:
            return tool_results_message(tool_call_info, tool_calls_exceeded)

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

        if self.native_tool_calls:
            return append_tool_results(message_history, tool_call_info, tool_calls_exceeded)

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
