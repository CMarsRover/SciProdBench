# QaAgent — 基于认知图谱采样的科学问题生成 Harness

## 1. 概述

QaAgent 是 ResearchFish 管线的下游组件，接收上游提取的**认知图谱**（Epistemic Graph），通过子图采样、反向问题生成、六维 Rubric 评估、迭代改写，最终输出高质量的科学问答数据。

### 核心循环

```
┌──────────────────────────────────────────────────────────┐
│                    Agent Loop                            │
│                                                          │
│   ┌─────────┐    ┌──────────┐    ┌─────────┐            │
│   │ 子图采样 │───▶│ 问题生成 │───▶│ 规则过滤 │            │
│   └─────────┘    └──────────┘    └─────────┘            │
│        ▲                              │                  │
│        │                              ▼                  │
│   ┌─────────┐    ┌──────────┐    ┌─────────┐            │
│   │  改写   │◀───│  反馈    │◀───│ Rubric  │            │
│   │(LLM/启发)│   │ (失败维度)│    │ 六维评估 │            │
│   └─────────┘    └──────────┘    └─────────┘            │
│        │                              │                  │
│        └────── 未通过? 重新评估 ────────┘                  │
│                  通过? → 输出                             │
└──────────────────────────────────────────────────────────┘
```

### 多智能体架构

| Sub-Agent | 角色 | 默认模型 | 职责 |
|-----------|------|---------|------|
| Orchestrator | 协调器 | Claude | 规划、协调、决策 |
| Generator | 生成器 | GPT | 根据子图 LLM 生成问题 |
| Rewriter | 改写器 | Gemini | 根据 Rubric 反馈改写问题 |
| Rubric Scorer | 评估器 | — (确定性) | 六维评估，不调用 LLM |

---

## 2. 快速开始

### 2.1 安装依赖

```bash
pip install openai pyyaml
```

### 2.2 命令行使用

```bash
# 纯模板模式（无需 API Key）
python -m QaAgent --input output/DOI/vlm/DOI_hierarchy.json --output qa.json

# 单模型模式
python -m QaAgent \
  --input output/DOI/vlm/DOI_hierarchy.json \
  --config config/gpt.yaml \
  --target 10 --verbose

# 多智能体模式（推荐）
python -m QaAgent \
  --input output/DOI/vlm/DOI_hierarchy.json \
  --config config/gpt.yaml \
  --generator-config config/Claude.yaml \
  --rewriter-config config/gemini.yaml \
  --target 10 --report
```

**命令行参数**

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--input / -i` | 输入图谱文件 | 必需 |
| `--output / -o` | 输出 JSON | `qa_output.json` |
| `--config` | 主 LLM 配置 YAML | `None` (模板模式) |
| `--generator-config` | Generator 的 LLM 配置 | 同 `--config` |
| `--rewriter-config` | Rewriter 的 LLM 配置 | 同 `--config` |
| `--file-type` | `auto / paper_graph / hierarchy / units` | `auto` |
| `--target / -t` | 目标问题数量 | `10` |
| `--strategies` | 指定采样策略 | 自动选择 |
| `--no-llm` | 禁用 LLM | `False` |
| `--pass-threshold` | Rubric 通过阈值 | `0.6` |
| `--seed` | 随机种子 | `42` |
| `--verbose / -v` | 详细输出 | `False` |
| `--report` | 输出通过的问题详情 | `False` |

### 2.3 Python API 使用

```python
from QaAgent.config import AgentConfig
from QaAgent.agent import QaAgent
from QaAgent.tools import GraphReader

# 加载图谱（含引用对齐边）
graph = GraphReader.load_from_hierarchy(
    "output/DOI/vlm/DOI_hierarchy.json",
    paper_graph_path="output/DOI/vlm/DOI_paper_graph.json",
)

# 配置 Agent
config = AgentConfig.from_multi_yaml(
    orchestrator_path="config/Claude.yaml",
    generator_path="config/gpt.yaml",
    rewriter_path="config/gemini.yaml",
)
config.rubric.pass_threshold = 0.7

# 运行
agent = QaAgent(config)
result = agent.run(graph, target_questions=10)

