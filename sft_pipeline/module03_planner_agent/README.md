# Module 03 — 规划与查询生成智能体 (Planner & Query Agent)

## 概述

Module 03 是 SFT Pipeline 的**搜索规划层**，负责将 Module 02 输出的每个种子（seed）转化为一棵**树状查询任务**。它模拟一个 deep research agent 拿到用户问题后的搜索规划过程：先理解问题，再拆解子任务，为每个子任务生成搜索查询词，并通过分簇的不确定性自动决定是否需要多层搜索。

**核心原则**：
- **倒推逻辑**：我们已拥有引用（答案），反向构建"agent 会怎样搜索到这些引用"的过程
- **改正的不然分簇太多了：EU 驱动分簇**：子任务数量由 EU 节点数决定（而非引用数量），每个 EU 节点对应 1~2 个子任务
- **分簇驱动层级**：L1/L2 层级由分簇确定性分数自然产生，不是人为规定
- **每个种子仅 2 次 LLM 调用**（主查询 1 次 + 语义/反思合并 1 次）
- **每个子任务仅 1 条语义查询**，避免冗余

## 数据流

```
sample_plan.json + enriched_bundle.json → PlannerEngine → query_tasks.json
                                              │
                                              ├─ MainQueryGenerator (LLM)
                                              ├─ ReferenceClustering (TF-IDF + AgglomerativeClustering)
                                              │       │
                                              │       ├─ 高确定性引用 → L1 子任务
                                              │       └─ 低确定性引用 → L2 子任务
                                              ├─ KeywordQueryBuilder (TF-IDF top-k，算法)
                                              ├─ SemanticQueryGenerator (LLM)
                                              └─ ReflectionQueryGenerator (LLM)
```

## 使用方式

### CLI

```bash
# 单篇处理（需要配置 LLM 环境变量）
python -m sft_pipeline.module03_planner_agent --paper_id 10.1101_2020.05.04.075119

# 批量处理
python -m sft_pipeline.module03_planner_agent --batch

# 使用 Mock LLM（测试模式，无需真实 API）
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --mock_llm

# 自定义参数
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --max_depth 2 \
    --distance_threshold 0.6 \
    --certainty_threshold 0.15 \
    --llm_model gpt-4o-mini

# 指定 sft 目录
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --sft_dir path/to/sft

# 详细日志
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --mock_llm -v
```

### Python API

```python
from sft_pipeline.module03_planner_agent import PlannerEngine, PlannerConfig, LLMConfig

# 使用默认配置
engine = PlannerEngine()

# 自定义配置
config = PlannerConfig(
    max_depth=2,
    eu_driven_clustering=True,   # EU 驱动分簇（推荐）
    max_subtasks_per_eu=2,       # 每个 EU 节点最多 2 个子任务
    max_l1_subtasks=12,          # L1 子任务硬上限
    certainty_threshold=0.15,
    max_keyword_queries=0,       # 不生成关键词查询
    max_semantic_queries=1,      # 每个子任务 1 条语义查询
    llm_config=LLMConfig(model="gpt-4o", temperature=0.3),
)
engine = PlannerEngine(config=config)

# dict 级接口
result = engine.plan(sample_plan_dict, enriched_bundle_dict)

# 文件级接口
from pathlib import Path
output_path = engine.plan_file(Path("sft_pipeline/sft/10.1101_2020.05.04.075119"))
```

### 使用 Mock LLM（测试 / 离线模式）

```python
from sft_pipeline.module03_planner_agent.llm_interface import MockLLM

engine = PlannerEngine(llm=MockLLM())
result = engine.plan(sample_plan_dict, enriched_bundle_dict)
```

## LLM 配置

使用 OpenAI 兼容 API，需设置以下环境变量：

| 环境变量 | 说明 |
|---------|------|
| `LLM_BASE_URL` | API 端点（如 `https://api.openai.com/v1`） |
| `LLM_API_KEY` | API 密钥 |

