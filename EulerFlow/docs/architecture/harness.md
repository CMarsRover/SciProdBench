# EulerFlow Harness 架构设计

> 分支：`optimize/harness-v5`

---

## 一、设计哲学

### 核心命题

> "模型是固定的变量，harness 是可以工程化的变量。"

在不微调模型权重的前提下，通过系统性地进化包裹模型的**工程层（harness）**，持续提升 agent 的任务成功率。每一次 harness 变更都应当有明确的失败证据驱动，有可测量的预期影响，并通过 git commit 固化。

### 优化方法论

1. **观测先于优化**：没有可信的失败分析，优化就是随机游走。先建立可观测性（轨迹日志、billing 记录、turn 统计），再找瓶颈。
2. **最小变更原则**：每次只改一个 harness 组件，单独测量效果。多变量同时变动无法归因。
3. **git 即审计链**：每个优化迭代 = 一个 commit。commit message 包含：失败证据 / 根因 / 针对性改动 / 预期影响。
4. **正交分层**：7 层组件互不耦合。同一个失败 pattern 可以从任意层修复；如果 prompt 层改了 2 轮没效果，换 middleware 层，不需要动其他组件。

### Git 管理规范

```
主线：main
优化分支：optimize/harness-vN
  │
  ├─ commit: 失败证据 + 针对性改动（每轮一个）
  ├─ commit: ...
  └─ tag: v-baseline-pre-optimization（优化前打基线快照）
```

**每个优化 commit 的 message 格式：**

```
<layer>: <改动描述>

Evidence: <具体失败现象，如"worker 第 3 轮开始重复搜索相同关键词">
Root cause: <根因，如"重复检测窗口只看当前 turn，跨 turn 不检测">
Fix: <改动内容>
Expected: <预期影响，如"重复率下降 50%，需在 GAIA 验证集上确认">
```

---

## 二、7 层架构

### 层级概览

```
干预深度（由浅到深）

Advisory ──► System Prompt        行为规则、角色定义、工作流约束
             Tool Description     工具元信息、用法说明（LLM 看到的）
执行层 ────► Tool Implementation  实际工具逻辑（MCP server）
             Middleware           执行管道强制拦截（agent 无法绕过）
             Skill                按需加载的知识包
             Sub-Agent            隔离上下文的委托执行
             Long-Term Memory     跨 session 持久记忆
```

### 各层当前状态

#### System Prompt ✅ 完全独立

- 位置：`config/prompts/*.yaml`
- 改动：只改 yaml，不碰代码
- 当前文件：
  - `prompt_outer_deep_research.yaml` — 外循环编排策略
  - `prompt_worker_deep_research.yaml` — 内循环搜索执行
  - `prompt_deep_research.yaml` — 单 agent 研究

#### Tool Description ⚠️ 部分耦合

- LLM 看到的工具描述（tool name、description、schema）由 MCP server 的 `@mcp.tool()` docstring 定义，与工具实现在同一 `.py` 文件。
- **改描述必须改 Python 文件**，有引入 bug 的风险。
- 已支持 yaml 覆盖（不改 Python）：

```yaml
# config/tool/tool-serper-search.yaml
description_override:
  google_search: "自定义描述文本，覆盖 Python docstring"
```

#### Tool Implementation ✅ 独立（plan 除外）

- 每个工具是独立的 MCP subprocess，互不影响
- `plan_manager_mcp_server.py` 是例外：它是有状态的共享资源（见§四）
- 所有写操作已加 `filelock`，并发安全
- **同一 LLM response 内的多个 tool_call 并发执行**（`asyncio.gather`，见§六）
- 传输层可靠性（MCP 超时兜底 + Session Pool 长连接）见§八

#### Middleware ✅ 已建立，可持续扩展

见§三详述。

#### Skill ✅ 独立

- `SkillManager` 独立模块，按需加载

#### Sub-Agent ⚠️ 路由已修复，声明结构待改进

- 路由：已从字符串匹配（`"agent-worker" in name`）改为配置集合（`_sub_agent_names: frozenset`）
- **已知设计债务**：`return_ctx_key` 配置位置错误（见§九）

#### Long-Term Memory — 未实现

---

## 三、Middleware 层详解

### 设计原则