# 输出
agent.save_result(result, "qa_output.json")
print(f"通过 {result.passed_questions}/{result.total_questions} 个问题")
```

### 2.4 LLM 配置文件格式

```yaml
# config/gpt.yaml
model_name: "gpt-4o"
api_key: "sk-..."
api_base_url: "https://api.openai.com/v1"
temperature: 0.15
max_tokens: 16384
```

---

## 3. 架构设计

### 3.1 模块依赖关系

```
                        ┌─────────┐
                        │  cli.py  │
                        └────┬────┘
                             │
                        ┌────▼────┐
                        │ agent.py │ ◀── 核心循环
                        └────┬────┘
               ┌─────────┬──┴──┬──────────┬──────────┐
               ▼         ▼     ▼          ▼          ▼
          ┌─────────┐ ┌────┐ ┌───────┐ ┌───────┐ ┌───────┐
          │ planner │ │hook│ │context│ │prompt │ │memory │
          └────┬────┘ └────┘ └───────┘ └───────┘ └───┬───┘
               │                                      │
               └──────────────┬───────────────────────┘
                              ▼
                        ┌──────────┐
                        │ schemas  │ ◀── 数据模型
                        └──────────┘
                              ▲
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        ┌──────────┐   ┌──────────┐   ┌──────────┐
        │  tools/  │   │ rubrics/ │   │ config   │
        │  (5个)   │   │  (8个)   │   │          │
        └──────────┘   └──────────┘   └──────────┘
```

### 3.2 文件清单 (6250 行)

```
QaAgent/
├── __init__.py              # 包声明 (16)
├── __main__.py              # python -m QaAgent 入口 (4)
├── schemas.py               # 所有数据模型 (263)
├── config.py                # LLM / Rubric / Agent 配置 (133)
├── agent.py                 # 核心 Agent 循环 (624)
├── cli.py                   # 命令行接口 (215)
├── memory.py                # 跨会话记忆 (416)
├── context.py               # 上下文窗口管理 (140)
├── hooks.py                 # 事件钩子系统 (131)
├── planner.py               # 执行规划器 (418)
├── prompt.py                # LLM 提示组装 (195)
├── e2e_test.py              # 端到端验证脚本 (867)
├── tools/
│   ├── __init__.py          # (26)
│   ├── graph_reader.py      # 知识图谱加载 (172)
│   ├── subgraph_sampler.py  # 六策略子图采样 (353)
│   ├── question_generator.py # LLM/模板问题生成 (481)
│   ├── rule_filter.py       # 规则过滤 (142)
│   └── rewriter.py          # LLM 改写 (157)
└── rubrics/
    ├── __init__.py          # (28)
    ├── base.py              # Rubric 抽象基类 (143)
    ├── scorer.py            # 多维评分器 + 动态层 (219)
    ├── structure.py         # 结构对齐 (232)
    ├── evidence.py          # 证据对齐 (175)
    ├── mechanism.py         # 机制对齐 (162)
    ├── boundary.py          # 边界对齐 (124)
    ├── counterfactual.py    # 反事实鲁棒 (200)
    └── citation.py          # 引用对齐 (214)
```

---

## 4. 核心模块详解

### 4.1 数据模型 (`schemas.py`)

所有模块间数据流转的统一语言。核心类型：

```
EpistemicNode        认知节点 (experiment / evidence / claim / mechanism / ...)
    ├── local_id     节点 ID
    ├── dimension    所属维度 (Dimension 枚举)
    ├── text         节点文本
    ├── citations    引用的参考文献编号列表
    └── confidence   置信度 [0, 1]

HierarchyEdge        EU→EU 层级关系边
    ├── source / target
    ├── relation_type   (produces / supports / explains / constrains / ...)
    └── confidence

CitationEdge         EU→CitedPaper 引用对齐边
    ├── source_node     EU 节点 ID
    ├── target_paper    被引文献 ref_id
    ├── relation_type   CITED_SUPPORTING / CITED_DERIVATIVE / CITED_CONTRASTING
    ├── anchor_text     引文锚文本
    └── confidence

