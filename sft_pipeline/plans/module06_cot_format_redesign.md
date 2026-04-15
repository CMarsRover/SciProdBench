# Module 06 CoT 格式重设计：Tree of Thought + 工具调用轨迹

> **目标**：将 `sft_data.jsonl` 中 assistant 的 `<think>` 内容从"自由段落式推理"改为"结构化工具调用轨迹 + LLM 分析"，体现真实 Deep Research 的 Tree of Thought 搜索行为。

---

## 一、最终 CoT 格式规范

### 1.1 整体结构

```
<think>
I need to answer: {main_query}

{L1 搜索轮次，每轮包含：固定骨架 + LLM 生成的 [Reflection] 或 From this search}
{L2 子搜索（如有），缩进在父 L1 之下，用 ### 标题}

## Synthesis
{LLM 生成：整合所有轮次的综合分析}
</think>

{LLM 生成：最终回答，含内联引用 [ref_XX][extra_N]}
```

### 1.2 完整格式示例

```
<think>
I need to answer: How can the combination of HDACi treatments like Panobinostat with type I IFNs enhance the immune-mediated elimination of HIV-1-reactivating CD4+ T-cells...

## Search Round 1 [claim / mechanism]
Query focus: Investigates how type I IFNs and HDAC inhibitors enhance NK-mediated ADCC in HIV-reactivating CD4+ T-cells.
Search results:
- [ref_27] "IFN-α augments natural killer-mediated antibody-dependent cellular cytotoxicity..." (supportive)
  Context: "Type I IFNs increase the potency of NK cells to eliminate HIV-1-infected cells ex vivo..."
  Abstract: IFN-α prestimulation significantly augments ADCC lysis of HIV-1-infected target cells...
- [ref_28] "NK cell lysis of HIV-1-infected autologous CD4 primary T cells..." (supportive)
  Abstract: PDC-stimulated NK lysis was dependent upon MHC class I downregulation...
- [ref_58] "Histone Deacetylase Inhibitors Enhance CD4 T Cell Susceptibility to NK Cell Killing but Reduce NK Cell Function" (contrastive)
  Abstract: HDACi impaired NK function, reducing degranulation and killing capacity...
- [extra_1] "Innate Immune Activity Correlates with CD4 T Cell-Associated HIV-1..."
  Abstract: NK cell responses are correlated with HIV-1 DNA levels during panobinostat...

[Reflection] {LLM 生成：本轮结果揭示了 IFN-α 增强 NK-ADCC [ref_27][ref_28]，但 HDACi 矛盾地抑制 NK 功能 [ref_58]。部分关键参考文献（ref_34, ref_44）置信度偏低，需要深入搜索。}

  ### Search Round 1.1 (Drill-down) [assumption / boundary / claim]
  Query focus: Supplementary search for outlier references in seed_001_L1_05
  Search results:
  - [ref_34] "Hepatitis C therapy with interferon-α and ribavirin reduces the CD4 cell count..." (supportive)
    Context: "Administration of pegylated IFN-α2a or -α2b in combination with ART..."
  - [ref_44] "Treatment of HIV-Infected Individuals with Panobinostat Results in Increased Numbers of Regulatory T Cells..." (derivative)
    Abstract: Panobinostat has multiple effects on innate and adaptive immune responses...
  - [extra_8] "Breaking the Silence: Regulation of HIV Transcription and Latency..."
    Abstract: Current approaches are primarily focused on permanent silencing or reactivating HIV-1 gene expression...

  From this drill-down: {LLM 生成：L2 补充搜索揭示了 Panobinostat 对调节性 T 细胞的影响 [ref_44]，以及 IFN-α 联合 ART 的临床证据 [ref_34]。}

## Search Round 2 [assumption / contrast / evidence]
Query focus: Examines transcriptional changes induced by Panobinostat versus Vorinostat...
Search results:
- [ref_38] "..." (derivative)
  Abstract: ...
- [extra_4] "..."
  Abstract: ...

From this search: {LLM 生成：本轮发现...}

## Search Round 3 [mechanism]
...

## Synthesis
{LLM 生成：整合所有搜索轮次的综合分析，含引用}
</think>

{LLM 生成：最终回答，含内联引用}
```

### 1.3 格式规则

