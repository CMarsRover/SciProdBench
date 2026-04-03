"""
SynthesizerConfig：Module 06 的配置类。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class SynthesizerConfig:
    """严谨溯源合成智能体配置。

    优先从环境变量读取 API Key，也可以直接传入。
    """

    # LLM 配置（通过 model_llm 模块）
    llm_base_url: str = "http://35.220.164.252:3888/v1/"
    llm_model: str = "claude-sonnet-4-20250514"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 20000
    llm_api_key: str = "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH"
    llm_api_key_env: str = "LLM_API_KEY"

    # 重试配置
    retry_count: int = 3

    # 上下文裁剪（避免超出 context window）
    max_articles_per_round: int = 8    # 每轮最多展示几篇文章
    max_abstract_chars: int = 400      # abstract 截断长度
    max_context_chars: int = 200       # citation_context 截断长度

    # 输出控制
    output_filename: str = "sft_data.jsonl"
    report_filename: str = "synthesis_report.json"
    skip_invalid: bool = False         # True = 验证失败的条目跳过不写入

    # 测试模式
    mock: bool = False

    def __post_init__(self) -> None:
        """初始化后从环境变量补充 API Key。"""
        if not self.llm_api_key:
            env_key = os.environ.get(self.llm_api_key_env, "")
            if env_key:
                self.llm_api_key = env_key

        # 参数校验
        if self.llm_temperature < 0.0 or self.llm_temperature > 2.0:
            raise ValueError(
                f"llm_temperature 必须在 [0.0, 2.0] 范围内，当前值：{self.llm_temperature}"
            )
        if self.llm_max_tokens <= 0:
            raise ValueError(
                f"llm_max_tokens 必须 > 0，当前值：{self.llm_max_tokens}"
            )
        if self.max_articles_per_round <= 0:
            raise ValueError(
                f"max_articles_per_round 必须 > 0，当前值：{self.max_articles_per_round}"
            )

    @classmethod
    def from_dict(cls, d: dict) -> "SynthesizerConfig":
        """从字典构造配置（忽略未知字段）。"""
        known_fields = {
            "llm_base_url", "llm_model", "llm_temperature", "llm_max_tokens",
            "llm_api_key", "llm_api_key_env", "retry_count",
            "max_articles_per_round", "max_abstract_chars", "max_context_chars",
            "output_filename", "report_filename", "skip_invalid", "mock",
        }
        filtered = {k: v for k, v in d.items() if k in known_fields}
        return cls(**filtered)

    def to_dict(self) -> dict:
        """序列化为字典（隐藏 API Key）。"""
        return {
            "llm_base_url": self.llm_base_url,
            "llm_model": self.llm_model,
            "llm_temperature": self.llm_temperature,
            "llm_max_tokens": self.llm_max_tokens,
            "llm_api_key": "***" if self.llm_api_key else "",
            "llm_api_key_env": self.llm_api_key_env,
            "retry_count": self.retry_count,
            "max_articles_per_round": self.max_articles_per_round,
            "max_abstract_chars": self.max_abstract_chars,
            "max_context_chars": self.max_context_chars,
            "output_filename": self.output_filename,
            "report_filename": self.report_filename,
            "skip_invalid": self.skip_invalid,
            "mock": self.mock,
        }
