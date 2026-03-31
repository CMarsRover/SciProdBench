# Module 06 设计文档：严谨溯源合成智能体 (Grounded Synthesizer Agent)

> **版本**：v0.2.0 | **Pipeline 位置**：Module 05 → **Module 06** → SFT 训练数据

---

## 1. 模块职责

Module 06 是 SFT Pipeline 的**最终合成层**，负责将 Module 05 输出的 `judged_results.json` 转化为高质量的 SFT 训练数据。

**核心范式**：模拟 Deep Research 过程。模型在 CoT 中扮演一个"研究者"，通过不断搜索、阅读文献、思考、再搜索的迭代过程，最终合成出有溯源的回答。

**关键约定**：
- **一个 seed = 一条 SFT 数据**：每个 seed 的 `main_query` 作为用户问题
- **模型不知道 EU 节点的内容**：EU 节点的 `text` 字段是希望模型生成的内容，不暴露给模型；EU 节点类型（`aligned_eu_ids` 中的维度前缀如 `mechanism`、`claim`）仅用于内部分组，可作为搜索方向提示
- **模型视角是"搜索者"**：模型看到的是通过 subquery 搜索到的一系列文章，不知道这些文章的具体来源（是 Core_Must_Find 还是 extra_hit）
- **结构化 CoT**：CoT 体现"决定搜索什么 → 阅读结果 → 提炼认知 → 决定下一步搜索"的迭代思考
- **强制溯源**：每个论断必须标注 `[ref_XX]` 或 `[extra_N]`，引用 ID 必须有效
- **英文 LLM 对话**：所有 Prompt 和 LLM 交互均使用英文

---

## 2. 核心范式：模拟搜索过程的 CoT

### 2.1 模型视角

从模型的视角来看，它收到了一个研究问题，然后通过多轮搜索找到了一批文章。每个 subquery（对应 `subtask`）是一次搜索行为，搜索结果包含若干篇文章（`ref_judgments` + `extra_hits`）。

模型**不知道**：
- 哪些文章是 `Core_Must_Find`，哪些是 `Optional_Enhance`
- 哪些文章是 `match_status: missing`（搜索未命中）
- EU 节点的具体文本内容

模型**知道**：
- 每次搜索用的是什么查询词（`subtask.description` 或从 `eu_alignment` 推断的搜索方向）
- 每篇文章的标题、摘要、引用上下文
- 文章的引用类型（supportive / contrastive / derivative）

### 2.2 CoT 结构

CoT 体现迭代搜索过程，每个 subtask 对应一个搜索轮次：

```
<think>
I need to answer the following research question: {main_query}

Let me start by searching for relevant literature.

## Search Round 1: {subtask_description or eu_dimension hint}

I'll search for information about {search_direction}.

Search results:
- [ref_27] "IFN-α augments natural killer-mediated ADCC..." (supportive)
  This paper shows that IFN-α prestimulation significantly augments ADCC lysis...
- [ref_56] "Interferon Alpha Enhances NK Cell Function..." (supportive)
  Key finding: IFN-α treatment enhanced cytokine secretion and degranulation...
- [extra_1] "Innate Immune Activity Correlates with CD4 T Cell..."
  This provides additional context on NK cell receptor expression...

From this search, I can establish that: Type I IFNs enhance NK cell-mediated 
killing of HIV-1-infected cells through multiple mechanisms [ref_27][ref_56].

## Search Round 2: {next subtask_description}

Building on the above, I need to understand the transcriptional impact...

Search results:
- [ref_58] "Histone Deacetylase Inhibitors Enhance CD4 T Cell..." (contrastive)
  Importantly, HDACi impairs NK function, which creates a tension with the 
  beneficial effects observed above [ref_58].
- [extra_2] "HIV-1 viral reservoir disruption with panobinostat..."

This reveals a key limitation: while IFN-α boosts NK activity, HDACi 
simultaneously impairs it [ref_58][ref_73].

## Search Round N: ...

## Synthesis

Integrating findings from all search rounds:
1. ...
2. ...
</think>

[Final answer with inline citations]
```

