"""轻量计费 — 按 model_name 匹配定价表，累计 token 用量和估算花费。"""


from __future__ import annotations

import threading
from dataclasses import dataclass, field


PRICING: list[tuple[str, dict[str, float | None]]] = [
    ("gpt-5.5", {"input": 3.575, "output": 21.45, "cache_read": 0.3575, "cache_write": None}),
    ("gpt-5.4", {"input": 1.7875, "output": 10.725, "cache_read": 0.17875, "cache_write": None}),
    ("claude-sonnet-4-6", {"input": 2.715, "output": 13.575, "cache_read": 0.2715, "cache_write": 5.6562}),
    ("deepseek", {"input": 0.146124, "output": 0.292248, "cache_read": 0.029225, "cache_write": None}),
    ("gemini", {"input": 0.262, "output": 1.572, "cache_read": 0.0262, "cache_write": None}),
    ("glm", {"input": 0.876744, "output": 3.507, "cache_read": None, "cache_write": None}),
]


def _lookup_pricing(model_name: str) -> dict[str, float | None] | None:
    name = (model_name or "").lower()
    for key, rates in PRICING:
        if key.lower() in name:
            return rates
    return None


def _extract_tokens(usage: dict) -> dict[str, int]:
    """兼容 OpenAI 风格 (prompt_tokens/completion_tokens) 和
    Anthropic 风格 (input_tokens/output_tokens) 的 usage 字段，
    以及各自的 prompt-cache 字段。"""
    usage = usage or {}
    input_tokens = usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0
    output_tokens = usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0

    cached = 0
    details = usage.get("prompt_tokens_details")
    if isinstance(details, dict):
        cached = details.get("cached_tokens", 0) or 0
    cache_read = usage.get("cache_read_input_tokens", cached) or cached
    cache_write = usage.get("cache_creation_input_tokens", 0) or 0


    billed_input = max(0, input_tokens - cache_read)

    return {
        "input": billed_input,
        "output": output_tokens,
        "cache_read": cache_read,
        "cache_write": cache_write,
    }


def estimate_cost(model_name: str, usage: dict) -> float | None:
    """返回本次调用的估算花费（USD），定价表没有该模型时返回 None。"""
    rates = _lookup_pricing(model_name)
    if rates is None or not usage:
        return None
    tok = _extract_tokens(usage)
    cost = 0.0
    cost += tok["input"] * (rates.get("input") or 0) / 1_000_000
    cost += tok["output"] * (rates.get("output") or 0) / 1_000_000
    if rates.get("cache_read") is not None:
        cost += tok["cache_read"] * rates["cache_read"] / 1_000_000
    if rates.get("cache_write") is not None:
        cost += tok["cache_write"] * rates["cache_write"] / 1_000_000
    return cost


@dataclass
class _ModelStats:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    unpriced_calls: int = 0


class UsageTracker:
    """进程内累计器，线程安全（batch 并发跑批场景）。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_model: dict[str, _ModelStats] = {}

    def record(self, model_name: str, usage: dict | None) -> float | None:
        if not usage:
            return None
        tok = _extract_tokens(usage)
        cost = estimate_cost(model_name, usage)
        with self._lock:
            stats = self._by_model.setdefault(model_name, _ModelStats())
            stats.calls += 1
            stats.input_tokens += tok["input"] + tok["cache_read"]
            stats.output_tokens += tok["output"]
            if cost is None:
                stats.unpriced_calls += 1
            else:
                stats.cost_usd += cost
        return cost

    def summary(self) -> dict:
        with self._lock:
            total_cost = sum(s.cost_usd for s in self._by_model.values())
            return {
                "total_cost_usd": round(total_cost, 4),
                "by_model": {
                    name: {
                        "calls": s.calls,
                        "input_tokens": s.input_tokens,
                        "output_tokens": s.output_tokens,
                        "cost_usd": round(s.cost_usd, 4),
                        "unpriced_calls": s.unpriced_calls,
                    }
                    for name, s in self._by_model.items()
                },
            }

    def format_summary(self) -> str:
        data = self.summary()
        lines = ["", "=== LLM 用量/花费汇总 ==="]
        for name, s in data["by_model"].items():
            note = f"  (⚠ {s['unpriced_calls']} 次调用无定价，未计入花费)" if s["unpriced_calls"] else ""
            lines.append(
                f"  {name}: {s['calls']} 次调用, "
                f"input={s['input_tokens']} output={s['output_tokens']} tokens, "
                f"≈${s['cost_usd']}{note}"
            )
        lines.append(f"  合计 ≈ ${data['total_cost_usd']}")
        return "\n".join(lines)

    def print_summary(self) -> None:
        print(self.format_summary())

    def reset(self) -> None:
        with self._lock:
            self._by_model.clear()


GLOBAL_TRACKER = UsageTracker()


def record_usage(model_name: str, usage: dict | None) -> float | None:
    return GLOBAL_TRACKER.record(model_name, usage)


def print_usage_summary() -> None:
    GLOBAL_TRACKER.print_summary()


def format_usage_summary() -> str:
    return GLOBAL_TRACKER.format_summary()
