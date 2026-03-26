# Module 03 设计文档：规划与查询生成智能体 (Planner & Query Agent)

> **版本历史**
> - v0.1.0：初始实现，keyword 查询由算法（TF-IDF 词袋拼接）生成
> - v0.2.0：**查询质量改进**，keyword 查询改为 LLM 生成，每簇固定 2 条查询（1 kw + 1 sem），TF-IDF 输入源改为 title + abstract

## 1. 模块职责

Module 03 是 SFT Pipeline 的**搜索规划层**，负责将 Module 02 输出的每个种子（seed）转化为一棵树状查询任务。它模拟一个 deep research agent 拿到用户问题后的搜索规划过程：先理解问题，再拆解子任务，为每个子任务生成搜索查询词，并通过分簇的不确定性自动决定是否需要多层搜索。

**核心原则**：
- 倒推逻辑：我们已经拥有引用（答案），反向构建"agent 会怎样搜索到这些引用"的过程
- **LLM 生成所有查询**：keyword 和 semantic 查询均由 LLM 生成，算法（TF-IDF）仅提供关键词上下文
- 分簇驱动层级：L1/L2 层级由分簇时的不确定性自然产生，不是人为规定
- 统一 LLM 抽象层：方便切换不同模型

---

## 2. 数据流

```mermaid
flowchart TD
    A[sample_plan.json] --> B[PlannerEngine]
    B --> C[MainQueryGenerator - LLM]
    B --> D[ReferenceClustering - 算法\ntitle+abstract TF-IDF]
    D --> E{分簇确定性判断}
    E -->|高确定性| F[L1 子任务]
    E -->|低确定性| G[L2 子任务]
    F --> H[KeywordQueryBuilder\n提取 top 关键词上下文]
    H -->|关键词上下文| I[批量查询生成 - LLM\nkeyword + semantic + reflection]
    G --> I
    C --> K[query_tasks.json]
    I --> K
```

---

## 3. 目录结构

```
sft_pipeline/
└── module03_planner_agent/
    ├── __init__.py
    ├── engine.py              # PlannerEngine 主类，串联所有流程
    ├── clustering.py          # 引用分簇逻辑（TF-IDF + 层次聚类）
    ├── query_builder.py       # 关键词查询构建器（算法）
    ├── llm_interface.py       # 统一 LLM 抽象层
    ├── prompts.py             # LLM prompt 模板
    ├── config.py              # 配置与阈值常量
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    ├── __main__.py            # python -m 入口
    └── tests/
        ├── __init__.py
        ├── test_clustering.py # 分簇算法单元测试
        └── test_engine.py     # 端到端集成测试
```

---

## 4. 输入规范

直接读取 Module 02 的输出：

```
sft_pipeline/sft/{paper_id}/sample_plan.json
```

关键输入字段（仅列出 Module 03 依赖的部分）：

| 来源 | 字段 | 用途 |
|------|------|------|
| `seeds[].seed_id` | `str` | 种子标识 |
| `seeds[].strategy_tags` | `list[str]` | 采样策略标签（影响主查询风格） |
| `seeds[].granularity` | `str` | 粒度（coarse/medium/fine，影响子任务数量） |
| `seeds[].eu_nodes[].node_id` | `str` | EU 节点标识 |
| `seeds[].eu_nodes[].dimension` | `str` | 认知维度（用于子任务分组） |
| `seeds[].eu_nodes[].text` | `str` | EU 节点文本（用于主查询生成和语义查询） |
| `seeds[].eu_nodes[].confidence` | `float` | 置信度（影响分簇判断） |
| `seeds[].eu_nodes[].role_in_seed` | `str` | 在种子中的角色 |
| `seeds[].references[].ref_id` | `str` | 引用标识 |
| `seeds[].references[].title` | `str` | 引用标题（用于分簇和关键词提取） |
| `seeds[].references[].citation_type` | `str` | 引用类型（影响查询策略） |
| `seeds[].references[].composite_weight` | `float` | 综合权重 |
| `seeds[].references[].label` | `str` | Core_Must_Find / Optional_Enhance |
| `seeds[].references[].aligned_eu_ids_in_seed` | `list[str]` | 关联的 EU 节点（分簇初始参考） |
| `seeds[].chain_path` | `list[str]?` | 论证链路径 |
| `seeds[].boundary_signals` | `list[str]` | 知识边界信号 |
| `seeds[].seed_stats` | `dict` | 种子统计摘要 |