---

## 3. 数据流

```mermaid
flowchart TD
    A[judged_results.json] --> B[ContextBuilder]
    B --> C[按 subtask 构建搜索轮次]
    C --> D[为每个 subtask 分配引用编号]
    D --> E[构建英文 Prompt]
    E --> F[LLM 生成结构化 CoT + 回答]
    F --> G[CitationValidator]
    G --> H{验证通过?}
    H -->|通过| I[OutputFormatter]
    H -->|失败| J[重试 / 标记 invalid]
    I --> K[sft_data.jsonl]
    I --> L[synthesis_report.json]
```

---

## 4. 目录结构

```
sft_pipeline/
└── module06_synthesizer_agent/
    ├── __init__.py            # 导出 SynthesizerEngine, SynthesizerConfig
    ├── __main__.py            # python -m 入口
    ├── engine.py              # SynthesizerEngine 主类，串联所有流程
    ├── builder.py             # ContextBuilder：构建搜索轮次上下文
    ├── prompts.py             # Prompt 模板（英文）
    ├── validator.py           # CitationValidator：验证引用 ID 有效性
    ├── formatter.py           # OutputFormatter：格式化最终 SFT 数据
    ├── config.py              # SynthesizerConfig 配置类
    ├── cli.py                 # CLI 入口（单篇 / 批量）
    ├── README.md              # 模块文档
    └── tests/
        ├── __init__.py
        └── test_engine.py     # 单元测试（使用 MockLLM，≥ 20 个测试）
```

---

## 5. 核心数据结构

### 5.1 输入：judged_results.json（Module 05 输出）

Module 06 使用的关键字段：

```json
{
  "paper_id": "10.1101_2020.05.04.075119",
  "judged_results": [
    {
      "seed_id": "seed_001",
      "main_query": "How can the combination of HDACi treatments...",
      "query_style": "comprehensive_review",
      "subtasks": [
        {
          "subtask_id": "seed_001_L1_00",
          "description": "Investigates how type I IFNs and HDAC inhibitors enhance NK-mediated ADCC",
          "eu_alignment": ["claim_1", "mechanism_1"],
          "ref_judgments": [
            {
              "ref_id": "ref_27",
              "citation_type": "supportive",
              "aligned_eu_ids": ["claim_1", "mechanism_1"],
              "title": "IFN-α augments natural killer...",
              "abstract": "...",
              "citation_context": "..."
            }
          ],
          "extra_hits": [
            {
              "hit_rank": 1,
              "title": "Innate Immune Activity...",
              "url": "https://pmc.ncbi.nlm.nih.gov/...",
              "abstract": "..."
            }
          ]
        }
      ]
    }
  ]
}
```

**关键约定**（来自 Module 05）：
- `ref_judgments` 中所有条目（无论 `match_status` 是 `found` 还是 `missing`）都有有效的 `abstract`
- `Core_Must_Find` 的 `match_status: "missing"` 不代表数据缺失，abstract 来自 `enriched_bundle`，质量高
- Module 06 将所有 `ref_judgments` 视为等价的可用证据，不区分 `found`/`missing`

### 5.2 内部数据结构：SearchRound（ContextBuilder 输出）

```python
@dataclass
class ArticleEntry:
    """单篇文章条目，统一 ref_judgment 和 extra_hit 的视图"""
    cite_key: str          # "ref_27" 或 "extra_1"（短格式）
    title: str
    abstract: str          # 可能为空，降级使用 citation_context 或 snippet
    citation_type: str     # "supportive" / "contrastive" / "derivative" / "unknown"
    citation_context: str  # 引用上下文（ref_judgment 专有，extra_hit 为空）
    source: str            # "ref_judgment" 或 "extra_hit"
    # 用于 citations_used 输出
    ref_id: str | None     # ref_judgment 的 ref_id
    url: str | None        # extra_hit 的 URL
    doi: str | None        # ref_judgment 的 DOI

@dataclass
class SearchRound:
    """一个 subtask 对应一个搜索轮次"""
    round_index: int        # 从 1 开始
    subtask_id: str
    description: str        # subtask 的描述，作为搜索方向提示
    eu_dimensions: list[str]  # 从 eu_alignment 提取的维度前缀，如 ["claim", "mechanism"]
    articles: list[ArticleEntry]
```

