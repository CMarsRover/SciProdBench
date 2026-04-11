# Module 05 设计文档：动态判定与守门智能体 (The Judge Agent)

> **版本**：v0.1.0

---

## 1. 模块职责

Module 05 是 SFT Pipeline 的**结果判定与内容融合层**，负责将 Module 04 的搜索结果与 Module 01 的 `enriched_bundle.json` 进行对比融合，输出带有完整 abstract 的树状判定结果。

**核心原则**：
- **核心死磕**：`Core_Must_Find` 引用无论是否在搜索结果中命中，都必须保留，并用 `enriched_bundle` 中已有的 abstract 填写
- **边缘平替**：`Optional_Enhance` 引用只保留搜索到的，未命中的直接丢弃
- **额外扩展**：每个 subtask 额外收集若干（可配置）个搜索返回的其他结果，通过 PubMed / OpenAlex / CrossRef API 自主召回 abstract
- **保持树状结构**：输出 `judged_results.json` 保持 query_tasks 的树状结构（seed → subtask → query），在每个 subtask 层注入判定结果

**在 Pipeline 中的位置**：
```
search_results.json  ──┐
                       ├──▶  [Module 05: 判定融合]  ──▶  judged_results.json
enriched_bundle.json ──┘                                         ↓
                                                      [Module 06: 溯源合成]
```

---

## 2. 数据流

```mermaid
flowchart TD
    A[search_results.json] --> E[JudgeEngine]
    B[enriched_bundle.json] --> E

    E --> F{遍历每棵 query_tree}
    F --> G{遍历每个 subtask}

    G --> H[RefMatcher: 匹配 ref_ids 与搜索结果]
    H --> I{ref.label?}

    I -->|Core_Must_Find| J[无论命中与否 → 注入 enriched_bundle abstract]
    I -->|Optional_Enhance| K{命中了吗?}
    K -->|命中| L[注入 enriched_bundle abstract]
    K -->|未命中| M[丢弃]

    G --> N[ExtraHitCollector: 收集 top-N 额外搜索结果]
    N --> O[AbstractFetcher: PubMed / OpenAlex / CrossRef 召回 abstract]

    J --> P[结果融合组装]
    L --> P
    O --> P
    P --> Q[judged_results.json]
```

---

## 3. 目录结构

```
sft_pipeline/
└── module05_judge_agent/
    ├── __init__.py            # 导出 JudgeEngine, JudgeConfig
    ├── __main__.py            # python -m 入口
    ├── engine.py              # JudgeEngine 主类，串联所有流程
    ├── matcher.py             # RefMatcher：DOI 精确匹配 + 标题相似度匹配
    ├── fetcher.py             # AbstractFetcher：PubMed / OpenAlex / CrossRef API 召回
    ├── config.py              # JudgeConfig 配置类
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    └── tests/
        ├── __init__.py
        └── test_engine.py     # 单元测试（使用 Mock 模式）
```

---

## 5. 核心算法

### 5.1 整体处理流程

```
输入：search_results.json（平铺列表）+ enriched_bundle.json

Step 1：重建树状索引
  - 将 search_results 平铺列表按 seed_id → subtask_id → query_id 分组
  - 从 enriched_bundle 构建 ref_id → ref_info 字典（含 label / doi / title / abstract）

Step 2：对每个 subtask 执行判定
  - 收集该 subtask 下所有 query 的全部 results（去重，按 rank 排序）
  - 对 subtask.ref_ids 中的每个 ref_id：
      ① 调用 RefMatcher 判断是否命中（DOI 精确匹配 + 标题相似度）
      ② 根据 ref.label 执行不同策略（见 5.2）
  - 收集 extra_hits（见 5.3）

Step 3：组装输出
  - 将判定结果按树状结构组装为 judged_results.json
```

### 5.2 三条判定规则

#### 规则 ① — Core_Must_Find：无论命中与否，必须保留

