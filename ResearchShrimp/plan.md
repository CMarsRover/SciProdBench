# Deep Research 金标思考轨迹生成系统 — 设计方案

> 状态：设计定稿（library 重构完成） | 最后更新：2026-04-14

---

## 0. 目标定位

本系统以论文内知识图谱（Epistemic Unit Graph，由 `ResearchFish/QaAgent` 产生）为地基，
通过多智能体协作，自动生成面向深度研究问题的**金标思考轨迹**（Gold-Standard Reasoning Trajectories）。

产出物兼具三种用途：

- **SFT 训练数据**：金标轨迹（所有 KSQ 均通过 Supervisor 验收的最终路径）
- **DPO 训练对**：完整轨迹树中的 (失败分支, 修正分支) 对，分 KSQ 级和路径级两种粒度
- **Benchmark**：金标轨迹作为评测基准，衡量模型的深度研究能力

---

## 1. 问题定义

### 1.1 输入

- 主 Query（由图谱子图采样生成，已包含隐式子问题结构）
- 种子论文库（构建 Query 所用的论文，含其 EU 图内的所有引用文献）

### 1.2 输出

**金标轨迹**（SFT / Benchmark 用）：
- KSQ 分解与动态演化过程
- 搜索行为序列（工具调用 + 关键词演化）
- 中间推理步骤（置信度更新、策略切换）
- 最终结论与依据

**完整轨迹树**（DPO 用，由 Recorder 保存）：
- 所有已回滚的失败分支（KSQ 级）
- 所有路径修正事件（路径级）
- 每次 Harness 注入内容与层级
- KSQ 图谱变更历史（增删改操作序列）

### 1.3 质量约束

- 轨迹须满足主 Query 的**问题结构**（所有 KSQ 均有显式答案）
- 轨迹可偏离图谱路径，但每一步须有依据、有上下逻辑承接
  - 接受：新文献支持的不同论证路径
  - 接受：比图谱更简洁或更迂回但逻辑自洽的路径
  - 拒绝：跳过必要证据层直达结论
  - 拒绝：将边界性结论（boundary 节点）表述为确定性结论

---

## 2. 技术栈

| 组件 | 来源 | 本地参考 |
|---|---|---|
| Agent 执行框架 | 自写异步主循环（无框架依赖） | — |
| 事件溯源 | SQLite append-only 事件日志 | — |
| KSQ 图谱持久化 | `learn-claude-code/s12` task graph 模式 | [refs/s12_task_graph.md](refs/s12_task_graph.md) |
| 跨 Query 知识 Memory | `learn-claude-code/s09` memory system 模式 | [refs/s09_memory_system.md](refs/s09_memory_system.md) |
| 上下文压缩 | `learn-claude-code/s06` 四杠压缩策略 | [refs/s06_context_compact.md](refs/s06_context_compact.md) |
| Prompt 初稿 | `SalesforceAIResearch/enterprise-deep-research` | [refs/salesforce_edr_prompts.md](refs/salesforce_edr_prompts.md) |
| Explorer 模型 | gpt/Google Gemini（深度研究能力强，支持 web browsing,claude现在无法做生物方面的知识） | — |
| Supervisor 模型 | gpt/gemini（推理与评判能力） | — |
| 配置管理 | 统一解耦的 Agent 配置模块（见 §8） | — |

**执行策略**：自写异步主循环驱动 KSQ 图谱状态机，无 LangGraph / LangChain 依赖。
`interrupt` 语义通过循环内条件分支实现；`checkpoint` 通过磁盘 KSQ 状态文件实现。
各 Agent 均为无状态调用，状态在磁盘而非对话历史。

**Prompt 借鉴策略**（详见 [refs/salesforce_edr_prompts.md](refs/salesforce_edr_prompts.md)）：

- `reflection_instructions` → Supervisor KSQ 级评分 prompt 初稿
- `query_writer_instructions` → Planning Agent prompt 初稿
- `summarizer_instructions` → Read Agent 证据提取 prompt 初稿
- 需从零写：`signal_done` 汇报格式、Harness 注入决策、路径级图谱监控

---

## 3. 系统架构

### 3.1 角色与信息可见度