同时读取 `enriched_bundle.json` 中的 `references[].title` 和 `references[].abstract` 字段用于分簇：

| 来源 | 字段 | 用途 |
|------|------|------|
| `references[].ref_id` | `str` | 引用标识（与 sample_plan 中的 ref_id 对应） |
| `references[].title` | `str` | 引用标题（用于分簇时的语义特征） |
| `references[].abstract` | `str` | 引用摘要（用于分簇时的语义特征） |

---

## 5. 核心算法

### 5.1 整体处理流程

对每个种子（seed），执行以下流程：

```
1. 主查询生成（LLM）
   └── 从种子的 EU 节点文本中提炼用户问题

2. 引用分簇（算法）
   ├── 特征提取：从 title + abstract 提取 TF-IDF 特征（v0.2.0 改进）
   ├── 层次聚类：基于余弦相似度的凝聚聚类
   ├── EU 对齐：将簇与 EU 子任务对齐
   └── 确定性评估：为每个引用计算分簇确定性分数

3. L1 子任务构建
   ├── 每个簇一个 L1 子任务
   └── 算法提取 TF-IDF top 关键词（优先 bigram）作为 LLM prompt 上下文

4. 批量查询生成（LLM，v0.2.0 改进）
   ├── 同时生成 keyword_queries（精准学术术语组合）
   ├── 同时生成 semantic_queries（自然语言问题）
   └── 对 needs_reflection=true 的子任务额外生成 reflection_queries

5. L2 子任务构建（条件触发）
   ├── 低确定性引用 → 使用 reflection_queries 作为 L2 查询
   └── 仅当存在低确定性引用时触发

6. 组装输出 → query_tasks.json
```

### 5.2 引用分簇算法

#### 5.2.1 特征提取

对每个引用构建文本特征向量：

```python
def build_feature_text(ref: dict, ref_context: str) -> str:
    """
    合并引用标题和上下文作为分簇特征文本。
    ref_context 是 title + abstract（来自 enriched_bundle.json）。
    v0.2.0 改进：从 citation_context 改为 title + abstract，
    信息量大幅提升，分簇质量显著改善。
    """
    title = ref.get("title", "")
    if title and ref_context.startswith(title):
        return ref_context
    return f"{title} {ref_context}".strip()
```

使用 TF-IDF 向量化：
- 使用 `sklearn.feature_extraction.text.TfidfVectorizer`
- 参数：`max_features=500`, `stop_words='english'`, `ngram_range=(1, 2)`

#### 5.2.2 层次聚类

```python
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics.pairwise import cosine_similarity

def cluster_references(tfidf_matrix, distance_threshold=0.6):
    """
    基于 TF-IDF 余弦相似度的凝聚层次聚类。
    distance_threshold 控制簇的粒度。
    """
    similarity_matrix = cosine_similarity(tfidf_matrix)
    distance_matrix = 1 - similarity_matrix
    
    clustering = AgglomerativeClustering(
        n_clusters=None,
        distance_threshold=distance_threshold,
        metric='precomputed',
        linkage='average'
    )
    labels = clustering.fit_predict(distance_matrix)
    return labels
```

选择层次聚类而非 K-Means 的原因：
- 不需要预设簇数量（由 `distance_threshold` 自动决定）
- 能处理不规则形状的簇
- 产出的树状图可以自然映射到查询树的层级结构

#### 5.2.3 EU 对齐

分簇结果需要与 EU 子任务对齐：

```python
def align_clusters_to_eu(clusters, refs, eu_nodes):
    """
    将引用簇与 EU 节点对齐。
    
    策略：
    1. 对每个簇，统计簇内引用的 aligned_eu_ids_in_seed 分布
    2. 出现频率最高的 EU 节点作为该簇的主 EU
    3. 如果一个簇跨多个 EU（无明显主 EU），标记为跨维度簇
    """
```

#### 5.2.4 分簇确定性评估

为每个引用计算分簇确定性分数（cluster certainty score）：

```python
def compute_cluster_certainty(ref_index, tfidf_matrix, cluster_labels):
    """
    计算引用的分簇确定性分数。
    
    方法：
    1. 计算该引用与其所属簇中心的余弦相似度 (intra_sim)
    2. 计算该引用与最近的其他簇中心的余弦相似度 (inter_sim)
    3. certainty = intra_sim - inter_sim
    
    certainty 高 → 引用明确属于该簇 → L1
    certainty 低 → 引用在簇边缘或跨簇 → L2
    """
```

