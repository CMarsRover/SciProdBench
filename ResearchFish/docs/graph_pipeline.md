# ResearchFish 知识图谱构建流水线

> 本文档描述从原始 PDF 到完整 `paper_graph.json` 的全流程，  
> 覆盖数据流、每步的输入/输出、关键设计决策与调试要点。

---

## 目录

1. [总体架构](#1-总体架构)
2. [目录结构](#2-目录结构)
3. [Step 0：PDF 解析（前置）](#3-step-0pdf-解析前置)
4. [Step 1：章节还原（restore_ocr_sections）](#4-step-1章节还原)
5. [Step 2：EU 抽取（extract_epistemic_units_gemini）](#5-step-2eu-抽取)
6. [Step 3：Claude 审校（validate_epistemic_units_claude）](#6-step-3claude-审校)
7. [Step 4：GPT 修正（decoupled_epistemic_review）](#7-step-4gpt-修正)
8. [Step 5：层级关系构建（build_epistemic_hierarchy）](#8-step-5层级关系构建)
9. [Step 6：完整图谱构建（build_paper_graph）](#9-step-6完整图谱构建)
10. [引用图旁路（citation_graph_builder_v2）](#10-引用图旁路)
11. [九维度体系](#11-九维度体系)
12. [层级关系类型](#12-层级关系类型)
13. [批量执行脚本](#13-批量执行脚本)
14. [配置文件格式](#14-配置文件格式)
15. [常见问题排查](#15-常见问题排查)

---

## 1. 总体架构

```
PDF
 │
 │  MinerU 解析（外部工具）
 ▼
content_list.json / middle.json
 │
 │  Step 0: 章节还原
 ▼
{stem}_restored_sections.json          ← 分章节的正文文本
 │
 │  Step 2: Gemini EU 抽取             ← 九维度触发词扫描 + LLM
 ▼
{stem}_epistemic_units.json            ← 原始 EU 列表
 │
 │  Step 3: Claude 审校（工具调用模式）
 ▼
{stem}_review_claude.json              ← 审校报告（哪些 EU 需修正）
 │
 │  Step 4: GPT/Gemini 修正
 ▼
{stem}_epistemic_units_corrected.json  ← 修正后 EU（最终版本）
 │
 │  Step 5: Hierarchy 构建             ← LLM 分析 EU 间 DAG 关系
 ▼
{stem}_hierarchy.json                  ← EU 节点 + DAG 边 + 层次标注
 │                                                        │
 │  Step 6: Paper Graph 构建           ← LLM EU-引用对齐   │
 │                          ┌──────────────────────────────┘
 ▼                          ▼
{stem}_paper_graph.json     ← 完整知识图谱（Neo4j 格式）
                            节点：Paper / EpistemicUnit / CitedPaper
                            边：HAS_* / DAG 关系 / CITES / CITED_SUPPORTING 等
```

**引用图旁路（并行于主流水线）：**

```
content_list.json
 │
 │  citation_graph_builder_v2.py（Claude + Semantic Scholar）
 ▼
{stem}_citation_graph.json / _v2_graph_Final.json
 │
 └──────────────────────────────────────────────▶ Step 6 输入
```

---

## 2. 目录结构

```
output_new/{paper}/
├── {paper}_hierarchy.json         Step 5 输出
└── {paper}_paper_graph.json       Step 6 输出

output_graphs/{paper}/
├── {paper}_v2_graph_Final.json    引用图（首选）
└── {paper}_v1_graph.json          引用图（备选）

output_align/{paper}/vlm/
├── {paper}_restored_sections.json  Step 1 输出
├── {paper}_epistemic_units.json    Step 2 输出
├── {paper}_review_claude.json      Step 3 输出
└── {paper}_epistemic_units_corrected.json  Step 4 输出

parsed_papers/{paper}/vlm/
├── {paper}_content_list.json      MinerU 解析结果（inline 格式）
├── {paper}_middle.json            MinerU 解析结果（block 格式）
└── {paper}_origin.pdf             原始 PDF

output_clean/                      过滤后质量合格的论文（Step 5/6 输出）
```

---

## 3. Step 0：PDF 解析（前置）

**工具**：MinerU（外部，非本代码库）  
**输入**：`{stem}_origin.pdf`  
**输出**：`{stem}_content_list.json`、`{stem}_middle.json`

MinerU 将 PDF 解析为结构化 JSON，每个文本块包含 `type`（text/figure/table）、`text_level`（标题层级）、`page_idx` 等字段。这是后续所有步骤的数据源。

> **注意**：MinerU 解析质量直接决定后续所有步骤的成败。PMC 新文献和特殊排版 PDF 容易导致章节识别失败（参见 [§15 常见问题排查](#15-常见问题排查)）。

---

## 4. Step 1：章节还原

**脚本**：`src/restore_ocr_sections.py`  
**输入**：`{stem}_content_list.json`（MinerU 输出）  
**输出**：`{stem}_restored_sections.json`

### 目标章节

```python
TARGET_SECTIONS = [
    "ABSTRACT", "INTRODUCTION", "RESULTS", "DISCUSSION",
    "MATERIAL AND METHODS", "DATA AVAILABILITY",
    "ACKNOWLEDGEMENTS", "AUTHOR CONTRIBUTIONS",
]
```

### 别名映射（容错识别）

| 标准名 | 接受的别名 |
|--------|-----------|
| `MATERIAL AND METHODS` | MATERIALS AND METHODS, METHODS, METHODOLOGY, EXPERIMENTAL PROCEDURES, PATIENTS AND METHODS |
| `DISCUSSION` | CONCLUSION, CONCLUSIONS, DISCUSSION AND CONCLUSION |
| `ACKNOWLEDGEMENTS` | ACKNOWLEDGMENTS, FUNDING |

### 输出格式

```json
{
  "found_count": 5,
  "missing_sections": ["DATA AVAILABILITY"],
  "sections": [
    {
      "section": "ABSTRACT",
      "page_idx_start": 0,
      "page_idx_end": 1,
      "content": "...",
      "subsections": [
        { "title": "Background", "content": "..." }
      ]
    }
  ]
}
```

### 失败模式

`found_count ≤ 1`（只找到 AUTHOR CONTRIBUTIONS 等末尾章节）表示 VLM 正文章节识别失败，将导致后续 EU 抽取结果为空。

---

## 5. Step 2：EU 抽取

**脚本**：`src/extract_epistemic_units_gemini.py`  
**模型**：Gemini（`config/gemini.yaml`）  
**输入**：`{stem}_restored_sections.json`  
**输出**：`{stem}_epistemic_units.json`

### 工作流程

```
restored_sections
      │
      ├─ build_index()         建立 section/subsection 文本分块索引
      │                        (chunk_size=2600, overlap=250 字符)
      │
      ├─ pre_scan_candidates() 触发词扫描，按维度预筛候选句子
      │                        (每维度最多 30 个候选)
      │
      └─ LLM 调用（工具调用模式）
           工具: list_context / get_context / search_triggers
           → 逐维度分析，提取 EU 节点
```

### 触发词示例

| 维度 | 代表性触发词 |
|------|------------|
| `experiment` | `we performed`, `we measured`, `we evaluated` |
| `claim` | `we demonstrate`, `we show that`, `outperforms` |
| `mechanism` | `because`, `mediated by`, `driven by` |
| `evidence` | `showed`, `p <`, `fold change`, `increased` |
| `boundary` | `limitation`, `cannot`, `may not generalize` |
| `contrast` | `unlike`, `in contrast to`, `previous methods` |
| `open` | `remains unclear`, `future work`, `open question` |

### 维度→章节映射

每个维度优先在对应章节中搜索，避免跨章节噪声：

```python
DIMENSION_SECTION_TARGETS = {
    "experiment":  ["MATERIAL AND METHODS", "RESULTS"],
    "claim":       ["ABSTRACT", "INTRODUCTION", "DISCUSSION"],
    "evidence":    ["ABSTRACT", "RESULTS"],
    "mechanism":   ["RESULTS", "DISCUSSION"],
    "boundary":    ["MATERIAL AND METHODS", "DISCUSSION"],
    "contrast":    ["INTRODUCTION", "DISCUSSION"],
    "open":        ["INTRODUCTION", "DISCUSSION", "CONCLUSION"],
}
```

### 输出格式

```json
{
  "paper_id": "s41586-022-05620-1",
  "unit_count": 18,
  "units": [
    {
      "local_id": "claim_1",
      "dimension": "claim",
      "text": "Microbiome transmission ... shows extensive person-to-person transmission.",
      "source_section": "DISCUSSION",
      "source_sent_ids": ["sec::DISCUSSION::3"],
      "trigger_phrase": "extensive previously overlooked",
      "citations": [27, 30],
      "confidence": 0.92
    }
  ]
}
```

---

## 6. Step 3：Claude 审校

**脚本**：`src/validate_epistemic_units_claude.py`  
**模型**：Claude（`config/Claude.yaml`）  
**输入**：`{stem}_epistemic_units.json` + `{stem}_restored_sections.json`  
**输出**：`{stem}_review_claude.json`  
**Prompt**：`prompts/Skill_claude_reviewer.md`

### 工作方式

Claude 以工具调用模式运行，可按需读取原文分块（`get_context`、`list_context`、`search_triggers`），对每个 EU 进行：

- **接地性验证**：EU 文本是否能在原文找到直接支持
- **维度校验**：标注的 dimension 是否符合九维度定义
- **触发词核查**：trigger_phrase 是否准确标记了维度判断依据
- **引用编号核实**：citations 列表是否与原文一致

输出为审校报告，标注每个 EU 的问题类型（`needs_fix` / `ok` / `remove`）。

---

## 7. Step 4：GPT 修正

**脚本**：`src/decoupled_epistemic_review.py`  
**模型**：GPT/Gemini（`config/gpt.yaml`）  
**输入**：`{stem}_epistemic_units.json` + `{stem}_review_claude.json`  
**输出**：`{stem}_epistemic_units_corrected.json`  
**Prompt**：`prompts/Skill_gemini_fix.md`

根据 Step 3 的审校报告，对标注为 `needs_fix` 的 EU 进行文本修正：

- 修正 dimension 标注错误
- 修正 trigger_phrase
- 修正 text 接地问题（使其更贴近原文）
- 删除 `remove` 标注的 EU

输出格式与 Step 2 相同，但 `correction_version` 字段标记为已修正版本。

---

## 8. Step 5：层级关系构建

**脚本**：`src/build_epistemic_hierarchy.py`  
**模型**：GPT（`config/gpt.yaml`）  
**输入**：`{stem}_epistemic_units_corrected.json`  
**输出**：`{stem}_hierarchy.json`  
**Prompt**：`prompts/hierarchy_system.yaml`

### 关系类型与约束

层级 DAG 的边类型有严格的 source→target 维度约束：

| 关系类型 | source 维度 | target 维度 | 语义 |
|---------|------------|------------|------|
| `produces` | experiment | evidence | 实验产出观测结果 |
| `requires` | experiment, mechanism | assumption | 前提条件依赖 |
| `supports` | evidence | claim, mechanism | 证据支撑主张 |
| `updates` | evidence | assumption | 修正既有前提 |
| `replicates` | evidence | evidence | 复制验证另一结果 |
| `supersedes` | evidence | evidence | 替代旧有结果 |
| `entails` | assumption | claim | 前提推导主张 |
| `constrains` | boundary | assumption | 限制前提适用范围 |
| `limits` | boundary | experiment | 限制实验适用场景 |
| `formalizes` | claim | formulation | 将主张形式化 |
| `refines` | claim | claim | 细化/特化另一主张 |
| `contradicts` | claim | claim, contrast | 反驳另一主张 |
| `rebuts` | claim | claim, contrast | 否定另一主张 |
| `grounds` | claim | assumption | 主张锚定某前提 |
| `derives` | formulation | claim | 从形式化推导主张 |
| `guides` | formulation | experiment | 形式化指导实验设计 |
| `explains` | mechanism | claim | 机制解释主张 |
| `composes` | mechanism | mechanism | 子机制组合 |

> `open` 维度永远不产生边（ISOLATED_DIMENSIONS），作为孤立节点存在。

### 层次标注

每个 EU 按维度归入认知层次：

```
layer_0_foundation   assumption, boundary        前提与约束
layer_1_operation    experiment                  实验操作
layer_2_observation  evidence                    观测结果
layer_3_assertion    claim, mechanism            主张与机制
layer_4_formalization formulation                数学形式化
layer_5_contrast     contrast                    外部对比
```

### 输出格式（关键字段）

```json
{
  "paper_id": "s41586-022-05620-1",
  "statistics": {
    "total_units": 18,
    "total_edges": 19,
    "units_by_dimension": { "claim": 5, "evidence": 4, "boundary": 2 }
  },
  "units": [ { "local_id": "claim_1", "dimension": "claim", "text": "..." } ],
  "hierarchy": {
    "edges": [
      {
        "source": "evidence_1",
        "target": "claim_1",
        "relation_type": "supports",
        "confidence": 0.92,
        "rationale": "...",
        "evidence_text": "..."
      }
    ],
    "layers": {
      "layer_0_foundation": ["assumption_1", "boundary_1"],
      "layer_3_assertion": ["claim_1", "claim_2", "mechanism_1"]
    },
    "validation": {
      "is_dag": true,
      "has_cycles": false,
      "orphan_units": ["open_1"],
      "root_units": ["assumption_1"],
      "leaf_units": ["claim_3"]
    }
  }
}
```

---

## 9. Step 6：完整图谱构建

**脚本**：`src/build_paper_graph.py`  
**模型**：GPT（`config/gpt.yaml`，用于 LLM EU-引用对齐）  
**输入**：`{stem}_hierarchy.json` + `{stem}_citation_graph.json`（或 `_v2_graph_Final.json`）  
**输出**：`{stem}_paper_graph.json`

### 图谱节点类型

| 标签 | ID 格式 | 说明 |
|------|---------|------|
| `Paper` | `paper:{paper_id}` | anchor 论文节点 |
| `EpistemicUnit` + `{DimLabel}` | `{dim}:{paper_id}:{local_id}` | EU 节点（如 `claim:xxx:claim_1`） |
| `Paper` + `CitedPaper` | `paper:{ref_id}` | 被引文献节点 |

### 图谱关系类型

| 关系 | 从 | 到 | 来源 |
|------|----|----|------|
| `HAS_CLAIM` / `HAS_EVIDENCE` / ... | Paper | EpistemicUnit | hierarchy |
| DAG 关系（`PRODUCES`, `SUPPORTS`, ...） | EU | EU | hierarchy |
| `CITES` | Paper（anchor） | Paper（cited） | citation_graph |
| `CITED_SUPPORTING` | EpistemicUnit | Paper（cited） | LLM 对齐 |
| `CITED_DERIVATIVE` | EpistemicUnit | Paper（cited） | LLM 对齐 |
| `CITED_CONTRASTING` | EpistemicUnit | Paper（cited） | LLM 对齐 |

### LLM EU-引用对齐

将引用列表分批（每批 8 篇，可配置），调用 LLM 判断每篇引文与哪些 EU 节点存在直接支撑关系。

**三步判断法**：
1. **先验检查**：该引文编号是否出现在某 EU 的 `citations` 列表中 → 强候选（置信度基础 0.85）
2. **语义匹配**：`citation_context`（原文引用句）与 EU `text` 的概念重叠程度
3. **一致性验证**：`citation_type`（supportive/derivative/contrastive）与目标 EU 维度是否匹配

**置信度规则**：

| 条件 | 置信度范围 |
|------|-----------|
| ref_num 在 EU.citations + 语义高度匹配 | 0.90–0.98 |
| ref_num 在 EU.citations + 语义部分匹配 | 0.80–0.90 |
| 不在 citations 但语义高度匹配 | 0.75–0.85 |
| 批量引用（[1-5]等）中的一个 | ≤ 0.65 |

**排除规则**：泛化背景引用、概念无重叠、语义角色不匹配 → 返回空 alignments。

### 输出格式（关键字段）

```json
{
  "paper_id": "s41586-022-05620-1",
  "statistics": {
    "total_nodes": 115,
    "total_relationships": 193,
    "eu_nodes": 17,
    "hierarchy_edges": 22,
    "cited_papers": 97,
    "alignment_edges": 57
  },
  "nodes": [
    { "id": "paper:s41586-022-05620-1", "labels": ["Paper"], "properties": {...} },
    { "id": "claim:s41586-022-05620-1:claim_1", "labels": ["EpistemicUnit","Claim"], "properties": {...} },
    { "id": "paper:ref_1", "labels": ["Paper","CitedPaper"], "properties": {...} }
  ],
  "relationships": [
    { "id": "rel:...:HAS_CLAIM:claim_1", "type": "HAS_CLAIM", "start": "paper:...", "end": "claim:..." },
    { "id": "rel:...:SUPPORTS:evidence_1->claim_1", "type": "SUPPORTS", "start": "evidence:...", "end": "claim:..." },
    { "id": "rel:...:CITED_SUPPORTING:claim_1->ref_9", "type": "CITED_SUPPORTING", "start": "claim:...", "end": "paper:ref_9",
      "properties": { "confidence": 0.88, "anchor_text": "..." } }
  ],
  "alignment_details": [
    { "ref_id": "ref_9", "alignments": [{ "local_id": "claim_1", "confidence": 0.88, "anchor_text": "..." }] }
  ]
}
```

---

## 10. 引用图旁路

**脚本**：`src/citation_graph_builder_v2.py`  
**模型**：Claude（Anthropic API 直连）+ Semantic Scholar API（可选）  
**输入**：`{stem}_content_list.json`（MinerU 输出）  
**输出**：`{stem}_v2_graph_Final.json`（存放于 `output_graphs/{paper}/`）

此流程独立于主流水线，并行构建引用元数据库，供 Step 6 使用。

### 处理步骤

```
content_list.json
      │
      ├─ Step 1: 解析 MinerU JSON → title, abstract, body, 引用列表, inline citation 上下文
      │
      ├─ Step 2: Claude 结构化引用条目（解析 raw_text → DOI/title/year/authors）
      │
      ├─ Step 3: Semantic Scholar API 补充元数据 + embedding（可选，--s2-key）
      │
      ├─ Step 4: Claude web search 补充缺失 abstract（可选）
      │
      └─ Step 5: Claude 分类引用类型（supportive / contrastive / derivative）
                  依据：citation_context（引用出现的原文句子）
```

### 输出格式

```json
{
  "anchor": { "paper_id": "anchor", "title": "...", "abstract": "..." },
  "references": [
    {
      "ref_num": 1,
      "raw_text": "1. Falony, G. et al. ...",
      "paper": {
        "paper_id": "ref_1",
        "doi": "10.1126/science.aad3503",
        "title": "Population-level analysis ...",
        "year": 2016,
        "citation_type": "contrastive",
        "citation_type_confidence": 0.65,
        "citation_context": "We opted for strain identity thresholds ...",
        "abstract": "..."
      }
    }
  ]
}
```

> `_v2_graph_Final.json`（citation_graph_builder_v2 输出）与 `_citation_graph.json`（早期版本命名）格式完全兼容，均可直接传入 `build_paper_graph.py` 的 `load_citation_graph()`。

---

## 11. 九维度体系

所有步骤的核心概念。每个 EpistemicUnit 归属于九个维度之一：

| 维度 | 核心判断问题 | 典型来源章节 |
|------|------------|------------|
| `experiment` | 本文**执行的操作/流程**？（做了什么） | MATERIAL AND METHODS, RESULTS |
| `evidence` | 支撑或反驳 Claim 的**观测事实**？（数值/统计） | ABSTRACT, RESULTS |
| `claim` | 本文提出的**可证伪命题**？（能用 yes/no 回答） | ABSTRACT, INTRODUCTION, DISCUSSION |
| `mechanism` | **因果链条**？（实体→活动→状态变化，含"怎么发生的"） | RESULTS, DISCUSSION |
| `assumption` | 本文**未验证**的前提条件？ | INTRODUCTION, MATERIAL AND METHODS |
| `boundary` | 方法/结论的**局限性/失效条件**？ | MATERIAL AND METHODS, DISCUSSION |
| `formulation` | **数学/计算形式化表达**？ | ABSTRACT, INTRODUCTION, MATERIAL AND METHODS |
| `contrast` | 与**外部文献/既有理论**的差异？（对比对象来自本文外） | INTRODUCTION, DISCUSSION |
| `open` | 当前**尚未解决**的问题？（指向未来研究） | INTRODUCTION, DISCUSSION |

**关键区分规则**：

- 实验内组间比较 → `evidence`，不是 `contrast`（contrast 必须涉及外部文献）
- 描述困难/挑战 → `boundary`，不是 `mechanism`
- 声称某机制存在但未表征 → `open`，不是 `mechanism`
- 性能/重要性断言 → `claim`，不是 `mechanism`

---

## 12. 层级关系类型

DAG 边的完整语义列表（source → target）：

```
experiment  ──produces──▶  evidence          实验产出观测结果
experiment  ──requires──▶  assumption        实验依赖前提
mechanism   ──requires──▶  assumption        机制依赖前提
evidence    ──supports──▶  claim             证据支撑主张
evidence    ──supports──▶  mechanism         证据支撑机制
evidence    ──updates───▶  assumption        修正前提
evidence    ──replicates─▶ evidence          复制验证
evidence    ──supersedes─▶ evidence          替代旧结果
assumption  ──entails───▶  claim             前提推导主张
boundary    ──constrains─▶ assumption        限制前提范围
boundary    ──limits────▶  experiment        限制实验场景
claim       ──formalizes─▶ formulation       主张形式化
claim       ──refines───▶  claim             细化特化
claim       ──contradicts▶ claim / contrast  反驳
claim       ──rebuts────▶  claim / contrast  否定
claim       ──grounds───▶  assumption        主张锚定前提
formulation ──derives───▶  claim             形式化推导主张
formulation ──guides────▶  experiment        形式化指导实验
mechanism   ──explains──▶  claim             机制解释主张
mechanism   ──composes──▶  mechanism         子机制组合
```

---

## 13. 批量执行脚本

### 全流水线（Step 2→6）

```powershell
cd d:\science\github\Deep-Research-Analysis-Agent\ResearchFish

# 查看将要处理的论文
python src/run_pipeline.py --dry-run

# 从 Step 5 开始（前 4 步已完成）
python src/run_pipeline.py --from-step 5 --workers 4

# 只跑 Step 6（hierarchy 已有）
python src/run_pipeline.py --from-step 6 --workers 3
```

### 补全 output_clean 的 paper_graph（推荐工作流）

```powershell
cd d:\science\github\Deep-Research-Analysis-Agent

# Step A：创建质量过滤目录（156 篇合格论文）
python ResearchFish/batch_infer/create_filtered_output.py --dry-run
python ResearchFish/batch_infer/create_filtered_output.py

# Step B：批量补全 paper_graph
python ResearchFish/batch_infer/batch_fill_paper_graph.py \
    --output-new output_clean --dry-run
python ResearchFish/batch_infer/batch_fill_paper_graph.py \
    --output-new output_clean --workers 3
```

### 单步脚本

```powershell
# Step 2：EU 抽取（单篇）
python src/extract_epistemic_units_gemini.py \
    --config config/gemini.yaml \
    --input output/DOI/vlm/DOI_restored_sections.json \
    --output output/DOI/vlm/DOI_epistemic_units.json

# Step 5：Hierarchy（单篇）
python src/build_epistemic_hierarchy.py \
    --config config/gpt.yaml \
    --input output/DOI/vlm/DOI_epistemic_units_corrected.json

# Step 5：Hierarchy（批量）
python src/build_epistemic_hierarchy.py \
    --config config/gpt.yaml --batch --output-root output/ --workers 4

# Step 6：Paper Graph（单篇）
python src/build_paper_graph.py \
    --hierarchy output/DOI/vlm/DOI_hierarchy.json \
    --graph output_graphs/DOI/DOI_v2_graph_Final.json \
    --config config/gpt.yaml \
    --output output_new/DOI/DOI_paper_graph.json

# 引用图构建（单篇）
python src/citation_graph_builder_v2.py \
    parsed_papers/DOI/vlm/DOI_content_list.json \
    --claude-key sk-xxx \
    --s2-key S2_KEY
```

---

## 14. 配置文件格式

所有步骤共享统一的 YAML 配置格式（`config/` 目录）：

```yaml
# config/gpt.yaml
provider: openai
model_name: gpt-5.4
api_base_url: http://35.220.164.252:3888/v1
api_key: sk-xxx
serper_api_key: xxx       # 仅 citation_graph_builder 使用
```

| 配置文件 | 默认用途 |
|---------|---------|
| `gemini.yaml` | Step 2（EU 抽取）、Step 5 备选 |
| `Claude.yaml` | Step 3（审校） |
| `gpt.yaml` | Step 4（修正）、Step 5（Hierarchy）、Step 6（图谱） |
| `glm.yaml` | 备选模型（GLM-5.1） |

所有配置均通过同一 base_url 代理，可随时切换模型名称而无需改代码。

---

## 15. 常见问题排查

### 问题 1：hierarchy.json 中 units=0

**现象**：`statistics.total_units=0`，`units=[]`  
**根因链**：`restored_sections.found_count ≤ 1` → EU 抽取无内容 → units=[]  
**验证**：检查对应的 `_restored_sections.json`，查看 `found_count` 和 `missing_sections`

```powershell
# 快速检查
python -c "
import json
d = json.load(open('output_align/PMC12833882/vlm/PMC12833882_restored_sections.json'))
print('found:', d['found_count'], '  missing:', d['missing_sections'])
"
```

**修复**：需回到 Step 0 检查原始 PDF 解析，或尝试直接从 `middle.json` 重跑 restore_ocr_sections。

---

### 问题 2：hierarchy.json 中 edges=0 但 units 正常

**两种子情况**：

| 子情况 | 识别方式 | 处理 |
|--------|---------|------|
| 全部 units 同一维度（全 experiment）| `units_by_dimension` 只有一个 key | EU 内容单一，需重跑 Step 2–4 补充其他维度 |
| 多维度但无边 | `units_by_dimension` 正常，`total_edges=0` | hierarchy builder LLM 返回空，重跑 Step 5 |

---

### 问题 3：paper_graph 中 alignment_edges=0

**可能原因**：
1. `citation_graph` 缺少 `citation_context`（引用上下文为空），LLM 无法匹配
2. EU 全部来自 MATERIAL AND METHODS，与引用的语义匹配度低
3. API 调用超时（检查 `alignment_details` 中的 `no_alignment_reason`）

---

### 问题 4：LLM 输出无法解析（JSON parse error）

Step 6 和 Step 5 的 LLM 输出使用正则剥离 Markdown 代码块，一般可自动处理。  
若持续失败，检查模型是否返回了 `null` 或异常格式（记录在 `tracker.failed_papers`）。

---

### 质量过滤标准（output_clean 筛选条件）

`create_filtered_output.py` 使用的过滤逻辑：

```python
is_ok = (total_units >= 4) and (total_edges > 0)
# 同时保留：正常（孤立率<50%）和 高孤立率（孤立率≥50%，但有边）
# 排除：空文件（units=0）、极少EU（units<4）、无边（edges=0）
```