| 元素 | 来源 | 格式 |
|------|------|------|
| `## Search Round N [dim1 / dim2]` | pipeline 生成 | L1 用 `##`，N 为全局递增序号 |
| `### Search Round N.M (Drill-down) [dim]` | pipeline 生成 | L2 用 `###`，N 为父 L1 序号，M 从 1 开始 |
| `Query focus: ...` | `subtask.description` | pipeline 生成 |
| `Search results:` 列表 | `ref_judgments` + `extra_hits` | pipeline 生成 |
| `[Reflection]` 段落 | **LLM 生成** | 仅在该 L1 有 L2 子搜索时出现；内容基于搜索结果本身推理，不提及置信度数据 |
| `From this search:` / `From this drill-down:` | **LLM 生成** | 每轮末尾的小结 |
| `## Synthesis` | **LLM 生成** | 最终综合分析 |
| 最终回答 | **LLM 生成** | `</think>` 之后 |

### 1.4 `[Reflection]` 触发条件

- 当 L1 subtask 有对应的 L2 子搜索时，pipeline 在该 L1 的搜索结果之后插入 `[Reflection]` 占位符
- `[Reflection]` 的内容由 LLM 生成，基于搜索结果本身推理（如"results are insufficient / need more specific evidence"），**不提及置信度分数或 outlier_ref_ids**，模型不知道这些内部数据
- 没有 L2 子搜索的 L1 轮次，只有 `From this search:` 小结

---

## 二、数据流变化

### 2.1 当前架构

```
judged_results.json
    → ContextBuilder.build(seed)
        → list[SearchRound]（平铺，无层级）
        → cite_map
    → build_user_prompt(main_query, search_rounds)
        → 把所有文章塞进 prompt
    → LLM.generate(prompt)
        → 自由生成完整 <think>...</think> + 最终回答
    → formatter.build_entry(generated_content)
        → sft_data.jsonl
```

### 2.2 新架构

```
judged_results.json
    → ContextBuilder.build(seed)
        → list[SearchRound]（含 level、parent_id、query_text、has_drilldown 字段）
        → cite_map
    → build_search_trace(main_query, search_rounds)
        → trace_skeleton（固定骨架文本，含 [Reflection]/From this search 占位符）
    → build_analysis_prompt(trace_skeleton)
        → 让 LLM 填写占位符的 prompt
    → LLM.generate(analysis_prompt)
        → llm_output（只含分析段落 + Synthesis + 最终回答）
    → assemble_content(trace_skeleton, llm_output)
        → 完整 assistant content（<think>...</think> + 最终回答）
    → formatter.build_entry(assembled_content)
        → sft_data.jsonl
```

---

## 三、代码变更详情

### 3.1 [`builder.py`](sft_pipeline/module06_synthesizer_agent/builder.py)

**变更：`SearchRound` dataclass 增加字段**

```python
@dataclass
class SearchRound:
    round_index: int          # 全局递增，L1 和 L2 共享序号空间（用于显示）
    subtask_id: str
    description: str
    eu_dimensions: list[str]
    articles: list[ArticleEntry]
    # 新增字段
    level: int                # 1 = L1，2 = L2
    parent_id: Optional[str]  # L2 的父 subtask_id，L1 为 None
    query_text: str           # 来自 subtask.queries[0].query_text，为空时降级用 description
    has_drilldown: bool       # 该 L1 是否有对应的 L2 子搜索（pipeline 后处理填充）
    drilldown_rounds: list["SearchRound"]  # L2 子搜索列表（pipeline 后处理填充）
    l1_index: int             # L1 的显示序号（如 Round 1, Round 2...）
    l2_index: int             # L2 在父 L1 下的序号（如 1.1, 1.2...）
```

**变更：`ContextBuilder.build()` 返回树形结构**

```python
def build(self, seed: dict) -> tuple[list[SearchRound], dict[str, ArticleEntry]]:
    """
    返回：
    - search_rounds: 只包含 L1 SearchRound，每个 L1 的 drilldown_rounds 字段含其 L2 子搜索
    - cite_map: 全局 cite_key → ArticleEntry 映射
    """
```