**层级分配规则**：

| 确定性分数 | 层级 | 含义 |
|-----------|------|------|
| `>= certainty_threshold` | L1 | 高确定性，簇的核心关键词即可搜到 |
| `< certainty_threshold` | L2 | 低确定性，需要新角度搜索词 |

**配置参数**：
- `certainty_threshold`: `float = 0.15`（确定性分层阈值）

### 5.3 关键词上下文提取（算法）→ 查询生成（LLM）

> **v0.2.0 重大改进**：关键词查询不再由算法直接生成，而是由 LLM 生成。
> 算法（`KeywordQueryBuilder`）降级为**上下文提供器**，为 LLM prompt 提供 TF-IDF top 关键词。

```python
def get_cluster_top_keywords(cluster_ref_ids, ref_id_order, tfidf_matrix,
                              feature_names, top_k=8):
    """
    获取簇的 top-k 关键词，用于 LLM prompt 上下文。
    
    改进：优先返回 bigram 短语（含空格的特征），再补充 unigram。
    bigram 如 "NK cell ADCC" 比 unigram "NK" 更有检索价值。
    """
```

**LLM 生成的 keyword 查询要求**：
- 3-6 个精准学术术语（基因名、蛋白名、药物名、通路名、实验方法名等）
- 禁止使用通用词（cells, study, analysis, treatment, expression 等）
- 示例：`"Panobinostat HDAC inhibitor NK ADCC HIV latency reversal"`

### 5.4 主查询生成（LLM）

对每个种子，调用 LLM 生成一个自然的用户问题：

```python
def generate_main_query(seed: dict, llm: LLMInterface) -> str:
    """
    从种子的 EU 节点文本中提炼一个用户会问的 deep research 问题。
    
    输入：种子中所有 EU 节点的 text + dimension + strategy_tags
    输出：一个自然语言问题字符串
    """
```

**Prompt 设计要点**：
- 告诉 LLM 这些 EU 节点来自一篇学术论文的认知结构
- 要求生成一个综合性的研究问题，覆盖种子中的主要认知维度
- 问题应该是一个真实用户会向 deep research agent 提出的问题
- 根据 `strategy_tags` 调整问题风格：
  - `full_coverage` → 综述级问题
  - `core_node` → 聚焦核心论点的深度问题
  - `argument_chain` → 多跳推理问题
  - `knowledge_boundary` → 包含不确定性的探索性问题

### 5.5 批量查询生成（LLM，v0.2.0 合并）

对每个种子的所有 L1 子任务，**一次 LLM 调用**同时生成三种查询：

```python
def generate_all_queries(main_query: str, subtasks_info: list[dict],
                          llm: LLMInterface) -> dict:
    """
    批量生成所有子任务的查询（keyword + semantic + reflection）。
    
    输入：
    - main_query：种子的主查询
    - subtasks_info：每个子任务的 EU 文本 + TF-IDF 关键词 + 引用标题 + needs_reflection
    
    输出 JSON 格式：
    {
      "subtasks": [
        {
          "subtask_id": "...",
          "description": "...",
          "keyword_queries": ["精准学术术语组合"],
          "semantic_queries": ["自然语言问题"],
          "reflection_queries": ["不同角度查询（仅 needs_reflection=true）"]
        }
      ]
    }
    """
```

### 5.6 LLM 调用策略

每个种子固定 2 次 LLM 调用（与 v0.1.0 相同）：

```
每个种子的 LLM 调用次数：
- 主查询生成：1 次
- keyword + semantic + reflection 查询：合并为 1 次批量调用
- 总计：每个种子 2 次 LLM 调用
```

对于 10 个种子的 sample_plan，总计 20 次 LLM 调用。

---

## 6. 统一 LLM 抽象层

### 6.1 接口设计

```python
from abc import ABC, abstractmethod

class LLMInterface(ABC):
    """统一 LLM 调用接口"""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: str | None = None,
                 temperature: float = 0.3, max_tokens: int = 2000) -> str:
        """
        发送 prompt 到 LLM，返回生成的文本。
        """
    
    @abstractmethod
    def generate_json(self, prompt: str, system_prompt: str | None = None,
                      temperature: float = 0.1, max_tokens: int = 4000) -> dict:
        """
        发送 prompt 到 LLM，返回结构化 JSON。
        内部处理 JSON 解析和重试逻辑。
        """
```