### 5.3 输出：sft_data.jsonl

每行一条 SFT 数据：

```json
{
  "id": "10.1101_2020.05.04.075119_seed_001",
  "paper_id": "10.1101_2020.05.04.075119",
  "seed_id": "seed_001",
  "query_style": "comprehensive_review",
  "generated_at": "2026-03-30T10:00:00+00:00",
  "messages": [
    {
      "role": "user",
      "content": "How can the combination of HDACi treatments like Panobinostat with type I IFNs enhance the immune-mediated elimination of HIV-1-reactivating CD4+ T-cells..."
    },
    {
      "role": "assistant",
      "content": "<think>\n...[结构化 CoT]...\n</think>\n\n[最终回答，含内联引用]"
    }
  ],
  "citations_used": [
    {
      "cite_key": "ref_27",
      "ref_id": "ref_27",
      "title": "IFN-α augments natural killer...",
      "doi": "10.1097/qad.0000000000001380",
      "source": "ref_judgment"
    },
    {
      "cite_key": "extra_1",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC4580197/",
      "title": "Innate Immune Activity Correlates with CD4 T Cell...",
      "source": "extra_hit"
    }
  ],
  "search_rounds_count": 5,
  "validation": {
    "status": "valid",
    "citation_check": "passed",
    "invalid_refs": []
  }
}
```

---

## 6. 核心算法

### 6.1 整体处理流程

```
输入：judged_results.json

Step 1：ContextBuilder — 构建搜索轮次
  - 遍历 seed 下所有 subtask，每个 subtask = 一个 SearchRound
  - 为每个 subtask 的 ref_judgments 分配 cite_key = ref_id（如 "ref_27"）
  - 为每个 subtask 的 extra_hits 分配 cite_key = "extra_N"（全局递增编号）
  - 从 eu_alignment 提取 eu_dimensions（如 ["claim", "mechanism"]）
  - 构建 cite_key → ArticleEntry 的全局映射（用于验证和 citations_used）

Step 2：构建 Prompt（英文）
  - System Prompt：角色定义 + 输出格式要求（含引用格式规则）
  - User Prompt：main_query + 按 SearchRound 组织的文献上下文

Step 3：LLM 生成
  - 调用 LLM（通过 model_llm 模块）生成结构化 CoT + 最终回答
  - CoT 在 <think>...</think> 标签内
  - 要求 LLM 在每个论断后标注 [ref_XX] 或 [extra_N]

Step 4：CitationValidator 验证
  - 提取生成文本中所有 [ref_XX] 和 [extra_N] 标注
  - 验证每个 cite_key 是否在 Step 1 构建的全局映射中存在
  - 统计 invalid_refs

Step 5：OutputFormatter 格式化
  - 从生成文本中提取实际被引用的 cite_key 列表
  - 构建 citations_used（只包含被实际引用的文章）
  - 组装最终 SFT 数据条目
  - 写入 sft_data.jsonl（追加模式）
```

### 6.2 ContextBuilder — 构建搜索轮次

```python
class ContextBuilder:
    def build(self, seed: dict) -> tuple[list[SearchRound], dict[str, ArticleEntry]]:
        """
        输入：seed（judged_results 中的一个 seed 条目）
        
        输出：
          - search_rounds: 按 subtask 顺序排列的 SearchRound 列表
          - cite_map: cite_key → ArticleEntry 的全局映射
        
        extra_hit 编号规则：
          - 全局递增，跨 subtask 连续编号
          - 如 seed 下有 3 个 subtask，各有 2 个 extra_hits
          - 编号为 extra_1 ~ extra_6
        """
```

**eu_dimensions 提取规则**：
- `eu_alignment` 中的每个 eu_id 按 `_` 分割取前缀
- 如 `["claim_1", "mechanism_1"]` → `["claim", "mechanism"]`
- 去重后作为该 SearchRound 的搜索方向提示

