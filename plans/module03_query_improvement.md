# Module 03 查询质量改进计划

## 1. 问题诊断

### 1.1 Keyword 查询质量极差

**现象**：生成的 keyword 查询如 `"hiv dependent cellular cellular cytotoxicity"` 完全无法在学术搜索引擎中找到相关文献。

**根因链**：

```mermaid
graph TD
    A[engine._build_ref_contexts] -->|只取 citation_context| B[短碎片文本]
    B --> C[clustering._build_feature_text\n合并 title + citation_context]
    C --> D[TF-IDF 向量化]
    D --> E[query_builder.build\n从簇中心取 top-k 词]
    E --> F[词袋拼接成查询]
    F --> G[无语义连贯性的查询]
    
    style A fill:#f99
    style E fill:#f99
    style F fill:#f99
```

1. **输入源问题**：`engine._build_ref_contexts()` 只提取 `citation_context`（正文中引用该文献的一两句话），而 `enriched_bundle.json` 中有完整的 `title` 和 `abstract` 字段未被利用
2. **算法局限**：`KeywordQueryBuilder.build()` 将 TF-IDF top-k 词直接拼接，产出的是无语义连贯性的词袋，不是有效的搜索查询
3. **停用词不足**：`_ACADEMIC_STOPWORDS` 未覆盖领域高频但无检索价值的词

### 1.2 每簇查询数量失控

**现象**：每簇约 5 条查询（3 keyword + 2 semantic），总计 528 条。

**根因**：
- `config.max_keyword_queries = 3` 被算法严格执行
- `config.max_semantic_queries = 2` 已定义但 **从未在 engine.py 中使用**
- LLM prompt 要求 `1-2 queries`，但代码追加时无截断

---

## 2. 改进方案

### 2.1 核心设计变更

| 维度 | 改前 | 改后 |
|------|------|------|
| keyword 生成方式 | 算法（TF-IDF 词袋拼接） | **LLM 生成**，算法仅提供上下文 |
| semantic 生成方式 | LLM | LLM（不变） |
| 每簇查询数 | ~5 条（3 kw + 2 sem） | **2 条**（1 kw + 1 sem） |
| TF-IDF 输入源 | citation_context | **title + abstract** |
| TF-IDF 用途 | 直接生成查询 | **仅为 LLM prompt 提供关键词上下文** |
| LLM 调用次数/种子 | 2 次 | 2 次（不变，仍是批量 prompt） |

### 2.2 改进后的数据流

```mermaid
flowchart TD
    A[enriched_bundle.json] -->|title + abstract| B[_build_ref_contexts]
    B --> C[ReferenceClustering\nTF-IDF + 层次聚类]
    C --> D[KeywordQueryBuilder\n提取簇 top 关键词]
    D -->|关键词上下文| E[LLM Prompt]
    
    F[sample_plan.json] -->|EU nodes| G[主查询生成 - LLM]
    G -->|main_query| E
    
    E -->|批量生成| H{LLM 输出}
    H -->|1 keyword query| I[keyword 查询]
    H -->|1 semantic query| J[semantic 查询]
    H -->|reflection queries\n仅 L2| K[反思查询]
    
    I --> L[query_tasks.json]
    J --> L
    K --> L
    
    style D fill:#ffa,stroke:#333
    style E fill:#afa,stroke:#333
```

### 2.3 预期效果

| 指标 | 改前 | 改后 |
|------|------|------|
| 总查询数 | 528 | ~220 |
| 每簇查询数 | ~5 | 2 |
| keyword 质量 | 词袋碎片 | LLM 生成的专业关键词组合 |
| LLM 调用次数 | 20 | 20（不变） |

---

## 3. 逐文件修改计划

### 3.1 `engine.py` — 改进 ref_contexts 构建 + 查询组装逻辑

**文件**：`sft_pipeline/module03_planner_agent/engine.py`

#### 修改点 1：`_build_ref_contexts()` (L145-153)

改用 `title + abstract` 替代 `citation_context`：