### 6.2 实现类

```python
class OpenAICompatibleLLM(LLMInterface):
    """OpenAI 兼容 API 实现（支持任何兼容 /v1/chat/completions 的第三方服务）"""
    def __init__(self, model: str = "gpt-4o-mini",
                 base_url: str | None = None,
                 api_key: str | None = None):
        """
        base_url 和 api_key 优先从参数传入，
        其次从环境变量 LLM_BASE_URL / LLM_API_KEY 读取。
        使用 openai Python SDK 的 base_url 参数指向第三方服务。
        """
        ...

class MockLLM(LLMInterface):
    """测试用 Mock 实现，返回预定义响应"""
    ...
```

> **说明**：统一使用 `OpenAICompatibleLLM` 一个实现类，通过 `base_url` 指向不同的 API 服务端点。
> 所有兼容 OpenAI `/v1/chat/completions` 协议的服务（包括第三方中转服务）均可直接使用。

### 6.3 配置

```python
@dataclass
class LLMConfig:
    provider: str = "openai_compatible"  # openai_compatible（兼容 OpenAI API 的第三方服务）
    base_url: str = ""                   # API 端点 URL（从环境变量 LLM_BASE_URL 读取）
    model: str = "gpt-4o-mini"           # 具体模型名
    temperature: float = 0.3             # 生成温度
    max_tokens: int = 4000               # 最大 token 数
    retry_count: int = 3                 # JSON 解析失败重试次数
    api_key_env: str = "LLM_API_KEY"     # API key 环境变量名
```

> **安全说明**：`base_url` 和 API key 不硬编码在代码中，通过环境变量或 `.env` 文件配置。

---

## 7. 预留接口

### 7.1 BGE Embedding Reranking 接口

```python
class EmbeddingReranker(ABC):
    """Embedding 重排序接口（预留）"""
    
    @abstractmethod
    def encode(self, texts: list[str]) -> list[list[float]]:
        """将文本列表编码为 embedding 向量"""
    
    @abstractmethod
    def rerank(self, query: str, documents: list[str], 
               top_k: int = 10) -> list[tuple[int, float]]:
        """
        对文档列表按与 query 的相关性重排序。
        返回 [(doc_index, score), ...] 按 score 降序。
        """

class BGEReranker(EmbeddingReranker):
    """BGE Embedding 实现（预留，暂不实现）"""
    def __init__(self, model_name: str = "BAAI/bge-reranker-v2-m3"):
        raise NotImplementedError("BGE Reranker 将在后续版本实现")

class NoopReranker(EmbeddingReranker):
    """空实现，不做重排序，直接返回原始顺序"""
    def encode(self, texts):
        return [[0.0]] * len(texts)
    
    def rerank(self, query, documents, top_k=10):
        return [(i, 1.0) for i in range(min(top_k, len(documents)))]
```

### 7.2 PageRank 接口

```python
class GraphRanker(ABC):
    """图排序接口（预留）"""
    
    @abstractmethod
    def rank(self, adjacency: dict[str, list[str]], 
             weights: dict[str, float] | None = None) -> dict[str, float]:
        """
        对图中节点进行排序。
        返回 {node_id: rank_score}。
        """

class PageRanker(GraphRanker):
    """PageRank 实现（预留，暂不实现）"""
    def rank(self, adjacency, weights=None):
        raise NotImplementedError("PageRank 将在后续版本实现")

class NoopRanker(GraphRanker):
    """空实现，返回均匀分数"""
    def rank(self, adjacency, weights=None):
        n = len(adjacency)
        return {node: 1.0 / n for node in adjacency} if n > 0 else {}
```

---

## 8. 输出规范：query_tasks.json

### 8.1 顶层结构

