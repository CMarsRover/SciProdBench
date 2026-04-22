# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Billing summary formatter for LLM token usage and tool calls."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from miroflow.llm.base import LLMClientBase


def format_billing_summary(
    llm_client: "LLMClientBase",
    tool_calls: dict[str, int],
) -> str:
    """
    Build a human-readable billing summary from an agent run.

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

    has_price = any([p_input, p_cached, p_output])
    has_llm = prompt > 0 or completion > 0
    has_tools = bool(tool_calls)

    if not has_llm and not has_tools:
        return ""

    W = 54
    lines = ["", "=" * W, "  费用摘要 / Cost Summary", "=" * W]

    if has_llm:
        lines.append(f"【LLM】模型: {llm_client.model_name}")
        if has_price:
            lines.append(f"  输入 tokens  : {non_cached_input:>10,}  (${input_cost:.4f})")
            if cached:
                lines.append(
                    f"  缓存命中     : {cached:>10,}  (${cached_cost:.4f})"
                )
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
        for tool_key, count in sorted(tool_calls.items()):
            lines.append(f"  {tool_key:<42} {count:>3} 次")

    if has_price:
        lines.append("=" * W)
        lines.append(f"  总计 / Total  :               ${total_cost:.4f}")

    lines.append("=" * W)
    return "\n".join(lines)
