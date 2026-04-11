"""
hooks.py – 钩子系统
====================
不改核心循环，也能扩展行为。
基于事件的钩子机制，支持在 Agent Loop 关键节点注入自定义逻辑。

事件类型:
  - on_loop_start      : 循环开始
  - on_subgraph_sampled: 子图采样完成
  - on_question_generated: 问题生成完成
  - on_question_filtered: 规则过滤完成
  - on_rubric_evaluated: rubric 评估完成
  - on_question_rewritten: 问题改写完成
  - on_loop_end        : 循环结束
  - on_iteration_start : 单次迭代开始
  - on_iteration_end   : 单次迭代结束
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable


EventHandler = Callable[..., Any]


class HookManager:
    """事件钩子管理器。"""

    EVENTS = frozenset({
        "on_loop_start",
        "on_subgraph_sampled",
        "on_question_generated",
        "on_question_filtered",
        "on_rubric_evaluated",
        "on_question_rewritten",
        "on_loop_end",
        "on_iteration_start",
        "on_iteration_end",
    })

    def __init__(self):
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def register(self, event: str, handler: EventHandler) -> None:
        if event not in self.EVENTS:
            raise ValueError(
                f"Unknown event '{event}'. Valid: {sorted(self.EVENTS)}"
            )
        self._handlers[event].append(handler)

    def unregister(self, event: str, handler: EventHandler) -> None:
        if event in self._handlers:
            self._handlers[event] = [
                h for h in self._handlers[event] if h is not handler
            ]

    def emit(self, event: str, **kwargs: Any) -> list[Any]:
        results = []
        for handler in self._handlers.get(event, []):
            result = handler(**kwargs)
            results.append(result)
        return results

    def clear(self, event: str | None = None) -> None:
        if event:
            self._handlers.pop(event, None)
        else:
            self._handlers.clear()


# ── 内置钩子实现 ──────────────────────────────────────────────

class LoggingHook:
    """日志钩子: 在每个事件点打印信息。"""

    def __init__(self, verbose: bool = True):
        self.verbose = verbose

    def register_all(self, manager: HookManager) -> None:
        for event in HookManager.EVENTS:
            manager.register(event, self._make_handler(event))

    def _make_handler(self, event: str) -> EventHandler:
        def handler(**kwargs: Any) -> None:
            if self.verbose:
                detail = ", ".join(f"{k}={_short_repr(v)}" for k, v in kwargs.items())
                print(f"  [HOOK] {event}: {detail}")
        return handler


class MetricsHook:
    """指标收集钩子: 收集每轮迭代的评分指标。"""

    def __init__(self):
        self.iteration_scores: list[float] = []
        self.question_counts: list[int] = []
        self.filter_pass_rates: list[float] = []

    def on_rubric_evaluated(self, **kwargs: Any) -> None:
        result = kwargs.get("result")
        if result and hasattr(result, "overall_score"):
            self.iteration_scores.append(result.overall_score)

    def on_question_filtered(self, **kwargs: Any) -> None:
        passed = kwargs.get("passed_count", 0)
        total = kwargs.get("total_count", 1)
        self.filter_pass_rates.append(passed / max(1, total))

    def register(self, manager: HookManager) -> None:
        manager.register("on_rubric_evaluated", self.on_rubric_evaluated)
        manager.register("on_question_filtered", self.on_question_filtered)

    def summary(self) -> dict[str, Any]:
        return {
            "total_iterations": len(self.iteration_scores),
            "avg_score": (
                sum(self.iteration_scores) / len(self.iteration_scores)
                if self.iteration_scores else 0.0
            ),
            "best_score": max(self.iteration_scores) if self.iteration_scores else 0.0,
            "avg_filter_pass_rate": (
                sum(self.filter_pass_rates) / len(self.filter_pass_rates)
                if self.filter_pass_rates else 0.0
            ),
        }


def _short_repr(v: Any, max_len: int = 60) -> str:
    s = repr(v)
    return s if len(s) <= max_len else s[:max_len] + "..."
