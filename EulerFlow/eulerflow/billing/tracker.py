# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Billing summary formatter for LLM token usage and tool calls."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from eulerflow.llm.base import LLMClientBase


def billing_numbers(
    llm_client: "LLMClientBase",
    tool_calls: dict[str, int] | None = None,
    *,
    tool_call_stats: dict[str, dict[str, int]] | None = None,
) -> dict:
    """
    Compute structured billing numbers from an agent run (no formatting).

    Single source of truth for the cost math: both ``format_billing_summary``
    (human-readable) and the batch harness (per-task ``billing_*.json`` +
    ``summary.md`` aggregation) read from here so the numbers never drift.

    llm_client.total_tokens  — accumulated by LLMClientBase.create_message()
    llm_client.billing_*     — prices read from LLM config YAML
    tool_calls               — {server::tool: count} from IterativeAgentWithToolAndRollback
    """
    tokens = llm_client.total_tokens
    prompt = tokens.get("prompt_tokens", 0)
    completion = tokens.get("completion_tokens", 0)
    cached = tokens.get("cached_tokens", 0)
    non_cached_input = prompt - cached

    p_input = llm_client.billing_price_input
    p_cached = llm_client.billing_price_cached_input
    p_output = llm_client.billing_price_output

    input_cost = non_cached_input / 1_000_000 * p_input
    cached_cost = cached / 1_000_000 * p_cached
    output_cost = completion / 1_000_000 * p_output
    total_cost = input_cost + cached_cost + output_cost

    result = {
        "model_name": getattr(llm_client, "model_name", "unknown"),
        "requested_model_name": getattr(llm_client, "model_name", "unknown"),
        "service_response_models": list(
            getattr(llm_client, "service_response_models", [])
        ),
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cached_tokens": cached,
        "non_cached_input_tokens": non_cached_input,
        "price_input": p_input,
        "price_cached_input": p_cached,
        "price_output": p_output,
        "input_cost": input_cost,
        "cached_cost": cached_cost,
        "output_cost": output_cost,
        "total_cost": total_cost,
        "cost_status": str(
            getattr(llm_client, "cfg", {}).get("billing_price_status", "estimated")
        ),
        "tool_calls": dict(tool_calls or {}),
    }
    if tool_call_stats is not None:
        result["tool_call_stats"] = {
            str(stage): dict(counts) for stage, counts in tool_call_stats.items()
        }
    return result


def format_billing_summary(
    llm_client: "LLMClientBase",
    tool_calls: dict[str, int],
    *,
    tool_call_stats: dict[str, dict[str, int]] | None = None,
) -> str:
    """
    Build a human-readable billing summary from an agent run.

    Cost math is delegated to ``billing_numbers`` (single source of truth);
    this function only handles presentation.
    """
    nums = billing_numbers(llm_client, tool_calls, tool_call_stats=tool_call_stats)
    prompt = nums["prompt_tokens"]
    completion = nums["completion_tokens"]
    cached = nums["cached_tokens"]
    non_cached_input = nums["non_cached_input_tokens"]

    p_input = nums["price_input"]
    p_cached = nums["price_cached_input"]
    p_output = nums["price_output"]

    input_cost = nums["input_cost"]
    cached_cost = nums["cached_cost"]
    output_cost = nums["output_cost"]
    total_cost = nums["total_cost"]

    has_price = any([p_input, p_cached, p_output])
    has_llm = prompt > 0 or completion > 0
    layered_tool_keys = {
        tool_key for counts in (tool_call_stats or {}).values() for tool_key in counts
    }
    has_tools = bool(tool_calls or layered_tool_keys)

    if not has_llm and not has_tools:
        return ""

    W = 54
    lines = ["", "=" * W, "  费用摘要 / Cost Summary", "=" * W]

    if has_llm:
        lines.append(f"【LLM】模型: {llm_client.model_name}")
        if has_price:
            lines.append(
                f"  输入 tokens  : {non_cached_input:>10,}  (${input_cost:.4f})"
            )
            if cached:
                lines.append(f"  缓存命中     : {cached:>10,}  (${cached_cost:.4f})")
            lines.append(f"  输出 tokens  : {completion:>10,}  (${output_cost:.4f})")
            lines.append(f"  {'─' * (W - 4)}")
            lines.append(f"  LLM 小计     :               ${total_cost:.4f}")
        else:
            lines.append(f"  输入 tokens  : {non_cached_input:>10,}")
            if cached:
                lines.append(f"  缓存命中     : {cached:>10,}")
            lines.append(f"  输出 tokens  : {completion:>10,}")

    if has_tools:
        lines.append("【外部工具调用】")
        if tool_call_stats is None:
            for tool_key, count in sorted(tool_calls.items()):
                lines.append(f"  {tool_key:<42} {count:>3} 次")
        else:
            for tool_key in sorted(layered_tool_keys | set(tool_calls)):
                lines.append(f"  {tool_key}")
                lines.append(
                    "    "
                    f"尝试: {tool_call_stats.get('attempted', {}).get(tool_key, 0)}  "
                    "参数有效: "
                    f"{tool_call_stats.get('arguments_valid', {}).get(tool_key, 0)}  "
                    f"已分派: {tool_call_stats.get('dispatched', {}).get(tool_key, 0)}  "
                    f"成功: {tool_call_stats.get('succeeded', {}).get(tool_key, 0)}"
                )

    if has_price:
        lines.append("=" * W)
        lines.append(f"  总计 / Total  :               ${total_cost:.4f}")

    lines.append("=" * W)
    return "\n".join(lines)