内部逻辑：
1. 第一遍遍历：构建所有 subtask 的 SearchRound（含 L1 和 L2）
2. 第二遍后处理：将 L2 挂载到对应 L1 的 `drilldown_rounds`，设置 `has_drilldown`
3. 返回只含 L1 的列表（L2 通过 `drilldown_rounds` 访问）

**变更：`_build_ref_entry()` 读取 `queries` 字段**

```python
# 从 subtask.queries[0].query_text 获取实际搜索词
query_text = ""
queries = subtask.get("queries", [])
if queries:
    query_text = queries[0].get("query_text", "") or description
else:
    query_text = description  # 降级
```

---

### 3.2 [`prompts.py`](sft_pipeline/module06_synthesizer_agent/prompts.py)

**完全重写，新增两个核心函数：**

#### `build_search_trace(main_query, search_rounds) -> str`

生成固定骨架文本（pipeline 确定性生成），格式如下：

```
<think>
I need to answer: {main_query}

## Search Round 1 [dim1 / dim2]
Query focus: {description}
Search results:
- [ref_27] "..." (supportive)
  Context: "..."
  Abstract: ...
- [extra_1] "..."
  Abstract: ...

[REFLECTION_PLACEHOLDER_1]

  ### Search Round 1.1 (Drill-down) [dim]
  Query focus: {l2_description}
  Search results:
  - [ref_34] "..." (supportive)
    Context: "..."
  - [extra_8] "..."
    Abstract: ...

  [DRILLDOWN_SUMMARY_PLACEHOLDER_1_1]

[ROUND_SUMMARY_PLACEHOLDER_1]

## Search Round 2 [dim]
...

[ROUND_SUMMARY_PLACEHOLDER_2]

## Synthesis
[SYNTHESIS_PLACEHOLDER]
</think>

[FINAL_ANSWER_PLACEHOLDER]
```

注意：
- 有 L2 子搜索的 L1：插入 `[REFLECTION_PLACEHOLDER_N]` + L2 内容 + `[DRILLDOWN_SUMMARY_PLACEHOLDER_N_M]`，**不插入** `[ROUND_SUMMARY_PLACEHOLDER_N]`（因为 L2 之后才是本 L1 的总结）
- 没有 L2 子搜索的 L1：只插入 `[ROUND_SUMMARY_PLACEHOLDER_N]`

#### `build_analysis_prompt(main_query, trace_skeleton) -> str`

生成让 LLM 填写占位符的 prompt（**全英文**）：

```python
SYSTEM_PROMPT = """\
You are a rigorous scientific researcher conducting a deep literature review.
You have already executed a series of literature searches (the search trace is provided).
Your task is to fill in the analytical sections of the research trace.

CRITICAL RULES:
1. Fill in EACH placeholder marked as [REFLECTION_PLACEHOLDER_N], [DRILLDOWN_SUMMARY_PLACEHOLDER_N_M],
   [ROUND_SUMMARY_PLACEHOLDER_N], [SYNTHESIS_PLACEHOLDER], and [FINAL_ANSWER_PLACEHOLDER].
2. [REFLECTION_PLACEHOLDER_N]: Based on the search results above it, explain what is still unclear
   or insufficient, and why a deeper search is needed. Reference specific papers by cite key.
   Do NOT mention confidence scores or internal metrics — reason only from the content of the papers.
3. [DRILLDOWN_SUMMARY_PLACEHOLDER_N_M]: Summarize what the drill-down search revealed.
   Start with "From this drill-down: ..."
4. [ROUND_SUMMARY_PLACEHOLDER_N]: Summarize key findings from this search round.
   Start with "From this search: ..."
5. [SYNTHESIS_PLACEHOLDER]: Integrate findings from ALL search rounds into a coherent synthesis.
6. [FINAL_ANSWER_PLACEHOLDER]: Write the complete, well-cited final answer to the research question.
7. Every factual claim MUST be followed by citation keys in square brackets, e.g. [ref_27] or [extra_1].
8. Only cite papers that explicitly appear in the search results. Do NOT fabricate citations.
"""

def build_analysis_prompt(main_query: str, trace_skeleton: str) -> str:
    return (
        f"Research Question: {main_query}\n\n"
        "Below is your literature search trace. "
        "Fill in each placeholder with the appropriate analytical content.\n\n"
        f"{trace_skeleton}\n\n"
        "Now fill in all placeholders above. "
        "Output the content for each placeholder in order, "
        "keeping the placeholder marker on its own line before the content."
    )
```