KnowledgeGraph       完整知识图谱
    ├── nodes            dict[str, EpistemicNode]
    ├── edges            list[HierarchyEdge]      EU↔EU
    ├── citation_edges   list[CitationEdge]        EU→Paper
    ├── cited_papers     dict[str, CitedPaper]
    └── subgraph(node_ids)  → 精确切割子图，保留相关引用边和被引文献

SubgraphSlice        采样得到的子图切片 + 采样元信息
GeneratedQuestion    生成的问题 + 来源子图引用
RubricResult         六维评分结果 + 动态层条目
```

**`subgraph()` 筛选逻辑**：当从完整图谱中提取子图时，会自动：
1. 筛选子图节点之间的层级边
2. 筛选 `source_node ∈ 子图` 的引用对齐边
3. 根据引用对齐边 + 节点 `citations` 字段，只保留相关的 `cited_papers`

### 4.2 Tools 工具集 (`tools/`)

| 工具 | 职责 | 关键方法 |
|------|------|---------|
| `GraphReader` | 从 JSON 加载知识图谱 | `load_from_paper_graph()` — 全量格式（含引用对齐边）<br>`load_from_hierarchy()` — 层级 + 可选 paper_graph 补充引用<br>`load_from_units()` — 仅节点（无边） |
| `SubgraphSampler` | 六策略子图采样 | `sample_bfs()` — 以 seed 节点 BFS 扩展<br>`sample_dimension_cover()` — 保证覆盖指定维度组合<br>`sample_path()` — 沿关系链条采样<br>`sample_entropy_driven()` — 优先采样高不确定性区域<br>`sample_top_down()` — 从高层 claim 向下遍历认知层级<br>`sample_citation_anchored()` — 以引用最密集节点为锚点扩展 |
| `QuestionGenerator` | 问题生成 | `generate_with_llm()` — LLM 根据子图生成<br>`generate()` — 模板匹配生成 |
| `RuleFilter` | 启发式规则过滤 | `filter()` — 检查长度、格式、接地性、幻觉、泄漏 |
| `Rewriter` | LLM 改写 | `rewrite_with_feedback()` — 根据 Rubric 失败维度定向改写 |

### 4.3 子图采样策略详解 (`subgraph_sampler.py`)

六种采样策略设计了不同的图谱探索方式，每种策略产出的子图在**形状、维度覆盖、结构连通性**上有本质差异，因此适合生成不同类型的科学问题。

所有策略都支持 `citation_aware` 参数：开启时会对有引用边的节点加分，使采样更偏向引用丰富的区域。

#### 认知层级模型

策略设计基于论文认知图谱的层级结构：

```
高层 (抽象)    claim / formulation / assumption      结论、假设
中层 (解释)    mechanism / boundary / contrast        机制、限制、对比
低层 (实证)    evidence / open                       证据、开放问题
底层 (实验)    experiment                            实验操作
```

#### 策略 A: BFS 扩展 — "以点带面"

```
算法: 选一个 seed 节点，BFS 逐层向邻居扩展
形状: 星形/树形，以 seed 为中心辐射
参数: seed_node, max_depth=2, max_nodes=10

           claim_1 (seed)
          /    |    \
    mech_1  evid_2  evid_1
    /   \     |       |
 exp_5  bnd_1 exp_1  exp_2
```

- **优势**：从核心论点出发自然覆盖多维度，结构连通性强
- **适用**：图谱边数充足（>5）时的默认选择
- **实测**：avg=0.845, **5/5 全通过**（覆盖 6 维）

#### 策略 B: 维度覆盖 — "强制拼盘"

```
算法: 先从每个必需维度各选一个节点，再随机补充邻居
形状: 离散拼凑，节点可能互不相连
参数: required_dims, max_nodes=10

Step 1: claim→claim_3, evidence→evidence_4, mechanism→mechanism_2, boundary→boundary_1
Step 2: 剩余预算随机补充节点 + 拉入邻居
```

- **优势**：保证维度多样性，可控性最强
- **弱点**：不保证节点间有边相连，structure_alignment 容易失败
- **适用**：维度 ≥ 3 时确保覆盖，配合改写循环弥补结构缺陷
- **实测**：avg=0.719, **0/5 通过**（结构断裂导致多维度低分）

#### 策略 C: 路径采样 — "顺藤摸瓜"

```
算法: 从起点沿出边方向一条路走到底，可指定关系链条
形状: 链状结构，极少分叉
参数: start_node, relation_chain=["supports","produces"], max_length=5