Middleware 是**唯一能在执行管道里强制拦截、agent 无法绕过**的层。每个 middleware 只实现自己关心的 hook，其余 hook 保持 no-op 默认。

### Hook 执行顺序

```
on_run_start(ctx, session)
│
└─ loop (每轮):
    before_llm_call(system_prompt, message_history, session)
        → [LLM 调用]
    after_model(llm_output, tool_calls, response_text, session)
        → 若 should_retry=True: pop history / inject message, continue
    before_tool_calls(tool_calls, session)
        → [工具执行]
    after_tool_call(call, result, session)  ← 每个工具单独过一次
    after_tool_calls_batch(tool_calls, results, session)
    after_turn(turn_count, message_history, session)

on_run_end(reached_limit, task_failed, session)
```

### 已实现的 Middleware

| 类 | Hook | 功能 |
|---|---|---|
| `PlanContextMiddleware` | `before_llm_call` | 每轮把 plan 状态注入 system_prompt |
| `RollbackMiddleware` | `after_model` | 检测截断/拒绝，触发重试 |
| `DuplicateDetectionMiddleware` | `after_model` + `after_tool_calls_batch` | 检测重复工具调用，触发重试 |
| `StallGuardMiddleware` | `after_model` | 无工具调用 + 本次 run 零研究进展 = 假完成（光说不做）→ 注入催促重试（上限 `max_stall_retries`）。须排在 Rollback/Duplicate 之后 |
| `ResultTruncationMiddleware` | `after_tool_call` | 截断超长工具结果，防 context 膨胀；`max_chars<=0`（如 -1）表示关闭截断 |
| `MetricsMiddleware` | `on_run_start/end` + `after_tool_calls_batch` + `after_turn` | latency / tool counts / billing / `tool_calls_per_turn` 分布 / `total_turns` |
| `ParallelWorkerMiddleware` | 辅助函数 | 并发执行多个 sub-agent 调用 |
| `QuotaGuardMiddleware` | `after_tool_call` | 检测工具结果里的额度/余额耗尽（jina/serper），抛 `QuotaExhaustedError` 冒泡停整批。模型额度在 LLM client 源头识别（hook 够不到 LLM 调用内异常）。词集 env `QUOTA_ERROR_MARKERS` 可热补 |

### 向后兼容

yaml **完全没有 `middleware:` 键**时，自动注入：
- `RollbackMiddleware`（从 `max_consecutive_rollbacks` 读配置）
- `DuplicateDetectionMiddleware`（从 `max_duplicate_rollbacks` 读配置）

**一旦显式声明 `middleware:` 键（哪怕是空列表 `[]`），自动注入停止，需手动列出所有需要的 middleware。** 判定基于"键是否存在"（`"middleware" in cfg`）而非"链是否为空"——因此 `middleware: []` 是受支持的"零中间件"写法（消融基线用），不会被回退逻辑重新注入 Rollback/Duplicate。

### 配置示例（完整声明）

```yaml
agent-worker:
  middleware:
    - type: RollbackMiddleware
      max_consecutive: 3
    - type: DuplicateDetectionMiddleware
      max_duplicate_rollbacks: 3
    - type: PlanContextMiddleware
      plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
    - type: ResultTruncationMiddleware
      max_chars: 20000          # 截断阈值，需配合 keep_tool_result 调整
    - type: MetricsMiddleware
      billing_log_path: ""      # 留空则只打印，非空则写文件
```

### 添加新 Middleware

1. 在 `miroflow/middleware/` 新建 `my_middleware.py`
2. 继承 `BaseMiddleware`，用 `@register_middleware("MyMiddleware")` 装饰类
3. 只覆盖需要的 hook，其余保持默认（no-op）
4. 在 `__init__.py` 的 `build_middleware_chain()` 里加一行 `import`
5. yaml 的 `middleware:` 列表里声明

---

## 四、Plan 管理系统

### 数据流

```
Agent 调用 edit_plan / get_plan (MCP tool)
    ↓
plan_manager_mcp_server.py (subprocess)
    ↓ 使用 _plan_lock() 加锁
plan.json (共享文件)
    ↑ 主进程也读（PlanContextMiddleware）
    ↑ WorkerLastMessageExtractor 写（cancel 子任务）
```