---

### 3.3 [`engine.py`](sft_pipeline/module06_synthesizer_agent/engine.py)

**变更：`_process_seed()` 方法重构**

```python
def _process_seed(self, ...):
    # Step 1: 构建搜索轮次上下文（树形结构）
    search_rounds, cite_map = self._builder.build(seed)

    # Step 2: 生成固定骨架（pipeline 确定性生成）
    trace_skeleton = build_search_trace(main_query, search_rounds)

    # Step 3: 构建分析 prompt
    analysis_prompt = build_analysis_prompt(main_query, trace_skeleton)

    # Step 4: LLM 生成分析内容
    llm_output = self._generate_with_retry(analysis_prompt)

    # Step 5: 将 LLM 输出填入骨架，组装完整 assistant content
    assembled_content = self._assemble_content(trace_skeleton, llm_output)

    # Step 6: 引用验证（对 assembled_content 验证）
    validation_result = self._validator.validate(assembled_content, set(cite_map.keys()))

    # Step 7: 格式化写出
    entry = formatter.build_entry(..., generated_content=assembled_content, ...)
```

**新增：`_assemble_content(trace_skeleton, llm_output) -> str`**

将 LLM 输出（按占位符顺序的分析段落）填入骨架：

```python
def _assemble_content(self, trace_skeleton: str, llm_output: str) -> str:
    """
    策略：
    1. 解析 llm_output 中的占位符标记和对应内容
    2. 逐一替换 trace_skeleton 中的占位符
    3. 如果解析失败（LLM 未遵循格式），降级为直接拼接
    """
```

---

### 3.4 [`formatter.py`](sft_pipeline/module06_synthesizer_agent/formatter.py)

**变更较小**：`build_entry()` 的 `generated_content` 参数现在接收的是已组装好的完整 assistant content（`<think>...</think>\n\n最终回答`），无需改变接口，只需确保 `generated_content` 的格式正确。

可选：增加 `trace_skeleton` 字段到 SFT 数据条目，便于后续分析。

---

### 3.5 [`README.md`](sft_pipeline/module06_synthesizer_agent/README.md)

更新内容：
- 新增"CoT 格式规范"章节，含完整示例
- 更新"关键设计决策"章节，说明 Tree of Thought 设计
- 更新"输出格式"章节

---

### 3.6 [`tests/test_engine.py`](sft_pipeline/module06_synthesizer_agent/tests/test_engine.py)

**变更：测试数据增加新字段**

```python
MINIMAL_JUDGED = {
    "paper_id": "test_paper",
    "judged_results": [
        {
            "seed_id": "seed_001",
            "main_query": "What is the mechanism of X?",
            "query_style": "comprehensive_review",
            "subtasks": [
                {
                    "subtask_id": "seed_001_L1_00",
                    "level": 1,           # 新增
                    "parent_id": None,    # 新增
                    "description": "Investigate mechanism of X",
                    "eu_alignment": ["mechanism_1", "claim_1"],
                    "queries": [          # 新增
                        {
                            "query_id": "seed_001_L1_00_sem1",
                            "query_type": "semantic",
                            "query_text": "What is the molecular mechanism of X?",
                            "search_status": "success",
                            "result_count": 3
                        }
                    ],
                    "ref_judgments": [...],
                    "extra_hits": [...]
                },
                {
                    "subtask_id": "seed_001_L2_00",
                    "level": 2,                    # 新增
                    "parent_id": "seed_001_L1_00", # 新增
                    "description": "Supplementary search for outlier refs in L1_00",
                    "eu_alignment": ["mechanism_1"],
                    "cluster_certainty": {
                        "outlier_ref_ids": ["ref_1"]  # 新增
                    },
                    "queries": [
                        {
                            "query_text": "Detailed molecular pathway of X activation",
                            ...
                        }
                    ],
                    "ref_judgments": [...],
                    "extra_hits": [...]
                }
            ]
        }
    ]
}
```

**变更：MockLLM 响应格式（全英文，不提及置信度）**

MockLLM 的默认响应需要包含占位符填写格式：