claim_1 ──[supports]──▶ evidence_1 ──[produces]──▶ experiment_2 ──▶ ...
```

- **优势**：链路清晰，天然适合因果推理问题
- **弱点**：维度覆盖窄（通常 2-3 维）
- **适用**：边数 ≥ 3，生成 "A 导致 B，B 支撑 C" 类问题

#### 策略 D: 熵驱动 — "哪里不确定去哪里"

```
算法: 计算每个节点的不确定性分数，从高熵节点向邻居扩展
形状: 局部簇，聚焦在图谱薄弱区域
参数: max_nodes=10

熵值 = (1 - confidence)
     + 0.3 if status == "unresolved"
     + 0.15 if status == "partial"
     + 0.1 if in_degree == 0
     + 0.15 * min(citation_count, 3)   ← citation_aware 时
```

- **优势**：自动聚焦最需要补强的薄弱区域
- **适用**：置信度分布不均匀时（部分节点低置信）
- **实测**：avg=0.857, **5/5 全通过**（聚焦 experiment→evidence 链）

#### 策略 E: 自顶向下 — "从结论追溯到实验"

```
算法: 从入度最高的高层节点 (claim/assumption) 出发，
      优先向底层方向 BFS，跨越完整认知层级
形状: 层级树，从抽象到具象
参数: max_depth=4, max_nodes=12

claim_1 (score=10+in_deg)
  ├── mechanism_1 (中层, 优先展开)
  │     ├── evidence_1 (低层, 最优先)
  │     └── experiment_2 (底层)
  ├── boundary_1 (中层)
  └── evidence_2 (低层)
```

BFS 邻居排序策略：低层节点优先入队，确保向下扩展：
```
experiment / evidence / open  → priority 2.0 (最先展开)
mechanism / boundary          → priority 1.0
claim / formulation           → priority 0.0 (最后展开)
```

- **优势**：跨越完整认知层级，生成需要深度推理的复杂问题
- **适用**：图谱含高层节点（claim/assumption/formulation）时**自动优先启用**
- **与 BFS 的区别**：BFS 是无方向性的扩展；top_down 有明确的"从结论到实验"方向

#### 策略 F: 引用锚点 — "围绕外部支撑展开"

```
算法: 以 citation_edges 最多的节点为锚点，BFS 扩展
形状: 以引用密集节点为中心的局部图
参数: max_depth=3, max_nodes=12

锚点选择:
  score = citation_edge_count * 3.0 + in_degree * 0.5
  优先选有层级邻居的节点（避免孤岛）

mechanism_1 (3 条引用边, 锚点)
  ├── ref_9  (CITED_SUPPORTING)
  ├── ref_16 (CITED_SUPPORTING)
  ├── claim_1 ← 向上
  └── evidence_1 ← 向下