所有读写操作通过 `miroflow/plan/schema.py` 统一入口：

| 函数 | 用途 |
|---|---|
| `load_plan / save_plan` | 文件 I/O |
| `format_plan` | 渲染为 system prompt 文本（唯一实现） |
| `read_plan_snapshot` | load + format + 异常兜底 |
| `cancel_child_items` | 只 cancel 有 `parent_id` 的子任务 |
| `_plan_lock` | filelock 文件锁，并发写安全 |

### `plan_file` 双重身份

`plan_file` 在 yaml 里需要出现**两处**（同一个环境变量）：

```yaml
main_agent:
  plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"   # 给 WorkerLastMessageExtractor 用
  middleware:
    - type: PlanContextMiddleware
      plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}" # 给 system prompt 注入用
```

缺任何一处都会静默失效（不报错）。

---

## 五、Context 管理

### 三层机制

| 机制 | 触发条件 | 效果 |
|---|---|---|
| `keep_tool_result` | LLM 每次调用前 | 只保留最近 N 条工具结果原文，其余替换为 "Tool result is omitted" |
| `ResultTruncationMiddleware` | 每次工具调用后 | 单条结果超过 max_chars 时截断；`max_chars<=0`（如 -1）关闭截断 |
| `ensure_summary_context` | 主动预检 | 接近 context 上限时提前触发 summarize |
| `ContextLimitError` | 被动兜底 | 触发 summarize |

### keep_tool_result 调优原则

`keep_tool_result` 在 `config/llm/*.yaml` 或 agent 的 `llm:` 块里配置。默认 `-1`（不限制）。

**重要**：调整前先上 `ResultTruncationMiddleware` 缩小单条结果体积，再减少 keep 数量。顺序颠倒会导致模型过早失去上下文：

```
正确顺序：
  1. ResultTruncationMiddleware.max_chars 截断单条 → context 峰值下降
  2. 在新峰值下测试，若仍有问题再收紧 keep_tool_result
  3. 两者配合找到稳定点
```

---

## 六、工具调用并发（同 turn 多 tool_call）

> 与§七 "并行 Worker"（多 sub-agent）是**不同粒度**：
> - 本节是 **同一 worker 在同一 LLM response 内** 产出多个 tool_call 的并发执行
> - §七 是 **多个 sub-agent（worker）实例** 的并发调度

### 现状

✅ 已启用。`ToolManager.execute_tool_calls_batch` 在 `len(tool_calls) > 1` 且 `parallel=True` 时通过 `asyncio.gather` 并发分发，错误隔离（一个工具失败不影响 sibling）。

### 三层 fallback

```
方法调用 parallel=...           （最高优先级，单次显式覆盖）
  ↓
ToolManager.parallel_execution   （agent yaml: tool_execution.parallel）
  ↓
env PARALLEL_TOOL_EXECUTION      （默认 true，运行时一键回退串行）
```

### 配置示例

```yaml
main_agent:
  tool_execution:
    parallel: ${oc.env:PARALLEL_TOOL_EXECUTION,true}
```

### 观测

`MetricsMiddleware` 在 `on_run_end` 输出：
```
tool_calls_per_turn: turns_with_calls=12 mean_width=1.42 max_width=3 fanout_turns=4
```

- `mean_width > 1.0` 说明模型在用 fan-out
- `fanout_turns` 是出现 width>1 的 turn 数

### Prompt 层配套引导

模型只有在 prompt 允许时才会真正 fan-out。当前两份 prompt 已用决策表引导：
- `prompt_worker_deep_research.yaml §Tool-Use Guidelines → How many tool calls per turn`
- `prompt_outer_deep_research.yaml §Budget` 表格中 "N parallel worker calls in one turn"
- `prompt_worker_deep_research.yaml §plan_guidance Turn sequence` 允许 plan_update + next_search 同 turn

### 单测保护

`tests/tool/test_parallel_tool_execution.py` 共 7 个：并发耗时、串行耗时、结果顺序、单 tool 短路、错误隔离、上限截断、env 默认。

---

## 七、并行 Worker（多 sub-agent）

### 现状

