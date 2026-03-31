# Deep Research SFT Pipeline — 项目背景与系统架构

## 核心目标

通过结构化文献分析，从每篇 anchor paper 的认知图谱中自动生成多条高质量、多跳推理的 SFT 训练数据。每条数据包含：
- **思考轨迹**（Chain-of-Thought）
- **最终回答**
- **强制溯源信息**（每句话标注引用出处）

认知结构为树状图：
- **第一层分支**：认知节点（EU Nodes）— 如 assumption、claim、mechanism、evidence 等
- **叶子节点**：具体引文（References）

每篇文章可通过不同的采样策略生成多条数据。

---

## 设计原则

1. **高内聚、低耦合**：每个模块独立文件夹，模块间通过明确的 JSON 接口通信
2. **算法优先于大模型**：核心逻辑尽量用纯算法实现，减少对大模型的依赖
3. **置信度分级**：对文献节点进行权重计算和标签分类，确保数据质量
4. **强制溯源**：生成的每条数据必须明确标注引用出处

> 你只需要阅读和修改 `sft_pipeline/` 下的代码，只关注自己负责模块的实现细节，对其他模块只关注接口。

---

## 数据流总览

```
anchor_bundle.json                                                    SFT 训练数据
       │                                                                    ▲
       ▼                                                                    │
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    │
│  Module 01  │    │  Module 02  │    │  Module 03  │    │  Module 04  │    │
│  置信度引擎  │───▶│  采样引擎    │───▶│  查询生成    │───▶│  混合检索    │    │
│             │    │             │    │             │    │             │    │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘    │
                                                                │          │
                                                                ▼          │
                                                         ┌─────────────┐   │
                                                         │  Module 05  │   │
                                                         │  质量判定    │   │
                                                         └──────┬──────┘   │
                                                                │          │
                                                                ▼          │
                                                         ┌─────────────┐   │
                                                         │  Module 06  │   │
                                                         │  溯源合成    │───┘
                                                         └─────────────┘
```

> 全局中枢（Tree Orchestrator）负责串联各模块，管理状态和消息路由。

---

## 模块定义

### Module 00 — 文件转换器 File Converter ✅ 已完成

- **输入**：`output_align/` 和 `output_graphs/` 下的三类原始 JSON 文件
- **输出**：`sft_pipeline/sft/{paper_id}/anchor_bundle.json`
- **职责**：合并、校验、规范化为统一的 AnchorBundle 格式
- **实现**：纯算法，无第三方依赖

### Module 01 — 图谱分析与置信度引擎 Graph & Confidence Engine

- **输入**：`anchor_bundle.json`
- **输出**：`enriched_bundle.json`（在 anchor_bundle 基础上为每个引用节点添加权重和标签）
- **职责**：
  - 为每个 reference 节点计算综合权重
  - 打标签：`Core_Must_Find` / `Optional_Enhance`
  - 分析认知节点间的关联强度
- **计算方法**：
  - 入度计算（indegree — 一个引用被多少个认知节点关联）
  - 共现频率统计（同一 citation_context 中共现的引用之间存在隐式关联）
  - 引用类型加权（derivative > contrastive > supportive）
  - 认知节点置信度继承（高置信度认知节点关联的引用权重更高）
- **实现**：纯算法，不依赖大模型

### Module 02 — 动态采样引擎 Sampling Engine

- **输入**：`enriched_bundle.json`（Module 01 输出）
- **输出**：`sample_plan.json`（一个或多个采样方案，每个包含选定的认知节点子集和关联引用）
- **职责**：
  - 从认知树中按策略采样出多个子集
  - 每个子集作为一条 SFT 数据的种子
  - 支持多种采样策略：全图覆盖、核心节点优先、跨维度组合等
- **实现**：纯算法

### Module 03 — 规划与查询生成智能体 Planner & Query Agent

- **输入**：`sample_plan.json`（Module 02 输出）
- **输出**：`query_tasks.json`（结构化查询任务列表）
- **职责**：
  - 接收采样结果，生成主查询
  - 将任务拆解为树状子任务
  - 为每个子任务生成搜索查询词
- **实现**：调用中等量级大模型

### Module 04 — 混合检索工具链 Hybrid Search Skills

- **输入**：`query_tasks.json`（Module 03 输出）
- **输出**：`search_results.json`（检索结果）
- **职责**：
  - 精确匹配（DOI / 标题查询）
  - 语义搜索
  - Web 搜索 / API 调用
- **实现**：工具链组合

### Module 05 — 动态判定与守门智能体 The Judge Agent

- **输入**：`search_results.json`（Module 04 输出）+ `enriched_bundle.json`（用于权重比对）
- **输出**：`judged_results.json`（带质量评分的结果）
- **职责**：
  - 评估检索结果的相关性和质量
  - 执行"核心死磕，边缘平替"逻辑：
    - `Core_Must_Find` 引用必须找到原文，否则标记缺失
    - `Optional_Enhance` 引用可接受语义等价替代
- **实现**：调用高级大模型

### Module 06 — 严谨溯源合成智能体 Grounded Synthesizer Agent

- **输入**：`judged_results.json`（Module 05 输出）
- **输出**：最终 SFT 数据（含思考轨迹 + 回答 + 溯源信息）
- **职责**：
  - 合成最终 SFT 训练数据
  - 每句话强制标注引用出处
  - 引用文献 ID 必须有效
