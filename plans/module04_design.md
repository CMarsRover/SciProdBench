# Module 04 设计文档：混合检索工具链 (Hybrid Search Skills)

> **版本**：v0.1.0

---

## 1. 模块职责

Module 04 是 SFT Pipeline 的**搜索执行层**，负责将 Module 03 生成的查询词转化为真实的 Web 搜索结果。

**核心原则**：
- **只执行搜索，不做判断**：Module 04 忠实地执行每一条查询，返回原始搜索结果，不做相关性过滤或匹配
- **结果全量保留**：每个 query 的搜索结果全部保留，由 Module 05 负责筛选和匹配
- **工具链可插拔**：Serper / Tavily 等 API 通过统一接口适配，可按配置切换
- **Mock 模式支持**：提供不依赖外部 API 的 Mock 模式，用于测试和开发

**在 Pipeline 中的位置**：
```
query_tasks.json  →  [Module 04: 执行搜索]  →  search_results.json
                                                        ↓
                                              [Module 05: 质量判定]
```

---

## 2. 数据流

```mermaid
flowchart TD
    A[query_tasks.json] --> B[SearchEngine]
    B --> C{遍历 query_trees}
    C --> D{遍历 subtasks}
    D --> E{遍历 queries}
    E --> F[SearchDispatcher]
    F --> G{query_type?}
    G -->|semantic| H[WebSearchAdapter]
    G -->|keyword| H
    G -->|reflection| H
    H --> I{provider?}
    I -->|serper| J[SerperAdapter]
    I -->|tavily| K[TavilyAdapter]
    I -->|mock| L[MockAdapter]
    J --> M[原始搜索结果]
    K --> M
    L --> M
    M --> N[结果标准化]
    N --> O[search_results.json]
```

---

## 3. 目录结构

```
sft_pipeline/
└── module04_search_skills/
    ├── __init__.py
    ├── __main__.py            # python -m 入口
    ├── engine.py              # SearchEngine 主类，串联所有流程
    ├── adapters.py            # 搜索 API 适配器（Serper / Tavily / Mock）
    ├── dispatcher.py          # SearchDispatcher，路由查询到对应适配器
    ├── config.py              # SearchConfig 配置类
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    └── tests/
        ├── __init__.py
        └── test_engine.py     # 单元测试（使用 Mock 模式）
```

---

## 4. 输入规范

读取 Module 03 的输出：

```
sft_pipeline/sft/{paper_id}/query_tasks.json
```

Module 04 依赖的关键字段：

| 字段路径 | 类型 | 用途 |
|---------|------|------|
| `query_trees[].seed_id` | `str` | 种子标识，用于结果分组 |
| `query_trees[].subtasks[].subtask_id` | `str` | 子任务标识 |
| `query_trees[].subtasks[].ref_ids` | `list[str]` | 该子任务关联的引用 ID（透传到输出，供 Module 05 使用） |
| `query_trees[].subtasks[].queries[].query_id` | `str` | 查询标识 |
| `query_trees[].subtasks[].queries[].query_type` | `str` | 查询类型：`semantic` / `keyword` / `reflection` |
| `query_trees[].subtasks[].queries[].query_text` | `str` | 查询文本，直接传给搜索 API |

---

