# ResearchShrimp — 完整代码库上下文

> 本文档供 AI 对话使用，完整描述 ResearchShrimp 的架构、数据流、所有模块实现细节，  
> 以及已完成的 EU 图加载和 Web 调试器扩展。  
> 最后更新：2026-04-15（RetryContext 跨 attempt 记忆、Search 预算管控、Supervisor boundary pass）

---

## 1. 项目定位

ResearchShrimp 是一个**黄金标准推理轨迹生成器（Gold-Standard Trajectory Generator）**，  
用于对单篇论文（seed paper）+ 单条研究问题（query）执行多智能体深度研究，  
最终产出结构化的 `gold.json` SFT 训练轨迹。

**工作目录**：`d:/science/github/Deep-Research-Analysis-Agent/ResearchShrimp/`  
**入口**：`loop/main_loop.py::run_query(query_id, query, seed_paper_ids)`  
**调试 UI 入口**：`python run_debugger.py` → http://localhost:8765

---

## 2. 目录结构

```
ResearchShrimp/
├── config.py                  # 全局配置：LLM endpoint、agent 参数、路径助手
├── eu_loader.py               # EU 图加载：output_new/ → library (本地库)
├── run_debugger.py            # uvicorn 入口，启动调试 Web UI
│
├── core/
│   ├── types.py               # 所有共享数据类：KSQ, KSQStatus, KSQDonePayload, SourceRef...
│   ├── events.py              # 事件类型枚举 + Event dataclass
│   └── ksq.py                 # KSQ CRUD：ksq_create/update/delete/read/list/relink
│
├── agents/
│   ├── base.py                # call_llm() — 统一 OpenAI-compatible 调用入口
│   ├── planning.py            # Planning Agent（stateless，Function Calling）
│   ├── search.py              # Search Agent（multi-turn 工具循环）
│   ├── read.py                # Read Agent（深度阅读单篇论文）
│   ├── supervisor.py          # Supervisor：evaluate_ksq() + monitor_path()
│   └── search_tools.py        # 搜索/浏览 Provider 抽象 + LibraryFirstSearchProvider + LibraryFirstSearchProvider
│
├── library/                   # ← 统一本地文献库（BM25 检索）
│   ├── __init__.py            # 公共 API：save_paper / search_papers / route_paper
│   ├── types.py               # PaperLevel, SourceType, SearchHit, RouterResult
│   ├── store.py               # 文件 CRUD：save/load/has/list paper
│   ├── index.py               # BM25 索引（rank_bm25，Jaccard fallback）
│   ├── searcher.py            # search_papers()：BM25 排序 + 内容加载
│   └── router.py              # route_paper() / get_context_papers()：token 预算分级路由
│
├── loop/
│   ├── main_loop.py           # run_query() — 6步主循环
│   └── state_machine.py       # 纯函数：KSQ 调度、快照/回滚
│
├── memory/
│   ├── memory_store.py        # 跨 query 知识：ksq_answers + search_patterns + MEMORY.md
│   └── router.py              # ← 已废弃，导入时抛 ImportError（迁至 library/）
│
├── recorder/
│   ├── recorder.py            # JSONL append-only 事件日志（events.jsonl）
│   └── trajectory.py          # build_gold_trajectory() + save_gold_trajectory()
│
├── debugger/
│   ├── event_bridge.py        # asyncio 广播桥：队列、暂停/恢复、注入
│   └── server.py              # FastAPI + WebSocket 调试服务器（含 /api/sessions）
│
└── output_new/                # EU 图输出（由 QaAgent 预处理产出）
    └── {paper_id}/
        ├── *_hierarchy.json   # EU 单元 + 层级边
        └── *_paper_graph.json # 引用图（CitedPaper 节点）
```

---

## 3. 配置（config.py）