```python
if ref.label == "Core_Must_Find":
    match_status = "found" if matched_hit else "missing"
    # 无论命中与否，都用 enriched_bundle 中的 abstract 填写
    abstract = ref.abstract or ""
    # 如果命中，额外记录命中的 hit 信息（title / url / rank）
    matched_hit_info = matched_hit if matched_hit else None
```

**设计理由**：`Core_Must_Find` 引用是 anchor paper 的核心引用，`enriched_bundle` 中已经通过 ResearchFish pipeline 填充了完整 abstract。即使搜索没有找到，也必须将其已知信息注入到输出中，供 Module 06 溯源合成使用。

#### 规则 ② — Optional_Enhance：命中保留，未命中丢弃

```python
if ref.label == "Optional_Enhance":
    if matched_hit:
        match_status = "found"
        abstract = ref.abstract or ""  # 同样用 enriched_bundle 中的 abstract
    else:
        # 直接跳过，不加入输出
        continue
```

#### 规则 ③ — extra_hits：额外搜索结果，自主召回 abstract

```python
# 收集该 subtask 下所有 query 结果中，未被匹配到任何 ref_id 的 hit
unmatched_hits = [h for h in all_hits if h not in matched_hits]
# 取 top-extra_hits_per_subtask 条（按 rank 排序，去重）
extra = unmatched_hits[:config.extra_hits_per_subtask]
# 对每条 extra hit，调用 AbstractFetcher 召回 abstract
for hit in extra:
    abstract, source = fetcher.fetch(title=hit.title, url=hit.url)
    hit["abstract"] = abstract
    hit["abstract_source"] = source
```

---

### 5.3 RefMatcher：引用命中判断

**输入**：一个 `ref_info`（含 doi、title）+ 一组 `hits`（含 url、title）

**匹配策略（按优先级）**：

#### 策略 A — DOI 精确匹配（最高优先级）

从 hit 的 `url` 中提取 DOI（正则 `10\.\d{4,9}/[-._;()/:A-Z0-9]+`），与 `ref.doi` 精确比对（normalize 后）。

```python
def extract_doi_from_url(url: str) -> str | None:
    m = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", url, re.I)
    return normalize_doi(m.group(0)) if m else None

def doi_match(ref_doi: str, hit_url: str) -> bool:
    hit_doi = extract_doi_from_url(hit_url)
    if not hit_doi or not ref_doi:
        return False
    return normalize_doi(ref_doi) == normalize_doi(hit_doi)
```

#### 策略 B — 标题词重叠相似度（次优先级）

使用 token Jaccard 相似度（与 `step01_citation_graph_builder.py` 中 [`_title_sim()`](ResearchFish/step01_citation_graph_builder.py:558) 相同逻辑）：

```python
def title_sim(a: str, b: str) -> float:
    wa = set(re.findall(r"\w+", a.lower()))
    wb = set(re.findall(r"\w+", b.lower()))
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)
```

阈值：`title_sim_threshold`（默认 `0.75`）

#### 匹配结果

| 情况 | match_status | matched_hit |
|------|-------------|-------------|
| DOI 精确命中 | `found` | 命中的 hit dict |
| 标题相似度 ≥ 阈值 | `found` | 命中的 hit dict |
| 均未命中 | `missing` | `null` |

**命中时取最高排名的 hit**（rank 最小的）。

---

## 6. 输出规范：`judged_results.json`

### 6.1 顶层结构