也可通过 `LLMConfig` 类配置：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `provider` | `"openai_compatible"` | LLM 提供商 |
| `base_url` | `""` | API 端点（优先级低于环境变量） |
| `model` | `"gpt-4o-mini"` | 模型名称 |
| `temperature` | `0.3` | 生成温度 |
| `max_tokens` | `4000` | 最大输出 token |
| `retry_count` | `3` | 失败重试次数 |
| `api_key_env` | `"LLM_API_KEY"` | API 密钥环境变量名 |

## 核心算法

### 引用分簇

使用 TF-IDF + 层次聚类（AgglomerativeClustering）对种子中的引用进行分簇：

1. **特征提取**：合并 `title` + `abstract` 为 TF-IDF 特征文本（信息量远大于 citation_context）
2. **EU 驱动目标簇数**（默认启用）：目标簇数 = `min(len(eu_nodes) × max_subtasks_per_eu, max_l1_subtasks, n_refs)`，避免学术文献 TF-IDF 稀疏导致每篇引用独占一个簇
3. **EU 对齐**：统计簇内引用的 `aligned_eu_ids_in_seed` 分布，对齐主 EU 节点
4. **确定性评估**：`certainty_score = intra_sim - inter_sim`

| 确定性分数 | 层级 | 含义 |
|-----------|------|------|
| `>= certainty_threshold` | L1 | 高确定性，簇核心关键词即可搜到 |
| `< certainty_threshold` | L2 | 低确定性，需要新角度搜索词 |

> **背景**：学术文献 title+abstract 的 TF-IDF 向量余弦相似度普遍偏低（< 0.4），若使用 `distance_threshold` 模式，几乎每篇引用独占一个簇，导致子任务数量 ≈ 引用数量（约 29 个/种子）。改为 EU 驱动后，子任务数量降至 4~13 个/种子，更符合"主题聚合"的设计意图。

### 查询生成

| 查询类型 | 生成方式 | 说明 |
|---------|---------|------|
| 主查询 (main_query) | LLM | 从种子 EU 节点提炼用户级研究问题 |
| 语义查询 (semantic) | LLM | 结合 EU 上下文的自然语言搜索词，每个子任务 **1 条** |
| 反思查询 (reflection) | LLM | 低确定性引用的新角度搜索词（仅 L2 子任务） |

### query_style 映射

根据种子的 `strategy_tags` 自动映射查询风格：

| strategy_tag | query_style | 说明 |
|-------------|-------------|------|
| `full_coverage` | `comprehensive_review` | 综述级问题 |
| `core_node` | `focused_deep_dive` | 聚焦核心论点 |
| `argument_chain` | `multi_hop_reasoning` | 多跳推理 |
| `cross_dimension` | `cross_domain_synthesis` | 跨维度综合 |
| `single_dimension` | `dimension_focused` | 单维度深入 |
| `knowledge_boundary` | `exploratory_boundary` | 探索性问题 |

## 关键配置参数

### 分簇参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `eu_driven_clustering` | `True` | 启用 EU 驱动分簇（推荐），用 EU 节点数决定目标簇数 |
| `max_subtasks_per_eu` | `2` | 每个 EU 节点最多对应的子任务数 |
| `max_l1_subtasks` | `12` | 每棵树 L1 子任务硬上限 |
| `distance_threshold` | `0.35` | 层次聚类距离阈值（`eu_driven_clustering=False` 时生效） |
| `certainty_threshold` | `0.15` | L1/L2 分层的确定性阈值 |
| `tfidf_max_features` | `500` | TF-IDF 最大特征数 |
| `tfidf_ngram_range` | `(1, 2)` | TF-IDF n-gram 范围 |

### 查询生成参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `max_depth` | `2` | 最大查询树深度（1=仅 L1，2=含 L2 反思） |
| `keyword_top_k` | `8` | 提供给 LLM prompt 的上下文关键词数 |
| `max_keyword_queries` | `0` | 每个子任务最大关键词查询数（0=不生成） |
| `max_semantic_queries` | `1` | 每个子任务最大语义查询数 |

## 输出格式

`query_tasks.json` 顶层结构：

