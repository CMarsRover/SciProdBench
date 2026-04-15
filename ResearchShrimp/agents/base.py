"""
agents/base.py — Unified LLM call interface (OpenAI-compatible API).

All agents in ResearchShrimp call LLMs via this module.  The concrete
endpoint and key are controlled through config.py + environment variables;
no credentials are hard-coded here.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional

import config

logger = logging.getLogger(__name__)


async def call_llm(
    model: str,
    messages: List[Dict[str, Any]],
    tools: Optional[List[dict]] = None,
    temperature: float = 0.5,
    max_tokens: int = 2048,
) -> dict:
    """
    Unified LLM call interface (OpenAI-compatible format).

    Parameters
    ----------
    model:
        Model name, e.g. ``"gemini-3-flash-preview"``.
    messages:
        Conversation messages in OpenAI format.
    tools:
        Optional list of tool definitions in OpenAI function-calling format.
    temperature:
        Sampling temperature (0–2).
    max_tokens:
        Maximum tokens for the completion.

    Returns
    -------
    dict with the following keys:

    .. code-block:: python

        {
            "content": str,          # text reply (may be empty)
            "tool_calls": [...],     # list of tool_call objects (may be empty)
            "finish_reason": str,    # "stop" | "tool_calls" | "length" | "error"
            "error": Optional[str],  # only present on failure
        }

    On failure the dict always has ``finish_reason == "error"`` and a
    non-None ``error`` field.  Exceptions are *not* re-raised.
    """
    # --- Resolve API key: env var first, then config fallback ---
    api_key = os.environ.get(config.LLM_API_KEY_ENV) or getattr(config, "LLM_API_KEY_FALLBACK", "")
    if not api_key:
        msg = (
            f"LLM API key not found.  "
            f"Set env var '{config.LLM_API_KEY_ENV}' or set LLM_API_KEY_FALLBACK in config.py."
        )
        logger.error(msg)
        return {"content": "", "tool_calls": [], "finish_reason": "error", "error": msg}

    try:
        # Import here to keep the module importable even when the package is
        # not installed (smoke-test imports will still succeed at the module
        # level; only actual LLM calls will fail).
        from openai import AsyncOpenAI

        client = AsyncOpenAI(
            base_url=config.LLM_API_BASE_URL,
            api_key=api_key,
        )

        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        response = await client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        message = choice.message

        # Extract text content (may be None when tool_calls are present).
        content: str = message.content or ""

        # Extract tool calls if present.
        raw_tool_calls = message.tool_calls or []
        tool_calls: list = []
        for tc in raw_tool_calls:
            tool_calls.append(
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
            )

        finish_reason: str = choice.finish_reason or "stop"

        return {
            "content": content,
            "tool_calls": tool_calls,
            "finish_reason": finish_reason,
            "error": None,
        }

    except Exception as exc:  # noqa: BLE001
        msg = f"call_llm failed: {type(exc).__name__}: {exc}"
        logger.exception(msg)
        return {"content": "", "tool_calls": [], "finish_reason": "error", "error": msg}
