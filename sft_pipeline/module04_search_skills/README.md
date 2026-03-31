# Module 04 — 混合检索工具链 (Hybrid Search Skills)

## 概述

Module 04 是 SFT Pipeline 的**搜索执行层**，负责将 Module 03 生成的查询词转化为真实的 Web 搜索结果。

**核心原则**：
- **只执行搜索，不做判断**：忠实执行每一条查询，返回原始搜索结果，不做相关性过滤或匹配
- **结果全量保留**：每个 query 的搜索结果全部保留，由 Module 05 负责筛选和匹配
- **工具链可插拔**：Serper / Tavily 等 API 通过统一接口适配，可按配置切换
- **Mock 模式支持**：提供不依赖外部 API 的 Mock 模式，用于测试和开发

## 数据流

```
query_tasks.json  →  [Module 04: 执行搜索]  →  search_results.json
                                                        ↓
                                              [Module 05: 质量判定]
```

详细流程：

```
query_tasks.json
    └─ SearchEngine
           └─ 遍历 query_trees → subtasks → queries
                  └─ SearchDispatcher
                         ├─ provider=serper  → SerperAdapter  → Google Serper API
                         ├─ provider=tavily  → TavilyAdapter  → Tavily Search API
                         └─ provider=mock    → MockAdapter    → 确定性假数据（测试用）
                                                    ↓
                                           标准化 Hit 列表
                                                    ↓
                                        search_results.json
```

## 使用方式

### CLI

```bash
# 单篇处理（Mock 模式，无需真实 API）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider mock

# 单篇处理（Serper，需设置 SERPER_API_KEY）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider serper \
    --top-k 10

# 单篇处理（Tavily，需设置 TAVILY_API_KEY）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider tavily \
    --top-k 10

# 批量处理（遍历 sft/ 下所有子目录）
python -m sft_pipeline.module04_search_skills \
    --batch sft_pipeline/sft \
    --provider mock

# 自定义输出路径（仅单篇模式）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --output /tmp/my_results.json \
    --provider mock

# 详细日志
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider mock -v
```

#### CLI 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input DIR` | — | 单篇输入目录（含 `query_tasks.json`），与 `--batch` 互斥 |
| `--batch ROOT_DIR` | — | 批量处理根目录，与 `--input` 互斥 |
| `--output PATH` | 同 input 目录 | 输出文件路径（仅单篇模式有效） |
| `--provider` | `serper` | 搜索提供商：`serper` / `tavily` / `mock` |
| `--top-k N` | `10` | 每次搜索返回结果数 |
| `--interval-ms MS` | `200` | 请求间隔毫秒数（避免限流） |
| `--timeout SEC` | `10` | 单次请求超时秒数 |
| `-v / --verbose` | `False` | 输出 DEBUG 级别日志 |

### Python API

```python
from sft_pipeline.module04_search_skills import SearchEngine, SearchConfig

# 使用 Mock 模式（测试 / 离线）
config = SearchConfig(provider="mock", top_k=5, request_interval_ms=0)
engine = SearchEngine(config)

# dict 级接口：接收 query_tasks 字典，返回 search_results 字典
import json
with open("sft_pipeline/sft/10.1101_2020.05.04.075119/query_tasks.json") as f:
    query_tasks = json.load(f)

results = engine.search(query_tasks)
print(results["generation_meta"]["stats"])
# {'total_queries_executed': 84, 'total_results_collected': 420, 'failed_queries': 0, ...}

# 文件级接口：读取 query_tasks.json，写出 search_results.json
from pathlib import Path
output_path = engine.search_file(Path("sft_pipeline/sft/10.1101_2020.05.04.075119"))
print(output_path)  # sft_pipeline/sft/10.1101_2020.05.04.075119/search_results.json
```

```python
# 使用 Serper（需设置环境变量 SERPER_API_KEY）
import os
os.environ["SERPER_API_KEY"] = "your_key_here"

config = SearchConfig(provider="serper", top_k=10)
engine = SearchEngine(config)
results = engine.search(query_tasks)
```

