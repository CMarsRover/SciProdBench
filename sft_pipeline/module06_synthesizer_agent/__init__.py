"""
Module 06：严谨溯源合成智能体 (Grounded Synthesizer Agent)

将 Module 05 输出的 judged_results.json 转化为高质量的 SFT 训练数据。

核心范式：模拟 Deep Research 过程，通过结构化 CoT 体现
"决定搜索什么 → 阅读结果 → 提炼认知 → 决定下一步搜索"的迭代思考。

导出接口：
    SynthesizerEngine  — 主引擎
    SynthesizerConfig  — 配置类
"""

from .config import SynthesizerConfig
from .engine import SynthesizerEngine

__all__ = ["SynthesizerEngine", "SynthesizerConfig"]
