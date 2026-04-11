"""
context.py – 上下文管理
========================
管理 Agent Loop 中的上下文窗口，避免越跑越脏、越跑越长。
策略:
  - 滑动窗口: 只保留最近 N 轮的上下文
  - 摘要压缩: 将旧轮次压缩为摘要
  - 优先级保留: 高分问题和关键反馈优先保留
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ContextEntry:
    """上下文中的一条记录。"""
    turn: int
    role: str  # "generate" | "evaluate" | "rewrite" | "filter"
    content: str
    priority: float = 0.5  # 0.0 (可丢弃) ~ 1.0 (必须保留)
    token_estimate: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


class ContextManager:
    """管理 Agent Loop 的上下文窗口。

    核心策略:
      1. 硬上限: max_tokens 控制总 token 数
      2. 滑动窗口: max_turns 控制最大轮次
      3. 优先级裁剪: 超限时优先移除低优先级条目
    """

    def __init__(
        self,
        max_tokens: int = 8000,
        max_turns: int = 20,
    ):
        self.max_tokens = max_tokens
        self.max_turns = max_turns
        self._entries: deque[ContextEntry] = deque()
        self._total_tokens = 0
        self._current_turn = 0

    @property
    def total_tokens(self) -> int:
        return self._total_tokens

    @property
    def current_turn(self) -> int:
        return self._current_turn

    @property
    def entries(self) -> list[ContextEntry]:
        return list(self._entries)

    def add(
        self,
        role: str,
        content: str,
        priority: float = 0.5,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """添加一条上下文记录。"""
        tokens = self._estimate_tokens(content)
        entry = ContextEntry(
            turn=self._current_turn,
            role=role,
            content=content,
            priority=priority,
            token_estimate=tokens,
            metadata=metadata or {},
        )
        self._entries.append(entry)
        self._total_tokens += tokens
        self._trim()

    def advance_turn(self) -> None:
        """推进到下一轮。"""
        self._current_turn += 1

    def get_context_window(self) -> list[ContextEntry]:
        """获取当前有效的上下文窗口。"""
        return list(self._entries)

    def get_context_text(self, separator: str = "\n---\n") -> str:
        """将上下文窗口拼接为文本。"""
        parts = []
        for entry in self._entries:
            parts.append(f"[Turn {entry.turn} | {entry.role}]\n{entry.content}")
        return separator.join(parts)

    def summarize_old(self, summary: str) -> None:
        """将旧条目替换为一条摘要。"""
        if len(self._entries) <= 2:
            return

        cutoff = self._current_turn - (self.max_turns // 2)
        old_entries = [e for e in self._entries if e.turn < cutoff]
        if not old_entries:
            return

        old_tokens = sum(e.token_estimate for e in old_entries)
        self._entries = deque(e for e in self._entries if e.turn >= cutoff)
        self._total_tokens -= old_tokens

        summary_entry = ContextEntry(
            turn=0,
            role="summary",
            content=summary,
            priority=0.8,
            token_estimate=self._estimate_tokens(summary),
        )
        self._entries.appendleft(summary_entry)
        self._total_tokens += summary_entry.token_estimate

    def clear(self) -> None:
        self._entries.clear()
        self._total_tokens = 0
        self._current_turn = 0

    def _trim(self) -> None:
        """超限时裁剪低优先级条目。"""
        while len(self._entries) > self.max_turns:
            self._entries.popleft()

        while self._total_tokens > self.max_tokens and len(self._entries) > 1:
            min_entry = min(self._entries, key=lambda e: e.priority)
            self._entries.remove(min_entry)
            self._total_tokens -= min_entry.token_estimate

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """粗略估算 token 数（~4 chars/token for English, ~2 for CJK）。"""
        cjk_count = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        ascii_count = len(text) - cjk_count
        return (ascii_count // 4) + (cjk_count // 2) + 1