```json
{
  "schema_version": "0.1.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "source_files": {
    "search_results": "search_results.json",
    "enriched_bundle": "enriched_bundle.json"
  },
  "generated_at": "2026-03-30T10:00:00+00:00",
  "generation_meta": {
    "engine_version": "0.1.0",
    "config": {
      "extra_hits_per_subtask": 3,
      "title_sim_threshold": 0.75,
      "abstract_fetch_methods": ["pubmed", "openalex", "crossref"]
    },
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

### 6.2 每棵判定树（对应一个 seed）

```json
{
  "seed_id": "seed_001",
  "main_query": "一个自然语言研究问题",
  "query_style": "multi_hop_reasoning",
  "subtasks": [ ... ]
}
```

### 6.3 每个 subtask 的判定结果

```json
{
  "subtask_id": "seed_001_L1_00",
  "level": 1,
  "parent_id": null,
  "eu_alignment": ["claim_1", "mechanism_1"],
  "description": "子任务描述",
  "ref_judgments": [
    {
      "ref_id": "ref_27",
      "label": "Core_Must_Find",
      "citation_type": "derivative",
      "composite_weight": 0.72,
      "aligned_eu_ids": ["claim_1", "mechanism_1"],
      "match_status": "found",
      "matched_query_id": "seed_001_L1_00_sem1",
      "matched_hit_rank": 1,
      "matched_hit_title": "Type I interferons sensitise HIV-1...",
      "matched_hit_url": "https://www.biorxiv.org/content/...",
      "title": "Type I interferons sensitise HIV-1-reactivating T-cells...",
      "doi": "10.1101/2020.05.04.075119",
      "abstract": "Co-treatment with type I IFNs sensitised HIV-1-reactivating cells...",
      "citation_context": "Co-treatment with type I IFNs sensitised HIV-1-reactivating cells for killing by NK cells..."
    },
    {
      "ref_id": "ref_28",
      "label": "Core_Must_Find",
      "citation_type": "supportive",
      "composite_weight": 0.51,
      "aligned_eu_ids": ["assumption_2"],
      "match_status": "missing",
      "matched_query_id": null,
      "matched_hit_rank": null,
      "matched_hit_title": null,
      "matched_hit_url": null,
      "title": "Latent infection of CD4+ T cells...",
      "doi": "10.1038/8394",
      "abstract": "HIV-1 reservoirs preclude virus eradication...",
      "citation_context": "HIV-1 persists as a viral reservoir in latently infected..."
    },
    {
      "ref_id": "ref_31",
      "label": "Optional_Enhance",
      "citation_type": "supportive",
      "composite_weight": 0.38,
      "aligned_eu_ids": ["evidence_1"],
      "match_status": "found",
      "matched_query_id": "seed_001_L1_00_sem1",
      "matched_hit_rank": 3,
      "matched_hit_title": "NK cell-mediated antibody-dependent cellular cytotoxicity...",
      "matched_hit_url": "https://pubmed.ncbi.nlm.nih.gov/...",
      "title": "NK cell-mediated ADCC in HIV cure strategies",
      "doi": "10.1016/j.celrep.2020.01.001",
      "abstract": "IFN-alpha treatment significantly enhanced ADCC-mediated killing...",
      "citation_context": "NK cells can eliminate HIV-1-reactivating cells via ADCC..."
    }
  ],
  "extra_hits": [
    {
      "source_query_id": "seed_001_L1_00_sem1",
      "hit_rank": 2,
      "title": "Broadly neutralizing antibodies and HIV cure",
      "url": "https://www.nature.com/articles/...",
      "snippet": "Broadly neutralizing antibodies can target HIV-1 Env...",
      "abstract": "We describe a class of broadly neutralizing antibodies...",
      "abstract_source": "pubmed",
      "abstract_fetch_confidence": 0.97
    },
    {
      "source_query_id": "seed_001_L1_00_sem1",
      "hit_rank": 4,
      "title": "HDAC inhibitors and immune modulation",
      "url": "https://www.ncbi.nlm.nih.gov/pmc/...",
      "snippet": "HDAC inhibitors modulate immune cell function...",
      "abstract": null,
      "abstract_source": "failed",
      "abstract_fetch_confidence": 0.0
    }
  ],
  "queries": [
    {
      "query_id": "seed_001_L1_00_sem1",
      "query_type": "semantic",
      "query_text": "How does IFN-alpha enhance NK-mediated killing of HIV-1-reactivating CD4+ T-cells?",
      "search_status": "success",
      "result_count": 10
    }
  ]
}
```

### 6.4 字段说明

#### ref_judgments 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `ref_id` | `str` | 引用 ID（来自 enriched_bundle） |
| `label` | `str` | `Core_Must_Find` / `Optional_Enhance` |
| `citation_type` | `str` | 引用类型（透传自 enriched_bundle） |
| `composite_weight` | `float` | 综合权重（透传自 enriched_bundle） |
| `aligned_eu_ids` | `list[str]` | 关联的 EU 节点 ID（透传自 enriched_bundle） |
| `match_status` | `str` | `found` / `missing` |
| `matched_query_id` | `str?` | 命中时所在的 query ID |
| `matched_hit_rank` | `int?` | 命中时的搜索排名 |
| `matched_hit_title` | `str?` | 命中时的搜索结果标题 |
| `matched_hit_url` | `str?` | 命中时的搜索结果 URL |
| `title` | `str` | 引用标题（来自 enriched_bundle） |
| `doi` | `str?` | DOI（来自 enriched_bundle） |
| `abstract` | `str?` | abstract（来自 enriched_bundle，已有则直接使用） |
| `citation_context` | `str` | 引用上下文（透传自 enriched_bundle） |

#### extra_hits 字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `source_query_id` | `str` | 来源 query ID |
| `hit_rank` | `int` | 原始搜索排名 |
| `title` | `str` | 搜索结果标题 |
| `url` | `str` | 搜索结果 URL |
| `snippet` | `str` | 搜索引擎摘要片段 |
| `abstract` | `str?` | 召回的 abstract（可能为 null） |
| `abstract_source` | `str` | `pubmed` / `openalex` / `crossref` / `failed` |
| `abstract_fetch_confidence` | `float` | 召回置信度 0.0–1.0 |

### 6.5 输出路径

```
sft_pipeline/sft/{paper_id}/judged_results.json
```

---

### 5.4 AbstractFetcher：extra_hits 的 abstract 召回

对 extra_hits 中的新文章，通过以下 API 链式尝试召回 abstract，**有一即可**：

#### 优先级顺序

```
PubMed E-utilities  →  OpenAlex API  →  CrossRef API  →  无（保留 snippet）
```

#### PubMed 召回（参考 [`abstract_from_pubmed()`](ResearchFish/step01_citation_graph_builder.py:847)）

- **接口**：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi` + `efetch.fcgi`
- **查询方式**：先用 DOI（从 URL 提取）查 PMID，再用标题查 PMID
- **解析**：提取 `<Abstract><AbstractText>` 节点文本
- **置信度**：DOI 查询 → 0.97；标题查询 → 0.90

