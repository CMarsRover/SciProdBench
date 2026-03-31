"""LLM 调用配置。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LLMConfig:
    """LLM 调用配置。

    api_key 解析优先级：
        1. api_key 字段（直接配置）
        2. 环境变量 api_key_env 指定的变量名
    """

    provider: str = "openai_compatible"
    base_url: str = "http://35.220.164.252:3888/v1/"
    model: str = "gpt-4o"
    temperature: float = 0.3
    max_tokens: int = 4000
    retry_count: int = 3
    # 直接写入 API key（优先级高于环境变量）
    api_key: str = "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH"
    # 环境变量名（api_key 为空时才读取）
    api_key_env: str = "LLM_API_KEY"