```python
MOCK_ANALYSIS_RESPONSE = """\
[REFLECTION_PLACEHOLDER_1]
The results from Round 1 provide an overview of the mechanism, but the specific molecular triggers
remain unclear. The retrieved papers describe the pathway at a high level [ref_1], but do not
detail the exact binding interactions. A more targeted search is needed to resolve this gap.

[DRILLDOWN_SUMMARY_PLACEHOLDER_1_1]
From this drill-down: The supplementary search confirms that the mechanism involves direct
activation of the Y pathway through protein binding [ref_1].

[ROUND_SUMMARY_PLACEHOLDER_2]
From this search: X activates Y through Z-mediated signaling [ref_1].

[SYNTHESIS_PLACEHOLDER]
Integrating findings across all search rounds: The mechanism of X involves Y pathway activation,
mediated by Z [ref_1]. This is consistent with evidence from multiple independent studies.

[FINAL_ANSWER_PLACEHOLDER]
The mechanism of X involves activation of the Y pathway through Z-mediated signaling [ref_1].
This process requires specific molecular interactions that have been characterized in detail.
"""
```

---

## 四、关键设计决策

### 4.1 占位符解析策略

LLM 输出的解析有两种策略：

**策略 A（严格解析）**：要求 LLM 输出包含占位符标记，按标记分割内容
- 优点：精确，可验证
- 缺点：LLM 可能不遵循格式，需要重试

**策略 B（降级拼接）**：如果 LLM 输出不含占位符，直接将 trace_skeleton + llm_output 拼接
- 优点：鲁棒
- 缺点：格式可能不完美

**推荐**：先尝试策略 A，失败时降级到策略 B，并记录 warning。

### 4.2 L2 子搜索的缩进

L2 内容在 trace_skeleton 中用 2 个空格缩进，`###` 标题：

```
## Search Round 1 [claim / mechanism]
...（L1 内容）

[REFLECTION_PLACEHOLDER_1]

  ### Search Round 1.1 (Drill-down) [assumption / boundary]
  Query focus: ...
  Search results:
  - [ref_34] "..." (supportive)
  ...

  [DRILLDOWN_SUMMARY_PLACEHOLDER_1_1]
```

### 4.3 全局搜索轮次编号

- L1 按出现顺序编号：Round 1, Round 2, Round 3...
- L2 用父 L1 编号 + 子编号：Round 1.1, Round 2.1...
- 如果一个 L1 有多个 L2（理论上可能），则 Round 1.1, Round 1.2...

### 4.4 `query_text` 降级规则

```
优先级：subtask.queries[0].query_text > subtask.description > subtask_id
```

---

## 五、Mermaid 流程图

```mermaid
flowchart TD
    A[judged_results.json] --> B[ContextBuilder.build]
    B --> C[list of L1 SearchRound with drilldown_rounds]
    B --> D[cite_map]
    C --> E[build_search_trace]
    E --> F[trace_skeleton with PLACEHOLDERS]
    F --> G[build_analysis_prompt]
    G --> H[LLM.generate]
    H --> I[llm_output with placeholder content]
    F --> J[_assemble_content]
    I --> J
    J --> K[assembled_content: think + final answer]
    K --> L[CitationValidator.validate]
    D --> L
    L --> M[ValidationResult]
    K --> N[formatter.build_entry]
    M --> N
    D --> N
    N --> O[sft_data.jsonl entry]
```

---

## 六、实现顺序

1. **[`builder.py`](sft_pipeline/module06_synthesizer_agent/builder.py)**：最先改，因为其他模块依赖其数据结构
2. **[`prompts.py`](sft_pipeline/module06_synthesizer_agent/prompts.py)**：改 `build_search_trace()` 和 `build_analysis_prompt()`
3. **[`engine.py`](sft_pipeline/module06_synthesizer_agent/engine.py)**：改 `_process_seed()` 和新增 `_assemble_content()`
4. **[`formatter.py`](sft_pipeline/module06_synthesizer_agent/formatter.py)**：接口基本不变，确认兼容
5. **[`tests/test_engine.py`](sft_pipeline/module06_synthesizer_agent/tests/test_engine.py)**：更新测试数据和 MockLLM 响应
6. **[`README.md`](sft_pipeline/module06_synthesizer_agent/README.md)**：最后更新文档