#### OpenAlex 召回（参考 [`abstract_from_openalex()`](ResearchFish/step01_citation_graph_builder.py:786)）

- **接口**：`https://api.openalex.org/works/https://doi.org/{doi}` 或 `https://api.openalex.org/works?search={title}`
- **解析**：重建 `abstract_inverted_index`（参考 [`openalex_abstract_from_inverted_index()`](ResearchFish/step01_citation_graph_builder.py:771)）
- **置信度**：DOI 查询 → 0.98；标题查询 → 标题相似度分数

#### CrossRef 召回

- **接口**：`https://api.crossref.org/works?query.bibliographic={title}&select=DOI,title,abstract`
- **解析**：提取 `abstract` 字段（CrossRef 部分文章有 abstract）
- **置信度**：标题相似度 × 0.7 + CrossRef score × 0.3

#### 缓存机制

复用 `step01_citation_graph_builder.py` 中的 [`S2Cache`](ResearchFish/step01_citation_graph_builder.py:304) 设计思路，实现磁盘缓存：
- 缓存目录：`.abstract_cache/`（可配置）
- 缓存键：`sha256(doi or title.lower())[:24]`
- 支持 negative cache（避免重复查询已知无结果的文章）

---

## 7. JudgeConfig 配置类

```python
@dataclass
class JudgeConfig:
    # 判定策略
    title_sim_threshold: float = 0.75
    extra_hits_per_subtask: int = 3

    # abstract 召回方法（按优先级，有一即可）
    abstract_fetch_methods: list[str] = field(
        default_factory=lambda: ["pubmed", "openalex", "crossref"]
    )

    # API 配置
    pubmed_api_key: str | None = None
    openalex_mailto: str = ""
    crossref_mailto: str = ""

    # 缓存配置
    cache_dir: str = ".abstract_cache"
    use_cache: bool = True

    # 请求控制
    fetch_timeout_seconds: int = 15
    fetch_max_retries: int = 2
    request_interval_ms: int = 500
```