✅ Framework 与 prompt 层都已就绪，主 agent 在多维独立场景会自发 fan-out 多个 worker call（commit `728fa25` 后）。
✅ `ParallelWorkerMiddleware` 已挂入 `agent_multi_deep_research.yaml`；`BaseAgent.run_sub_agents_as_mcp_tools` 已改造为并发路径（检测到链中有 `ParallelWorkerMiddleware` 时自动切换）。

### Sub-agent 并发的剩余前提

1. ✅ `plan.json` 并发写安全（已加 `filelock`）
2. ✅ `ParallelWorkerMiddleware` 已实现
3. ✅ Prompt 层配合：main agent 的 §Execution Sequence 已支持 "Response 2 issue N worker calls in one turn"（commit `728fa25`）
4. ✅ `BaseAgent.run_sub_agents_as_mcp_tools` 已改造为并发路径（`base.py`：检测到 `ParallelWorkerMiddleware` 时通过 `run_sub_agents_parallel` / `asyncio.gather` 并发分发，否则串行）
5. ✅ 每个并行 worker 写各自的 plan 子条目命名空间（`0.x`, `1.x`），不共享同一个父 item — prompt 层 `Plan item ID` 设计已支持

### 启用方式

```yaml
main_agent:
  middleware:
    - type: ParallelWorkerMiddleware
      max_concurrency: 4   # 同时最多 4 个 worker
```

`BaseAgent.run_sub_agents_as_mcp_tools` 检测到链中有此 middleware 时自动切换并发路径。

---

## 八、MCP 传输层可靠性

> 完整设计与灰度策略见 [../design/mcp_session_pool.md](../design/mcp_session_pool.md)。
> 本节是架构层概览：所有工具（含 search / sandbox / plan-manager）都经由 `ToolManager` 的 MCP 传输层，这一层的稳定性直接决定整条链路是否会卡死。

### 背景：per-call 短连接的偶发卡死

默认实现下，**每次工具调用都重新 spawn MCP server 子进程 → initialize → call_tool → 退出**。死锁窗口出现在 spawn / handshake / call_tool / close 四个点上，每次调用都赌一次。现象：worker 已返回 tool_call 后 `[Turn N]` 完全静默几分钟，`step_logs` 停在 LLM span_end 之后没有 `execute_tool_call` 的 span_start（sandbox + Docker 路径每 3–4 次跑复现 1 次）。

### 已落地的两层防护

| 层 | 机制 | 代码 | 状态 |
|---|---|---|---|
| 超时兜底（方案 A） | `session.initialize()` / `call_tool()` 全部包 `asyncio.wait_for`；超时返回 LLM 友好错误，由模型自行重试或拆小 | `tool/manager.py`：`INIT_TIMEOUT_S`（默认 30s）/ `CALL_TIMEOUT_S`（默认 240s） | ✅ 已完成，默认生效 |
| 长连接根治（方案 C） | `MCPSessionPool`：每个 server 在 `ToolManager` 生命周期内只 spawn 一次，所有调用共享同一 session；每 server 一把 `asyncio.Lock` 串行化（MCP stdio 是单工流） | `tool/session_pool.py`；`tool/manager.py` 持有 `self._session_pool`；`agents/base.py::aclose()` 级联关闭 | ✅ 代码已落地，**默认关**，灰度开关 `MCP_USE_SESSION_POOL` |

### 配置（env var）

| env | 默认 | 含义 |
|---|---|---|
| `MCP_INIT_TIMEOUT` | `30` | initialize / list_tools 超时秒数 |
| `MCP_CALL_TIMEOUT` | `240` | call_tool 超时秒数 |
| `MCP_USE_SESSION_POOL` | `0` | `1` 启用长连接复用；回退一键置 `0` |

### 与其他层的关联

- **§六 工具并发**：方案 A 的 `wait_for` 与长连接正交并存——长连接也可能 call_tool 卡（概率低），超时仍是最后兜底。
- **§九 D3（plan_manager）**：Session Pool 开启后，同一 plan_manager server 的并发调用被串行化，缓解 filelock 争用。
- **Sandbox reaper**：短连接模式下 reaper task 与 MCP server 进程同生共死，根本跑不满 30s 周期；长连接让 MCP server 进程长存，reaper 才有机会运行（任务结束清理仍由 host 端 `sandbox_cleanup.py` 兜底，不依赖 reaper，见 compute_sandbox_docker.md §3.2）。