**abstract 降级规则**：
- `ref_judgment`：优先使用 `abstract`，为空时使用 `citation_context`
- `extra_hit`：优先使用 `abstract`，为空时使用 `snippet`
- 两者均为空时，该文章仍保留（标题可作为弱证据）

### 6.3 CitationValidator — 引用验证

```python
class CitationValidator:
    # 匹配 [ref_27] 格式
    REF_PATTERN = re.compile(r'\[ref_\d+\]')
    # 匹配 [extra_3] 格式
    EXTRA_PATTERN = re.compile(r'\[extra_\d+\]')
    
    def validate(
        self,
        content: str,
        valid_cite_keys: set[str]
    ) -> ValidationResult:
        """
        从生成文本中提取所有引用标注，验证是否在 valid_cite_keys 中。
        
        返回：
          ValidationResult(
            status="valid" | "invalid",
            citation_check="passed" | "failed",
            found_cite_keys={"ref_27", "extra_1", ...},  # 实际被引用的
            invalid_refs=["ref_999", "extra_99"]          # 无效的
          )
        """
```

---

## 7. Prompt 设计（英文）

### 7.1 System Prompt

```
You are a rigorous scientific researcher conducting a deep literature review. 
You have access to a set of research articles retrieved through multiple search rounds.
Your task is to synthesize these findings into a comprehensive, well-cited answer.

CRITICAL RULES:
1. Every factual claim MUST be followed by one or more citation keys in square brackets.
   - Use [ref_XX] for articles from the knowledge base (e.g., [ref_27], [ref_56])
   - Use [extra_N] for additional search results (e.g., [extra_1], [extra_3])
2. Only cite articles that are explicitly listed in the search results below.
   Do NOT fabricate or hallucinate citation keys.
3. In your thinking process, simulate the research workflow:
   - For each search round, briefly note what you were looking for
   - Summarize key findings from the retrieved articles
   - Identify what additional information you still need
4. Your response MUST follow this exact format:
   <think>
   [Your structured reasoning process, organized by search rounds]
   </think>
   
   [Your final answer with inline citations]
```

### 7.2 User Prompt 模板

```
Research Question: {main_query}

I have conducted {N} search rounds to gather relevant literature. 
Here are the results:

---

## Search Round 1 [{eu_dimensions hint, e.g., "claim / mechanism"}]
Query focus: {subtask.description}

Retrieved articles:
{for each article in round_1.articles:}
[{cite_key}] "{title}" ({citation_type})
{if citation_context:}
  Original context: "{citation_context[:200]}"
{end if}
  Abstract: {abstract[:400]}

---

## Search Round 2 [{eu_dimensions hint}]
Query focus: {subtask.description}

Retrieved articles:
...

---

[Repeat for all search rounds]

---

Based on the above search results, please provide a comprehensive answer 
to the research question. Remember to cite every factual claim.
```

**关于 eu_dimensions hint 的使用**：
- 仅作为搜索方向的标签（如 `claim / mechanism`），不暴露 EU 节点的具体文本
- 帮助模型理解每轮搜索的认知目的，从而在 CoT 中自然地按认知类型组织思考

---

## 8. 配置类 SynthesizerConfig

```python
@dataclass
class SynthesizerConfig:
    # LLM 配置（通过 model_llm 模块）
    llm_base_url: str = ""
    llm_model: str = "gpt-4o"
    llm_temperature: float = 0.3
    llm_max_tokens: int = 8000
    llm_api_key: str = ""
    llm_api_key_env: str = "LLM_API_KEY"
    
    # 上下文裁剪（避免超出 context window）
    max_articles_per_round: int = 8    # 每轮最多展示几篇文章
    max_abstract_chars: int = 400      # abstract 截断长度
    max_context_chars: int = 200       # citation_context 截断长度
    
    # 输出控制
    output_filename: str = "sft_data.jsonl"
    report_filename: str = "synthesis_report.json"
    skip_invalid: bool = False         # True = 验证失败的条目跳过不写入
    
    # 测试模式
    mock: bool = False
    
    @classmethod
    def from_dict(cls, d: dict) -> "SynthesizerConfig": ...
    def to_dict(self) -> dict: ...
```