- **实现**：调用擅长长文本总结的大模型

### 全局中枢 — 树状状态机 Tree Orchestrator

- **职责**：维护系统状态，串联各模块执行流程，管理消息路由
- **实现**：基于 Python 状态机

---

## 核心数据结构

### AnchorBundle anchor_bundle.json — Module 00 输出

| 字段 | 类型 | 说明 |
|------|------|------|
| `schema_version` | `str` | 格式版本号 |
| `paper_id` | `str` | 论文标识符 |
| `anchor` | `AnchorMeta` | 锚点论文元信息：标题、作者、DOI、摘要 |
| `eu_nodes` | `List[EUNode]` | 认知单元列表 |
| `references` | `List[Reference]` | 引用文献列表 |
| `alignments` | `List[Alignment]` | 引用 ↔ 认知节点对齐记录 |
| `convert_status` | `str` | OK / WARNING / SKIPPED / ERROR |

### EUNode 认知节点

| 字段 | 类型 | 说明 |
|------|------|------|
| `node_id` | `str` | 如 `claim_1`、`mechanism_1` |
| `dimension` | `str` | assumption / claim / mechanism / evidence / boundary / contrast / open |
| `text` | `str` | 节点文本描述 |
| `source_section` | `str` | 来源段落：ABSTRACT / RESULTS / DISCUSSION 等 |
| `confidence` | `float` | 置信度 0.0–1.0 |
| `indegree` | `int` | 关联的引用数量 |
| `search_queries` | `dict` | 预生成的搜索查询词 |

### Reference 引用

| 字段 | 类型 | 说明 |
|------|------|------|
| `ref_id` | `str` | 如 `ref_1` |
| `ref_num` | `int` | 引用编号 |
| `title` | `str` | 文献标题 |
| `doi` | `str?` | DOI |
| `authors` | `List[str]` | 作者列表 |
| `year` | `int?` | 发表年份 |
| `abstract` | `str?` | 摘要 |
| `citation_type` | `str` | supportive / contrastive / derivative |
| `citation_type_confidence` | `float` | 引用类型置信度 |
| `citation_context` | `str` | 引用上下文 |

### Alignment 对齐

| 字段 | 类型 | 说明 |
|------|------|------|
| `ref_id` | `str` | 对应的引用 ID |
| `citation_type` | `str` | 引用类型 |
| `cognitive_nodes` | `dict` | 按维度分组的认知节点关联 |
| `alignment_reasoning` | `str` | 对齐推理说明 |
| `alignment_source` | `str` | 对齐来源 |

`cognitive_nodes` 内部按维度分组，每个维度包含零或多个 `{local_id, anchor_text, confidence}`。

---

## 技术要求

- **Python ≥ 3.10**
- **模块可替换性**：每个模块的实现可独立替换
- **独立可验证性**：每个模块必须有独立的测试方案
- **开源代码复用**：优先使用现有开源库

---

## model_llm — 统一 LLM 接口

> 源文件：[`sft_pipeline/model_llm/`](sft_pipeline/model_llm/)

**所有需要调用大模型的模块（Module 03、05、06 等）必须从此包导入，禁止各模块自行封装 HTTP 调用。**

### 导入方式

```python
from sft_pipeline.model_llm import LLMConfig, OpenAICompatibleLLM, MockLLM
```

### LLMConfig

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `base_url` | `str` | — | OpenAI 兼容 API 的 base URL |
| `model` | `str` | `"gpt-4o"` | 模型名称 |
| `temperature` | `float` | `0.3` | 采样温度 |
| `max_tokens` | `int` | `4000` | 最大生成 token 数 |
| `retry_count` | `int` | `3` | JSON 解析失败时的最大重试次数 |
| `api_key` | `str` | `""` | 直接配置的 API key（优先级高于环境变量） |
| `api_key_env` | `str` | `"LLM_API_KEY"` | 回退读取的环境变量名 |

### LLMInterface 调用方法

| 方法签名 | 返回值 | 说明 |
|----------|--------|------|
| `generate(prompt, system_prompt, temperature, max_tokens)` | `str` | 返回原始文本 |
| `generate_json(prompt, system_prompt, temperature, max_tokens)` | `dict` | 返回解析后的 JSON，内部自动重试 |

### 可用实现

| 类 | 用途 |
|----|------|
| [`OpenAICompatibleLLM`](sft_pipeline/model_llm/interface.py:120) | 正式调用，支持任何兼容 `/v1/chat/completions` 的服务 |
| [`MockLLM`](sft_pipeline/model_llm/interface.py:196) | 单元测试用，无需真实 API，通过 `.call_log` 可查看调用记录 |

### 使用示例

```python
from sft_pipeline.model_llm import LLMConfig, OpenAICompatibleLLM, MockLLM

# 正式调用
cfg = LLMConfig(base_url="http://your-endpoint/v1/", api_key="sk-xxx")
llm = OpenAICompatibleLLM(config=cfg)
text = llm.generate("Summarize the paper.")
data = llm.generate_json("Return JSON with key 'result'.")

# 单元测试用 Mock（无需真实 API）
mock = MockLLM(responses={"summarize": '{"subtasks": ["task1"]}'})
result = mock.generate_json("please summarize this")
assert mock.call_log[0]["method"] == "generate_json"
```