| 角色 | 图谱可见度 | 模型 | 职责 |
|---|---|---|---|
| **Planning Agent** | 不可见 | Gemini Flash | KSQ 图谱的增删改查，研究策略决策 |
| **Search Agent** | 不可见 | Gemini Flash | 执行单个 KSQ 的搜索操作 |
| **Read Agent** | 不可见 | Gemini Flash | 对特定文献执行深读 |
| **Supervisor** | 完整子图可见 | Claude Opus | KSQ 级验收 + 路径级健康监控 |
| **Router** | 元数据可见 | — | 按 token 预算分级返回论文内容 |
| **Recorder** | 轨迹可见 | — | SQLite 事件溯源，记录完整轨迹树 |

Explorer = Planning Agent + Search Agent + Read Agent 的总称。

### 3.2 Explorer 双层结构

```
Explorer
  ├── Planning Agent（策略层）
  │     看到：KSQ 图谱概览（ksq_list，compact）
  │     工具：ksq_create / ksq_update / ksq_delete / ksq_relink
  │     触发：KSQ_APPROVED 后 / 搜索发现新方向时
  │     特性：永远无状态——每次从磁盘读，不积累对话历史
  │
  ├── Search Agent（执行层）
  │     看到：当前 KSQ + 相关 paper L0 摘要
  │     工具：search() / fetch_l1()
  │
  └── Read Agent（执行层）
        看到：当前 KSQ + 目标文献
        工具：read_full() / extract_section()
```

### 3.3 Supervisor 双维度触发


| 维度 | 触发时机 | 输入 | 介入方式 |
|---|---|---|---|
| **KSQ 级** | Explorer 调用 `signal_done()` | KSQDonePayload（≤500 tokens） | 评分 → 通过 or KSQ Harness |
| **路径级** | Planning Agent 修改 KSQ 图谱时 | 图谱 diff + 当前图谱快照 | 通过 or Path Harness + 图谱修正 |

Supervisor **从不**读取 Explorer 的对话历史，只消费结构化 payload。

### 3.4 总体执行流程

```
初始化
  ├── 加载本地库（种子论文 + EU 图引用文献）
  ├── 初始化 KSQ 图谱（.research/ksqs/{query_id}/）
  └── Planning Agent 分解初始 KSQ 列表
          ↓
  Supervisor 路径级验证初始 KSQ 覆盖度
          ↓
  ┌─────── KSQ 精炼循环（按依赖顺序）───────┐
  │                                         │
  │  Planning Agent 选取当前可执行 KSQ       │
  │          ↓                              │
  │  Search / Read Agent 执行               │
  │  （结果落磁盘，context 留标记）          │
  │          ↓                              │
  │  Explorer 调用 signal_done(ksq_id)      │
  │          ↓                              │
  │  Supervisor KSQ 级评分                  │
  │    ├── 通过 → KSQ 完成，解锁下游        │
  │    │         Planning Agent 更新图谱    │
  │    └── 失败 → KSQ Harness（渐进）       │
  │             LangGraph 回滚该 KSQ        │
  │             Recorder 保存失败分支       │
  │             Search/Read 重做该 KSQ     │
  │                                         │
  │  Planning Agent 发现新方向时             │
  │    → ksq_create() 动态新增              │
  │    → Supervisor 路径级检查              │
  │       ├── 通过 → 图谱更新              │
  │       └── 异常 → Path Harness          │
  │                 Planning Agent          │
  │                 在当前图谱上做 graph_ops│
  └─────────────────────────────────────────┘
          ↓
  全部 KSQ 通过 → 金标轨迹完成
```

---

## 4. KSQ 动态图谱

> 持久化模式参考：[refs/s12_task_graph.md](refs/s12_task_graph.md)

### 4.1 KSQ 记录结构

每个 KSQ 存储为独立 JSON 文件，对应 s12 的 `task_{id}.json`，在其字段基础上扩展：

```python
# .research/ksqs/{query_id}/ksq_{id}.json
{
    "id": "ksq_001",
    "query_id": "query_abc123",
    "question": "What is the mechanism of X?",
    "status": "pending",      # pending | in_progress | completed | partial | deleted
    "blocked_by": [],         # 必须先完成的 KSQ id
    "blocks": [],             # 完成后解锁的 KSQ id
    "spawned_by": null,       # 动态新增时填父 KSQ id，初始分解为 null
    "attempts": 0,            # Harness 注入次数
    "harness_level": null,    # L0 | L1 | L2 | null
    "summary": null           # KSQSummary，completed 后写入
}
```

KSQ 完成时自动调用 `_clear_dependency`，从所有下游 KSQ 的 `blocked_by` 中移除自身。

