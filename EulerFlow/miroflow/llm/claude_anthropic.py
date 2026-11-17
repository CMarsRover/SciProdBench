# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

import asyncio
import json
import re

from anthropic import (
    NOT_GIVEN,
    Anthropic,
    AsyncAnthropic,
)
from omegaconf import DictConfig
from tenacity import retry, stop_after_attempt, wait_fixed

from miroflow.llm.base import LLMClientBase
from miroflow.llm.tool_protocol import (
    MISSING_RESULT,
    NATIVE_SEP,
    append_tool_results,
    as_blocks,
    block_text,
    flatten_tool_blocks,
    native_tool_name,
    native_tool_specs,
    repair_tool_pairing,
    split_native_name,
)

from miroflow.logging.task_tracer import get_tracer

logger = get_tracer()


def _tool_use_to_text(name: str, tool_input) -> str:
    """Render a tool_use block as the harness's <use_mcp_tool> text protocol.

    Without declared tools, Claude sometimes emits the text protocol as a
    structured ``use_mcp_tool`` block (input = server_name / tool_name /
    arguments) instead of writing the XML; the parser only reads text.
    """
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    if name == "use_mcp_tool":
        server = tool_input.get("server_name", "")
        tool = tool_input.get("tool_name", "")
        arguments = tool_input.get("arguments", {})
    else:
        sep = "::" if "::" in name else "__"
        server, _, tool = name.rpartition(sep)
        arguments = tool_input
    if not isinstance(arguments, str):
        arguments = json.dumps(arguments, ensure_ascii=False)
    return (
        "<use_mcp_tool>\n"
        f"<server_name>{server}</server_name>\n"
        f"<tool_name>{tool}</tool_name>\n"
        f"<arguments>\n{arguments}\n</arguments>\n"
        "</use_mcp_tool>"
    )


# The native protocol's provider-neutral parts live in tool_protocol.py; the old
# private names stay importable from here.
_NATIVE_SEP = NATIVE_SEP
_MISSING_RESULT = MISSING_RESULT
_native_tool_name = native_tool_name
_as_blocks = as_blocks
_block_text = block_text
_repair_tool_pairing = repair_tool_pairing
_flatten_tool_blocks = flatten_tool_blocks