```json
{
  "schema_version": "0.4.0",
  "paper_id": "10.1101_2020.05.04.075119",
  "source_file": "sample_plan.json",
  "generated_at": "2026-03-26T18:00:00+08:00",
  "generation_meta": {
    "engine_version": "0.2.0",
    "llm_config": {
      "provider": "openai",
      "model": "gpt-4o-mini",
      "temperature": 0.3
    },
    "config": {
      "max_depth": 2,
      "distance_threshold": 0.6,
      "certainty_threshold": 0.15,
      "tfidf_max_features": 500,
      "keyword_top_k": 8,
      "max_keyword_queries": 1,
      "max_semantic_queries": 1
    },
    "stats": {
      "total_query_trees": 10,
      "total_subtasks": 85,
      "total_queries": 170,
      "l1_count": 62,
      "l2_count": 23,
      "llm_calls": 20,
      "avg_queries_per_seed": 17.0
    }
  },
  "query_trees": [ ... ]
}
```

### 8.2 单个查询树结构

```json
{
  "seed_id": "seed_003",
  "main_query": "How does combining latency-reversing agents with type I interferons enhance NK-mediated killing of HIV-1-reactivating T-cells, and what are the mechanistic and practical limitations of this approach?",
  "query_style": "multi_hop_reasoning",
  "subtasks": [
    {
      "subtask_id": "seed_003_L1_01",
      "level": 1,
      "parent_id": null,
      "eu_alignment": ["claim_1"],
      "cluster_id": 0,
      "description": "Investigate evidence for LRA + IFN combination therapy enhancing immune-mediated HIV elimination",
      "ref_ids": ["ref_27", "ref_28", "ref_29", "ref_56"],
      "queries": [
        {
          "query_id": "seed_003_L1_01_kw1",
          "query_type": "keyword",
          "query_text": "Panobinostat IFN-alpha NK ADCC HIV-1 elite controllers",
          "generator": "llm"
        },
        {
          "query_id": "seed_003_L1_01_sem1",
          "query_type": "semantic",
          "query_text": "How do type I interferons enhance antibody-dependent cellular cytotoxicity against HIV-infected cells during latency reversal?",
          "generator": "llm"
        }
      ],
      "cluster_certainty": {
        "mean": 0.42,
        "min": 0.28,
        "outlier_ref_ids": []
      }
    }
  ],
  "tree_stats": {
    "total_subtasks": 5,
    "l1_count": 3,
    "l2_count": 2,
    "total_queries": 10,
    "keyword_queries": 5,
    "semantic_queries": 5,
    "total_refs_covered": 15,
    "refs_in_l1": 12,
    "refs_in_l2": 3
  }
}
```

### 8.3 字段说明

#### 查询树级别

| 字段 | 类型 | 说明 |
|------|------|------|
| `seed_id` | `str` | 对应的种子 ID |
| `main_query` | `str` | LLM 生成的主查询（用户问题） |
| `query_style` | `str` | 查询风格（见下表） |
| `subtasks` | `list[dict]` | 子任务列表 |
| `tree_stats` | `dict` | 查询树统计摘要 |

**query_style 映射**：

| strategy_tags 包含 | query_style |
|-------------------|-------------|
| `full_coverage` | `comprehensive_review` |
| `core_node` | `focused_deep_dive` |
| `argument_chain` | `multi_hop_reasoning` |
| `cross_dimension` | `cross_domain_synthesis` |
| `single_dimension` | `dimension_focused` |
| `knowledge_boundary` | `exploratory_boundary` |

若 `strategy_tags` 包含多个标签，取第一个标签对应的风格。

#### 子任务级别

| 字段 | 类型 | 说明 |
|------|------|------|
| `subtask_id` | `str` | 子任务唯一标识，格式 `{seed_id}_L{level}_{seq}` |
| `level` | `int` | 层级（1 或 2，受 max_depth 限制） |
| `parent_id` | `str?` | 父子任务 ID（L1 为 null，L2 指向其 L1 父节点） |
| `eu_alignment` | `list[str]` | 对齐的 EU 节点 ID 列表 |
| `cluster_id` | `int` | 所属簇编号 |
| `description` | `str` | 子任务描述（LLM 生成） |
| `ref_ids` | `list[str]` | 该子任务应覆盖的引用 ID 列表 |
| `queries` | `list[dict]` | 查询词列表 |
| `cluster_certainty` | `dict` | 簇确定性统计 |

#### 查询级别

| 字段 | 类型 | 说明 |
|------|------|------|
| `query_id` | `str` | 查询唯一标识 |
| `query_type` | `str` | `keyword` 或 `semantic` |
| `query_text` | `str` | 查询文本 |
| `generator` | `str` | `llm` |

### 8.4 输出路径

```
sft_pipeline/sft/{paper_id}/query_tasks.json
```

---

## 9. 类接口设计