---

## 8. 类接口设计

### 8.1 JudgeEngine

```python
class JudgeEngine:
    def __init__(self, config: JudgeConfig | None = None): ...

    def judge(self, search_results: dict, enriched_bundle: dict) -> dict:
        """接收两个 dict，返回 judged_results dict。
        主流程：重建树状索引 → 遍历 subtask → 匹配判定 → 召回 abstract → 组装输出"""

    def judge_file(self, input_dir: Path, output_path: Path | None = None) -> Path:
        """文件级接口：读取 search_results.json + enriched_bundle.json，写出 judged_results.json"""
```

### 8.2 RefMatcher

```python
class RefMatcher:
    def __init__(self, title_sim_threshold: float = 0.75): ...

    def match(self, ref: dict, hits: list[dict]) -> dict | None:
        """返回命中的 hit dict（含 rank/title/url/snippet/query_id），未命中返回 None。
        优先 DOI 精确匹配，次之标题相似度匹配。"""

    @staticmethod
    def extract_doi_from_url(url: str) -> str | None:
        """从 URL 中提取 DOI（正则匹配 10.xxxx/xxx 模式）"""

    @staticmethod
    def normalize_doi(doi: str) -> str:
        """规范化 DOI（去除前缀、URL 编码等）"""

    @staticmethod
    def title_sim(a: str, b: str) -> float:
        """Token Jaccard 相似度（与 step01 _title_sim 逻辑相同）"""
```

### 8.3 AbstractFetcher

```python
class AbstractFetcher:
    def __init__(self, config: JudgeConfig): ...

    def fetch(self, title: str, url: str = "", doi: str = "") -> tuple[str | None, str]:
        """按优先级尝试 pubmed → openalex → crossref 召回 abstract。
        返回 (abstract_text, source)，source 为 pubmed/openalex/crossref/failed。
        自动使用磁盘缓存。"""

    def _fetch_pubmed(self, doi: str, title: str) -> tuple[str | None, float]:
        """PubMed E-utilities 召回（参考 step01 abstract_from_pubmed）"""

    def _fetch_openalex(self, doi: str, title: str) -> tuple[str | None, float]:
        """OpenAlex API 召回（参考 step01 abstract_from_openalex）"""

    def _fetch_crossref(self, title: str) -> tuple[str | None, float]:
        """CrossRef API 召回"""
```

### 8.4 MockAbstractFetcher（测试用）

```python
class MockAbstractFetcher(AbstractFetcher):
    """不调用任何外部 API，根据 title 哈希返回确定性假 abstract。"""
    def fetch(self, title: str, url: str = "", doi: str = "") -> tuple[str | None, str]:
        if not title:
            return None, "failed"
        return f"Mock abstract for: {title[:50]}", "mock"
```

---

## 9. CLI 设计

