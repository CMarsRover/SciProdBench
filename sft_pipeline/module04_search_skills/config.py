"""
SearchConfig：Module 04 的配置类。
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class SearchConfig:
    """搜索引擎配置。

    优先从环境变量读取 API Key，也可以直接传入。
    """

    # 搜索提供商
    provider: str = "serper"          # "serper" | "tavily" | "mock"

    # 搜索参数
    top_k: int = 10                   # 每次搜索返回结果数

    # 请求控制
    timeout_seconds: int = 10         # 单次请求超时（秒）
    max_retries: int = 3              # 最大重试次数
    retry_delay_ms: int = 1000        # 重试间隔（毫秒）
    request_interval_ms: int = 200    # 请求间隔（毫秒，避免限流）

    # Mock 模式
    mock_failure_rate: float = 0.0    # Mock 模式下的失败率（0.0-1.0）

    # API Key（优先从环境变量读取；也可在此直接填写默认值）
    serper_api_key: str | None = "9d3fd897cb06eeed263071d3e0a04ed5e0affd3b"
    tavily_api_key: str | None = None

    def __post_init__(self) -> None:
        """初始化后从环境变量补充 API Key（环境变量优先级更高）。"""
        env_serper = os.environ.get("SERPER_API_KEY")
        if env_serper:
            self.serper_api_key = env_serper

        env_tavily = os.environ.get("TAVILY_API_KEY")
        if env_tavily:
            self.tavily_api_key = env_tavily

        # 参数校验
        if self.provider not in ("serper", "tavily", "mock"):
            raise ValueError(
                f"provider 必须是 'serper'、'tavily' 或 'mock'，当前值：{self.provider!r}"
            )
        if self.top_k < 1:
            raise ValueError(f"top_k 必须 >= 1，当前值：{self.top_k}")
        if not (0.0 <= self.mock_failure_rate <= 1.0):
            raise ValueError(
                f"mock_failure_rate 必须在 [0.0, 1.0] 范围内，当前值：{self.mock_failure_rate}"
            )

    @classmethod
    def from_dict(cls, data: dict) -> "SearchConfig":
        """从字典构造配置（忽略未知字段）。"""
        known_fields = {
            "provider", "top_k", "timeout_seconds", "max_retries",
            "retry_delay_ms", "request_interval_ms", "mock_failure_rate",
            "serper_api_key", "tavily_api_key",
        }
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)

    def to_dict(self) -> dict:
        """序列化为字典（不含 API Key 明文）。"""
        return {
            "provider": self.provider,
            "top_k": self.top_k,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "retry_delay_ms": self.retry_delay_ms,
            "request_interval_ms": self.request_interval_ms,
            "mock_failure_rate": self.mock_failure_rate,
        }