### 9.1 PlannerEngine（主入口）

```python
class PlannerEngine:
    def __init__(self, config: PlannerConfig | None = None,
                 llm: LLMInterface | None = None,
                 reranker: EmbeddingReranker | None = None,
                 graph_ranker: GraphRanker | None = None):
        """
        初始化引擎。
        若 llm 为 None，根据 config.llm_config 自动创建。
        若 reranker 为 None，使用 NoopReranker。
        若 graph_ranker 为 None，使用 NoopRanker。
        """

    def plan(self, sample_plan: dict, enriched_bundle: dict) -> dict:
        """
        接收 sample_plan dict 和 enriched_bundle dict，
        返回 query_tasks dict。
        主流程：遍历种子 → 分簇 → 生成查询 → 组装输出
        """

    def plan_file(self, input_dir: Path, output_path: Path | None = None) -> Path:
        """
        文件级接口：读取 sample_plan.json 和 enriched_bundle.json，
        写出 query_tasks.json。
        若 output_path 为 None，默认写入同目录下 query_tasks.json。
        """

    def _process_seed(self, seed: dict, ref_contexts: dict[str, str]) -> dict:
        """
        处理单个种子：分簇 → 生成主查询 → 构建子任务 → 返回查询树。
        ref_contexts: {ref_id: feature_text} 映射
        """
```

### 9.2 ReferenceClustering

```python
class ReferenceClustering:
    def __init__(self, config: PlannerConfig):
        """初始化分簇器"""

    def cluster(self, refs: list[dict], ref_contexts: dict[str, str],
                eu_nodes: list[dict]) -> ClusterResult:
        """
        对引用列表执行分簇。
        
        返回 ClusterResult，包含：
        - clusters: list[Cluster]，每个 Cluster 包含 ref_ids, eu_alignment, certainty_scores
        - outliers: list[str]，低确定性引用的 ref_id 列表
        - tfidf_matrix: 用于后续关键词提取
        - feature_names: TF-IDF 特征名列表
        """

    def _compute_certainty(self, ref_index: int, tfidf_matrix, 
                           cluster_labels: list[int]) -> float:
        """计算单个引用的分簇确定性分数"""
```

### 9.3 KeywordQueryBuilder

```python
class KeywordQueryBuilder:
    def __init__(self, config: PlannerConfig):
        """初始化关键词上下文提供器"""

    def get_cluster_top_keywords(self, cluster_ref_ids: list[str], 
                                 ref_id_order: list[str], tfidf_matrix, 
                                 feature_names: list[str], top_k: int = 8) -> list[str]:
        """
        获取簇的 top-k 关键词，用于 LLM prompt 上下文。
        """
```

### 9.4 PlannerConfig

```python
@dataclass
class PlannerConfig:
    # 分簇参数
    distance_threshold: float = 0.6       # 层次聚类距离阈值
    certainty_threshold: float = 0.15     # L1/L2 分层的确定性阈值
    tfidf_max_features: int = 500         # TF-IDF 最大特征数
    tfidf_ngram_range: tuple[int, int] = (1, 2)  # TF-IDF n-gram 范围
    
    # 查询生成参数（v0.2.0 更新）
    max_depth: int = 2                    # 最大查询树深度
    keyword_top_k: int = 8               # 提供给 LLM prompt 的上下文关键词数（从 5 增至 8）
    max_keyword_queries: int = 1          # 每个子任务最大关键词查询数（从 3 改为 1）
    max_semantic_queries: int = 1         # 每个子任务最大语义查询数（从 2 改为 1）
    
    # LLM 配置
    llm_config: LLMConfig = field(default_factory=LLMConfig)
```

---

## 10. Prompt 设计

### 10.1 主查询生成 Prompt

```
System: You are a research assistant that formulates deep research questions.

User:
Given the following cognitive structure from a scientific paper, generate a 
natural research question that a user would ask a deep research agent.

## Cognitive Nodes:
{for each eu_node: dimension, text, confidence}

## Query Style: {query_style}
- comprehensive_review: Generate a broad, review-style question
- focused_deep_dive: Generate a focused question about the core claim
- multi_hop_reasoning: Generate a question requiring multi-step reasoning
- cross_domain_synthesis: Generate a question connecting different domains
- dimension_focused: Generate a question focused on one specific aspect
- exploratory_boundary: Generate a question exploring unknowns and limitations

## Requirements:
- The question should be specific enough to guide literature search
- The question should naturally cover the main cognitive dimensions
- Output ONLY the question text, nothing else
```