### 单测保护

`tests/tool/test_session_pool.py`（8 个）：spawn 唯一性、per-server lock、init/call timeout、idempotent close、closed-after-call 拒绝。既有 `tests/tool/test_parallel_tool_execution.py`（7 个）无回归。

剩余债务（自动重连 / aclose 残留兜底）见 §九 D4。

---

## 九、已知设计债务

### D1：`return_ctx_key` 配置位置错误（待修）

**现象**：`base.py` 从 sub-agent 自身的 config block 读取 `return_ctx_key`（父 agent 期望的返回字段名），但这是父 agent 的关切，不应放在子 agent config 里。

**当前行为**：`return_ctx_key` 从未在 yaml 里显式声明，代码永远取默认值 `"summary"`，与硬编码等价。

**正确设计**：应将 sub_agents 声明从 agent config 中分离，支持 orchestrator-level metadata：

```yaml
# 期望的未来结构（待实现）
main_agent:
  sub_agents:
    agent-worker:
      config: ${agent-worker}      # agent 配置引用
      return_ctx_key: summary      # orchestrator metadata，与 agent config 分离
```

**影响**：不影响当前功能（默认值正确），但限制了未来需要不同返回字段的场景。

### D2：~~Middleware 未写入 yaml~~ ✅ 已修复

**已修复（`agent_multi_deep_research.yaml`）**：为 `main_agent` 和 `agent-worker` 添加了完整 `middleware:` 块。

**修复时发现的隐蔽 bug**：backward compat 机制只注入 `RollbackMiddleware` + `DuplicateDetectionMiddleware`，**不注入 `PlanContextMiddleware`**。这意味着在此次修复之前，`plan.json` 状态从未被注入到 system_prompt，模型只能通过显式调用 `get_plan` 工具才能看到 plan——浪费轮次且与设计意图不符。

**当前激活状态**：

| 位置 | Middleware / 配置 | 激活 |
|---|---|---|
| main_agent | PlanContext + Rollback + DuplicateDetection + Metrics | ✅ |
| main_agent | `tool_execution.parallel`（同 turn 多 tool_call 并发，见§六） | ✅ |
| agent-worker | PlanContext + Rollback + DuplicateDetection + ResultTruncation(20k) + Metrics | ✅ |
| agent-worker | `tool_execution.parallel` | ✅ |
| agent-worker | keep_tool_result: 15（初始保守值，可向 10 收紧） | ✅ |

**注意**：`ParallelWorkerMiddleware`（多 sub-agent 并发，§七）已挂入 `agent_multi_deep_research.yaml`，`BaseAgent.run_sub_agents_as_mcp_tools` 改造已完成。

### D3：`plan_manager_mcp_server` 仍是独立子进程

**现象**：plan 数据通过文件 I/O 在主进程和 MCP 子进程间共享，文件锁是临时方案。

**根本原因**：plan 是有状态的共享资源，不适合 subprocess 模式，应为 in-process 服务。

**影响**：自 v5+ 启用同 turn 多 tool_call 并发（§六）后，worker 内部若同时发出 `edit_plan` + 其他 tool_call，会触发 plan_manager 子进程的 filelock 争用（毫秒级）；可接受但非最优。当多 sub-agent 并行 worker 开启后，多个 worker 子进程同时写 `plan.json`，filelock 争用会进一步放大。schema 变更仍需改多处。

**长期修复**：plan_manager 改为 in-process FastMCP 服务，主进程直接调用，消除文件 IPC。

> **关联**：D3 描述的 filelock 争用，在 §八 Session Pool 开启后会因"同 server 调用被串行化"而进一步收敛，但根治仍需 in-process 化。

### D4：MCP Session Pool 自动重连缺失（§八延伸）

**现象**：长连接模式下若 session 中途崩溃，dead session 会残留，首版只靠 LLM 看到 `call_tool` timeout 后自然重试，无 dead-detect + 自动重连。

**当前缓解**：`ToolManager.aclose` 若未被调用，靠 atexit hook 兜底，防 MCP server 子进程残留。

**长期修复**：Session Pool v2 加 dead-detect + 重连（mcp_session_pool.md §四「风险」已登记）。这也是 `MCP_USE_SESSION_POOL` 默认保持 `0` 的原因之一。