```python
LLM_API_BASE_URL = "http://35.220.164.252:3888/v1/"
LLM_API_KEY_FALLBACK = "sk-..."  # 直接填在代码里，无需环境变量

AGENT_CONFIG = {
    "planning_agent": {"provider": "google", "model": "gemini-3-flash-preview", "temperature": 0.5, "max_tokens": 4000},
    "search_agent":   {
        "provider": "google", "model": "gemini-3-flash-preview",
        "temperature": 0.5, "max_tokens": 4000,
        "max_llm_calls": 5,                  # 每次 attempt 最多 5 轮 LLM（最后一轮强制 signal_done）
        "max_web_searches_per_attempt": 2,   # 每次 attempt 最多 2 次真实 web 搜索；超出后退化为纯本地 BM25
    },
    "read_agent":     {"provider": "google", "model": "gemini-3-flash-preview", "temperature": 0.3, "max_tokens": 4000},
    "supervisor":     {"provider": "anthropic", "model": "claude-haiku-4-5-20251001", "temperature": 0.3, "max_tokens": 8000},
    "ksq_validator":  {"provider": "anthropic", "model": "claude-haiku-4-5-20251001", "temperature": 0.1},
}

KSQ_CONFIG = {"max_attempts": 4, "max_ksq_multiplier": 2.0}
SEARCH_CACHE = {
    "local_min_hits": 1,    # BM25 至少 1 条强相关命中才走本地
    "local_min_score": 15.0 # BM25Okapi 原始分阈值（18 doc 语料典型区间 5–43；<15 为噪音匹配，穿透至 web）
}
RESEARCH_DIR = Path(".research")
```

**路径助手**（都基于 `RESEARCH_DIR`）：
- `ksq_dir(query_id)` → `.research/ksqs/{query_id}/`
- `trajectories_dir(query_id)` → `.research/trajectories/{query_id}/`
- `library_dir()` → `.research/library/`（本地文献库）
- `memory_dir()` → `.research/memory/`（跨 query 知识）

---

## 4. 核心数据类型（core/types.py）

### KSQ（知识子问题节点）
```python
@dataclass
class KSQ:
    id: str              # "ksq_001", "ksq_002", ...
    query_id: str
    question: str
    status: KSQStatus    # pending | in_progress | completed | partial | deleted
    blocked_by: List[str]  # 依赖 ksq_id 列表（DAG 边）
    blocks: List[str]      # 反向边
    spawned_by: Optional[str]
    attempts: int = 0
    harness_level: Optional[HarnessLevel] = None  # L0 | L1 | L2
    summary: Optional[KSQSummary] = None
    retry_context: RetryContext = field(default_factory=RetryContext)  # 跨 attempt 搜索记忆
```

持久化为 `.research/ksqs/{query_id}/ksq_NNN.json`（每个 KSQ 一个文件）。

### AttemptRecord / RetryContext（跨 attempt 搜索记忆）

每次 Supervisor 拒绝并 rollback 时，本次 attempt 的搜索足迹被记录到 `RetryContext`，
下次 attempt 的 Search Agent prompt 中注入 `RETRY CONTEXT` 段落，明确禁止重复已搜词。

```python
@dataclass
class AttemptRecord:
    attempt_n: int                  # 第几次 attempt（1-indexed）
    searched_queries: List[str]     # 本次 search() 调用的所有 query 字符串
    browsed_urls: List[str]         # 本次 browse()/fetch_l1() 访问的所有 URL
    rejection_reason: str           # Supervisor 的拒绝原因
    search_advice: str              # Supervisor 给下次的搜索方向建议

@dataclass
class RetryContext:
    records: List[AttemptRecord]
    # 只读属性（去重合并所有历史记录）：
    #   .exhausted_queries  — 所有历史 queries
    #   .exhausted_urls     — 所有历史 URLs
    #   .latest_advice      — 最近一次 Supervisor 建议
    #   .latest_rejection   — 最近一次拒绝原因
```

