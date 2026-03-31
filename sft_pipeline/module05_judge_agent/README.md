# Module 05 — 动态判定与守门智能体 (The Judge Agent)

> **版本**：v0.2.0 | **Pipeline 位置**：Module 04 → **Module 05** → Module 06

---

## 目录

- [模块职责](#模块职责)
- [Pipeline 位置](#pipeline-位置)
- [目录结构](#目录结构)
- [快速开始](#快速开始)
- [CLI 用法](#cli-用法)
- [Python API](#python-api)
- [核心算法](#核心算法)
- [配置参考](#配置参考)
- [输出格式](#输出格式)
- [缓存机制](#缓存机制)
- [环境变量](#环境变量)
- [运行测试](#运行测试)
- [依赖说明](#依赖说明)
- [与其他模块的接口约定](#与其他模块的接口约定)

---

## 模块职责

Module 05 是 SFT Pipeline 的**结果判定与内容融合层**，负责将 Module 04 的搜索结果与 Module 01 的 `enriched_bundle.json` 进行对比融合，输出带有完整 abstract 的树状判定结果。

**三条核心规则**：

| 规则 | 引用类型 | 策略 |
|------|----------|------|
| 核心死磕 | `Core_Must_Find` | 无论是否命中，**必须保留**，用 `enriched_bundle` 中已有的 abstract 填写 |
| 边缘平替 | `Optional_Enhance` | 只保留搜索到的，**未命中直接丢弃** |
| 额外扩展 | `extra_hits` | 每个 subtask 额外收集 top-N 条搜索结果，通过 PubMed / OpenAlex / CrossRef API 自主召回 abstract |

---

## Pipeline 位置

```
search_results.json  ──┐
query_tasks.json     ──┼──▶  [Module 05: 判定融合]  ──▶  judged_results.json
enriched_bundle.json ──┘                                  (含 level/parent_id/
                                                           eu_alignment/description/
                                                           cluster_certainty)
                                                                ↓
                                                       [Module 06: 溯源合成]
```

**输入文件**：
- [`search_results.json`](../../sft_pipeline/sft/) — Module 04 输出的搜索结果（平铺列表）
- [`enriched_bundle.json`](../../sft_pipeline/sft/) — Module 01 输出的引用信息（含 label / abstract / doi）
- [`query_tasks.json`](../../sft_pipeline/sft/) — Module 03 输出的查询任务树（**可选**，提供时透传 L1/L2 层级元数据）

**输出文件**：
- `judged_results.json` — 带有完整 abstract 的树状判定结果（含 L1/L2 层级信息）

---

## 目录结构

```
sft_pipeline/module05_judge_agent/
├── __init__.py          # 导出 JudgeEngine, JudgeConfig
├── __main__.py          # python -m 入口
├── engine.py            # JudgeEngine 主类，串联所有流程
├── matcher.py           # RefMatcher：DOI 精确匹配 + 标题相似度匹配
├── fetcher.py           # AbstractFetcher：PubMed / OpenAlex / CrossRef API 召回
├── config.py            # JudgeConfig 配置类
├── cli.py               # CLI 入口（单篇 / 批量）
├── README.md            # 本文档
└── tests/
    ├── __init__.py
    └── test_engine.py   # 单元测试（使用 Mock 模式，≥ 20 个测试）
```

---

## 快速开始

### 安装依赖

```bash
pip install requests
```

> 其余依赖（`re`、`xml.etree.ElementTree`、`hashlib`）均为 Python 标准库，无需额外安装。

### 单篇处理（Mock 模式，不调用真实 API）

```bash
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --mock
```

### 单篇处理（真实 API）

```bash
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --extra-hits 3
```

### 批量处理

```bash
python -m sft_pipeline.module05_judge_agent \
    --batch sft_pipeline/sft \
    --extra-hits 3
```

---

## CLI 用法

```
usage: module05_judge_agent [-h] (--input DIR | --batch ROOT_DIR)
                             [--output PATH] [--extra-hits N]
                             [--title-sim THRESHOLD]
                             [--fetch-methods {pubmed,openalex,crossref} [...]]
                             [--cache-dir DIR] [--no-cache] [--mock] [-v]
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input DIR` | — | 单篇输入目录（包含 `search_results.json` 和 `enriched_bundle.json`） |
| `--batch ROOT_DIR` | — | 批量处理根目录（遍历所有子目录中的 `search_results.json`） |
| `--output PATH` | 同 input 目录 | 输出文件路径（仅单篇模式有效） |
| `--extra-hits N` | `3` | 每个 subtask 额外收集的搜索结果数量 |
| `--title-sim THRESHOLD` | `0.75` | 标题相似度命中阈值（0.0–1.0） |
| `--fetch-methods` | `pubmed openalex crossref` | abstract 召回方法（按优先级） |
| `--cache-dir DIR` | `.abstract_cache` | abstract 磁盘缓存目录 |
| `--no-cache` | `False` | 禁用磁盘缓存 |
| `--mock` | `False` | Mock 模式（不调用真实 API，用于测试） |
| `-v` / `--verbose` | `False` | 详细日志 |

**示例：仅使用 PubMed 和 OpenAlex 召回**

```bash
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --fetch-methods pubmed openalex
```

---

## Python API

### 基本用法

```python
from sft_pipeline.module05_judge_agent import JudgeEngine, JudgeConfig

# 使用默认配置
engine = JudgeEngine()
result = engine.judge_file(Path("sft_pipeline/sft/10.1101_2020.05.04.075119"))

# 自定义配置
config = JudgeConfig(
    extra_hits_per_subtask=5,
    title_sim_threshold=0.8,
    abstract_fetch_methods=["pubmed", "openalex"],
    mock=False,
)
engine = JudgeEngine(config)
```

### [`JudgeEngine.judge()`](engine.py)

接收两个字典，返回 `judged_results` 字典：

```python
result: dict = engine.judge(
    search_results=search_results_dict,   # Module 04 输出
    enriched_bundle=enriched_bundle_dict, # Module 01 输出
)
```

### [`JudgeEngine.judge_file()`](engine.py)

文件级接口，自动读写 JSON 文件：

```python
output_path: Path = engine.judge_file(
    input_dir=Path("sft_pipeline/sft/paper_id"),
    output_path=None,  # 默认写到 input_dir/judged_results.json
)
```

---

## 核心算法

### 整体处理流程

```
输入：search_results.json（平铺列表）+ enriched_bundle.json

Step 1：重建树状索引
  - 将 search_results 平铺列表按 seed_id → subtask_id → query_id 分组
  - 从 enriched_bundle 构建 ref_id → ref_info 字典（含 label / doi / title / abstract）

Step 1.5（可选）：从 query_tasks.json 构建 subtask 元数据索引
  - 提取每个 subtask 的 level / parent_id / eu_alignment / description / cluster_certainty
  - 提取每个 seed 的 main_query / query_style
  - query_tasks.json 不存在时静默跳过（降级模式）

Step 2：对每个 subtask 执行判定
  - 收集该 subtask 下所有 query 的全部 results（去重，按 rank 排序）
  - 对 subtask.ref_ids 中的每个 ref_id：
      ① 调用 RefMatcher 判断是否命中（DOI 精确匹配 + 标题相似度）
      ② 根据 ref.label 执行不同策略（见下文）
  - 收集 extra_hits（未被匹配到任何 ref_id 的 hit，top-N 条）

Step 3：组装输出
  - 将判定结果按树状结构组装为 judged_results.json
  - 透传 seed 级元数据（main_query / query_style）
  - 透传 subtask 级元数据（level / parent_id / eu_alignment / description / cluster_certainty）
```

### [`RefMatcher`](matcher.py) — 引用命中判断

匹配策略按优先级依次执行：

#### 策略 A — DOI 精确匹配（最高优先级）

从 hit 的 `url` 中提取 DOI（正则 `10\.\d{4,9}/[-._;()/:A-Z0-9]+`），与 `ref.doi` 精确比对（normalize 后）。

```python
# 示例
RefMatcher.extract_doi_from_url("https://doi.org/10.1038/387183a0")
# → "10.1038/387183a0"

RefMatcher.normalize_doi("DOI: 10.1038/387183a0.")
# → "10.1038/387183a0"
```

#### 策略 B — Token Jaccard 标题相似度（次优先级）

```python
# |A ∩ B| / |A ∪ B|，阈值默认 0.75
RefMatcher.title_sim("HIV cure strategies", "HIV cure strategies")
# → 1.0
```

#### 匹配结果

| 情况 | `match_status` | `matched_hit` |
|------|----------------|---------------|
| DOI 精确命中 | `"found"` | 命中的 hit dict |
| 标题相似度 ≥ 阈值 | `"found"` | 命中的 hit dict |
| 均未命中 | `"missing"` | `null` |

命中时取**最高排名**（rank 最小）的 hit。

### [`AbstractFetcher`](fetcher.py) — Abstract 召回

对 `extra_hits` 中的新文章，按以下优先级链式尝试召回 abstract，**有一即可**：

```
PubMed E-utilities  →  OpenAlex API  →  CrossRef API  →  failed（保留 snippet）
```

| API | 查询方式 | DOI 置信度 | 标题置信度 |
|-----|----------|-----------|-----------|
| PubMed | DOI → PMID → efetch XML | 0.97 | 0.90 |
| OpenAlex | DOI 直查 / 标题搜索 | 0.98 | 标题相似度分数 |
| CrossRef | 标题 bibliographic 查询 | — | 标题相似度 × 0.7 |

---

## 配置参考

[`JudgeConfig`](config.py) 支持通过构造函数参数或环境变量配置：

```python
from sft_pipeline.module05_judge_agent import JudgeConfig

config = JudgeConfig(
    # 判定策略
    title_sim_threshold=0.75,       # 标题相似度阈值（0.0–1.0）
    extra_hits_per_subtask=3,       # 每个 subtask 额外收集的搜索结果数量

    # abstract 召回方法（按优先级）
    abstract_fetch_methods=["pubmed", "openalex", "crossref"],

    # API 配置（也可通过环境变量设置，见下文）
    pubmed_api_key=None,            # PubMed API Key（可选，提升速率限制）
    openalex_mailto="",             # OpenAlex polite pool 邮箱
    crossref_mailto="",             # CrossRef polite pool 邮箱

    # 缓存配置
    cache_dir=".abstract_cache",    # 磁盘缓存目录
    use_cache=True,                 # 是否启用磁盘缓存

    # 请求控制
    fetch_timeout_seconds=15,       # 单次请求超时（秒）
    fetch_max_retries=2,            # 最大重试次数
    request_interval_ms=500,        # 请求间隔（毫秒）

    # 测试模式
    mock=False,                     # True = 不调用真实 API
)
```

从字典构造：

```python
config = JudgeConfig.from_dict({
    "extra_hits_per_subtask": 5,
    "title_sim_threshold": 0.8,
    "mock": True,
})
```

---

## 输出格式

输出文件路径：`sft_pipeline/sft/{paper_id}/judged_results.json`

### 顶层结构

```json
{
  "schema_version": "0.2.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "source_files": {
    "search_results": "search_results.json",
    "enriched_bundle": "enriched_bundle.json"
  },
  "generated_at": "2026-03-30T10:00:00+00:00",
  "generation_meta": {
    "engine_version": "0.1.0",
    "config": { ... },
    "stats": {
      "total_seeds": 10,
      "total_subtasks": 45,
      "core_must_find_total": 220,
      "core_must_find_found": 180,
      "core_must_find_missing": 40,
      "optional_enhance_found": 95,
      "optional_enhance_dropped": 130,
      "extra_hits_collected": 135,
      "extra_hits_abstract_fetched": 98,
      "abstract_fetch_stats": {
        "pubmed": 52,
        "openalex": 31,
        "crossref": 15,
        "failed": 37
      }
    }
  },
  "judged_results": [ ... ]
}
```

### seed 级字段（新增，来自 `query_tasks.json`）

| 字段 | 类型 | 说明 |
|------|------|------|
| `main_query` | `str` | seed 的主研究问题（透传自 query_tasks） |
| `query_style` | `str` | 查询风格（透传自 query_tasks） |

### subtask 级字段（新增，来自 `query_tasks.json`）

| 字段 | 类型 | 说明 |
|------|------|------|
| `level` | `int` | 层级：`1`=L1，`2`=L2；无 query_tasks 时默认 `1` |
| `parent_id` | `str?` | 父 subtask ID（L2 subtask 的父 L1 subtask）；L1 为 `null` |
| `eu_alignment` | `list[str]` | 关联的 EU 节点 ID 列表（透传自 query_tasks） |
| `description` | `str` | subtask 描述（透传自 query_tasks） |
| `cluster_certainty` | `dict` | 分簇确定性信息（`mean` / `min` / `outlier_ref_ids`） |

### `ref_judgments` 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `ref_id` | `str` | 引用 ID（来自 enriched_bundle） |
| `label` | `str` | `Core_Must_Find` / `Optional_Enhance` |
| `citation_type` | `str` | 引用类型（透传自 enriched_bundle） |
| `composite_weight` | `float` | 综合权重（透传自 enriched_bundle） |
| `aligned_eu_ids` | `list[str]` | 关联的 EU 节点 ID（透传自 enriched_bundle） |
| `match_status` | `str` | `"found"` / `"missing"` |
| `matched_query_id` | `str?` | 命中时所在的 query ID |
| `matched_hit_rank` | `int?` | 命中时的搜索排名 |
| `matched_hit_title` | `str?` | 命中时的搜索结果标题 |
| `matched_hit_url` | `str?` | 命中时的搜索结果 URL |
| `title` | `str` | 引用标题（来自 enriched_bundle） |
| `doi` | `str?` | DOI（来自 enriched_bundle） |
| `abstract` | `str?` | abstract（来自 enriched_bundle，已有则直接使用） |
| `citation_context` | `str` | 引用上下文（透传自 enriched_bundle） |

### `extra_hits` 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `source_query_id` | `str` | 来源 query ID |
| `hit_rank` | `int` | 原始搜索排名 |
| `title` | `str` | 搜索结果标题 |
| `url` | `str` | 搜索结果 URL |
| `snippet` | `str` | 搜索引擎摘要片段 |
| `abstract` | `str?` | 召回的 abstract（可能为 `null`） |
| `abstract_source` | `str` | `"pubmed"` / `"openalex"` / `"crossref"` / `"failed"` |
| `abstract_fetch_confidence` | `float` | 召回置信度 0.0–1.0 |

---

## 缓存机制

[`AbstractFetcher`](fetcher.py) 实现了两级缓存，避免重复调用外部 API：

- **内存缓存**：进程内 dict，同一进程内命中直接返回
- **磁盘缓存**：JSON 文件，缓存目录默认为 `.abstract_cache/`
  - 缓存键：`sha256(doi or title.lower())[:24]`
  - 支持 **negative cache**（已知无结果的文章不再重复查询）

```
.abstract_cache/
├── a3f2c1d4e5b6789012345678.json   # {"abstract": "...", "source": "pubmed"}
├── b7e8f9a0c1d2345678901234.json   # {"abstract": null, "source": "failed"}
└── ...
```

禁用缓存：

```bash
python -m sft_pipeline.module05_judge_agent --input ... --no-cache
```

---

## 环境变量

| 变量名 | 说明 |
|--------|------|
| `PUBMED_API_KEY` | PubMed E-utilities API Key（可选，提升速率限制至 10 req/s） |
| `OPENALEX_MAILTO` | OpenAlex polite pool 邮箱（可选，提升速率限制） |
| `CROSSREF_MAILTO` | CrossRef polite pool 邮箱（可选，提升速率限制） |

环境变量优先级高于构造函数参数。

```bash
export PUBMED_API_KEY="your_api_key_here"
export OPENALEX_MAILTO="your@email.com"
python -m sft_pipeline.module05_judge_agent --input sft_pipeline/sft/paper_id
```

---

## 运行测试

所有测试使用 **Mock 模式**，不依赖外部 API，可离线运行：

```bash
# 运行 Module 05 全部测试（使用 unittest）
python -m unittest sft_pipeline.module05_judge_agent.tests.test_engine -v
```

测试覆盖范围（[`tests/test_engine.py`](tests/test_engine.py)，58 个测试）：

| 测试类 | 测试内容 |
|--------|---------|
| `TestRefMatcher` | DOI 精确匹配命中/未命中；标题相似度阈值边界；从 URL 提取 DOI；`normalize_doi` 各种格式 |
| `TestAbstractFetcherMock` | Mock 模式确定性输出；缓存命中不重复调用；negative cache |
| `TestJudgeEngine_CoreMustFind` | 命中 → `found` + abstract 填写；未命中 → `missing` + abstract 仍填写 |
| `TestJudgeEngine_OptionalEnhance` | 命中 → `found` + abstract 填写；未命中 → 不出现在输出中 |
| `TestJudgeEngine_ExtraHits` | 数量符合配置；不包含已匹配的 ref；abstract 召回结果正确 |
| `TestJudgeEngine_TreeStructure` | 输出保持树状结构；字段完整性校验；stats 统计正确 |
| `TestJudgeEngine_FileInterface` | 文件级接口读写正确 |
| `TestJudgeConfig` | 默认值正确；参数覆盖生效 |
| `TestJudgeEngine_L1L2Hierarchy` | L1/L2 层级透传；`level`/`parent_id` 正确；`main_query`/`query_style` 透传；`eu_alignment`/`cluster_certainty`/`description` 透传；降级模式（无 query_tasks）；`judge_file()` 自动读取 query_tasks |

---

## 依赖说明

| 库 | 用途 | 来源 |
|----|------|------|
| `requests` | HTTP 请求（PubMed / OpenAlex / CrossRef API） | PyPI（需安装） |
| `xml.etree.ElementTree` | 解析 PubMed XML 响应 | Python 标准库 |
| `hashlib` | 缓存键生成 | Python 标准库 |
| `re` | DOI 提取、标题分词 | Python 标准库 |

无需 `scikit-learn`、`numpy` 等重型依赖，保持轻量。

---

## 与其他模块的接口约定

| 方向 | 模块 | 接口文件 | 关键字段 |
|------|------|---------|---------|
| 输入 | Module 04 | `search_results.json` | `search_results[].ref_ids`、`search_results[].results[]` |
| 输入 | Module 01 | `enriched_bundle.json` | `references[].label`、`references[].abstract`、`references[].doi` |
| 输入（可选） | Module 03 | `query_tasks.json` | `query_trees[].subtasks[].level`、`parent_id`、`eu_alignment`、`description`、`cluster_certainty`；`query_trees[].main_query`、`query_style` |
| 输出 | Module 06 | `judged_results.json` | `judged_results[].subtasks[].ref_judgments[]`、`judged_results[].subtasks[].extra_hits[]`、`judged_results[].subtasks[].level`、`parent_id` |

**重要约定**：

- `ref_judgments[].abstract` 是 Module 06 溯源合成的核心输入，必须尽量填充
- `Core_Must_Find` 引用的 `match_status: "missing"` **不代表数据缺失**，只代表搜索未命中，abstract 仍然有效
- `extra_hits` 是对搜索结果的扩展，Module 06 可选择性使用