```json
{
  "schema_version": "0.4.0",
  "paper_id": "...",
  "source_file": "sample_plan.json",
  "generated_at": "2026-03-26T...",
  "generation_meta": {
    "engine_version": "0.1.0",
    "llm_config": { "provider": "...", "model": "...", "temperature": 0.3 },
    "config": {
      "max_depth": 2,
      "distance_threshold": 0.6,
      "certainty_threshold": 0.15,
      "tfidf_max_features": 500,
      "keyword_top_k": 5
    },
    "stats": {
      "total_query_trees": 10,
      "total_subtasks": 25,
      "total_queries": 80,
      "l1_subtasks": 20,
      "l2_subtasks": 5,
      "llm_calls": 20,
      "avg_queries_per_seed": 8.0
    }
  },
  "query_trees": [ ... ]
}
```

每棵查询树（对应一个种子）：

```json
{
  "seed_id": "seed_001",
  "main_query": "一个自然语言研究问题",
  "query_style": "multi_hop_reasoning",
  "subtasks": [
    {
      "subtask_id": "seed_001_L1_00",
      "level": 1,
      "parent_id": null,
      "eu_alignment": ["claim_1", "mechanism_1"],
      "cluster_id": 0,
      "description": "子任务描述",
      "ref_ids": ["ref_01", "ref_02"],
      "queries": [
        {
          "query_id": "seed_001_L1_00_kw1",
          "query_type": "keyword",
          "query_text": "CRISPR genome editing efficiency",
          "generator": "algorithm"
        },
        {
          "query_id": "seed_001_L1_00_sem1",
          "query_type": "semantic",
          "query_text": "How does CRISPR-Cas9 improve ...",
          "generator": "llm"
        }
      ],
      "cluster_certainty": {
        "mean": 0.35,
        "min": 0.12,
        "outlier_ref_ids": ["ref_02"]
      }
    },
    {
      "subtask_id": "seed_001_L2_00",
      "level": 2,
      "parent_id": "seed_001_L1_00",
      "description": "Supplementary search for outlier references ...",
      "ref_ids": ["ref_02"],
      "queries": [ ... ]
    }
  ],
  "tree_stats": {
    "total_subtasks": 3,
    "l1_count": 2,
    "l2_count": 1,
    "total_queries": 10,
    "keyword_queries": 6,
    "semantic_queries": 4,
    "total_refs_covered": 5,
    "refs_in_l1": 5,
    "refs_in_l2": 1,
    "llm_calls": 2
  }
}
```

## 预留接口

| 接口 | 类名 | 说明 |
|------|------|------|
| Embedding 重排序 | `EmbeddingReranker` | BGE 等模型对查询结果重排序 |
| 图排序 | `GraphRanker` | PageRank 等图算法排序 |

当前使用 `NoopReranker` 和 `NoopRanker` 作为占位实现。

## 测试

```bash
python -m unittest sft_pipeline.module03_planner_agent.tests.test_engine -v
```

覆盖 27 个测试用例：JSON 提取、分簇算法、MockLLM、端到端集成（输出结构、字段完整性、L1/L2 逻辑、多种子、query_style 映射、max_depth 限制）。

## 目录结构

```
module03_planner_agent/
├── __init__.py          # 模块入口（导出 PlannerEngine, PlannerConfig, LLMConfig）
├── __main__.py          # python -m 入口
├── config.py            # PlannerConfig + LLMConfig 配置类
├── llm_interface.py     # 统一 LLM 抽象层（OpenAICompatibleLLM + MockLLM + 预留接口）
├── prompts.py           # LLM Prompt 模板（主查询 + 语义/反思查询）
├── clustering.py        # 引用分簇（TF-IDF + AgglomerativeClustering + 确定性分数）
├── query_builder.py     # 关键词查询构建器（TF-IDF top-k 提取）
├── engine.py            # PlannerEngine 主引擎
├── cli.py               # CLI 入口（--paper_id / --batch / --mock_llm）
├── README.md
└── tests/
    ├── __init__.py
    └── test_engine.py   # 27 个测试，全部通过
```
