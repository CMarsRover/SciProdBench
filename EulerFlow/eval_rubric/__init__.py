"""EulerBench 逐-rubric 评测模块（生成层）。

- config：路径 / judge / 环境
- index ：两棵树发现器 + (subject, query_id) join
- judge ：逐-rubric pass/fail，写 stability_pipeline 兼容 cache
- run   ：CLI（--dry-run / 断点续跑 / 任意切片）

分析层复用 researchrubrics/scripts/stability_pipeline.py（详见 README）。
"""