### 4.2 Planning Agent 的 KSQ 工具集

```python
ksq_list(query_id)                         # 紧凑概览，注入 Planning Agent context
ksq_create(query_id, question,
           blocked_by=[], spawned_by=None) # 新增 KSQ（初始 or 动态）
ksq_update(ksq_id, status, summary)        # 更新状态和摘要
ksq_delete(ksq_id)                         # 标记 deleted（图谱修正时）
ksq_relink(ksq_id, blocked_by, blocks)     # 调整依赖关系
```

### 4.3 路径级修正（Path Harness 触发后）

不回退图谱快照，在当前图谱上直接执行 graph_ops（省 token，DPO pair 粒度更精准）：

```python
graph_ops: [
    {"op": "DELETE",  "ksq_id": "ksq_3a"},
    {"op": "MODIFY",  "ksq_id": "ksq_3",  "question": "...（收窄后）"},
    {"op": "RELINK",  "ksq_id": "ksq_4",  "blocked_by": ["ksq_3"]},
]
```

Recorder 写入 `GRAPH_CORRECTED` 事件，记录修正前后的图谱 diff。

**DPO pair（路径级）**：

```
rejected：导致路径问题的 graph_ops（或 add_ksq 决策）
chosen：  Path Harness 后的修正 graph_ops
context： 当前图谱快照 + Path Harness 内容
```

---

## 5. Supervisor 评分与 Harness 机制

### 5.1 KSQ 级触发

Explorer 调用 `signal_done(ksq_id, summary, confidence)` 时触发。
Supervisor 只接收结构化 payload：

```python
@dataclass
class KSQDonePayload:
    ksq_id: str
    answer: str
    confidence: float
    evidence: List[SourceRef]        # 关键来源（≤5 条）
    reasoning_summary: str           # 推理链摘要（≤300 tokens）
    boundary_declarations: List[str]
```

### 5.2 KSQ 评分标准

**机械检查**（可程序化）：
- 有显式答案或"无法回答 + 原因"声明
- 结论有 ≥2 个来源支撑
- boundary 类内容附有不确定性声明

**语义检查**（Supervisor LLM 判断）：
- 每一步有依据、有上下逻辑承接
- 无证据跳跃
- 置信度表述与证据强度匹配

### 5.3 KSQ Harness 渐进层级

| 层级 | 触发条件 | 介入方式 | Token 预算 |
|---|---|---|---|
| L0 | 首次失败 | 纯逻辑约束 | ≤80 tokens |
| L1 | 第 2 次失败 | 方向性提示 | ≤150 tokens |
| L2 | 第 3 次失败 | 收窄搜索框架（不揭示答案） | ≤250 tokens |
| 接受 | 第 4 次仍失败 | 接受当前最优，标记 `partial` | — |

Harness **不揭示图谱内容**，不直接给出答案或关键词。

### 5.4 KSQ 级分支回滚

LangGraph 回滚至该 KSQ 开始前的 checkpoint，重启上下文：

```
已完成 KSQ 摘要（compressed，从磁盘读）
+ 当前 KSQ 描述
+ Harness 约束
```

### 5.5 路径级触发与 Path Harness

Supervisor 检查 Planning Agent 的图谱变更，触发条件：
- KSQ 数量超过初始分解的 2 倍
- 新增 KSQ 偏离原始 Query 的问题结构
- KSQ 依赖链出现循环或跳跃

Path Harness 注入后 Planning Agent 执行 graph_ops（见 §4.3），不触发 LangGraph 深层回滚。

---

## 6. Token 效率架构

> 压缩模式参考：[refs/s06_context_compact.md](refs/s06_context_compact.md)

### 6.1 三区划分

```
Hot Zone（各 Agent 的 live context）
  ├── Planning Agent：System + ksq_list 快照（每次调用重新从磁盘读）
  ├── Search/Read：System + 当前 KSQ + 相关 paper L0
  └── Supervisor：System + KSQDonePayload or 图谱 diff

Warm Zone（LangGraph checkpoint，RAM）
  └── 当前分支 checkpoint，用于 KSQ 级 rollback

Cold Zone（磁盘，Recorder SQLite + .research/）
  └── 完整轨迹树、所有失败分支、所有原始工具输出
```

### 6.2 四杠压缩（对应 s06，具体实现见参考文件）