---

## 9. 输入输出接口

### 9.1 输入文件

| 文件 | 来源 | 必须 | 说明 |
|------|------|------|------|
| `judged_results.json` | Module 05 | ✅ | 主输入，含 ref_judgments + extra_hits |

> `enriched_bundle.json` 在 Module 06 中**不使用**。EU 节点的 `text` 不暴露给模型，`dimension` 信息已通过 `eu_alignment` 中的 eu_id 前缀可推断。

### 9.2 输出文件

| 文件 | 说明 |
|------|------|
| `sft_data.jsonl` | 每行一条 SFT 数据（JSONL 格式） |
| `synthesis_report.json` | 合成统计报告 |

### 9.3 synthesis_report.json 格式

```json
{
  "paper_id": "10.1101_2020.05.04.075119",
  "generated_at": "...",
  "stats": {
    "total_seeds": 10,
    "success": 9,
    "invalid": 1,
    "skipped": 0,
    "total_citations_used": 87,
    "avg_citations_per_entry": 9.7,
    "avg_search_rounds_per_entry": 5.2
  },
  "entries": [
    {
      "seed_id": "seed_001",
      "status": "valid",
      "citations_used_count": 11,
      "search_rounds": 5,
      "invalid_refs": []
    }
  ]
}
```

---

## 10. 降级处理策略

| 情况 | 处理方式 |
|------|---------|
| 某个 subtask 无任何文章（ref_judgments 和 extra_hits 均为空） | 跳过该 SearchRound，不在 Prompt 中展示 |
| ref 的 abstract 为 null | 使用 `citation_context` 作为证据；两者均为空时仅展示标题 |
| extra_hit 的 abstract 为 null | 使用 `snippet` 作为证据；为空时仅展示标题 |
| LLM 生成失败 | 重试（最多 `retry_count` 次），仍失败则标记 `status: "error"` |
| 引用验证失败 | 根据 `skip_invalid` 配置决定是否写入，始终记录 `invalid_refs` |
| seed 下只有 1 个 subtask | 正常处理，SearchRound 数量为 1 |

---

## 11. 单元测试设计

测试文件：[`tests/test_engine.py`](../sft_pipeline/module06_synthesizer_agent/tests/test_engine.py)

使用 `MockLLM`（来自 `sft_pipeline.model_llm`），不依赖真实 API，可离线运行。

### 11.1 测试数据构造