### 10.2 批量查询生成 Prompt（v0.2.0 重构）

```
System: You are a search query planner for academic research.
        You output ONLY valid JSON — no markdown, no commentary.

User:
I am researching the following question:
"{main_query}"

I have decomposed this into subtasks. For each subtask, generate TWO types of
search queries:

1. keyword_query: A concise combination of 3-6 specific academic terms that
   would work well in Google Scholar or PubMed. Use precise terminology: gene
   names, protein names, drug names, pathway names, assay names, cell types.
   Do NOT use generic words like "cells", "study", "analysis", "treatment".
   Good: "Panobinostat HDAC inhibitor NK ADCC HIV latency reversal"
   Bad:  "hiv dependent cellular cellular cytotoxicity"

2. semantic_query: A natural language question (10-25 words) capturing the
   conceptual essence of the subtask.

For subtasks marked needs_reflection=true, also generate one reflection query
from a completely different angle.

## Subtasks:
{for each subtask:
  - subtask_id
  - EU context
  - Cluster keywords (TF-IDF top terms, bigram priority)
  - Reference titles (up to 3)
  - needs_reflection: true/false
  - Outlier context (if needs_reflection)
}

## Output Format (JSON):
{
  "subtasks": [
    {
      "subtask_id": "...",
      "description": "one-sentence description",
      "keyword_queries": ["concise 3-6 term academic keyword combination"],
      "semantic_queries": ["natural language question 10-25 words"],
      "reflection_queries": ["different angle — only when needs_reflection=true"]
    }
  ]
}

## Requirements:
- keyword_queries: exactly 1 entry, 3-6 specific academic terms, NO generic words
- semantic_queries: exactly 1 entry, natural language question (10-25 words)
- reflection_queries: exactly 1 entry only when needs_reflection=true; else []
- Do NOT use specific paper titles or DOIs
```

---

## 11. 真实数据推演

基于 `sample_plan.json`（paper_id: 10.1101_2020.05.04.075119）的真实数据：

**v0.2.0 实测结果（10 个种子）**：

| 指标 | v0.1.0（旧） | v0.2.0（新） | 变化 |
|------|------------|------------|------|
| 总查询数 | 528 | ~220 | -58% |
| 每簇查询数 | ~4.7 | 2 | -57% |
| keyword 质量 | 词袋碎片 | LLM 精准术语 | 大幅提升 |
| LLM 调用次数 | 20 | 20 | 不变 |
| TF-IDF 输入 | citation_context | title + abstract | 信息量提升 |

**改进前 keyword 示例**（seed_001_L1_00）：
```
hiv dependent cellular cellular cytotoxicity   ← 词序混乱、重复
the cells hiv dependent cellular               ← 带冠词、无意义
```

**改进后 keyword 示例**（预期）：
```
Panobinostat IFN-alpha NK ADCC HIV-1 elite controllers   ← 精准学术术语
```

**以 seed_003 为例**（core_node + argument_chain，5 EU，15 引用）：

| 步骤 | 操作 | 预期结果 |
|------|------|---------|
| 主查询生成 | LLM 从 5 个 EU 文本提炼问题 | 1 个多跳推理问题 |
| 引用分簇 | TF-IDF（title+abstract）+ 层次聚类 | 预计 3~4 个簇（质量更好） |
| EU 对齐 | 簇与 EU 对齐 | claim_1 簇、mechanism_1 簇、boundary_1 簇 |
| 确定性评估 | 计算每个引用的 certainty | 预计 2~3 个低确定性引用 |
| L1 子任务 | 3~4 个 L1 子任务 | 每个 **2 条查询**（1 kw + 1 sem） |
| L2 子任务 | 1~2 个 L2 子任务 | 每个 1 条反思查询 |

---

## 12. CLI 入口

```bash
# 单篇处理
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119

# 批量处理
python -m sft_pipeline.module03_planner_agent \
    --batch

# 自定义配置
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --max_depth 3 \
    --distance_threshold 0.5 \
    --llm_provider openai \
    --llm_model gpt-4o-mini

# 使用 Mock LLM（测试模式，不实际调用 API）
python -m sft_pipeline.module03_planner_agent \
    --paper_id 10.1101_2020.05.04.075119 \
    --mock_llm
```