## 5. 输出规范：`search_results.json`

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
      "query_text": "How does IFN-alpha enhance NK-mediated killing of HIV-1-reactivating CD4+ T-cells treated with Panobinostat?",
      "provider": "serper",
      "search_status": "success",
      "error_message": null,
      "results": [
        {
          "rank": 1,
          "title": "Type I interferons sensitise HIV-1-reactivating T-cells...",
          "url": "https://www.biorxiv.org/content/...",
          "snippet": "Co-treatment with type I IFNs sensitised HIV-1-reactivating cells for killing by NK cells...",
          "source": "biorxiv.org"
        },
        {
          "rank": 2,
          "title": "NK cell-mediated antibody-dependent cellular cytotoxicity...",
          "url": "https://pubmed.ncbi.nlm.nih.gov/...",
          "snippet": "IFN-alpha treatment significantly enhanced ADCC-mediated killing...",
          "source": "pubmed.ncbi.nlm.nih.gov"
        }
      ]
    }
  ]
}
```

### 5.1 SearchResult 单条结果字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `seed_id` | `str` | 来源种子 ID（透传自 query_tasks） |
| `subtask_id` | `str` | 来源子任务 ID |
| `ref_ids` | `list[str]` | 该子任务关联的引用 ID（透传，供 Module 05 匹配） |
| `query_id` | `str` | 来源查询 ID |
| `query_type` | `str` | 查询类型 |
| `query_text` | `str` | 实际执行的查询文本 |
| `provider` | `str` | 实际使用的搜索提供商 |
| `search_status` | `str` | `success` / `failed` / `skipped` |
| `error_message` | `str?` | 失败时的错误信息 |
| `results` | `list[Hit]` | 搜索命中列表 |

### 5.2 Hit 单条命中字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `rank` | `int` | 搜索排名（从 1 开始） |
| `title` | `str` | 结果标题 |
| `url` | `str` | 结果 URL |
| `snippet` | `str` | 搜索引擎返回的摘要片段 |
| `source` | `str` | 来源域名（从 URL 提取） |

---

## 6. 核心算法

### 6.1 整体处理流程

```
对每个 query_tree 中的每个 subtask 中的每个 query：
  1. 从 query_text 构造搜索请求
  2. 通过 SearchDispatcher 路由到对应 Adapter
  3. Adapter 调用外部 API，获取原始响应
  4. 标准化为统一的 Hit 格式
  5. 附加元信息（seed_id, subtask_id, ref_ids, query_id 等）
  6. 追加到 search_results 列表
```

### 6.2 并发控制

为避免 API 限流，采用**顺序执行 + 请求间隔**策略：
- 默认每次请求后等待 `request_interval_ms`（默认 200ms）
- 支持配置 `max_retries`（默认 3 次）和 `retry_delay_ms`（默认 1000ms）
- 失败的查询记录 `search_status: "failed"` 和 `error_message`，不中断整体流程

### 6.3 查询类型处理

所有查询类型（`semantic` / `keyword` / `reflection`）均直接使用 `query_text` 调用 Web 搜索，不做额外处理。查询类型字段透传到输出，供 Module 05 参考。

---

## 7. 适配器设计

### 7.1 统一接口

```python
class BaseSearchAdapter(ABC):
    """所有搜索适配器的基类。"""

    @abstractmethod
    def search(self, query: str, top_k: int) -> list[dict]:
        """
        执行搜索，返回标准化的 Hit 列表。

        Args:
            query: 查询文本
            top_k: 返回结果数量

        Returns:
            list of Hit dicts，每个包含 title, url, snippet, source
        """
```

### 7.2 Serper 适配器

- **API**：`https://google.serper.dev/search`
- **认证**：`X-API-KEY` header
- **请求体**：`{"q": query, "num": top_k}`
- **响应解析**：提取 `organic` 列表中的 `title`、`link`（→ url）、`snippet`
- **环境变量**：`SERPER_API_KEY`

### 7.3 Tavily 适配器

- **API**：`https://api.tavily.com/search`
- **认证**：`api_key` 字段
- **请求体**：`{"query": query, "max_results": top_k, "search_depth": "basic"}`
- **响应解析**：提取 `results` 列表中的 `title`、`url`、`content`（→ snippet）
- **环境变量**：`TAVILY_API_KEY`

### 7.4 Mock 适配器

用于测试，不调用任何外部 API：
- 根据 `query_text` 的哈希值生成确定性的假结果
- 返回固定数量（`top_k`）的假 Hit，格式与真实结果相同
- 支持配置 `mock_failure_rate`（模拟失败场景）

---

## 8. SearchConfig 配置类

