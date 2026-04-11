# Module 02 — 动态采样引擎 (Sampling Engine)

## 概述

Module 02 从 Module 01 输出的 `enriched_bundle.json` 中，按 **6 种采样策略** 自动提取认知子图（EU 节点子集 + 关联引用），每个子图作为一条 SFT 训练数据的**种子**。

- **纯算法实现**，不依赖大模型
- **全局种子数上限**（默认 10），按质量评分保留最优种子
- 各策略独立产出 → Jaccard 去重合并 → 质量校验 → **全局裁剪** → 输出 `sample_plan.json`
- 内置数量控制：DFS 链排除不合逻辑的起始维度、单维度采样门槛可调

## 采样策略

| 策略 | ID | 粒度 | 说明 |
|------|----|------|------|
| 全图覆盖 | `full_coverage` | 粗 | 所有 EU + Core 引用，综述级种子 |
| 核心节点优先 | `core_node` | 中 | 高 indegree EU 为锚点，扩展邻居 |
| 论证链采样 | `argument_chain` | 中 | 模板链 + 数据驱动链（DFS，按 strength 排序取 top-N） |
| 跨维度组合 | `cross_dimension` | 中 | 基于 eu_associations 的跨维度节点簇 |
| 单维度深入 | `single_dimension` | 细 | 维度内 EU 数 ≥ 阈值时产出种子（默认 ≥ 2） |
| 知识边界探测 | `knowledge_boundary` | 细 | open/partial 节点 + 缺 DOI 引用 |

## 数据流

```
enriched_bundle.json → SamplingEngine → sample_plan.json
                          │
                          ├─ FullCoverageSampler
                          ├─ CoreNodeSampler
                          ├─ ArgumentChainSampler  (模板链 + DFS top-N)
                          ├─ CrossDimensionSampler
                          ├─ SingleDimensionSampler (维度 EU ≥ 阈值)
                          └─ KnowledgeBoundarySampler
                               │
                               ▼
                         SeedDeduplicator → 去重合并 → 质量校验
                               │
                               ▼
                         GlobalTrimmer → 按质量分裁剪到 max_total_seeds
```

## 使用方式

### CLI

```bash
# 单篇处理
python -m sft_pipeline.module02_sampling_engine --paper_id 10.1101_2020.05.04.075119

# 批量处理
python -m sft_pipeline.module02_sampling_engine --batch

# 指定策略子集
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --strategies core_node,argument_chain,knowledge_boundary

# 自定义阈值
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --core_indegree_threshold 15 \
    --dedup_threshold 0.7

# 控制种子总数（0=不限制）
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --max_total_seeds 8

# 不限制种子数
python -m sft_pipeline.module02_sampling_engine \
    --paper_id 10.1101_2020.05.04.075119 \
    --max_total_seeds 0
```

### Python API

```python
from sft_pipeline.module02_sampling_engine import SamplingEngine, SamplingConfig

config = SamplingConfig(
    max_total_seeds=8,             # 全局种子数上限（None=不限制）
    core_indegree_threshold=10,
    max_data_driven_seeds=5,       # 限制 DFS 发现链的最大数量
    min_nodes_per_dimension=2,     # 单维度至少 2 个 EU 才产种子
    enabled_strategies=["core_node", "argument_chain"],
)
engine = SamplingEngine(config=config)

# dict 接口
plan = engine.sample(enriched_bundle_dict)

# 文件接口
out_path = engine.sample_file("sft_pipeline/sft/{paper_id}/enriched_bundle.json")
```

## 关键配置参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| **`max_total_seeds`** | **10** | **全局种子数上限（None=不限制），按质量分裁剪** |
| `optional_include_threshold` | 0.35 | 全图覆盖纳入 Optional 引用的最低权重 |
| `core_indegree_threshold` | 10 | 核心节点的最低 indegree |
| `association_strength_threshold` | 0.5 | 核心节点扩展邻居的最低 strength |
| `min_chain_length` | 3 | 论证链最短长度 |
| `max_chain_length` | 5 | 论证链最长长度 |
| `max_data_driven_seeds` | 5 | DFS 发现链的最大产出数（按 strength 降序取 top-N） |
| `dfs_excluded_start_dimensions` | `["open", "boundary"]` | DFS 链不允许以这些维度作为起始节点 |
| `cross_dim_min_strength` | 0.5 | 跨维度关联最低 strength |
| `cross_dim_merge_threshold` | 0.7 | 跨维度种子合并 Jaccard 阈值 |
| `min_nodes_per_dimension` | 2 | 单维度至少需要的 EU 数才产出种子 |
| `low_confidence_threshold` | 0.4 | 知识边界低置信度门槛 |
| `low_weight_threshold` | 0.3 | 知识边界低权重门槛 |
| `dedup_threshold` | 0.8 | Jaccard 去重阈值 |

