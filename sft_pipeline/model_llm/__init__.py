"""统一 LLM 抽象层。

所有需要调用大模型的模块统一从此包导入，禁止各模块自行封装 HTTP 调用。

快速导入：
    from sft_pipeline.model_llm import LLMConfig, OpenAICompatibleLLM, MockLLM
"""

from .config import LLMConfig
from .interface import (
    LLMInterface,
    OpenAICompatibleLLM,
    MockLLM,
    EmbeddingReranker,
    NoopReranker,
    GraphRanker,
    NoopRanker,
)

__all__ = [
    "LLMConfig",
    "LLMInterface",
    "OpenAICompatibleLLM",
    "MockLLM",
    "EmbeddingReranker",
    "NoopReranker",
    "GraphRanker",
    "NoopRanker",
]