```python
@dataclass
class SearchConfig:
    # 搜索提供商
    provider: str = "serper"          # "serper" | "tavily" | "mock"

    # 搜索参数
    top_k: int = 10                   # 每次搜索返回结果数

    # 请求控制
    timeout_seconds: int = 10         # 单次请求超时
    max_retries: int = 3              # 最大重试次数
    retry_delay_ms: int = 1000        # 重试间隔（毫秒）
    request_interval_ms: int = 200    # 请求间隔（毫秒，避免限流）

    # Mock 模式
    mock_failure_rate: float = 0.0    # Mock 模式下的失败率（0.0-1.0）

    # API Key（优先从环境变量读取）
    serper_api_key: str | None = None
    tavily_api_key: str | None = None
```

---

## 9. SearchEngine 主引擎

```python
class SearchEngine:
    def search(self, query_tasks: dict) -> dict:
        """接收 query_tasks，返回 search_results。"""

    def search_file(self, input_dir: Path, output_path: Path | None = None) -> Path:
        """文件级接口：读取 query_tasks.json，写出 search_results.json。"""
```

处理逻辑：
1. 遍历 `query_tasks["query_trees"]`
2. 对每个 `query_tree` 遍历 `subtasks`
3. 对每个 `subtask` 遍历 `queries`
4. 调用 `SearchDispatcher.dispatch(query_text, query_type)` 执行搜索
5. 将结果附加元信息后追加到 `search_results` 列表
6. 统计 `total_queries_executed`、`failed_queries` 等

---

## 10. CLI 设计

```bash
# 单篇处理（读取 query_tasks.json，输出 search_results.json）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider serper \
    --top-k 10

# 批量处理
python -m sft_pipeline.module04_search_skills \
    --batch sft_pipeline/sft \
    --provider serper

# Mock 模式（不调用真实 API，用于测试）
python -m sft_pipeline.module04_search_skills \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --provider mock
```

CLI 参数：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input` | - | 单篇输入目录（含 query_tasks.json） |
| `--batch` | - | 批量处理根目录 |
| `--output` | 同 input 目录 | 输出文件路径 |
| `--provider` | `serper` | 搜索提供商 |
| `--top-k` | `10` | 每次搜索返回结果数 |
| `--interval-ms` | `200` | 请求间隔毫秒数 |

---

## 11. 单元测试方案

所有测试使用 **Mock 模式**，不依赖外部 API。

| 测试类 | 测试内容 |
|--------|---------|
| `TestMockAdapter` | Mock 适配器返回正确格式；确定性输出（相同 query 相同结果）；失败率模拟 |
| `TestSerperAdapter` | 使用 `unittest.mock` 模拟 HTTP 响应；正确解析 organic 结果；处理 API 错误 |
| `TestTavilyAdapter` | 使用 `unittest.mock` 模拟 HTTP 响应；正确解析 results；处理超时 |
| `TestSearchDispatcher` | 正确路由到对应 Adapter；provider 配置生效 |
| `TestSearchEngine` | 端到端：输入 query_tasks → 输出 search_results；字段完整性校验；失败查询不中断流程；stats 统计正确 |
| `TestSearchConfig` | 环境变量读取 API Key；默认值正确 |

目标：**≥ 20 个测试，全部通过**

---

## 12. 依赖

| 库 | 用途 | 备注 |
|----|------|------|
| `requests` | HTTP 请求 | 标准库替代方案 |
| `python-dotenv` | 从 `.env` 文件读取 API Key | 可选 |

无需 `scikit-learn`、`numpy` 等重型依赖，保持轻量。

---

## 13. 与其他模块的接口约定

| 方向 | 模块 | 接口文件 | 关键字段 |
|------|------|---------|---------|
| 输入 | Module 03 | `query_tasks.json` | `query_trees[].subtasks[].queries[].query_text` |
| 输出 | Module 05 | `search_results.json` | `search_results[].results[]`、`search_results[].ref_ids` |

**重要**：`ref_ids` 字段从 `query_tasks.json` 透传到 `search_results.json`，Module 05 依赖此字段将搜索结果与 `enriched_bundle.json` 中的已知引用进行匹配。
