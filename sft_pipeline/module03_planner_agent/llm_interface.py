"""向后兼容的 LLM 接口导出。

LLM 实现已迁移至 sft_pipeline.model_llm，此文件保留以兼容旧导入路径。
新代码请直接从 sft_pipeline.model_llm 导入。
"""

from sft_pipeline.model_llm.interface import (  # noqa: F401
    LLMInterface,
    OpenAICompatibleLLM,
    MockLLM,
    EmbeddingReranker,
    NoopReranker,
    GraphRanker,
    NoopRanker,
    _extract_json,
)

__all__ = [
    "LLMInterface",
    "OpenAICompatibleLLM",
    "MockLLM",
    "EmbeddingReranker",
    "NoopReranker",
    "GraphRanker",
    "NoopRanker",
    "_extract_json",
]