测试用的最小 `judged_results` 结构：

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
                    "description": "Investigate mechanism of X",
                    "eu_alignment": ["mechanism_1", "claim_1"],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_1",
                            "citation_type": "supportive",
                            "aligned_eu_ids": ["mechanism_1"],
                            "title": "Paper about X mechanism",
                            "abstract": "X works by activating Y pathway.",
                            "citation_context": "X activates Y (ref_1)"
                        }
                    ],
                    "extra_hits": [
                        {
                            "hit_rank": 1,
                            "title": "Additional study on X",
                            "url": "https://example.com/paper1",
                            "abstract": "Further evidence for X mechanism."
                        }
                    ]
                }
            ]
        }
    ]
}
```

MockLLM 返回的标准响应（含有效引用）：

```python
MOCK_RESPONSE = """<think>
## Search Round 1 [mechanism / claim]
Query focus: Investigate mechanism of X

From this search, I can establish that X operates through Y pathway [ref_1][extra_1].
</think>

Based on the available literature, X works by activating the Y pathway [ref_1].
Additional evidence confirms this mechanism [extra_1]."""
```

### 11.2 测试用例表

| 测试类 | 测试方法 | 测试内容 |
|--------|---------|---------|
| `TestContextBuilder` | `test_basic_build` | 单 subtask 正确构建 SearchRound |
| | `test_extra_hit_global_numbering` | extra_hit 全局递增编号（跨 subtask 连续） |
| | `test_eu_dimensions_extraction` | `eu_alignment` → `eu_dimensions` 前缀提取 |
| | `test_abstract_fallback_to_context` | abstract 为 null 时降级使用 citation_context |
| | `test_abstract_fallback_to_snippet` | extra_hit abstract 为 null 时降级使用 snippet |
| | `test_empty_subtask_skipped` | 无文章的 subtask 被跳过 |
| | `test_cite_map_completeness` | cite_map 包含所有 ref_id 和 extra_N |
| `TestCitationValidator` | `test_ref_pattern_extracted` | `[ref_27]` 格式正确提取 |
| | `test_extra_pattern_extracted` | `[extra_3]` 格式正确提取 |
| | `test_valid_citations_pass` | 所有引用在 valid_cite_keys 中 → passed |
| | `test_invalid_ref_detected` | `[ref_999]` 不在映射中 → invalid |
| | `test_invalid_extra_detected` | `[extra_99]` 不在映射中 → invalid |
| | `test_mixed_valid_invalid` | 部分有效部分无效 → 正确分类 |
| `TestSynthesizerEngine` | `test_single_seed_success` | 单 seed 生成成功，输出格式正确 |
| | `test_messages_format` | messages 包含 user + assistant，格式正确 |
| | `test_think_tag_present` | assistant content 包含 `<think>` 标签 |
| | `test_citations_used_only_actual` | citations_used 只包含被实际引用的文章 |
| | `test_validation_passed` | 有效引用 → validation.status = "valid" |
| | `test_validation_failed_skip` | 无效引用 + skip_invalid=True → 不写入 |
| | `test_validation_failed_keep` | 无效引用 + skip_invalid=False → 写入并标记 |
| | `test_multi_seed_output` | 多 seed 生成多条 JSONL 记录 |
| `TestSynthesizerEngine_FileInterface` | `test_synthesize_file` | 文件级接口读写正确 |
| | `test_output_is_valid_jsonl` | 输出文件每行是有效 JSON |
| | `test_synthesis_report_generated` | synthesis_report.json 正确生成 |
| `TestSynthesizerConfig` | `test_defaults` | 默认值正确 |
| | `test_from_dict` | from_dict 正确覆盖参数 |

---

## 12. CLI 设计

```
usage: module06_synthesizer_agent [-h] (--input DIR | --batch ROOT_DIR)
                                   [--output PATH]
                                   [--model MODEL]
                                   [--base-url URL]
                                   [--api-key KEY]
                                   [--max-tokens N]
                                   [--max-articles-per-round N]
                                   [--skip-invalid]
                                   [--mock] [-v]
```

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--input DIR` | — | 单篇输入目录（包含 `judged_results.json`） |
| `--batch ROOT_DIR` | — | 批量处理根目录（遍历所有子目录中的 `judged_results.json`） |
| `--output PATH` | 同 input 目录 | 输出文件路径（仅单篇模式有效） |
| `--model MODEL` | `gpt-4o` | LLM 模型名称 |
| `--base-url URL` | — | LLM API base URL（OpenAI 兼容） |
| `--api-key KEY` | — | LLM API Key（优先级高于环境变量 `LLM_API_KEY`） |
| `--max-tokens N` | `8000` | LLM 最大生成 token 数 |
| `--max-articles-per-round N` | `8` | 每轮最多展示文章数（避免超出 context window） |
| `--skip-invalid` | `False` | 验证失败的条目跳过不写入 |
| `--mock` | `False` | Mock 模式（使用 MockLLM，不调用真实 API） |
| `-v` / `--verbose` | `False` | 详细日志 |

**示例**：

```bash
# 单篇处理（Mock 模式，测试用）
python -m sft_pipeline.module06_synthesizer_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --mock

# 单篇处理（真实 LLM）
python -m sft_pipeline.module06_synthesizer_agent \
    --input sft_pipeline/sft/10.1101_2020.05.04.075119 \
    --base-url http://your-endpoint/v1/ \
    --model gpt-4o \
    --max-tokens 8000

# 批量处理
python -m sft_pipeline.module06_synthesizer_agent \
    --batch sft_pipeline/sft \
    --base-url http://your-endpoint/v1/ \
    --skip-invalid
```

