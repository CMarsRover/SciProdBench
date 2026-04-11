"""
Module 04: 混合检索工具链 (Hybrid Search Skills)

负责将 Module 03 生成的查询词转化为真实的 Web 搜索结果。
"""

from .config import SearchConfig
from .adapters import BaseSearchAdapter, SerperAdapter, TavilyAdapter, MockAdapter
from .dispatcher import SearchDispatcher
from .engine import SearchEngine

__version__ = "0.1.0"

__all__ = [
    "SearchConfig",
    "BaseSearchAdapter",
    "SerperAdapter",
    "TavilyAdapter",
    "MockAdapter",
    "SearchDispatcher",
    "SearchEngine",
]