```bash
# 单篇处理
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --extra-hits 3

# 批量处理
python -m sft_pipeline.module05_judge_agent \
    --batch sft_pipeline/sft \
    --extra-hits 3

# Mock 模式（不调用真实 API）
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --mock

# 自定义 abstract 召回方法
python -m sft_pipeline.module05_judge_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --fetch-methods pubmed openalex
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input` | - | 单篇输入目录 |
| `--batch` | - | 批量处理根目录 |
| `--output` | 同 input 目录 | 输出文件路径 |
| `--extra-hits` | `3` | 每个 subtask 额外收集的搜索结果数量 |
| `--title-sim` | `0.75` | 标题相似度命中阈值 |
| `--fetch-methods` | `pubmed openalex crossref` | abstract 召回方法 |
| `--cache-dir` | `.abstract_cache` | abstract 缓存目录 |
| `--no-cache` | `False` | 禁用磁盘缓存 |
| `--mock` | `False` | Mock 模式 |
| `-v` | `False` | 详细日志 |

---

## 10. 单元测试方案

所有测试使用 **Mock 模式**，不依赖外部 API。

| 测试类 | 测试内容 |
|--------|---------|
| `TestRefMatcher` | DOI 精确匹配命中/未命中；标题相似度阈值边界；从 URL 提取 DOI；normalize_doi 各种格式 |
| `TestAbstractFetcherMock` | Mock 模式确定性输出；缓存命中不重复调用；negative cache |
| `TestJudgeEngine_CoreMustFind` | 命中 → found + abstract 填写；未命中 → missing + abstract 仍填写 |
| `TestJudgeEngine_OptionalEnhance` | 命中 → found + abstract 填写；未命中 → 不出现在输出中 |
| `TestJudgeEngine_ExtraHits` | 数量符合配置；不包含已匹配的 ref；abstract 召回结果正确 |
| `TestJudgeEngine_TreeStructure` | 输出保持树状结构；字段完整性校验；stats 统计正确 |
| `TestJudgeEngine_FileInterface` | 文件级接口读写正确 |
| `TestJudgeConfig` | 默认值正确；参数覆盖生效 |

目标：**≥ 20 个测试，全部通过**

---

## 11. 依赖

| 库 | 用途 | 备注 |
|----|------|------|
| `requests` | HTTP 请求（PubMed / OpenAlex / CrossRef API） | 已在 Module 04 使用 |
| `xml.etree.ElementTree` | 解析 PubMed XML 响应 | Python 标准库 |
| `hashlib` | 缓存键生成 | Python 标准库 |
| `re` | DOI 提取、标题分词 | Python 标准库 |

无需 `scikit-learn`、`numpy` 等重型依赖，保持轻量。

---

## 12. 与其他模块的接口约定

| 方向 | 模块 | 接口文件 | 关键字段 |
|------|------|---------|---------|
| 输入 | Module 04 | `search_results.json` | `search_results[].ref_ids`、`search_results[].results[]` |
| 输入 | Module 01 | `enriched_bundle.json` | `references[].label`、`references[].abstract`、`references[].doi` |
| 输出 | Module 06 | `judged_results.json` | `judged_results[].subtasks[].ref_judgments[]`、`judged_results[].subtasks[].extra_hits[]` |

**重要约定**：
- `ref_judgments[].abstract` 是 Module 06 溯源合成的核心输入，必须尽量填充
- `Core_Must_Find` 引用的 `match_status: "missing"` 不代表数据缺失，只代表搜索未命中，abstract 仍然有效
- `extra_hits` 是对搜索结果的扩展，Module 06 可选择性使用

---

## 13. 设计决策记录

| 决策 | 选择 | 理由 |
|------|------|------|
| Core_Must_Find 未命中时是否保留 | 保留，用 enriched_bundle abstract | enriched_bundle 已有完整 abstract，不应因搜索失败而丢失核心引用 |
| abstract 召回 API 选择 | PubMed + OpenAlex + CrossRef，有一即可 | 三者覆盖范围互补；均为免费 API，无需 API Key |
| 不使用 Semantic Scholar | 暂不使用 | 避免依赖 S2 API Key，三个免费 API 已足够 |
| 标题匹配阈值 | 0.75（可配置） | 学术文献标题词汇重叠度通常较高，0.75 可有效区分同主题不同文章 |
| 输出保持树状结构 | 是 | 与 query_tasks.json 结构对齐，便于 Module 06 按 seed/subtask 维度合成 |
| extra_hits 默认数量 | 3（可配置） | 每个 subtask 3 条额外结果足以提供补充上下文，不会造成信息过载 |