**终端输出格式**：
```
[OK] 10.1101_2020.05.04.075119 → query_tasks.json
     Trees: 32 | Subtasks: 85 (L1=62, L2=23)
     Queries: 210 (keyword=130, semantic=80)
     LLM calls: 64 | Avg queries/seed: 6.6
────────────────────────────────────────
Total: 1 paper planned
```

---

## 13. 测试策略

### 13.1 单元测试

| 测试文件 | 覆盖范围 |
|---------|---------|
| `test_clustering.py` | 分簇算法：空输入、单引用、全相同标题、确定性分数计算 |
| `test_engine.py` | 端到端：输入 sample_plan + enriched_bundle → 验证 query_tasks 字段完整性 |

### 13.2 关键断言

- 每个查询树至少有一个 L1 子任务
- `subtask_id` 全局唯一
- `query_type` 只能是 `keyword` 或 `semantic`
- `generator` 只能是 `llm`
- L2 子任务的 `parent_id` 必须指向一个存在的 L1 子任务
- 所有种子中的引用都被至少一个子任务覆盖（`ref_ids` 并集 = 种子的全部引用）
- `level` 不超过 `max_depth`
- Mock LLM 模式下不发起任何网络请求

### 13.3 真实数据回归测试

使用 `sft_pipeline/sft/10.1101_2020.05.04.075119/sample_plan.json` 作为测试输入：
- 验证产出 32 个查询树
- 验证 knowledge_boundary 种子的 `query_style` 为 `exploratory_boundary`
- 验证分簇结果的合理性（同一簇内引用的标题应有语义关联）
- 验证 L2 子任务确实包含低确定性引用

---

## 14. 模块间接口约定

### 14.1 对上游（Module 02）的依赖

主要依赖 `sample_plan.json` 的结构化字段。
额外依赖 `enriched_bundle.json` 中的 `references[].title` 和 `references[].abstract`。

Module 02 承诺的字段（Module 03 直接消费）：

| 字段 | 保证 |
|------|------|
| `seeds[].seed_id` | str，全局唯一 |
| `seeds[].eu_nodes` | list[dict]，至少 1 个元素 |
| `seeds[].references` | list[dict]，至少 1 个元素 |
| `seeds[].strategy_tags` | list[str]，非空 |
| `seeds[].granularity` | coarse / medium / fine |
| `seeds[].boundary_signals` | list[str]，可能为空 |

### 14.2 对下游（Module 04）的承诺

| 字段 | 保证 |
|------|------|
| `query_trees[].seed_id` | str，对应 sample_plan 中的 seed_id |
| `query_trees[].main_query` | str，非空 |
| `query_trees[].subtasks` | list[dict]，至少 1 个元素 |
| `query_trees[].subtasks[].queries` | list[dict]，至少 1 个元素 |
| `query_trees[].subtasks[].queries[].query_type` | keyword 或 semantic |
| `query_trees[].subtasks[].queries[].query_text` | str，非空 |
| `query_trees[].subtasks[].ref_ids` | list[str]，可能为空（L2 反思子任务） |

---

## 15. 可扩展性设计

### 15.1 新增 LLM 提供商

实现 `LLMInterface` 接口 → 在 `LLMConfig` 中注册 → 自动可用。无需修改核心逻辑。

### 15.2 启用 BGE Embedding Reranking

实现 `BGEReranker` 类 → 传入 `PlannerEngine` 构造函数 → 分簇时自动使用 embedding 相似度替代 TF-IDF。

```python
reranker = BGEReranker(model_name="BAAI/bge-reranker-v2-m3")
engine = PlannerEngine(config=config, reranker=reranker)
```

### 15.3 启用 PageRank

实现 `PageRanker` 类 → 传入 `PlannerEngine` 构造函数 → 分簇和关键词排序时自动使用 PageRank 权重。

```python
ranker = PageRanker(damping=0.85, max_iter=100)
engine = PlannerEngine(config=config, graph_ranker=ranker)
```

### 15.4 增加查询树深度

修改 `max_depth` 参数即可支持更深的查询树。L3+ 层级的触发逻辑与 L2 相同：分簇确定性低于阈值的引用自动下沉到下一层。

### 15.5 自定义分簇算法

替换 `ReferenceClustering` 类即可。只需实现相同的 `cluster()` 接口，返回 `ClusterResult`。
