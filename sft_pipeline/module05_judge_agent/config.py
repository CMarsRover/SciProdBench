"""
JudgeConfig：Module 05 的配置类。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class JudgeConfig:
    """判定引擎配置。

    优先从环境变量读取 API Key，也可以直接传入。
    """

    # 判定策略
    title_sim_threshold: float = 0.75
    extra_hits_per_subtask: int = 3

    # abstract 召回方法（按优先级，有一即可）
    abstract_fetch_methods: list[str] = field(
        default_factory=lambda: ["pubmed", "openalex", "crossref"]
    )

    # API 配置
    pubmed_api_key: str | None = None
    openalex_mailto: str = ""
    crossref_mailto: str = ""

    # 缓存配置
    cache_dir: str = ".abstract_cache"
    use_cache: bool = True

    # 请求控制
    fetch_timeout_seconds: int = 15
    fetch_max_retries: int = 2
    request_interval_ms: int = 500

    # Mock 模式（不调用真实 API）
    mock: bool = False

    def __post_init__(self) -> None:
        """初始化后从环境变量补充 API Key（环境变量优先级更高）。"""
        env_pubmed = os.environ.get("PUBMED_API_KEY")
        if env_pubmed:
            self.pubmed_api_key = env_pubmed

        env_openalex = os.environ.get("OPENALEX_MAILTO")
        if env_openalex:
            self.openalex_mailto = env_openalex

        env_crossref = os.environ.get("CROSSREF_MAILTO")
        if env_crossref:
            self.crossref_mailto = env_crossref

        # 参数校验
        if not (0.0 <= self.title_sim_threshold <= 1.0):
            raise ValueError(
                f"title_sim_threshold 必须在 [0.0, 1.0] 范围内，当前值：{self.title_sim_threshold}"
            )
        if self.extra_hits_per_subtask < 0:
            raise ValueError(
                f"extra_hits_per_subtask 必须 >= 0，当前值：{self.extra_hits_per_subtask}"
            )
        valid_methods = {"pubmed", "openalex", "crossref"}
        for m in self.abstract_fetch_methods:
            if m not in valid_methods:
                raise ValueError(
                    f"abstract_fetch_methods 中包含无效方法：{m!r}，"
                    f"有效值：{valid_methods}"
                )

    @classmethod
    def from_dict(cls, data: dict) -> "JudgeConfig":
        """从字典构造配置（忽略未知字段）。"""
        known_fields = {
            "title_sim_threshold", "extra_hits_per_subtask",
            "abstract_fetch_methods", "pubmed_api_key",
            "openalex_mailto", "crossref_mailto",
            "cache_dir", "use_cache",
            "fetch_timeout_seconds", "fetch_max_retries",
            "request_interval_ms", "mock",
        }
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)

    def to_dict(self) -> dict:
        """序列化为字典（不含 API Key 明文）。"""
        return {
            "extra_hits_per_subtask": self.extra_hits_per_subtask,
            "title_sim_threshold": self.title_sim_threshold,
            "abstract_fetch_methods": list(self.abstract_fetch_methods),
            "cache_dir": self.cache_dir,
            "use_cache": self.use_cache,
            "fetch_timeout_seconds": self.fetch_timeout_seconds,
            "fetch_max_retries": self.fetch_max_retries,
            "request_interval_ms": self.request_interval_ms,
            "mock": self.mock,
        }