---

## 14. 设计变更：L1/L2 层级元数据透传（v0.2.0）

### 14.1 问题描述

**根因**：`search_results.json`（Module 04 输出）的平铺条目中**不含** `level`、`parent_id`、`eu_alignment`、`description`、`cluster_certainty` 等字段，这些字段只存在于 `query_tasks.json`（Module 03 输出）中。

当前 `engine.py` 的 `_build_query_tree_index()` 仅从 `search_results.json` 重建索引，导致：

1. `judged_results.json` 中每个 subtask **缺少** `level`、`parent_id`、`eu_alignment`、`description`、`cluster_certainty` 字段
2. L2 subtask（如 `seed_001_L2_05`，`parent_id="seed_001_L1_05"`）与 L1 subtask 平铺在同一 `subtasks[]` 数组中，**层级关系丢失**
3. Module 06 无法区分 L1/L2 subtask，无法利用父子关系进行溯源合成

**实际数据验证**（`query_tasks.json`）：

```json
{
  "subtask_id": "seed_001_L2_05",
  "level": 2,
  "parent_id": "seed_001_L1_05",
  "eu_alignment": ["assumption_2", "boundary_1", "claim_1"],
  "description": "Supplementary search for outlier references in seed_001_L1_05",
  "cluster_certainty": { "mean": 0.139, "min": 0.132, "outlier_ref_ids": [...] }
}
```

### 14.2 解决方案

**新增输入文件**：`judge_file()` 接口额外读取 `query_tasks.json`（可选，不存在时降级为无元数据模式）。

**新增内部方法** `_build_subtask_meta_index(query_tasks: dict) -> dict`：

```python
def _build_subtask_meta_index(query_tasks: dict) -> dict:
    """从 query_tasks.json 构建 subtask_id -> subtask_meta 字典。
    
    提取字段：level, parent_id, eu_alignment, description, cluster_certainty
    """
    index = {}
    for tree in query_tasks.get("query_trees", []):
        seed_id = tree.get("seed_id", "")
        main_query = tree.get("main_query", "")
        query_style = tree.get("query_style", "")
        # 保存 seed 级元数据
        index[f"__seed__{seed_id}"] = {
            "main_query": main_query,
            "query_style": query_style,
        }
        for subtask in tree.get("subtasks", []):
            subtask_id = subtask.get("subtask_id", "")
            if subtask_id:
                index[subtask_id] = {
                    "level": subtask.get("level", 1),
                    "parent_id": subtask.get("parent_id", None),
                    "eu_alignment": subtask.get("eu_alignment", []),
                    "description": subtask.get("description", ""),
                    "cluster_certainty": subtask.get("cluster_certainty", {}),
                }
    return index
```

**修改 `_judge_tree()`**：透传 seed 级元数据（`main_query`、`query_style`）到输出树。

**修改 `_judge_subtask()`**：透传 subtask 级元数据（`level`、`parent_id`、`eu_alignment`、`description`、`cluster_certainty`）到输出 subtask。

### 14.3 修改后的输出格式

#### judged_results 树（seed 级）

```json
{
  "seed_id": "seed_001",
  "main_query": "How can the combination of HDACi...",
  "query_style": "comprehensive_review",
  "subtasks": [ ... ]
}
```

新增字段：`main_query`、`query_style`（透传自 `query_tasks.json`）

#### judged_results subtask（subtask 级）

