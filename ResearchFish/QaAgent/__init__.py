"""
QaAgent – Graph-based Scientific Question Generation Harness
=============================================================
基于认知图谱采样的科学问题生成 Agent 环境。

核心组件:
  - Agent Loop : 生成 → rubrics 评估 → 反向改写 → 再评估
  - Tools      : 读图、采样子图、反向生成问题、规则过滤、改写流畅
  - Rubrics    : 六维评估体系 (核心层固定 + 动态层可变)
  - Planner    : 大目标拆解成小步骤
  - Context    : 上下文管理, 避免越跑越脏
  - Hooks      : 不改核心循环也能扩展行为
  - Memory     : 跨会话持久化有价值信息
"""

__version__ = "0.1.0"