---

## 13. 与其他模块的接口约定

| 方向 | 模块 | 接口文件 | 关键字段 |
|------|------|---------|---------|
| 输入 | Module 05 | `judged_results.json` | `judged_results[].main_query`、`subtasks[].description`、`subtasks[].eu_alignment`、`subtasks[].ref_judgments[]`、`subtasks[].extra_hits[]` |
| 输出 | 训练系统 | `sft_data.jsonl` | `messages[]`（user/assistant 对话格式）、`citations_used[]`、`validation` |

**重要约定**：

- Module 06 **不读取** `enriched_bundle.json`，EU 节点的 `text` 不暴露给模型
- Module 06 将所有 `ref_judgments` 视为等价证据，不区分 `match_status: found/missing`
- `citations_used` 只包含 LLM 实际引用的文章（通过 CitationValidator 提取），不是所有输入文章
- `sft_data.jsonl` 的 `messages` 格式兼容 OpenAI Chat Completions fine-tuning 格式

---

## 14. 关键设计决策

### 14.1 为什么模型不知道 EU 节点的 text？

EU 节点的 `text` 字段（如"The mechanism involves a type I IFN-induced pre-budding defect..."）是 anchor paper 作者的原始表述，也是我们**希望模型通过推理自主生成**的内容。如果直接暴露给模型，会导致：
- 模型直接复制 EU 节点文本，而不是通过文献推理得出
- 生成的 CoT 失去训练价值（模型没有真正"思考"）

因此，EU 节点的 `dimension` 前缀（如 `mechanism`、`claim`）仅作为搜索方向标签，帮助模型理解每轮搜索的认知目的。

### 14.2 为什么 CoT 节点顺序由采样决定？

subtask 的顺序来自 Module 02 的采样策略，反映了该 seed 的认知结构。不同采样策略（如 `ArgumentChainSampler`、`CrossDimensionSampler`）会产生不同的 subtask 顺序，这种多样性正是 SFT 数据的价值所在——模型学习到不同的推理路径。

### 14.3 为什么 extra_hits 使用 [extra_N] 短格式？

- URL 可能很长（如 `https://pmc.ncbi.nlm.nih.gov/articles/PMC4580197/`），在 CoT 中频繁出现会增加 token 消耗
- 短格式 `[extra_1]` 更接近真实的引用标注习惯
- URL 映射在 `citations_used` 中维护，不丢失溯源信息

### 14.4 为什么 Core_Must_Find missing 不影响合成？

Module 05 的设计保证：`match_status: "missing"` 只代表搜索未命中，但 `abstract` 字段来自 `enriched_bundle`，质量高且有效。Module 06 将所有 `ref_judgments` 视为可用证据，这与用户的约定一致：**Module 06 只需把每个 subquery 当作可以搜索召回这些文章，并不知道这些文章的具体来源**。

### 14.5 为什么不使用 enriched_bundle.json？

Module 06 的设计目标是生成"模型通过搜索发现文献并合成答案"的训练数据。`enriched_bundle.json` 包含的是 anchor paper 的原始认知结构，属于"答案"而非"搜索过程"。引入它会破坏训练数据的真实性。

---

## 15. 实现优先级

| 优先级 | 文件 | 说明 |
|--------|------|------|
| P0 | `config.py` | SynthesizerConfig 配置类 |
| P0 | `builder.py` | ContextBuilder：核心数据转换逻辑 |
| P0 | `prompts.py` | 英文 Prompt 模板 |
| P0 | `validator.py` | CitationValidator：引用验证 |
| P0 | `formatter.py` | OutputFormatter：JSONL 输出 |
| P0 | `engine.py` | SynthesizerEngine：串联所有流程 |
| P1 | `cli.py` | CLI 入口 |
| P1 | `__main__.py` | python -m 入口 |
| P1 | `__init__.py` | 导出接口 |
| P1 | `tests/test_engine.py` | 单元测试（MockLLM，≥ 20 个测试） |
| P2 | `README.md` | 模块文档 |