```python
def _build_ref_contexts(self, enriched_bundle: dict) -> dict[str, str]:
    """从 enriched_bundle 构建 {ref_id: feature_text} 映射。"""
    result: dict[str, str] = {}
    for ref in enriched_bundle.get("references", []):
        rid = ref.get("ref_id", "")
        # 改用 title + abstract 作为特征文本
        title = ref.get("title", "")
        abstract = ref.get("abstract", "")
        ctx = f"{title} {abstract}".strip() if abstract else title
        if rid:
            result[rid] = ctx
    return result
```

#### 修改点 2：`_process_seed()` 中的查询组装 (L271-294)

- 移除算法生成的 keyword 查询作为最终输出
- 改为从 LLM 结果中获取 keyword 查询
- 加入 `max_keyword_queries` 和 `max_semantic_queries` 截断

```python
# 合并 LLM 结果到子任务
for st in l1_subtasks:
    sid = st["subtask_id"]
    llm_data = llm_subtasks_map.get(sid, {})
    
    st["description"] = llm_data.get("description", st["_eu_text"][:200])
    
    # 清空算法生成的 keyword 查询，改用 LLM 生成
    st["queries"] = []
    
    # 追加 LLM 生成的 keyword 查询（截断）
    max_kw = self._config.max_keyword_queries
    for i, kq in enumerate(llm_data.get("keyword_queries", [])[:max_kw]):
        st["queries"].append({
            "query_id": f"{sid}_kw{i + 1}",
            "query_type": "keyword",
            "query_text": kq,
            "generator": "llm",
        })
    
    # 追加 LLM 生成的 semantic 查询（截断）
    max_sem = self._config.max_semantic_queries
    for i, sq in enumerate(llm_data.get("semantic_queries", [])[:max_sem]):
        st["queries"].append({
            "query_id": f"{sid}_sem{i + 1}",
            "query_type": "semantic",
            "query_text": sq,
            "generator": "llm",
        })
```

#### 修改点 3：L2 子任务的查询组装 (L298-319)

同样改为从 LLM 结果获取，不再调用 `_kw_builder.build()` 生成 L2 keyword：

```python
if needs_reflection:
    reflection_queries = llm_data.get("reflection_queries", [])
    l2_kw_queries = llm_data.get("l2_keyword_queries", [])
    if reflection_queries or l2_kw_queries:
        l2_id = f"{seed_id}_L2_{st['cluster_id']:02d}"
        l2_queries = []
        
        # L2 keyword 查询
        for i, kq in enumerate(l2_kw_queries[:max_kw]):
            l2_queries.append({
                "query_id": f"{l2_id}_kw{i + 1}",
                "query_type": "keyword",
                "query_text": kq,
                "generator": "llm",
            })
        
        # L2 reflection/semantic 查询
        for i, rq in enumerate(reflection_queries[:max_sem]):
            l2_queries.append({
                "query_id": f"{l2_id}_sem{i + 1}",
                "query_type": "semantic",
                "query_text": rq,
                "generator": "llm",
            })
        # ... 组装 l2_subtask
```

### 3.2 `prompts.py` — 重构 LLM Prompt

**文件**：`sft_pipeline/module03_planner_agent/prompts.py`

#### 修改 `SEMANTIC_QUERY_USER` prompt

将 keyword 和 semantic 查询合并到同一个 prompt 中，让 LLM 同时生成两种类型：