向后兼容：旧的 KSQ JSON 无 `retry_context` 键时 `from_dict()` 返回空 `RetryContext()`，行为不变。

### KSQDonePayload（Search Agent → Supervisor）
```python
@dataclass
class KSQDonePayload:
    ksq_id: str
    answer: str
    confidence: float          # 0–1
    evidence: List[SourceRef]  # ≤5 篇
    reasoning_summary: str     # ≤300 tokens
    boundary_declarations: List[str]
```

### 事件类型（EventType）
| 事件 | 触发时机 |
|------|----------|
| `KSQ_CREATED` | 初始分解或动态 spawn |
| `KSQ_STARTED` | Search Agent 开始执行 |
| `KSQ_DONE` | Search Agent 调用 signal_done |
| `KSQ_APPROVED` | Supervisor 通过（含 partial） |
| `KSQ_ROLLED_BACK` | Supervisor 拒绝，触发回滚 |
| `KSQ_SPAWNED` | Planning Agent 动态新建子 KSQ |
| `GRAPH_CORRECTED` | Path Harness 完成图修正 |
| `PATH_HARNESS_TRIGGERED` | Supervisor 检测到路径偏离 |
| `TRAJECTORY_DONE` | 全部 KSQ 完成，轨迹输出 |

---

## 5. 主循环（loop/main_loop.py）

入口：`async run_query(query_id, query, seed_paper_ids) -> dict`

### Step 1 — 初始化
```python
init_query_dir(query_id)   # 建 .research/ksqs/{query_id}/
init_db(query_id)          # 建 .research/trajectories/{query_id}/events.db
```

### Step 2 — 本地库初始化（EU 图加载）
```python
for pid in seed_paper_ids:
    ctx = store_eu_graph(pid)  # eu_loader.py
    # → 种子论文存为 L2（完整 EU graph markdown）→ library/papers/{pid}.md
    # → 所有引用论文存为 L0（title + abstract）→ library/papers/ref_*.md
    # → L0 内容自动更新 BM25 索引
    # → 返回 ~635 token 的紧凑规划上下文字符串
```
若 `output_new/{pid}/` 不存在则 fallback 到 L0 占位。

### Step 3 — Planning Agent INIT
```python
plan_result = await planning.run(
    query_id=query_id,
    trigger="INIT",
    trigger_payload={"query": query, "eu_context": eu_context_combined},
)
```
Planning Agent 读取 EU 图上下文，将根问题分解为初始 KSQ 集合。

### Step 4 — Supervisor 路径验证
`monitor_path()` 检查初始图健康度（KSQ 数量倍数 + 依赖环 + LLM 范围偏离检查）。

### Step 5 — KSQ 执行循环（最多 MAX_ITERATIONS=50 轮）
```
a. 拓扑调度：get_next_ksq(ksqs, planning_suggestion)
b. 快照回滚点：snapshot_graph(ksqs)
c. 标记 in_progress
d. Search Agent 执行：
   - get_context_papers(question) → BM25 搜索 → 注入 L0 上下文
   - search.run(ksq, context_papers)
   - web search 结果 → library.save_paper(source_type="web") → 触发 BM25 索引更新
   - 无 signal_done → 触发 SEARCH_DISCOVERY Planning
e. Supervisor KSQ 评审：evaluate_ksq(payload, ksq)
   - 通过 → KSQ_APPROVED，unblock 下游，触发 KSQ_APPROVED Planning
   - 拒绝 + attempts < max → KSQ_ROLLED_BACK：
       1. 从 `signal_done_payload`（优先）或 `search_result` 顶层取出本次 queries/urls
       2. 构建 `AttemptRecord`（含 rejection_reason + search_advice）
       3. 追加到 `current_ksq.retry_context.records`
       4. `ksq_update(retry_context=updated_rc)` 持久化到磁盘
       5. `_rollback_ksq()` → status = pending，注入新 Harness
   - 拒绝 + max_attempts → accept_partial，标记 partial
```