## 输出格式

`sample_plan.json` 顶层结构：

```json
{
  "schema_version": "0.3.0",
  "paper_id": "...",
  "sampling_meta": {
    "stats": {
      "total_seeds": 10,
      "pre_dedup_count": 24,
      "seeds_by_strategy": { ... }
    }
  },
  "seeds": [ ... ]
}
```

每个种子包含：

| 字段 | 说明 |
|------|------|
| `seed_id` | 唯一标识 `seed_NNN` |
| `strategy_tags` | 来源策略列表 |
| `granularity` | coarse / medium / fine |
| `quality_flag` | ok / warning |
| `eu_nodes` | EU 节点子集（含 `role_in_seed`） |
| `references` | 引用子集（含 `aligned_eu_ids_in_seed`） |
| `chain_path` | 论证链路径（仅 argument_chain） |
| `focus_dimension` | 聚焦维度（仅 single_dimension） |
| `boundary_signals` | 不确定性信号（仅 knowledge_boundary） |
| `seed_stats` | 统计摘要 |

## 全局裁剪机制

v0.2.0 新增基于**种子质量评分**的全局裁剪，确保最终输出数量可控：

1. **质量评分**（0~1 范围，加权求和）：
   - EU 覆盖率 (25%)：种子 EU 数 / 论文总 EU 数
   - 维度多样性 (25%)：种子维度数 / 论文总维度数
   - Core 引用占比 (20%)：Core 引用数 / 总引用数
   - 策略多样性 (15%)：被多策略标记的种子得分更高
   - 质量标记 (15%)：ok=1.0, warning=0.3

2. **裁剪规则**：
   - 每个策略**至少保留 1 条**最高分种子（保证策略多样性）
   - 剩余名额按质量分降序填满
   - 裁剪后重新编号 seed_id

3. **DFS 链逻辑过滤**：
   - `dfs_excluded_start_dimensions` 排除不合逻辑的 DFS 起始维度
   - 默认排除 `open` 和 `boundary`（这些维度适合作为链尾而非链头）

## 真实数据运行结果

论文 `10.1101_2020.05.04.075119`（8 EU 节点，97 引用，8 eu_associations）：

```
# 默认配置（max_total_seeds=10）
[OK] 10.1101_2020.05.04.075119 → sample_plan.json
     Seeds: 10 (pre-dedup: 24)
     By strategy: full_coverage=1 core_node=1 argument_chain=6
                  cross_dimension=2 knowledge_boundary=1
                  single_dimension=1
     Granularity: coarse=6 medium=2 fine=2
```

## 目录结构

```
module02_sampling_engine/
├── __init__.py
├── __main__.py          # python -m 入口
├── cli.py               # CLI 参数解析
├── config.py            # SamplingConfig 配置类
├── dedup.py             # SeedDeduplicator 去重合并
├── engine.py            # SamplingEngine 主引擎
├── samplers.py          # BaseSampler 基类 + 6 个策略实现
├── README.md
└── tests/
    ├── __init__.py
    └── test_engine.py   # 41 tests, all passed
```

## 测试

```bash
python -m unittest sft_pipeline.module02_sampling_engine.tests.test_engine -v
```

**41 个测试**，覆盖：
- 配置与粒度判定（含 max_total_seeds、dfs_excluded_start_dimensions）
- 6 个采样器的单元测试（含边界条件、DFS 起始维度过滤）
- 去重器 Jaccard 计算与合并逻辑
- 引擎端到端集成测试（含全局裁剪、质量评分、策略多样性保持）
- 真实数据回归测试（`10.1101_2020.05.04.075119`）

## 扩展

新增采样策略只需：

1. 继承 `BaseSampler`，实现 `strategy_id` 和 `sample()` 方法
2. 在 `samplers.py` 的 `ALL_SAMPLERS` 列表中注册
3. 自动参与采样和去重，无需修改核心逻辑