```python
SEMANTIC_QUERY_USER = """\
I am researching the following question:
"{main_query}"

I have decomposed this into subtasks. For each subtask, generate TWO types of \
search queries:

1. **keyword_query**: A concise combination of 3-6 specific academic terms \
that would work well in Google Scholar or PubMed. Use precise terminology, \
gene names, protein names, method names, etc. Do NOT use generic words like \
"cells", "study", "analysis". Example: "Panobinostat HDAC inhibitor NK ADCC HIV latency"

2. **semantic_query**: A natural language question (10-25 words) capturing the \
conceptual essence of the subtask. Example: "How does Panobinostat treatment \
sensitize HIV-1-reactivating cells to NK-mediated killing through ADCC?"

For subtasks marked needs_reflection=true, also generate reflection queries \
that approach the topic from a different angle.

## Subtasks
{subtasks_block}

## Output Format (JSON)
{{
  "subtasks": [
    {{
      "subtask_id": "...",
      "description": "A one-sentence description of what this subtask investigates",
      "keyword_queries": ["concise keyword combination"],
      "semantic_queries": ["natural language question"],
      "reflection_queries": ["different angle query"]
    }}
  ]
}}

## Requirements
- keyword_queries: exactly 1 query of 3-6 specific academic terms (no generic words).
- semantic_queries: exactly 1 natural language question (10-25 words).
- reflection_queries: 1 query only when needs_reflection=true; otherwise [].
- Do NOT use specific paper titles or DOIs in queries.
- Use precise scientific terminology (gene names, protein names, pathway names).
"""
```

#### 修改 `format_subtasks_block()` 

增加引用标题信息，让 LLM 有更好的上下文：

```python
def format_subtasks_block(subtasks_info: list[dict]) -> str:
    lines: list[str] = []
    for st in subtasks_info:
        kw_str = ", ".join(st.get("cluster_keywords", []))
        ref_titles = "; ".join(st.get("ref_titles", [])[:3])  # 新增
        line = (
            f"- subtask_id: {st['subtask_id']}\n"
            f"  EU context: {st.get('eu_text', '')}\n"
            f"  Cluster keywords: {kw_str}\n"
            f"  Reference titles: {ref_titles}\n"  # 新增
            f"  needs_reflection: {st.get('needs_reflection', False)}"
        )
        if st.get("needs_reflection") and st.get("outlier_context"):
            line += f"\n  Outlier context: {st['outlier_context']}"
        lines.append(line)
    return "\n".join(lines)
```

### 3.3 `config.py` — 调整默认配置

**文件**：`sft_pipeline/module03_planner_agent/config.py`

```python
# ── 查询生成参数 ──
max_depth: int = 2
keyword_top_k: int = 8          # 提供给 LLM 的上下文关键词数（从 5 增加到 8）
max_keyword_queries: int = 1    # 每个子任务最大关键词查询数（从 3 改为 1）
max_semantic_queries: int = 1   # 每个子任务最大语义查询数（从 2 改为 1）
```

### 3.4 `query_builder.py` — 降级为上下文提供器

**文件**：`sft_pipeline/module03_planner_agent/query_builder.py`

`KeywordQueryBuilder` 不再直接生成查询，而是为 LLM prompt 提供关键词上下文。保留 `get_cluster_top_keywords()` 方法，删除或标记废弃 `build()` 方法。

主要变更：
- `build()` 方法标记为 `@deprecated`，或直接删除
- `get_cluster_top_keywords()` 增加 `top_k` 参数到 8，提供更丰富的上下文
- 扩充 `_ACADEMIC_STOPWORDS`，增加领域通用词

```python
_ACADEMIC_STOPWORDS = {
    # 原有
    "study", "analysis", "result", "results", "method", "methods",
    "approach", "using", "based", "effect", "effects", "role",
    "new", "novel", "recent", "review", "research", "paper",
    "showed", "shown", "found", "suggest", "suggests", "suggested",
    "important", "significant", "significantly", "however", "therefore",
    "conclusion", "conclusions", "introduction", "discussion",
    "figure", "table", "supplementary", "data", "model",
    # 新增：领域通用词
    "cells", "cell", "specific", "induced", "dependent",
    "treatment", "expression", "activity", "function", "response",
    "associated", "increased", "decreased", "compared", "observed",
    "levels", "showed", "demonstrated", "investigated", "examined",
    "patients", "samples", "group", "groups", "control",
    "protein", "proteins", "gene", "genes",  # 太通用
}
```

### 3.5 `clustering.py` — 改进特征文本构建

**文件**：`sft_pipeline/module03_planner_agent/clustering.py`