### Step 6 — 轨迹输出
`build_gold_trajectory()` → `save_gold_trajectory()` → `.research/trajectories/{query_id}/gold.json`

---

## 6. Planning Agent（agents/planning.py）

**无状态**，每次调用读取磁盘 KSQ 快照，通过 Function Calling 操作图。

工具集：`ksq_create | ksq_update | ksq_delete | ksq_relink | signal_planning_done`

触发类型：
- `INIT`：EU 上下文注入，初始 KSQ 分解
- `KSQ_APPROVED`：已通过的 KSQ 后续规划
- `SEARCH_DISCOVERY`：Search 发现新信息

**EU 上下文注入**（`_build_user_message`）：
`trigger_payload["eu_context"]` 被提取并渲染为独立的 `## Epistemic Unit Graph` section，  
包含 CLAIMS / MECHANISMS / OPEN QUESTIONS / BOUNDARIES / CONTRASTS / EXPERIMENTS / KEY EVIDENCE CHAINS。

---

## 7. Search Agent（agents/search.py）

**多轮工具循环**，预算受 config 管控（默认 `max_llm_calls=5`）。

工具集：`search(query, k) | browse(url) | fetch_l1(paper_id, url) | signal_done(...)`

### 搜索预算管控

| 参数                          | 默认值 | 说明                                              |
|-------------------------------|--------|---------------------------------------------------|
| `max_llm_calls`               | 5      | 每次 attempt 最多 LLM 轮数                        |
| `max_web_searches_per_attempt`| 2      | 每次 attempt 最多触发真实 web 搜索次数            |

- **最后一轮（synthesis phase）**：`active_tools` 限制为仅 `signal_done`，并注入强制总结消息，确保 agent 一定提交答案。
- **web 预算耗尽后**：`search()` 调用退化为 `search_papers()`（纯本地 BM25），不消耗 SerpApi 配额，并在结果前加 `[Web search budget exhausted — local library results only]` 提示。

### RetryContext 注入

当 `ksq.retry_context.records` 非空时（即这是第 2+ 次 attempt），`user_message` 中自动注入 `## RETRY CONTEXT` 段落：

```text
## RETRY CONTEXT — Attempt N
This KSQ has been attempted N-1 time(s) without approval.

**Exhausted queries (DO NOT repeat these):** ...
**Exhausted URLs (DO NOT browse these again):** ...
**Last rejection reason:** ...
**Suggested direction for this attempt:** ...
```

Agent 的系统 prompt 明确要求不重复已列出的 queries 和 URLs。

### search 工具调用链（三层缓存，`search_tools.LibraryFirstSearchProvider`）

1. **L1 精确缓存**：`normalize(query)` → `.research/library/.query_cache.json`。命中直接返回，零 API 消耗。
2. **L2 BM25 覆盖检查**：`search_papers(query, k)` 返回 ≥ `local_min_hits`（默认 1）且 score ≥ `local_min_score`（默认 15.0）时，从本地库返回，结果写入缓存。
3. **L3 SerpApi fallback**：未命中时调用 web（受 `max_web_searches_per_attempt` 预算管控），结果存入 library（L0）+ 查询缓存。

### signal_done payload

除标准字段外，还携带：

- `searched_queries`: 本次 attempt 所有 search() 调用的 query 字符串（用于 RetryContext 记录）
- `browsed_urls`: 本次 attempt 所有 browse()/fetch_l1() 访问的 URL

其余流程：

1. 注入 `context_papers`（BM25 top-k L0 摘要）作为初始上下文
2. LLM 自主调用 search/browse/fetch_l1 搜集证据
3. 调用 signal_done 时提交 `KSQDonePayload`
4. browse 结果自动存为 L1，search 结果自动存为 L0，均触发 BM25 索引更新