```json
{
  "subtask_id": "seed_001_L2_05",
  "level": 2,
  "parent_id": "seed_001_L1_05",
  "eu_alignment": ["assumption_2", "boundary_1", "claim_1"],
  "description": "Supplementary search for outlier references in seed_001_L1_05",
  "cluster_certainty": {
    "mean": 0.139,
    "min": 0.132,
    "outlier_ref_ids": ["ref_34", "ref_44", "ref_54", "ref_74"]
  },
  "ref_judgments": [ ... ],
  "extra_hits": [ ... ],
  "queries": [ ... ]
}
```

新增字段：`level`、`parent_id`、`eu_alignment`、`description`、`cluster_certainty`

### 14.4 接口变更

#### `judge()` 方法签名不变，新增可选参数

```python
def judge(
    self,
    search_results: dict,
    enriched_bundle: dict,
    query_tasks: dict | None = None,   # 新增，可选
) -> dict:
```

- `query_tasks=None` 时：降级模式，subtask 输出中 `level` 默认为 `1`，`parent_id` 为 `null`，其余元数据字段为空
- `query_tasks` 存在时：从中提取元数据并透传

#### `judge_file()` 方法

```python
def judge_file(
    self,
    input_dir: Path,
    output_path: Path | None = None,
) -> Path:
```

逻辑变更：自动尝试读取 `input_dir / "query_tasks.json"`，存在则传入 `judge()`，不存在则以 `None` 传入（向后兼容）。

### 14.5 数据流变更

```
search_results.json  ──┐
query_tasks.json     ──┼──▶  [Module 05: 判定融合]  ──▶  judged_results.json
enriched_bundle.json ──┘                                  (含 level/parent_id/
                                                           eu_alignment/description/
                                                           cluster_certainty)
```

### 14.6 需要修改的文件

| 文件 | 修改内容 |
|------|---------|
| [`engine.py`](../sft_pipeline/module05_judge_agent/engine.py) | 新增 `_build_subtask_meta_index()`；修改 `judge()` 签名（新增 `query_tasks` 可选参数）；修改 `_judge_tree()` 透传 seed 元数据；修改 `_judge_subtask()` 透传 subtask 元数据；修改 `judge_file()` 自动读取 `query_tasks.json` |
| [`tests/test_engine.py`](../sft_pipeline/module05_judge_agent/tests/test_engine.py) | 新增测试：`TestJudgeEngine_L1L2Hierarchy`，覆盖 `level`/`parent_id` 字段透传、`main_query`/`query_style` 透传、降级模式（无 `query_tasks`）、L2 subtask 的 `parent_id` 正确性 |
| [`README.md`](../sft_pipeline/module05_judge_agent/README.md) | 更新输入文件说明（新增 `query_tasks.json`）；更新输出格式文档（新增字段说明）；更新数据流图 |

### 14.7 向后兼容性

- `judge()` 新增参数为**可选**（默认 `None`），不破坏现有调用方
- `judge_file()` 自动探测 `query_tasks.json`，不存在时静默降级，不报错
- 输出 `judged_results.json` 新增字段，不删除/修改现有字段，Module 06 可忽略新字段

### 14.8 测试用例补充

新增测试类 `TestJudgeEngine_L1L2Hierarchy`（≥ 5 个测试）：

| 测试名 | 验证内容 |
|--------|---------|
| `test_subtask_level_propagated` | L1 subtask 输出中 `level=1`，`parent_id=null` |
| `test_l2_subtask_parent_id_propagated` | L2 subtask 输出中 `level=2`，`parent_id` 正确 |
| `test_seed_main_query_propagated` | seed 输出中含 `main_query`、`query_style` |
| `test_eu_alignment_propagated` | subtask 输出中含正确的 `eu_alignment` 列表 |
| `test_cluster_certainty_propagated` | subtask 输出中含正确的 `cluster_certainty` dict |
| `test_fallback_without_query_tasks` | `query_tasks=None` 时，`level` 默认 1，`parent_id` 为 null，不报错 |