class ClaudeAnthropicClient(LLMClientBase):
    SUPPORTS_NATIVE_TOOLS = True

    def __post_init__(self):
        super().__post_init__()

    def _native_tools(self, tool_definitions) -> list[dict]:
        specs, self._native_tool_map = native_tool_specs(tool_definitions)
        return [{"name": s["name"], "description": s["description"], "input_schema": s["schema"]} for s in specs]

    def _split_native_name(self, name: str) -> tuple[str, str]:
        return split_native_name(name, getattr(self, "_native_tool_map", None))

    def _create_client(self, config: DictConfig):
        """Create Anthropic client"""
        if self.async_client:
            return AsyncAnthropic(
                api_key=self.cfg.api_key,
                base_url=self.cfg.base_url,
                timeout=600.0,  # 10 minutes timeout for long requests
            )
        else:
            return Anthropic(
                api_key=self.cfg.api_key,
                base_url=self.cfg.base_url,
                timeout=600.0,  # 10 minutes timeout for long requests
            )

    @retry(wait=wait_fixed(10), stop=stop_after_attempt(10))
    async def _create_message(
        self,
        system_prompt,
        messages,
        tools_definitions,
        keep_tool_result: int = -1,
    ):
        """
        Send message to Anthropic API.
        :param system_prompt: System prompt string.
        :param messages: Message history list.
        :return: Anthropic API response object or None (if error).
        """
        logger.debug(f" Calling LLM ({'async' if self.async_client else 'sync'})")

        messages_copy = self._remove_tool_result_from_messages(
            messages, keep_tool_result
        )

        tools = NOT_GIVEN
        if self.native_tool_calls:
            messages_copy = _repair_tool_pairing(messages_copy)
            # A history with tool_use / tool_result blocks must declare tools.
            native = self._native_tools(
                tools_definitions or getattr(self, "tool_definitions", None)
            )
            tools = native or NOT_GIVEN
            if not native:
                # e.g. a summary call made without tool definitions
                messages_copy = _flatten_tool_blocks(messages_copy)

        processed_messages = self._apply_cache_control(messages_copy)

        try:
            if self.async_client:
                response = await self.client.messages.create(
                    model=self.model_name,
                    temperature=self.temperature,
                    top_p=self.top_p if self.top_p != 1.0 else NOT_GIVEN,
                    top_k=self.top_k if self.top_k != -1 else NOT_GIVEN,
                    max_tokens=self.max_tokens,
                    system=[
                        {
                            "type": "text",
                            "text": system_prompt,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    messages=processed_messages,
                    tools=tools,
                    stream=False,
                )
            else:
                response = self.client.messages.create(
                    model=self.model_name,
                    temperature=self.temperature,
                    top_p=self.top_p if self.top_p != 1.0 else NOT_GIVEN,
                    top_k=self.top_k if self.top_k != -1 else NOT_GIVEN,
                    max_tokens=self.max_tokens,
                    system=[
                        {
                            "type": "text",
                            "text": system_prompt,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    messages=processed_messages,
                    tools=tools,
                    stream=False,
                )
            usage = getattr(response, "usage", None)
            if usage is not None:
                self.last_call_tokens = {
                    "prompt_tokens": (getattr(usage, "input_tokens", 0) or 0)
                    + (getattr(usage, "cache_read_input_tokens", 0) or 0)
                    + (getattr(usage, "cache_creation_input_tokens", 0) or 0),
                    "completion_tokens": getattr(usage, "output_tokens", 0) or 0,
                    "cached_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
                }
            logger.debug(f"LLM call status: {getattr(response, 'stop_reason', 'N/A')}")
            return response
        except asyncio.CancelledError:
            logger.error("[WARNING] LLM API call was cancelled during execution")
            raise  # Re-raise to allow decorator to log it
        except Exception as e:
            logger.error(
                f"Anthropic LLM call failed [{type(e).__name__}]: {str(e)}",
                exc_info=True,
            )
            raise e

    def process_llm_response(self, llm_response) -> tuple[str, bool, dict]:
        """
        Process Anthropic LLM response

        Returns:
            tuple[str, bool, dict]: (response_text, is_invalid, assistant_message)
        """
        if not llm_response:
            logger.debug("[ERROR] LLM call failed, skipping this response.")
            return "", True, {}

        if not hasattr(llm_response, "content") or not llm_response.content:
            logger.debug("[ERROR] LLM response is empty or doesn't contain content.")
            return "", True, {}

        if self.native_tool_calls:
            text = "\n\n".join(
                b.text for b in llm_response.content if b.type == "text" and b.text
            )
            content = []
            for block in llm_response.content:
                if block.type == "text" and block.text:
                    content.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    content.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )
            assistant_message = {
                "role": "assistant",
                "content": content or [{"type": "text", "text": " "}],
            }
            logger.debug(f"LLM Response: {text}")
            return text, False, assistant_message

        # Extract response content. tool_use blocks are folded into the text as
        # <use_mcp_tool> blocks so tool parsing and history stay on the text protocol
        # (tool results come back as plain user text, never as tool_result blocks).
        parts = []
        for block in llm_response.content:
            if block.type == "text":
                parts.append(block.text)
            elif block.type == "tool_use":
                parts.append(_tool_use_to_text(block.name, block.input))
        assistant_response_text = "\n\n".join(p for p in parts if p)

        assistant_message = {
            "role": "assistant",
            "content": [{"type": "text", "text": assistant_response_text or " "}],
        }

        logger.debug(f"LLM Response: {assistant_response_text}")

        return assistant_response_text, False, assistant_message

    def extract_tool_calls_info(self, llm_response, assistant_response_text):
        """Extract tool call information from Anthropic LLM response"""
        from miroflow.utils.parsing_utils import (
            coerce_write_report_arguments,
            parse_llm_response_for_tool_calls,
        )

        # Text protocol (also a fallback in native mode, if the model writes XML).
        calls, bad_calls = parse_llm_response_for_tool_calls(
            assistant_response_text, getattr(self, "tool_definitions", None)
        )
        if not self.native_tool_calls:
            return calls, bad_calls

        native = []
        for block in getattr(llm_response, "content", None) or []:
            if getattr(block, "type", None) != "tool_use":
                continue
            server, tool = self._split_native_name(block.name)
            arguments = block.input if isinstance(block.input, dict) else {}
            native.append(
                {
                    "server_name": server,
                    "tool_name": tool,
                    "arguments": coerce_write_report_arguments(tool, arguments),
                    "id": block.id,
                }
            )
        return native + calls, bad_calls

    def update_message_history(
        self, message_history, tool_call_info, tool_calls_exceeded: bool = False
    ):
        """Update message history with tool calls data (llm client specific)"""

        if self.native_tool_calls:
            return append_tool_results(message_history, tool_call_info, tool_calls_exceeded)

        merged_text = "\n".join(
            [item[1]["text"] for item in tool_call_info if item[1]["type"] == "text"]
        )

        message_history.append(
            {
                "role": "user",
                "content": [{"type": "text", "text": merged_text}],
            }
        )

        return message_history

    def handle_max_turns_reached_summary_prompt(self, message_history, summary_prompt):
        """Handle max turns reached summary prompt"""
        if message_history[-1]["role"] == "user":
            last_user_message = message_history.pop()
            return (
                "\n".join(_block_text(b) for b in _as_blocks(last_user_message["content"]))
                + "\n*************\n"
                + summary_prompt
            )
        else:
            return summary_prompt

    def _apply_cache_control(self, messages):
        """Apply cache control to the last user message and system message (if applicable)"""
        cached_messages = []
        user_turns_processed = 0
        for turn in reversed(messages):
            if turn["role"] == "user" and user_turns_processed < 1:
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
                            # Other types of content (like image) copied directly
                            new_content.append(item.copy())
                    # A native-protocol turn carries only tool_result blocks; without
                    # a breakpoint on it nothing of the conversation is ever cached.
                    if not processed_text and new_content and new_content[-1].get("type") == "tool_result":
                        new_content[-1]["cache_control"] = {"type": "ephemeral"}
                    cached_messages.append({"role": "user", "content": new_content})
                else:
                    # If content is not a list (e.g., plain text), add as is without cache control
                    # Or adjust logic as needed
                    logger.debug(
                        "Warning: User message content is not in expected list format, cache control not applied."
                    )
                    cached_messages.append(turn)

                user_turns_processed += 1
            else:
                # Add other messages directly
                cached_messages.append(turn)
        return list(reversed(cached_messages))