## 8. Supervisor（agents/supervisor.py）

### evaluate_ksq()

LLM 判断 KSQ 答案是否满足 7 条标准（3 机械 + 4 语义）：

- 机械：有明确答案、≥2 来源引用、不确定性声明
- 语义：无跳跃推理、置信度与证据匹配、边界节点不作为确定结论

**BOUNDARY DECLARATION PASS（例外规则）**：当文献中确实不存在直接证据时，只要同时满足以下三个条件，即使引用数 <2 也自动批准（confidence 须在 0.2–0.5）：

- **B1**：`boundary_declarations` 中明确声明当前文献无直接证据
- **B2**：`reasoning_summary` 解释了至少 2 种不同的搜索策略均已失败
- **B3**：`confidence` 在 0.2–0.5 之间

**`search_advice` 字段**：拒绝时 LLM 还须输出 `search_advice`（≤60 词，给出具体的下次搜索方向），批准时为 null。该字段由 main_loop 写入 `AttemptRecord`，注入下次 attempt 的 RETRY CONTEXT。

**Harness 渐进注入**（失败时）：

| attempts   | harness_level  | token_budget              |
|------------|----------------|---------------------------|
| 1 次失败   | L0             | 80 tokens（约束描述）     |
| 2 次失败   | L1             | 150 tokens（方向性问题）  |
| 3 次失败   | L2             | 250 tokens（搜索框架限定）|
| 4 次失败   | accept_partial | 强制接受                  |

### monitor_path()

三重检查：

1. KSQ 数量是否超过初始数量的 2× 倍数
2. `blocked_by` 依赖图是否有环（迭代 DFS）
3. LLM 语义检查是否有范围偏离

若触发 → 生成 Path Harness 文本 + `graph_ops`（DELETE/MODIFY/RELINK）

---

## 9. 本地库（library/）

**职责**：可检索的文献仓库。负责存储、索引、按需路由论文内容。  
与 memory/ 明确分离：memory 存跨 query 知识，library 存文献内容。

### 磁盘布局

```text
.research/library/
  papers/
    {paper_id}.md            # L0/L1/L2 层级内容
  .bm25_corpus.json          # 持久化语料，BM25 索引重建用
```

### 存储格式（papers/{paper_id}.md）
```markdown
---
paper_id: xxx
title: ...
source_type: seed | citation | accumulated | web
last_accessed: 2026-04-14T10:00:00Z
---

## L0
title + abstract / snippet（~200 tokens）

## L1
full page text（browse 结果，cap 4000 chars）

## L2
完整 EU graph markdown（仅种子论文）
```

### 检索（BM25）
- `search_papers(query, k=5)`：BM25Okapi（rank_bm25）排序，返回 `List[SearchHit]`
  - 语料：title（2×）+ L0 abstract
  - 索引增量更新：每次 `save_paper(level=L0)` 时自动 rebuild（<1000 docs < 100ms）
  - Jaccard fallback：若 rank_bm25 未安装时使用
- `route_paper(paper_id, level, budget)`：按预算截断，fallback 到低 level

### 来源标记
| source_type | 来源 |
|-------------|------|
| `seed` | 初始种子论文 |
| `citation` | 种子论文 EU 图引用文献 |
| `accumulated` | 历史 query 积累 |
| `web` | Search Agent web 搜索发现 |

### 依赖
```
pip install rank-bm25
```

---

## 10. Memory（memory/）

**职责**：跨 query 积累的知识，不存文献内容。

### ksq_answers（memory_store.py）
- 精确匹配：SHA-256(question) hash 查找（O(1)）
- Fallback：Jaccard 全扫描（集合小，可接受）
- 存储于：`.research/memory/ksq_answers/{prefix}/{hash}.md`

### search_patterns（memory_store.py）
- 有效 / 无效搜索模式记录
- 存储于：`.research/memory/search_patterns.md`