`_build_feature_text()` 函数已经合并了 `title + citation_context`，但由于 `engine._build_ref_contexts()` 现在传入的是 `title + abstract`，需要避免 title 重复：

```python
def _build_feature_text(ref: dict, ref_context: str) -> str:
    """合并引用标题和上下文作为分簇特征文本。
    
    ref_context 现在是 title + abstract（来自 engine._build_ref_contexts）。
    为避免 title 重复，直接使用 ref_context。
    """
    title = ref.get("title", "")
    # 如果 ref_context 已包含 title，直接用 ref_context
    if title and ref_context.startswith(title):
        return ref_context
    return f"{title} {ref_context}".strip()
```

### 3.6 `engine.py` — 传递引用标题到 prompt

在 `_process_seed()` 构建 `subtasks_info` 时，增加引用标题信息：

```python
# 在构建 subtasks_info 时增加 ref_titles
refs_by_id = {r["ref_id"]: r for r in refs}
for st in l1_subtasks:
    ref_titles = [
        refs_by_id[rid].get("title", "")
        for rid in st["ref_ids"]
        if rid in refs_by_id
    ]
    subtasks_info.append({
        "subtask_id": st["subtask_id"],
        "eu_text": st["_eu_text"],
        "cluster_keywords": st["_cluster_keywords"],
        "ref_titles": ref_titles[:3],  # 新增：最多 3 个标题
        "needs_reflection": st["_needs_reflection"],
        "outlier_context": outlier_context,
    })
```

---

## 4. 改进前后对比示例

### seed_001_L1_00 的查询

**改前**（5 条，keyword 质量差）：
```
[keyword |algorithm] hiv dependent cellular cellular cytotoxicity
[keyword |algorithm] the cells hiv dependent cellular
[keyword |algorithm] hiv cellular cytotoxicity specific dependent cellular
[semantic|llm      ] Role of type I interferons in sensitizing HIV-1-reactivating T-cells to NK-mediated cytotoxicity
[semantic|llm      ] Impact of Panobinostat and IFN-alpha co-treatment on antibody-dependent cellular cytotoxicity in HIV-1-reactivating cells
```

**改后**（2 条，keyword 由 LLM 生成）：
```
[keyword |llm] Panobinostat IFN-alpha NK ADCC HIV-1 elite controllers
[semantic|llm] How do type I interferons enhance NK-mediated ADCC against HIV-1-reactivating T-cells treated with Panobinostat?
```

---

## 5. 修改文件清单

| 文件 | 修改类型 | 关键变更 |
|------|---------|---------|
| `engine.py` | 重构 | `_build_ref_contexts` 改用 title+abstract；查询组装改用 LLM 结果；加入截断逻辑；传递 ref_titles |
| `prompts.py` | 重构 | prompt 合并 keyword+semantic 生成；`format_subtasks_block` 增加 ref_titles |
| `config.py` | 参数调整 | `max_keyword_queries=1`, `max_semantic_queries=1`, `keyword_top_k=8` |
| `query_builder.py` | 降级 | `build()` 废弃；扩充停用词；保留 `get_cluster_top_keywords()` |
| `clustering.py` | 小改 | `_build_feature_text` 避免 title 重复 |
| `tests/test_engine.py` | 更新 | 适配新的查询结构和数量 |
| `plans/module03_design.md` | 更新 | 反映新的设计决策 |

---

## 6. 风险与注意事项

1. **LLM 输出格式变更**：prompt 现在要求 `keyword_queries` 字段（原来没有），需要确保 JSON 解析兼容
2. **分簇质量也会提升**：`_build_ref_contexts` 改用 abstract 后，TF-IDF 分簇的质量也会提升（abstract 比 citation_context 信息量大得多）
3. **向后兼容**：`query_tasks.json` 的 schema 不变（仍是 `query_type: keyword/semantic`），但 `generator` 字段从 `algorithm` 变为 `llm`
4. **LLM 调用次数不变**：仍是每种子 2 次（主查询 1 次 + 批量子任务查询 1 次）