```python
# 直接使用适配器
from sft_pipeline.module04_search_skills.adapters import MockAdapter
from sft_pipeline.module04_search_skills.config import SearchConfig

adapter = MockAdapter(SearchConfig(provider="mock", top_k=3))
hits = adapter.search("HIV NK cell killing mechanism", top_k=3)
# [{'rank': 1, 'title': '...', 'url': '...', 'snippet': '...', 'source': '...'}, ...]
```

## API Key 配置

| 提供商 | 环境变量 | 说明 |
|--------|---------|------|
| Serper | `SERPER_API_KEY` | [serper.dev](https://serper.dev) 申请 |
| Tavily | `TAVILY_API_KEY` | [tavily.com](https://tavily.com) 申请 |

也可在 `SearchConfig` 中直接传入：

```python
config = SearchConfig(
    provider="serper",
    serper_api_key="sk-...",   # 优先级低于环境变量
)
```

> **注意**：`SearchConfig.to_dict()` 序列化时不包含 API Key 明文，输出文件中不会泄露密钥。

## 核心配置参数

```python
from sft_pipeline.module04_search_skills import SearchConfig

config = SearchConfig(
    provider="serper",          # "serper" | "tavily" | "mock"
    top_k=10,                   # 每次搜索返回结果数
    timeout_seconds=10,         # 单次请求超时（秒）
    max_retries=3,              # 最大重试次数
    retry_delay_ms=1000,        # 重试间隔（毫秒）
    request_interval_ms=200,    # 请求间隔（毫秒，避免限流）
    mock_failure_rate=0.0,      # Mock 模式失败率（0.0~1.0，用于测试容错）
)
```

## 输出格式

输出文件：`sft_pipeline/sft/{paper_id}/search_results.json`

```json
{
  "schema_version": "0.1.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "source_file": "query_tasks.json",
  "generated_at": "2026-03-30T10:00:00+00:00",
  "generation_meta": {
    "engine_version": "0.1.0",
    "search_config": {
      "provider": "serper",
      "top_k": 10,
      "timeout_seconds": 10
    },
    "stats": {
      "total_queries_executed": 84,
      "total_results_collected": 840,
      "failed_queries": 0,
      "avg_results_per_query": 10.0
    }
  },
  "search_results": [
    {
      "seed_id": "seed_001",
      "subtask_id": "seed_001_L1_00",
      "ref_ids": ["ref_27", "ref_28", "ref_31"],
      "query_id": "seed_001_L1_00_sem1",
      "query_type": "semantic",
      "query_text": "How does IFN-alpha enhance NK-mediated killing of HIV-1-reactivating CD4+ T-cells?",
      "provider": "serper",
      "search_status": "success",
      "error_message": null,
      "results": [
        {
          "rank": 1,
          "title": "Type I interferons sensitise HIV-1-reactivating T-cells...",
          "url": "https://www.biorxiv.org/content/...",
          "snippet": "Co-treatment with type I IFNs sensitised HIV-1-reactivating cells...",
          "source": "biorxiv.org"
        }
      ]
    }
  ]
}
```

### search_results 条目字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `seed_id` | `str` | 来源种子 ID（透传自 query_tasks） |
| `subtask_id` | `str` | 来源子任务 ID |
| `ref_ids` | `list[str]` | 该子任务关联的引用 ID（**透传，供 Module 05 匹配**） |
| `query_id` | `str` | 来源查询 ID |
| `query_type` | `str` | 查询类型：`semantic` / `keyword` / `reflection` |
| `query_text` | `str` | 实际执行的查询文本 |
| `provider` | `str` | 实际使用的搜索提供商 |
| `search_status` | `str` | `success` / `failed` / `skipped` |
| `error_message` | `str?` | 失败时的错误信息，成功时为 `null` |
| `results` | `list[Hit]` | 搜索命中列表 |

### Hit 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `rank` | `int` | 搜索排名（从 1 开始） |
| `title` | `str` | 结果标题 |
| `url` | `str` | 结果 URL |
| `snippet` | `str` | 搜索引擎返回的摘要片段 |
| `source` | `str` | 来源域名（从 URL 提取） |

## 适配器设计

### 统一接口

所有适配器继承 [`BaseSearchAdapter`](adapters.py)，实现统一的 [`search()`](adapters.py) 方法：

```python
class BaseSearchAdapter(ABC):
    def search(self, query: str, top_k: int) -> list[dict]:
        """返回标准化的 Hit 列表，每个包含 title, url, snippet, source。"""
```

### Serper 适配器

- **API**：`https://google.serper.dev/search`
- **认证**：`X-API-KEY` header
- **请求体**：`{"q": query, "num": top_k}`
- **响应解析**：提取 `organic[]` 中的 `title`、`link`（→ `url`）、`snippet`
- **环境变量**：`SERPER_API_KEY`

### Tavily 适配器

- **API**：`https://api.tavily.com/search`
- **认证**：`api_key` 字段（请求体内）
- **请求体**：`{"query": query, "max_results": top_k, "search_depth": "basic"}`
- **响应解析**：提取 `results[]` 中的 `title`、`url`、`content`（→ `snippet`）
- **环境变量**：`TAVILY_API_KEY`

### Mock 适配器

用于测试，不调用任何外部 API：

- 根据 `query_text` 的 MD5 哈希值生成**确定性**假结果（相同 query 永远返回相同结果）
- 返回固定数量（`top_k`）的假 Hit，格式与真实结果完全相同
- 支持配置 `mock_failure_rate`（0.0~1.0）模拟失败场景，用于测试容错逻辑

## 错误处理

| 场景 | 行为 |
|------|------|
| 单条查询 API 失败 | 记录 `search_status: "failed"` 和 `error_message`，**不中断整体流程** |
| 请求超时 | 按 `max_retries` 重试，耗尽后标记失败 |
| API Key 未配置 | 抛出 `ValueError`，提示设置对应环境变量 |
| 输入文件不存在 | 抛出 `FileNotFoundError` |

## 与其他模块的接口约定

| 方向 | 模块 | 接口文件 | 关键字段 |
|------|------|---------|---------|
| 输入 | Module 03 | `query_tasks.json` | `query_trees[].subtasks[].queries[].query_text` |
| 输出 | Module 05 | `search_results.json` | `search_results[].results[]`、`search_results[].ref_ids` |

> **重要**：`ref_ids` 字段从 `query_tasks.json` 透传到 `search_results.json`，Module 05 依赖此字段将搜索结果与 `enriched_bundle.json` 中的已知引用进行匹配。

## 测试

```bash
python -m unittest sft_pipeline.module04_search_skills.tests.test_engine -v
```

31 个测试，全部通过（运行时间 < 0.1s，不依赖外部 API）：

| 测试类 | 测试数 | 覆盖内容 |
|--------|--------|---------|
| `TestSearchConfig` | 5 | 默认值、非法参数校验、环境变量读取、`to_dict()` 安全性 |
| `TestMockAdapter` | 6 | 结果数量、字段完整性、确定性输出、不同 query 不同结果、失败率模拟、rank 递增 |
| `TestSerperAdapter` | 3 | `organic` 解析、缺少 API Key、HTTP 错误重试 |
| `TestTavilyAdapter` | 3 | `results` 解析（`content`→`snippet`）、缺少 API Key、超时处理 |
| `TestSearchDispatcher` | 5 | 路由到正确适配器（3 种 provider）、`dispatch()` 返回值、`provider` 属性 |
| `TestSearchEngine` | 9 | schema 结构、结果数量、字段完整性、`ref_ids` 透传、stats 统计、失败不中断、文件写出、文件不存在、空 query_trees |

## 目录结构

```
module04_search_skills/
├── __init__.py          # 模块入口（导出 SearchEngine, SearchConfig, 适配器类）
├── __main__.py          # python -m 入口
├── config.py            # SearchConfig 配置类
├── adapters.py          # BaseSearchAdapter / SerperAdapter / TavilyAdapter / MockAdapter
├── dispatcher.py        # SearchDispatcher（按 provider 路由）
├── engine.py            # SearchEngine 主引擎（search() + search_file()）
├── cli.py               # CLI 入口（--input 单篇 / --batch 批量）
├── README.md
└── tests/
    ├── __init__.py
    └── test_engine.py   # 31 个测试，全部通过
```

## 依赖

| 库 | 用途 | 备注 |
|----|------|------|
| `requests` | HTTP 请求（Serper / Tavily） | Python 标准生态 |
| `python-dotenv` | 从 `.env` 文件读取 API Key | 可选，手动设置环境变量亦可 |

无需 `scikit-learn`、`numpy` 等重型依赖，保持轻量。