```

- **优势**：子图自带丰富的引用上下文，citation_alignment 维度天然高分
- **适用**：citation_edges > 0 时，专门生成"引用是否充分支撑 claim"类问题
- **特点**：始终 `citation_aware=True`，即使未显式传入

#### 策略效果对比（实测数据）

以论文 `10.1101_2023.06.07.544120`（21 节点、22 边、10 条引用边）为例：

| 策略 | 子图形状 | 覆盖维度 | 结构连通性 | 适合的问题类型 | avg_score | pass_rate |
|------|---------|---------|-----------|---------------|-----------|-----------|
| **bfs** | 星形/树形 | 广（6维） | 强 | 围绕核心论点的综合问题 | 0.845 | 100% |
| **dimension_cover** | 离散拼凑 | 最广（可控） | 弱 | 跨维度对比（需改写补救） | 0.719 | 0% |
| **path** | 链状 | 窄（2-3维） | 最强 | 因果推理链问题 | — | — |
| **entropy_driven** | 局部簇 | 窄（2维） | 中 | 薄弱环节探究问题 | 0.857 | 100% |
| **top_down** | 层级树 | 广（纵深） | 强 | 跨层级推理问题 | — | — |
| **citation_anchored** | 引用中心 | 中 | 中 | 引用支撑分析问题 | — | — |

> `dimension_cover` 的低通过率不代表"坏策略"——它故意牺牲结构连通性换取维度覆盖，
> 设计上就是用来暴露失败模式的"挑战性策略"。Memory 的失败模式反馈用于调整采样参数，
> 但改写轮次仍固定封顶为 2。

### 4.4 Rubrics 评分体系 (`rubrics/`)

**双层架构**：

```
┌─────────────────────────────────────────────────────┐
│                   核心层 (固定)                       │
│   保证跨论文可比性，六维不变                           │
│                                                     │
│   结构对齐 ─ 证据对齐 ─ 机制对齐                      │
│   边界对齐 ─ 反事实鲁棒 ─ 引用对齐                    │
└─────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────┐
│                   动态层 (可变)                       │
│   每篇论文、每个子图动态选条目                         │
│                                                     │
│   SubgraphDynamicRubric:                            │
│     - 子图含 experiment → 检查 experiment→evidence   │
│     - 子图含 mechanism → 检查因果链完整性             │
│     - ...                                           │
└─────────────────────────────────────────────────────┘
```

**六维详解**：

| 维度 | 评估什么 | 检查项 |
|------|---------|--------|
| `structure_alignment` | 图/路径合法性 | 节点存在性、边类型合法、DAG 无环、无悬空节点 |
| `evidence_alignment` | evidence 是否真实支撑 claim | 可验证事实、supports 边有 evidence_text、语义相关 |
| `mechanism_alignment` | mechanism 是否解释而非复述 | 因果标记词、与 claim 不重复、explains 边质量、实体-活动-状态三元组 |
| `boundary_alignment` | boundary 是否降低结论强度 | limitation 描述、constrains/limits 边合法、boundary 具体性 |
| `counterfactual_robustness` | 去除关键节点后结论变化 | seed 节点关键性、evidence 移除后 claim 仍有支撑、mechanism 链完整性、单节点移除鲁棒 |
| `citation_alignment` | citation 是否真支撑而非背景噪声 | EU↔Paper 语义相关、anchor_text 非泛化背景、批量引用处理、citation edge type 与 dimension 一致、anchor_text 匹配度 |

### 4.5 Planner 规划器 (`planner.py`)

**认知层级模型**：

Planner 将 9 种 EU 维度划分为三个认知层级，作为策略选择和参数生成的基础：

```
高层 (HIGH)    claim, formulation, assumption      → 抽象结论
中层 (MID)     mechanism, boundary                 → 解释机制
低层 (LOW)     evidence, experiment, contrast, open → 实证基础
```

`_analyze_graph()` 统计各层级节点数量和 `layers_present`（有几个层级有节点），直接影响：
- 高层节点存在 → 自动启用 `top_down` 策略
- `layers_present` 决定 `top_down`/`citation_anchored` 的遍历深度

**决策链**：

```
_analyze_graph()        图谱静态特征
       │                  节点数、边数、维度分布、置信度
       │                  + 认知层级分布 (high/mid/low_level_count)
       │                  + 引用边数、含引用节点数
       │
_gather_insights()      从 Memory 获取:
       │                  ├── 该论文历史最优策略
       │                  ├── Rubric 失败模式分布 + 脆弱维度
       │                  └── 跨论文迁移知识 (被引论文的最优策略、失败模式)
       │
_select_strategies()    融合特征 + 记忆选策略:
       │                  ├── 0. 高层节点存在 → 首选 top_down
       │                  ├── 1. 历史最优策略优先
       │                  ├── 2. 被引论文最优策略作为候选
       │                  ├── 3. 图谱特征规则
       │                  │     边多(>5)→bfs  维度多(≥3)→dim_cover
       │                  │     置信度低(<0.5)→entropy  边≥3→path
       │                  └── 4. 脆弱维度高发策略降权（top_down 免降权）
       │
