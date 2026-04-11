"""
SearchDispatcher：根据配置将查询路由到对应的搜索适配器。
"""

from __future__ import annotations

from .adapters import BaseSearchAdapter, MockAdapter, SerperAdapter, TavilyAdapter
from .config import SearchConfig


class SearchDispatcher:
    """将查询分发到对应的搜索适配器。

    根据 SearchConfig.provider 选择适配器：
    - "serper"  → SerperAdapter
    - "tavily"  → TavilyAdapter
    - "mock"    → MockAdapter
    """

    def __init__(self, config: SearchConfig) -> None:
        self.config = config
        self._adapter: BaseSearchAdapter = self._build_adapter(config)

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def dispatch(self, query_text: str, query_type: str = "semantic") -> list[dict]:
        """执行搜索并返回标准化的 Hit 列表。

        Args:
            query_text: 查询文本（直接传给搜索 API）
            query_type: 查询类型（semantic / keyword / reflection），仅透传，不影响路由

        Returns:
            list of Hit dicts
        """
        return self._adapter.search(query_text, self.config.top_k)

    @property
    def provider(self) -> str:
        """当前使用的搜索提供商名称。"""
        return self.config.provider

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    @staticmethod
    def _build_adapter(config: SearchConfig) -> BaseSearchAdapter:
        """根据 provider 构造对应的适配器实例。"""
        provider = config.provider
        if provider == "serper":
            return SerperAdapter(config)
        elif provider == "tavily":
            return TavilyAdapter(config)
        elif provider == "mock":
            return MockAdapter(config)
        else:
            raise ValueError(
                f"未知的搜索提供商：{provider!r}，支持的值：'serper', 'tavily', 'mock'"
            )