| 杠 | ResearchShrimp 触发点 | context 中留下 |
|---|---|---|
| Lever 0（大输出落盘） | search/read 原始结果写入 paper cache | `[Read: {title}, stored]` |
| Lever 1（micro-compact） | KSQ 完成后原始步骤压缩 | `[KSQ_001: {summary_ref}]` |
| Lever 2（auto-compact） | Explorer context > 12k tokens | 强制 KSQ 边界压缩 |
| Lever 3（Planning Agent） | Planning Agent 天然无状态 | 策略层零积累 |

### 6.3 Router token 预算

```python
ROUTER_TOKEN_BUDGET = {
    "L0_per_paper": 200,   # title + abstract + key metadata
    "L0_top_k": 5,
    "L1_per_section": 500,
    "L2_per_eu": 300,
}
```

### 6.4 Context 规模估算（5-KSQ query）

| 阶段 | 无压缩 | 三区 + 四杠 |
|---|---|---|
| 完成第 3 个 KSQ 时 Explorer context | ~18k tokens | ~5k tokens |
| 一次 KSQ rollback 重试的 context | ~8k tokens | ~2.5k tokens |
| 整个 query Explorer 总 token 消耗 | ~50k | ~15k |

---

## 7. 本地搜索库（library/）

> **实现状态**：已重构为独立 `library/` 模块，使用 BM25 检索（2026-04-14）

本地库与 Memory 系统严格分离：