_strategy_params()      基于脆弱维度 + 层级深度微调参数:
       │                  ├── top_down: depth = min(5, layers+1), 脆弱→+1
       │                  ├── citation_anchored: depth = min(4, layers)
       │                  ├── bfs: depth=3, 有高层节点→4
       │                  ├── dim_cover: 脆弱→强制包含对应维度
       │                  ├── path: length=5, mechanism脆弱→6
       │                  └── 全部策略透传 citation_aware
       │
create_plan()           组装完整执行计划
                          每种采样策略单次最多生成 2 个问题
                          改写最多 2 轮，基础 rubrics 引导方向
```

### 4.6 Context Management (`context.py`)

**滑动窗口** + **优先级剪裁**，防止上下文越跑越长：

- 每轮迭代产生的信息按 `priority` 评分（系统信息 0.9、评估结果 0.7、采样信息 0.4）
- 当总 token 超限，低优先级 + 老轮次的条目被截断
- `summarize_old()` 可将早期条目压缩为摘要

### 4.7 Hooks 事件系统 (`hooks.py`)

不改核心循环即可扩展行为。预定义事件：

```
on_loop_start / on_loop_end         循环开始/结束
on_iteration_start / on_iteration_end  每轮迭代
on_subgraph_sampled                  子图采样完成
on_question_generated                问题生成完成
on_question_filtered                 过滤完成
on_rubric_evaluated                  Rubric 评估完成
on_question_rewritten                改写完成
```

内置 Hook：`LoggingHook`（日志）、`MetricsHook`（指标统计）。

### 4.8 Prompt Construction (`prompt.py`)

将系统说明、工具信息、约束和上下文组装成 LLM 提示。提供：

- `build_system_prompt()` — 系统级指令
- `build_generation_prompt()` — 根据子图生成问题的 prompt
- `build_rewrite_prompt()` — 附带 Rubric 反馈的改写 prompt
- `build_evaluation_summary()` — 评估结果摘要

---

## 5. Memory 机制

### 5.1 完整分类

| category | record_id 模式 | 写入时机 | 读取时机 | 影响什么 |
|----------|---------------|---------|---------|---------|
| `paper_profile` | `profile_{paper_id}` | Agent 启动 | Planner 跨论文迁移 | 论文相似度比较 |
| `strategy` | `strategy_{paper_id}_{name}` | 每轮迭代结束 | Planner 策略选择 | 优先用高分策略 |
| `question` | `q_{question_id}` | 问题通过 Rubric | 查询/统计 | 历史高分问题 |
| `rewrite_pattern` | `rw_{qid}_r{round}` | 每次改写后 | Rewriter/统计 | 改写策略优化 |
| `rewrite_summary` | `rw_summary_{paper_id}` | 改写记录写入后自动刷新 | Planner/调试 | 压缩后的改写失败签名摘要 |
| `rubric_failure` | `rubfail_{pid}_{strategy}_{ts}` | 每轮评估后 | Planner 脆弱维度 | 策略降权/参数调整 |

### 5.2 改写模式学习

每次改写后，将 `{失败维度, 问题专属失败项, 改写手法, 各维度分数变化}` 作为一条 `rewrite_pattern` 写入 Memory。专属失败项使用 `question_specific:{axis}` / `question_specific:{axis}:{item_id}` 签名压缩保存，避免把整段 rubric 和长问题文本无限堆积。

```
数据结构 (MemoryRecord, category="rewrite_pattern"):
  failed_dims      → ["mechanism_alignment", "boundary_alignment"]
  failure_signature→ ["mechanism_alignment", "question_specific:mechanism"]
  rewrite_type     → "llm" | "heuristic"
  score_before     → 0.65
  score_after      → 0.82
  delta            → +0.17
  dim_deltas       → {
                        "mechanism_alignment": {before: 0.45, after: 0.78, delta: +0.33},
                        "boundary_alignment":  {before: 0.30, after: 0.55, delta: +0.25},
                     }
  text_before      → "原始问题文本..."
  text_after       → "改写后问题文本..."
  question_specific_failures → [{axis, item_id, missing_elements, required_terms, ...}]
  effective        → true (delta > 0.01)
