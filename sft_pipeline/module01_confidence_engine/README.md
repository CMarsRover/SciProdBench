# Module 01 — 图谱分析与置信度引擎 (Graph & Confidence Engine)

## 概述

Module 01 是 SFT Pipeline 的**权重标注层**，读取 Module 00 输出的 `anchor_bundle.json`，通过纯算法对每个引用节点计算综合权重并打标签（`Core_Must_Find` / `Optional_Enhance`），同时分析认知节点间的关联强度。

**纯算法实现，不依赖大模型调用。**

## 数据流

```
anchor_bundle.json → ConfidenceEngine → enriched_bundle.json
```

## 四维评分体系

| 维度 | 权重 | 算法 |
|------|------|------|
| 入度 (Indegree) | 0.25 | 引用被关联的 EU 节点数，归一化 |
| 共现 (Cooccurrence) | 0.15 | citation_context 精确匹配分组，共现伙伴数 |
| 类型 (CitationType) | 0.30 | derivative(1.0) > contrastive(0.7) > supportive(0.4) × LLM置信度 |
| EU继承 (EUConfidence) | 0.25 | 关联 EU 的 confidence × alignment confidence 均值 |
| 权威度 (Authority) | 0.05 | 预留接口，默认 None |

> 当某维度为 None 时，其权重自动分配给其余维度。

## 标签规则

- 无 EU 对齐 → `Optional_Enhance`
- `composite_weight >= 0.45` → `Core_Must_Find`
- 其余 → `Optional_Enhance`

## 用法

### 单篇处理

```bash
python -m sft_pipeline.module01_confidence_engine.cli \
    --paper_id 10.1101_2020.05.04.075119
```

### 批量处理

```bash
python -m sft_pipeline.module01_confidence_engine.cli --batch
```

### 自定义配置

```bash
python -m sft_pipeline.module01_confidence_engine.cli \
    --paper_id 10.1101_2020.05.04.075119 \
    --core_threshold 0.5 \
    --w_citation_type 0.4
```

### Python API

```python
from sft_pipeline.module01_confidence_engine import ConfidenceEngine, EngineConfig

config = EngineConfig(core_threshold=0.5)
engine = ConfidenceEngine(config=config)

# dict 级接口
enriched = engine.enrich(bundle_dict)

# 文件级接口
output_path = engine.enrich_file("sft_pipeline/sft/{paper_id}/anchor_bundle.json")
```

## 输出格式

在 `references[]` 中扩展以下字段：

```json
{
  "composite_weight": 0.72,
  "label": "Core_Must_Find",
  "weight_components": {
    "indegree_score": 1.0,
    "cooccurrence_score": 0.33,
    "citation_type_score": 0.90,
    "eu_confidence_score": 0.707,
    "authority_score": null
  },
  "aligned_eu_ids": ["claim_1", "mechanism_1", "evidence_1"]
}
```

新增顶层字段 `enrichment_meta`（配置快照 + 统计）和 `eu_associations`（EU 节点关联强度）。

## 测试

```bash
python -m unittest sft_pipeline.module01_confidence_engine.tests.test_engine -v
```

## 文件结构

```
module01_confidence_engine/
├── __init__.py        # 模块入口
├── __main__.py        # python -m 支持
├── config.py          # 权重配置与阈值
├── scorers.py         # 5 个评分器
├── labeler.py         # 标签分类
├── eu_analyzer.py     # EU 关联分析
├── engine.py          # 主引擎
├── cli.py             # CLI 入口
└── tests/
    └── test_engine.py # 19 个单元测试
```