| 系统 | 职责 | 磁盘位置 |
|------|------|----------|
| **library/** | 可检索的文献仓库，Router 入口 | `.research/library/` |
| **memory/** | 跨 query 积累的知识 | `.research/memory/` |

### 7.1 初始化

以构建 Query 的原始论文集 + **EU 图内所有引用文献**作为种子库启动。
每次 `save_paper(level=L0)` 会自动触发 BM25 索引增量更新。

### 7.2 层级设计

不需要下载具体文献

| 层级 | 内容 | 适用范围 | 写入时机 |
|------|------|----------|----------|
| L0 | 标题 + 摘要 + 元数据 | 所有文献 | 默认写入，自动更新 BM25 索引 |
| L1 | 结构化段落（按 Section 切分） | Explorer 决定深读时 | 按需写入 |
| L2 | 轻量 EU 结构提取 | 仅种子库论文 | 初始化时预加载 |

**非种子库 Web 文献**：默认 L0，Explorer 可请求 L1（Router 实时抓取）。

### 7.3 跨 Query 累积

本地库在多个 Query 之间累积，每步检索来源标记：`seed` / `citation` / `accumulated` / `web`。

### 7.4 搜索方案：BM25

| | 旧（Jaccard）| 新（BM25）|
|--|--|--|
| 词频考虑 | ❌ | ✅ TF 加权 |
| 稀有词权重 | ❌ | ✅ IDF 加权 |
| 文档长度归一化 | ❌ | ✅ |
| 标题加权 | ❌ | ✅ 标题文本 2× 重复 |
| 依赖 | 无 | `rank-bm25`（纯 Python） |

索引语料：`{title} {title} {L0_abstract}`（title 重复 2 次加权）。
语料持久化到 `.research/library/.bm25_corpus.json`，启动时 lazy 重建，无需重解析全部 `.md`。

### 7.5 模块结构

```
library/
  __init__.py     # 统一入口：save_paper / search_papers / route_paper
  types.py        # PaperLevel, SourceType, SearchHit, RouterResult
  store.py        # 文件 CRUD（papers/{paper_id}.md）
  index.py        # LibraryIndex：BM25 + Jaccard fallback + 语料持久化
  searcher.py     # search_papers()：排序 + 内容加载
  router.py       # route_paper() / get_context_papers()：token 预算路由
```

---

## 8. 持久化与 Memory 系统

> 持久化模式参考：[refs/s12_task_graph.md](refs/s12_task_graph.md)
> Memory 模式参考：[refs/s09_memory_system.md](refs/s09_memory_system.md)

### 8.1 磁盘布局

```
.research/
  library/                        ← 统一本地文献库（BM25 检索）
    papers/
      {paper_id}.md               # L0/L1/L2 层级内容
    .bm25_corpus.json             # 持久化语料，启动时 lazy 重建索引
  memory/                         ← 跨 query 积累的知识（非文献）
    ksq_answers/
      {prefix}/
        {question_hash}.md        # 跨 query 可复用的 KSQ 摘要
    search_patterns.md            # 搜索策略反馈
    MEMORY.md                     # 索引（200 行上限）
  ksqs/
    {query_id}/
      ksq_{id}.json               # KSQ 图谱（s12: task_{id}.json）
      events.jsonl                # append-only 事件日志
  trajectories/
    {query_id}/
      events.db                   # SQLite（Recorder 主存）
      gold.json                   # 最终金标轨迹
```

**设计原则**：论文内容（文献库）与学习知识（memory）严格分离。
- `library/papers/` ← 所有文献内容，Router 入口，BM25 可检索
- `memory/ksq_answers/` ← 跨 query 可复用的答案
- `memory/search_patterns.md` ← 有效/无效搜索策略

### 8.2 Memory 两种类型

| s09 类型 | 用途 | 写入时机 |
|----------|------|----------|
| `project` | ksq_answers（可复用 KSQ 摘要） | KSQ 被 Supervisor 验收后 |
| `feedback` | search_patterns（有效/无效策略） | Planning Agent 做图谱修正后 |

> **注意**：原设计中的 `reference`（paper cache）已迁移到 `library/`，不再属于 memory。

### 8.3 各 Agent 加载策略

**Planning Agent**（永远无状态，每次调用从磁盘读）：

- 加载：`ksq_list(query_id)` + 当前触发事件
- 不加载：任何对话历史、paper 内容

**Search / Read Agent**（每 KSQ 独立上下文）：

- 加载：当前 KSQ + 相关 ksq_answers（≤3 条）+ 相关 paper L0（≤5 篇）
- 不加载：完整对话历史、其他 query 内容

**Supervisor**（每次 signal_done 全新调用）：

- 加载：KSQDonePayload（≤500 tokens）+ 知识图谱子图
- 不加载：Explorer 任何历史

### 8.4 Digest（对应 s09 DreamConsolidator）

每完成 N 个 query 后触发，复用 s09 的 7 门控 + PID 锁机制：

1. 合并 ksq_answers 中语义相近条目（去重）
2. 清理低命中率的 search_patterns
3. LRU 淘汰 paper cache 的 L1/L2（L0 永久保留）
4. 重建 `MEMORY.md` 索引，保持 200 行以内

---

## 9. 轨迹数据结构

### 9.1 金标轨迹（最终输出）

```
GoldTrajectory:
  query: str
  ksqs: List[KSQ]              # 最终完整图谱（含动态新增）
  steps: List[TrajectoryStep]  # 按时序排列的最终通过路径
  final_answer: str
  rubric_scores: RubricResult  # 内容六维 + 过程六维
```

### 9.2 完整轨迹树（Recorder 保存）

```
TrajectoryTree:
  query: str
  events: List[Event]
  branches:
    KSQ_i:
      attempt_1: [steps...] + KSQ_ROLLED_BACK + harness_L0
      attempt_2: [steps...] + KSQ_APPROVED
  graph_history: [KSQ_CREATED, KSQ_SPAWNED, GRAPH_CORRECTED, ...]
  dpo_pairs:
    ksq_level:  List[(rejected_branch, chosen_branch)]
    path_level: List[(rejected_graph_ops, chosen_graph_ops)]
```

### 9.3 事件类型（Recorder 记录）

```
KSQ_CREATED     # 初始分解 or 动态新增
KSQ_STARTED     # 开始执行
KSQ_DONE        # signal_done() 触发
KSQ_APPROVED    # Supervisor 验收通过，解锁 downstream
KSQ_ROLLED_BACK # KSQ 失败，回滚（含 harness 内容）
KSQ_SPAWNED     # 搜索中动态新增子 KSQ
GRAPH_CORRECTED # Path Harness 触发后的图谱 diff
TRAJECTORY_DONE # 全部 KSQ 通过，金标轨迹完成
```

### 9.4 TrajectoryStep 结构

```
TrajectoryStep:
  step_id: int
  ksq_id: str
  action_type: "search" | "read" | "reason" | "signal_done" | "plan"
  action_content: dict          # 紧凑摘要，不含原始工具输出
  confidence_snapshot: dict[ksq_id → float]
  sources_used: List[SourceRef] # 含 seed/citation/accumulated/web 标记
  timestamp: datetime
```

---

## 10. 统一 Agent 配置模块

```python
# ResearchShrimp/config.py

AGENT_CONFIG = {
    "planning_agent": {
        "provider": "google",
        "model": "gemini-2.0-flash",
        "temperature": 0.5,
        "max_tokens": 2048,
        "stateless": True,
    },
    "search_agent": {
        "provider": "google",
        "model": "gemini-2.0-flash",
        "temperature": 0.5,
        "max_tokens": 2048,
    },
    "read_agent": {
        "provider": "google",
        "model": "gemini-2.0-flash",
        "temperature": 0.3,
        "max_tokens": 2048,
    },
    "supervisor": {
        "provider": "anthropic",
        "model": "claude-opus-4-6",
        "temperature": 0.3,
        "max_tokens": 4096,
    },
    "ksq_validator": {
        "provider": "anthropic",
        "model": "claude-sonnet-4-6",
        "temperature": 0.1,
    },
}

TOKEN_BUDGET = {
    # Router
    "router_l0_per_paper": 200,
    "router_l0_top_k": 5,
    "router_l1_per_section": 500,
    "router_l2_per_eu": 300,
    # Harness
    "harness_l0_max_tokens": 80,
    "harness_l1_max_tokens": 150,
    "harness_l2_max_tokens": 250,
    # KSQ 摘要
    "ksq_summary_max_tokens": 300,
    "signal_done_reasoning_max_tokens": 300,
    # 压缩阈值
    "explorer_context_compact_threshold": 12000,
}
```

---

## 11. 评估体系

### 11.1 内容 Rubric（沿用 QaAgent 六维）

| 维度 | 评估内容 |
|---|---|
| `structure_alignment` | 轨迹是否覆盖了 Query 的全部论证结构 |
| `evidence_alignment` | 证据是否充分、来源是否可溯 |
| `mechanism_alignment` | 机制性解释是否完整、因果链是否清晰 |
| `boundary_alignment` | 边界条件和不确定性是否被正确声明 |
| `counterfactual_robustness` | 结论是否经过反例检验 |
| `citation_alignment` | 引用是否准确对应声明 |

### 11.2 过程 Rubric（新增六维）

| 维度 | 评什么 | 可观测信号 |
|---|---|---|
| `decomposition_quality` | KSQ 是否覆盖 Query 的论证结构 | KSQ 与图谱子问题的覆盖率 |
| `strategy_adaptation` | 遇到死胡同时是否有策略切换 | 关键词演化序列、工具切换记录 |
| `boundary_recognition` | 是否在正确位置承认不确定性 | boundary 类内容的处置方式 |
| `confidence_calibration` | 置信度更新是否跟随证据合理变化 | 每步置信度快照序列 |
| `self_recovery` | Harness 介入前能否自我纠偏 | Harness 注入日志与推理状态时序 |
| `source_triangulation` | 关键结论是否经过多源交叉验证 | 支撑同一结论的来源多样性 |

---

## 12. 开放问题

### 12.1 多 Query 轨迹的一致性评估

随着本地库累积，不同时序生成的轨迹难度会自然下降。
**方向**：在轨迹元数据中记录每步信息来源，评估时按来源分层报告难度分布。

### 12.2 KSQ 动态扩展的上限标定

Path Harness 的 2x 阈值需要根据实际数据标定，不同复杂度的 Query 可能有不同的合理上限。

---

## 13. 里程碑

| 阶段 | 目标 | 关键验收标准 |
|---|---|---|
| **M1** | 单 Query 单轨迹端到端（无 Supervisor 介入） | Planning Agent + Search/Read 完成 KSQ 分解 + 搜索 + 轨迹生成 |
| **M2** | KSQ 图谱持久化 + Planning Agent 无状态调用 | ksq_list / ksq_create / ksq_update 可用，context 压缩验证 |
| **M3** | Supervisor KSQ 级验证 + KSQ Harness | 至少一次 L0 Harness 触发并成功修正，DPO pair 可提取 |
| **M4** | 路径级监控 + Path Harness + 图谱修正 | GRAPH_CORRECTED 事件记录，路径级 DPO pair 可提取 |
| **M5** | 本地库初始化 + Router token 预算 | L0/L1 按预算分级返回，paper memory 跨 query 复用 |
| **M6** | Digest 整合 + 跨 query 累积 | ksq_answers 复用率 > 0，Digest 可触发 |
| **M7** | 批量生成（全量 Query） | 吞吐量 + 成本可接受 |
| **M8** | 轨迹质量评估 + Benchmark 构建 | 双层 Rubric 完整评分 |