```

**查询接口**：
- `get_effective_rewrites(failed_dims, paper_id)` — 按失败维度交集匹配 + delta 降序排列
- `get_rewrite_summary(paper_id)` — 返回按失败签名聚合的压缩 rewrite 摘要

### 5.3 Rubric 失败模式分析

每轮迭代评估后，聚合该轮各维度的通过/失败统计，写入 `rubric_failure` 记录。

```
数据结构 (MemoryRecord, category="rubric_failure"):
  strategy          → "bfs"
  total_evaluated   → 5
  dim_scores        → {
                        "mechanism_alignment": {avg_score: 0.45, fail_count: 3, total: 5},
                        "boundary_alignment":  {avg_score: 0.30, fail_count: 4, total: 5},
                        ...
                      }
  most_failed_dim   → "boundary_alignment"
```

**分析接口**：
- `get_failure_distribution(paper_id)` — 汇总维度失败率排行
- `get_fragile_dims(threshold=0.3)` — 返回脆弱维度列表

**反馈回路**：

```
              Memory 失败模式
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
   Planner      Generator    Rewriter
   选策略时      生成 prompt   知道要重点
   降权高发      注入"注意     修复哪些维度
   失败策略      脆弱维度"
```

具体行为：
1. **Planner 策略选择**：脆弱维度高发策略降权（`top_down` 免降权）
2. **Planner 参数微调**：`mechanism` 脆弱 → BFS depth +1、path length +1；`boundary` 脆弱 → dimension_cover 强制包含 `boundary`
3. **Planner 改写轮次**：`max_rewrites` 固定封顶为 2，避免专属 rubric 触发持续追改
4. **Plan 元数据**：`avoid_fragile_dims` 传给生成步骤

### 5.4 跨论文知识迁移

基于 `citation_edges` 实现——当前论文引用的被引论文，如果此前被 QaAgent 处理过，其经验可以迁移。

```
论文 A 引用了论文 B, C, D
        │
        │  Memory 查询: B, C, D 是否被 QaAgent 处理过？
        │
        ├── B 处理过 → 最优策略 = "bfs", 脆弱维度 = [mechanism]
        ├── C 处理过 → 最优策略 = "entropy_driven"
        └── D 未处理 → 跳过
        │
        ▼
   处理论文 A 时:
     1. 优先尝试 B 的最优策略 "bfs"
     2. 已知 mechanism 是被引论文的脆弱维度 → 预防性加深采样深度
     3. 复用 B 的有效改写模式作为 few-shot
```

**接口**：
- `memory.get_cross_paper_insights(current_paper_id, cited_paper_ids)` → 返回：
  - `found_papers` — 已处理的被引论文
  - `best_strategies` — 各论文最优策略
  - `common_failures` — 共同失败维度及失败率
  - `effective_rewrites` — 有效改写模式

**数据流**：

```
GraphReader                  Memory
load_from_hierarchy()        save_paper_profile(cited_paper_ids=[...])
    │                              │
    │  graph.cited_papers ─────────┘
    │  graph.citation_edges
    │                        Planner._gather_insights()
    ▼                              │
KnowledgeGraph                     │
    │                              ▼
    │                    get_cross_paper_insights(cited_ids)
    │                              │
    ▼                              ▼
subgraph()              _select_strategies(insights)
  筛选相关引用边            被引论文最优策略 → 候选列表
  筛选相关被引文献