### MEMORY.md（memory_store.update_memory_index()）
- 200 行上限的索引文件
- 仅列 ksq_answers + search_patterns，不列文献

---

## 11. EU 图加载（eu_loader.py）

三个核心函数：

```python
def load_eu_graph(paper_id: str) -> Optional[dict]:
    # 解析 output_new/{paper_id}/*_hierarchy.json + *_paper_graph.json
    # 返回 {paper_id, units, edges, layers, cited_papers, stats}

def eu_to_planning_context(eu_data: dict) -> str:
    # 生成 ≤635 token 的规划上下文
    # 覆盖：claims, mechanisms, open questions, boundaries, contrasts,
    #       experiments, evidence chains（top 5）

def store_eu_graph(paper_id: str) -> Optional[str]:
    # 一次性调用：
    # 1. 种子论文 → L2 markdown 存入 library
    # 2. 所有引用论文（平均 38 篇）→ L0 存入 library（自动更新 BM25 索引）
    # 3. 返回规划上下文字符串
```

EU 维度映射：
| dimension | 用途 |
|-----------|------|
| `claim` | 已验证断言，答案候选 |
| `mechanism` | 因果/过程描述 |
| `open` | 开放问题，直接映射为 KSQ |
| `boundary` | 范围限制，KSQ 定界 |
| `contrast` | 矛盾，需在 KSQ 中验证 |
| `experiment` | 实验方法，证据评估上下文 |
| `evidence` | 关键证据 |

---

## 12. 事件系统（recorder/）

### recorder.py
SQLite 存储：`.research/trajectories/{query_id}/events.db`

```sql
CREATE TABLE events (
    event_id     TEXT PRIMARY KEY,
    event_type   TEXT NOT NULL,
    query_id     TEXT NOT NULL,
    ksq_id       TEXT,
    payload_json TEXT NOT NULL,
    timestamp    TEXT NOT NULL
);
```

函数：`init_db() | write_event(Event) | read_events(query_id) | read_events_by_type()`

### trajectory.py
`build_gold_trajectory(query_id, query, ksqs) → dict`  
从 events.db 重建完整执行轨迹，含每个 KSQ 的 attempts、harness、evidence。  
`save_gold_trajectory()` → `.research/trajectories/{query_id}/gold.json`

---

## 13. 调试 Web UI（debugger/）

### 启动
```bash
cd ResearchShrimp
python run_debugger.py
# → http://localhost:8765
```

### server.py — FastAPI + WebSocket
| 路由 | 功能 |
|------|------|
| `GET /` | 返回 `debugger/static/index.html` |
| `GET /api/papers` | 列出 `output_new/` 中所有可用论文 |
| `POST /api/run` | 启动 `run_query()` 异步任务 |
| `POST /api/pause` | 暂停 pipeline（下一次 LLM 调用前生效） |
| `POST /api/resume` | 恢复 pipeline |
| `POST /api/inject` | 注入调试消息（下一次 LLM 调用时插入 system message） |
| `POST /api/stop` | 取消当前 Task |
| `WS /ws` | 实时事件流 |

**Monkey-patching 机制**（startup 时注入）：
1. `recorder.recorder.write_event` → 额外广播到 WebSocket
2. `agents.base.call_llm` → 包裹：
   - 调用前：广播 `llm_call_start`（含 prompt 预览），检查暂停，应用注入消息
   - 调用后：广播 `llm_call_done`（含响应摘要）
3. 每个 agent 模块（`agents.planning`、`agents.search` 等）中的 `call_llm` 引用也被重新绑定

