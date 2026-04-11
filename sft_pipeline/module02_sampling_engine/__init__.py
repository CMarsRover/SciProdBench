"""Module 02 — 动态采样引擎 (Sampling Engine)

从 enriched_bundle.json 中按多种策略采样认知子图，
每个子图作为一条 SFT 数据的种子。
"""

from .engine import SamplingEngine
from .config import SamplingConfig

__all__ = ["SamplingEngine", "SamplingConfig"]