```

---

## 6. 引用对齐边 (`CitationEdge`)

`paper_graph.json` 中的 `CITED_SUPPORTING / CITED_DERIVATIVE / CITED_CONTRASTING` 关系被加载为 `CitationEdge`，独立于 EU↔EU 的层级边存储。

**完整链路**：

1. `GraphReader.load_from_paper_graph()` 加载 `CITED_*` 关系边为 `CitationEdge`
2. `GraphReader.load_from_hierarchy(paper_graph_path=...)` 可从 paper_graph 补充引用
3. `KnowledgeGraph.subgraph()` 精确筛选相关的引用对齐边和被引文献
4. `SubgraphSampler` 的 `citation_aware` 模式对引用密集节点加权
5. `sample_citation_anchored()` 以引用最密集节点为种子专门采样
6. `CitationAlignmentRubric` 利用 `anchor_text` 做语义匹配评估

---

## 7. 输入/输出格式

### 7.1 输入

| 文件 | 说明 | 推荐 |
|------|------|------|
| `*_paper_graph.json` | 完整 Neo4j 格式，含 EU 节点、层级边、被引文献节点、引用对齐边 | 最完整 |
| `*_hierarchy.json` | 节点 + 层级边，可通过 `paper_graph_path` 补充引用 | 推荐 |
| `*_epistemic_units.json` | 仅节点，无边 | 不推荐 |

### 7.2 输出

```json
{
  "paper_id": "10.1101_2023.06.07.544120",
  "elapsed_seconds": 45.2,
  "total_generated": 15,
  "total_passed": 10,
  "iterations_summary": [...],
  "passed_questions": [
    {
      "question_id": "bfs_q1",
      "text": "How does host reverse transcriptase ...",
      "overall_score": 0.8542,
      "scores": {
        "structure_alignment": {"score": 0.95, "passed": true},
        "evidence_alignment": {"score": 0.82, "passed": true}
      },
      "source_subgraph": {
        "nodes": {
          "mechanism_1": {
            "dimension": "mechanism",
            "text": "...",
            "citations": ["Goic et al. 2016"]
          }
        },
        "edges": [...],
        "citation_edges": [
          {
            "source_node": "mechanism_1",
            "target_paper": "ref_9",
            "relation_type": "CITED_SUPPORTING",
            "anchor_text": "Host reverse transcriptase is required...",
            "confidence": 0.85
          }
        ],
        "cited_papers": {
          "ref_9": {
            "title": "Host reverse transcriptase is required to maintain ...",
            "citation_type": "supportive"
          }
        }
      }
    }
  ]
}
```

---

## 8. 端到端测试

```bash
cd ResearchFish
python QaAgent/e2e_test.py
```

验证全链路：GraphReader → Hooks → Memory → Planner (含 insights + 层级分析) → Context → Rubrics → PromptBuilder → 六策略采样 → LLM 生成 → 规则过滤 → 六维评估 → LLM 改写循环（含改写模式保存）→ 失败模式分析 → 跨论文迁移查询。

输出文件：
- `QaAgent/e2e_passed_questions_<timestamp>.json` — 通过的问题 + 完整来源子图（含引用对齐边）
- `QaAgent/e2e_result.txt` — 完整运行日志

---

## 9. 扩展指南

### 添加新的采样策略

```python
# tools/subgraph_sampler.py
def sample_xxx(self, ..., citation_aware: bool = False) -> SubgraphSlice:
    # 1. 选择种子节点
    # 2. 按策略逻辑扩展 visited 集合
    # 3. 调用 self.graph.subgraph(visited) 切割子图
    return SubgraphSlice(graph=sub, seed_node=seed, sampling_strategy="xxx", ...)
```

同时在 `planner.py` 的 `_select_strategies()` 和 `_strategy_params()` 中添加对应的选择逻辑。

### 添加新的 Rubric 维度

```python
# rubrics/my_rubric.py
from .base import CoreRubric, RubricItem

class MyRubric(CoreRubric):
    dimension = RubricDimension.MY_DIM  # 先在 schemas.py 添加枚举

    def _define_core_items(self):
        return [RubricItem("my_01", "检查项描述")]

    def evaluate(self, question, subgraph, full_graph):
        return self._make_score(score, "说明", items)
```

### 添加新的 Hook

```python
def my_hook(**kwargs):
    print(f"Rubric 结果: {kwargs.get('result')}")

agent.hooks.register("on_rubric_evaluated", my_hook)
```

### 自定义 Memory 查询

```python
# 查找 mechanism 维度失败率最高的策略
dist = memory.get_failure_distribution(paper_id="10.1101_xxx")
mech = dist.get("mechanism_alignment", {})
print(f"mechanism fail_rate: {mech['fail_rate']:.1%}")
print(f"最易失败的策略: {mech['strategies_most_prone']}")

# 查找对脆弱维度最有效的改写模式
rewrites = memory.get_effective_rewrites(
    failed_dims=["mechanism_alignment", "boundary_alignment"],
    min_delta=0.05,
)
for r in rewrites[:3]:
    print(f"delta={r.data['delta']:+.4f}, type={r.data['rewrite_type']}")
```