### event_bridge.py — asyncio 广播桥
```python
_event_queue: asyncio.Queue   # 广播消息队列
_pause_event: asyncio.Event   # set=运行, clear=暂停
_inject_queue: asyncio.Queue  # 调试注入消息队列
_clients: set[WebSocket]      # 已连接客户端

# 主要函数
setup()                       # 初始化所有全局对象
register_client(ws)           # WebSocket 连接时注册
enqueue(msg)                  # 同步入队（线程安全，from sync code）
aenqueue(msg)                 # 异步入队
dispatch_loop()               # 持续 dequeue 并广播到所有客户端
check_pause()                 # 协程：若暂停则 await 直到恢复
request_pause() / resume()    # 暂停/恢复控制
inject(message)               # 写入注入队列
get_injection()               # 消费一条注入消息（非阻塞）
```

### index.html — 调试 UI
- 深色 GitHub 主题，3 栏布局：左侧（控制 + KSQ 图 + 统计）+ 中央（事件时间线）+ 右侧（Inspector）
- 按事件类型色标 + Filter chips 过滤
- Inspector 展示每个事件的完整 payload（KSQ 状态、拒绝原因、Harness 文本、LLM prompt 预览）
- Footer 常驻：暂停状态指示 + 注入输入框

---

## 14. 调度逻辑（loop/state_machine.py）

纯函数，无 IO：

```python
get_executable_ksqs(ksqs)
    # 返回所有 status==pending 且所有 blocked_by 已 completed/partial 的 KSQ

get_next_ksq(ksqs, planning_suggestion)
    # 优先 Planning Agent 推荐的 ksq_id，fallback 到 id 最小的 executable KSQ

is_all_done(ksqs)
    # 所有非 deleted 节点都是 completed/partial

snapshot_graph(ksqs) -> List[dict]    # deep copy → plain dicts
restore_from_snapshot(snapshot)       # plain dicts → KSQ objects
```

---

## 15. 关键数据流（端到端）

```
output_new/{paper_id}/
    ↓ eu_loader.store_eu_graph()
.research/library/papers/
    {paper_id}.md (L2)          ← 种子论文完整 EU
    ref_1.md ... ref_38.md (L0) ← 引用论文摘要
    ↓ 自动更新 BM25 索引
.research/library/.bm25_corpus.json

eu_context (≤635 tokens)
    ↓ trigger_payload["eu_context"]
Planning Agent INIT
    ↓ Function Calling
.research/ksqs/{query_id}/
    ksq_001.json ... ksq_NNN.json

    ↓ (循环)
library.get_context_papers(question)  ← BM25 检索 L0
    ↓
Search Agent
    search() → library.save_paper(source_type="web") → BM25 更新
    browse() → library.save_paper(L1)
    signal_done → KSQDonePayload
    ↓
Supervisor evaluate_ksq()
    ↓ APPROVED
KSQ.status = completed
write_event(KSQ_APPROVED)
    ↓
Planning Agent KSQ_APPROVED
    ↓ (all done)
build_gold_trajectory()
    ↓
.research/trajectories/{query_id}/gold.json
```

---

## 16. 已知局限 / 待改进点

| 问题 | 描述 |
|------|------|
| BM25 无语义理解 | 同义词/近义词可能漏检；未来可升级为 BM25 + embedding 混合检索 |
| Search Agent 使用真实 web 搜索 | 若网络不可用则需 mock provider |
| Harness 不携带 EU 上下文 | L1/L2 harness 未引用种子论文的具体证据 |
| `output_new/` 路径硬编码 | 相对于 `eu_loader.py` 所在目录 |
| 调试 UI 无历史 replay | 重启 server 后旧的 run 事件不会重新推送 |

---

## 17. 常用命令

```bash
# 安装 BM25 依赖
pip install rank-bm25

# 启动调试 UI
cd ResearchShrimp
python run_debugger.py

# 直接跑 pipeline（不含 UI）
cd ResearchShrimp
python -c "
import asyncio
from loop.main_loop import run_query
result = asyncio.run(run_query('test_q1', 'Your research question', ['paper_id_here']))
print(result)
"

# 查看可用论文（output_new 子目录）
ls ResearchShrimp/output_new/
```

---

