"""
Module 05：动态判定与守门智能体 (The Judge Agent)

将 Module 04 的 search_results.json 与 Module 01 的 enriched_bundle.json
进行对比融合，输出带有完整 abstract 的树状判定结果 judged_results.json。
"""

from .config import JudgeConfig
from .engine import JudgeEngine

__all__ = ["JudgeConfig", "JudgeEngine"]
