# EulerFlow Deep Research — 架构文档

> 本文档描述 Deep Research 功能的核心架构（v1–v4 设计决策 + v5 增量）。
> Harness v5 架构（Middleware / Plan Schema / 工具并发）见 [harness.md](harness.md)。
> 工具串行化问题与 fan-out 解锁见 [../design/concurrent_tool_calls.md](../design/concurrent_tool_calls.md)。

---

## 1. MiroFlow 总体架构速查

```
┌─────────────────────────────────────────┐
│           Web / CLI 入口                 │
├─────────────────────────────────────────┤
│  IO 流水线: InputProcessor → Agent → OutputProcessor │
├─────────────────────────────────────────┤
│  Agent 执行层                            │
│  IterativeAgentWithToolAndRollback       │
│  SequentialAgent / Agent Graph           │
├─────────────────────────────────────────┤
│  脚手架: Rollback │ PromptManager        │
│  ComponentRegistry │ SkillSystem         │
├─────────────────────────────────────────┤
│  基础设施: LLM Clients │ Tool Manager (MCP) │
└─────────────────────────────────────────┘
```

### 核心机制

| 机制 | 说明 |
|------|------|
| **Smart Rollback** | 检测格式错误/截断/拒绝/重复调用，回滚并附错误反馈重试 |
| **上下文三层管理** | ① 主动预检 `ensure_summary_context` ② 被动兜底 `ContextLimitError` ③ 历史压缩 `keep_tool_result` |
| **AgentContext** | 就是一个 `dict`，在 Agent 之间传递任意键值，无需预定义 schema |
| **配置传播** | `llm/tools/prompt` 从父 Agent 自动继承到子模块（若子模块未声明） |
| **消息 ID 注入** | 每条 user 消息前注入随机 ID，防止跨对话 prompt cache 碰撞 |

### Multi-Agent 原理

Sub-Agent 被伪装成 MCP 工具暴露给父 Agent：

```
父 Agent → 调用 agent-worker::execute_subtask（以为是普通工具）
              ↓
         动态实例化子 Agent（无状态共享）
              ↓
         子 Agent 独立跑完整迭代循环（有自己的 LLM/工具/history）
              ↓
         只返回 summary 字符串给父 Agent
```

分流逻辑（`iterative_agent_with_rollback.py`，Config-driven call routing）：
- `server_name` 在 `_sub_agent_names`（frozenset，由 `sub_agents` 配置 keys 派生）→ sub_agent_calls
- `server_name` 在 `_skill_server_names`（frozenset，由 SkillManager 派生）→ skill_calls
- 其余 → tool_calls

---

## 2. 单 Agent 深度研究（config/agent_deep_research.yaml）

单层结构，工具直挂，无 sub_agents。内循环（搜索综合）直接在 main_agent 里跑。

```yaml
main_agent:
  type: IterativeAgentWithToolAndRollback
  max_turns: 100
  prompt: config/prompts/prompt_deep_research.yaml
  tools:
    - config/tool/tool-serper-search.yaml
    - config/tool/tool-jina-scrape.yaml
    - config/tool/tool-reading.yaml
```

`prompt_deep_research.yaml` 的核心目标：
- **最大完整性**：收集所有可能的候选答案，不过早下结论
- **透明度**：保留所有不确定性、冲突信息、中间结果
- **不纠错**：任务描述中的错误/歧义原样呈现所有解释，不自行修正
- 输出结构化研究报告（含引用 `[[n]]` + References 章节）

### Plan 变体（config/agent_deep_research_plan.yaml）

在单 agent 基础上接入 plan：`tools` 加 `tool-plan-manager.yaml`，`middleware` 显式声明 `PlanContextMiddleware`（+ Rollback / Duplicate / Metrics），prompt 换为 `prompt_deep_research_plan.yaml`。与两层架构的 plan 不同，这里 agent 是**顶层 owner**——用 `init_plan` 建立顶层研究维度、`edit_plan` 维护进度，plan 作为研究日志（非必须清空的清单），停止由自主判断覆盖度决定。`run_eval_batch.py` 默认使用此配置，详见 [../experiments/eval_batch.md](../experiments/eval_batch.md)。

两个接线陷阱：
- **middleware 块一旦显式声明，backward-compat auto-inject 即停止**，所以 `RollbackMiddleware` / `DuplicateDetectionMiddleware` 必须手动补回，否则静默丢失 rollback。
- 单 agent 用 `SummaryGenerator`，不做 worker 式的截断 cleanup，所以**不需要**顶层 `plan_file` 字段（那是给 `WorkerLastMessageExtractor` 的），只需 `middleware[PlanContextMiddleware].plan_file` + 工具读 `PLAN_FILE_PATH` env。

---

## 3. 两层 Multi-Agent 深度研究（config/agent_multi_deep_research.yaml）

```
main_agent (外循环, max_turns=30)     ← 编排 + 质量评审 + plan 管理
│  tools: plan-manager
│  plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
│  sub_agents: agent-worker
│  prompt: prompt_outer_deep_research.yaml
│
└── agent-worker (内循环, max_turns=50)  ← 多轮搜索综合 + 子任务 plan
       tools: serper + jina + reading + plan-manager
       plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
       output_processor: WorkerLastMessageExtractor   ← v4 新增
       prompt: prompt_worker_deep_research.yaml
```

主要配置演变：

| 参数 | 初始值 | 当前值 | 原因 |
|------|--------|--------|------|
| main_agent `tools` | null | plan-manager | 外循环新增 plan 管理工具 |
| main_agent `max_turns` | 10 | 30 | 每轮 worker call 额外消耗 2-4 个 plan 操作轮次 |
| agent-worker `max_turns` | 100 | 50 | 补偿 plan 工具调用开销（子任务 add + update），缩减至 50 |
| 两个 agent `plan_file` | 无 | env var 插值路径 | 动态注入 plan 快照所需 |
| worker `output_processor` | `LastMessageExtractor` | `WorkerLastMessageExtractor` | v4：截断时强制生成结构化报告 |

### Prompt 分工

| 角色 | Prompt 文件 | 职责 |
|------|------------|------|
| main_agent | `prompt_outer_deep_research.yaml` | 策略规划、worker 调用、主动覆盖率检查、plan 管理（**仅顶层 item**）、最终综合 |
| agent-worker | `prompt_worker_deep_research.yaml` | 执行具体研究子任务、管理自己的子 item、scope-driven 停止、输出结构化发现报告 |

---

## 4. prompt_worker_deep_research.yaml 设计说明

### 为什么需要独立的 worker prompt

`prompt_deep_research.yaml` 是为**单 agent** 设计的：它假设 agent 直接面向用户、输出最终答案。把它强行复用为 sub-agent 的 prompt 存在根本性错位：

| 问题 | 原因 |
|------|------|
| `"empower the user to judge"` | worker 的下游是 orchestrator，不是用户 |
| `"User does not intend to set traps"` | subtask 是 main_agent 构造的，不是人类输入 |
| `task_hint` 组件 | 单 agent 专用，sub-agent 收到的是程序构造的 subtask |
| `summarize_prompt` 输出格式 | 单 agent 格式面向用户；worker 的输出应服务于 orchestrator 的 gap 分析 |

### 核心设计

**`task_guidance`（重写）**
- 角色定位：执行 orchestrator 委派的子任务，不负责完整问题的最终回答
- 搜索策略：先广后深 → 针对性深挖 → 交叉验证重要声明
- 明确输出受众：报告给 orchestrator 做 gap 分析用，不是给用户的最终答案
- 强调汇报"找不到什么"：Research Gaps 章节是 orchestrator 判断是否需要补充研究的直接依据

**`system_prompt`**
- 加入研究专属工具链策略：search → scrape → reading 的递进用法
- 去掉 file path handling（研究场景不需要）
- 保留：cross-check、flag conflicts、prefer quoting original source text

**`summarize_prompt`（完全重写）**
- 输出从"用户最终答案"改为"研究发现报告"（给 orchestrator 消费）
- 固定输出结构：

```
## Research Scope       ← 本次子任务的范围和角度
## Key Findings         ← 按主题组织，每个声明附 [[n]] 引用
## Conflicting Information  ← 信源矛盾，全部呈现，不做裁决
## Unverified Claims    ← 未能交叉验证的信息
## Research Gaps        ← 以原始问题的维度描述（非以自身搜索范围描述）
## References
```

- Research Gaps 要求从**原始问题的维度**来描述，而非仅从 worker 自身搜索视角
- 明确禁止写 Conclusion：综合判断是 orchestrator 的工作

### v4：设计哲学变更 — Plan = 研究日志，而非执行合同

**根本问题**：v3 中 worker 的停止条件是"plan 中无 pending 条目"，导致模型不断新增 plan 条目来维持活跃，最终触发 `max_turns=35` 被强制截断。

**v4 改动：scope-driven 停止条件**

| 维度 | v3 (plan-driven) | v4 (scope-driven) |
|------|------|------|
| 停止判据 | plan 中无 pending 条目 | 自主判断 assigned scope 覆盖充分 |
| plan 语义 | 必须完成的任务清单 | 记录已调查内容的研究日志 |
| 初始 add 限制 | 无限制 | 至多 4 个子条目 |
| 写报告前 | 无清理 | 先 cancel/delete 未调查子条目（cleanup 独立为步骤 5） |
| 修改父条目 | 未明确限制 | **明确禁止**，父条目归主 agent 管理 |

**`plan_guidance`（initial_user_text）v4 重写要点**
- 开头明确：plan 是研究日志，不是必须完成的清单，停止由自主判断 scope 覆盖度决定
- 操作权限限定：只管理自己的子条目（如 `0.0`, `0.1`），**禁止修改父条目**（如 `0`）
- Workflow 步骤 5（新增）：写报告前先做一次 `edit_plan` cleanup，cancel 或 delete 不会调查的子条目，最终 plan 只呈现 `done` 条目

**`system_prompt` v4 Task Strategy 调整**
- 步骤 2：初始 `add` 限定为"at most 4 items"
- 步骤 5（新增，独立）：scope 覆盖后，写报告前做 cleanup，明确"不修改父条目"
- Tool-Use Communication Rules 步骤 2：`"all planned research is complete"` → `"you judge the assigned scope is adequately covered"`（消除 plan-driven 语义残留）
- `task_guidance`：`"Exhaust the assigned scope"` → `"Cover the assigned scope thoroughly"`

### Worker 子任务 plan 透明化

Worker 可以在主 agent 为其创建的 plan item 下创建自己的子任务，呈层级结构：

```
[→] 0. Research X comprehensively           ← 主 agent 管理
  [✓] 0.0. Search strain persistence         ← worker 创建 + 更新
  [✓] 0.1. Search hit generalizability       ← worker 创建 + 更新
  [→] 0.2. Cross-verify conflicting claims   ← worker 创建 + 更新
[○] 1. Investigate follow-up angle B        ← 主 agent 管理（如需要）
```

Worker 的 `plan_guidance` 禁止调用 `init_plan`，只操作主 agent 传入的 item ID 下的子任务。

---

## 5. prompt_outer_deep_research.yaml 设计说明

### 核心设计原则：策略由模型自主决定 + 主动覆盖率检查

原版将流程硬编码为固定步骤，存在两个问题：
- "先广后补"只是众多策略之一，不适用于所有问题
- 被动读取 worker 的 Research Gaps 章节作为停止判据过于宽松——worker 从"我搜索了什么"的视角写 gaps，倾向于把剩余内容描述为"锐化细节"

新设计改为**预算约束 + 模型自主选策略 + 主动覆盖率检查**：

**`task_guidance` 结构**

1. **预算声明**：最多 `{{ max_worker_calls }}` 次调用，目标是用**尽可能少**的 call 完成覆盖。

2. **开始前先评估问题**，自主选策略：
   - 单一聚焦问题 → 1 次广覆盖，按需补充
   - 有独立子维度 → 按维度拆分，每个维度 1 次 call
   - 概览 + 重点深挖 → 1 次全景，1 次深挖最关键领域
   - 按视角/时段 → 分别调研

3. **每次 worker call 必须包含**：原始问题 + 本次聚焦范围 + Plan item ID + （补充 call 时）已知背景摘要

4. **每次 call 后的两步评估框架**：
   - **Step 1（主动检查，主导）**：重读原始问题，枚举关键维度，逐一检查 worker Key Findings 的覆盖情况（充分 / 不足 / 缺失）。这是主 agent 的独立判断，不依赖 worker 自报。
   - **Step 2（补充信号）**：读 worker 的 Research Gaps 和 Conflicting Information 作为参考。

5. **停止条件**：所有重要维度都有充分覆盖，或预算耗尽 → 最终综合。明确禁止仅因 worker 列出"锐化细节"类 gap 而发起跟进调用。

**`plan_guidance` 组件**

主 agent 使用 `edit_plan` 批量工具管理研究进度，**2 步工作流**（每次 worker call）：

| Response | 动作 | 约束 |
|----------|------|------|
| Response 1 | `edit_plan(init + update→in_progress)` | → STOP |
| Response 2 | 调用 worker | → STOP，必须等到实际 findings 返回 |
| Response 3 | **评估文本（Part A）+ `edit_plan` 工具调用（Part B，强制）** | → STOP，Part B 不可省略 |
| Response 4 | 若需继续：调 worker（同 Response 2）；若研究完成：一句话无工具调用 → SummaryGenerator | → STOP |

> **关键设计约束**：Response 3 必须以 `edit_plan` 工具调用结尾（Part B 强制执行）。
> 原因：`IterativeAgentWithToolAndRollback` 检测到"无工具调用响应"即退出迭代循环、触发 SummaryGenerator。
> 若 Response 3 只有评估文本而无工具调用，框架会立即结束外循环，主 agent 的文字结论被完全忽视。

Response 3 Part A 包含显式的 DECISION 行，以及对 worker 被强制截断的处理：
- 若 worker 的 Research Gaps 中注明被截断（"max turns"/"cut short" 等），视为 partial delivery，DECISION 必须是"more research"（除非预算耗尽）。

Part B（`edit_plan` 工具调用）：
- 固定操作：将当前 item 标为 `done`，附 1 句关键发现
- "more research"时：同时将下一个 item 设为 `in_progress`，如有新缺口则 `add`
- "sufficient coverage"时：只标 `done`，无其他操作

### v4：主 agent plan 权责边界（防止主 agent 模仿 worker 行为）

**问题**：v3 中 worker cleanup 后 plan 快照呈现干净的子条目（全 done），主 agent 开始模仿此模式，直接创建子条目并将顶层条目标 done，跳过了调用 worker 的步骤。

**v4 `plan_guidance` 新增权责边界**：
- 开头加：`"You manage top-level items only. Sub-items (e.g., 0.0, 0.1) are created and managed by the worker — do not add, update, or delete them."`
- `add` 操作注释补充：`always parent_id: ""`，防止主 agent 误用非空 parent_id 创建子条目
- 步骤 3："add new dimensions" → "add new **top-level** items"，消除歧义

### max_worker_calls 参数化

`{{ max_worker_calls }}` 是模板变量，通过以下链路传入：

```
agent_multi_deep_research.yaml
  input-message-generator:
    max_worker_calls: 4          ← 在这里配置
         ↓
InputMessageGenerator.run_internal()
  self.cfg.get("max_worker_calls", 4)  ← 读取，同时传入 initial_user_text 和
                                          system_prompt 两个 render_prompt 调用
         ↓
prompt_outer_deep_research.yaml
  {{ max_worker_calls }}         ← 注入到 task_guidance 和 system_prompt
```

**注意**：`{{ max_worker_calls }}` 同时出现在 `initial_user_text` 和 `system_prompt` 两个 section，两处 render 调用都需要传入该变量，否则 Jinja2 `StrictUndefined` 报错。

---

## 6. Plan 管理系统

### 整体设计

**Plan 状态作为动态注入的固定内容，工具调用只返回简短确认。**

- Plan 源数据始终存储在 `plan.json` 文件（通过 `PLAN_FILE_PATH` 环境变量指定路径）
- 每次 LLM 调用前，agent runner 从文件读取最新 plan 状态，追加到 system_prompt 末尾作为 `## Current Research Plan` 区块
- 所有 plan 工具调用返回极简确认（`"Plan updated."` 等），不在 message_history 中堆积完整 plan 文本
- `get_plan` 仍返回完整文本，供显式查询

这解决了 v2 中 plan 工具返回值（~200 token/次）随对话轮次不断堆积导致 context 膨胀的问题。

### `edit_plan` 批量工具

`plan_manager_mcp_server.py` 新增 `edit_plan(operations: list[dict])` 工具，支持在单次调用中混合执行：

| op | 参数 | 效果 |
|----|------|------|
| `init` | `items: list[str]` | 重置 plan，创建新顶层条目 |
| `add` | `descriptions`, `parent_id`, `reason` | 添加条目（无 parent_id = 顶层，有 = 子条目） |
| `update` | `id`, `status`, `notes` | 更新条目状态 |
| `delete` | `id` | 删除条目 |

返回值示例：`"Plan updated: init(2), update(0→in_progress)."`

### 工具调用开销对比

| 指标 | v2 | v3/v4（当前） |
|------|----|----|
| 每轮 worker call 的主 agent plan 操作次数 | 3–5 次 | 1–2 次 |
| 每次搜索后 worker 的 plan 操作次数 | 2–4 次（含 get_plan） | 1 次（edit_plan 批量） |
| plan 工具返回内容大小 | ~200 token/次（完整文本） | ~5 token/次（简短确认） |
| LLM 获取当前 plan 的方式 | 调用 `get_plan` 工具（占一轮） | system_prompt 自动注入（零轮次） |

### Plan 文件存储位置

```
# 单任务
logs/single_task_tests/single_task_{id}_{ts}/
├── task_{id}_attempt_0_retry_0.json   ← 运行记录
└── plan.json                          ← plan 文件

# Benchmark
logs/
├── task_{id}_attempt_0_retry_0.json   ← 运行记录
└── plan_{id}.json                     ← plan 文件
```

### Plan 数据结构

```json
{
  "items": [
    {
      "id": "0",
      "description": "Research X comprehensively",
      "status": "done",
      "notes": "Found evidence for Y and Z"
    },
    {
      "id": "0.0",
      "description": "Search strain persistence",
      "status": "done",
      "notes": "Found 3 relevant papers"
    },
    {
      "id": "1",
      "description": "Investigate follow-up angle B",
      "status": "pending",
      "notes": "Added: Worker found unexpected angle A"
    }
  ]
}
```

**状态值：** `pending` | `in_progress` | `done` | `cancelled`

---

## 7. Worker 超时机制：WorkerLastMessageExtractor

### 触发链（v4）

```
worker turn_count >= max_turns(35)
  → reached_limit = True
  → output_processor: WorkerLastMessageExtractor
      ├─ reached_limit=False（正常完成）
      │    → 直接取最后一条 assistant 消息（同原 LastMessageExtractor，零额外 LLM 调用）
      └─ reached_limit=True（max_turns 截断）
           → cancel_child_items_in_file(plan_file)   ← 清理 plan
           → 强制调用 summarize_prompt（task_failed=True）← 生成结构化研究报告
           → 返回 findings report 给主 agent
```

**关键约束**：只 cancel 有 `parent_id` 的 item（worker 创建的子任务，如 `0.0`, `0.1`）。顶层 item（如 `0`）没有 `parent_id`，**不会被 cancel，保持 `in_progress`**。

### 设计含义

- Worker 超时后，其子任务（`0.x`）被清理为 `cancelled`，plan 状态整洁
- 顶层 item `0` 仍为 `in_progress`：刻意保留让主 agent 处理（Response 3 Part B 负责将其标为 `done`）
- Worker 的 summarize_prompt 在 `task_failed=True` 时会在 Research Gaps 中注明"被截断"，主 agent 据此判断是否需要 follow-up

### v4 前后对比

| 场景 | v3 | v4 |
|------|----|----|
| Worker 正常完成 | `LastMessageExtractor` 取最后消息 | 同上，无变化 |
| Worker 触发 max_turns | 取最后一条 assistant 消息（中间过程，可能是垃圾输入） | 程序清理 plan → LLM 强制生成结构化报告 |
| Worker plan 停止条件 | "无 pending 条目"（plan-driven） | 自主判断 scope 覆盖（scope-driven） |
| Worker 写报告前 | 无 cleanup | 先 cancel/delete 未调查的子条目 |
| Worker 修改父条目 | 未明确限制 | 明确禁止，父条目归主 agent 管理 |
| 主 agent 添加条目 | 未明确限定层级 | 明确只允许添加顶层条目（`parent_id: ""`） |

---

## 8. 框架层 Bug 诊断：Response 3 无工具调用导致循环提前终止

### 问题现象

当 worker 超过 max_turns=50 被强制截断后，主 agent 收到 worker 的 findings report，做完覆盖评估（Response 3），正确输出"需要 follow-up 研究"——然后 SummaryGenerator 直接触发，follow-up 从未执行。

### 根因（框架层）

`IterativeAgentWithToolAndRollback` 的终止条件是：**LLM 响应中无工具调用**。框架不读取响应文本，只检测工具调用是否存在。Response 3 是纯文本响应 → 框架认为 agent 已完成 → 退出循环 → SummaryGenerator 强制触发。

### 修复

将旧 Response 3（纯文本评估）+ Response 4（edit_plan 工具调用）合并为新 Response 3：

- Response 3 = 评估文本（Part A）+ **edit_plan 工具调用**（Part B，强制，不可省略）
- Response 4 = 若继续研究则调 worker；若研究完成则一句话无工具调用 → SummaryGenerator 正确触发
- 每次 worker call 从 3 个 response 降为 2 个

prompt 中显式注明：
> "A Response 3 without a tool call will prematurely terminate the loop — do not skip Part B."

### 框架层兜底：StallGuardMiddleware

prompt 层修复（强制 Part B）解决的是主 agent 的中途 stall。但同一 bug 类还会在 **worker 第 1 轮**出现：模型把检索计划用纯文字念一遍（"下一步先做产品清单摸底…"）却不发任何工具调用，框架 `if not tool_calls: break` 当成完成、返回垃圾报告（实测见 `logs/web_runs/20260605_111331_e435ad2e`，item 2 worker 1 轮 349 字假完成）。

`StallGuardMiddleware`（`after_model`）提供框架层兜底，**只在零误伤区间触发**：本轮无工具调用 **且** 本次 run 从未有过研究进展（progress = 任一 `server_name ∉ non_progress_servers` 的调用；编辑 plan 不算进展，sub-agent 派发算）。命中即注入催促文本并重试，上限 `max_stall_retries`（默认 2）后放行 break。**不处理中途 stall**（progress 已 >0 后的纯文字轮）——那与合法收尾结构上不可区分，仍由上述 prompt 层负责。链序须排在 Rollback/Duplicate 之后。

| 决策 | 原因 |
|------|------|
| main_agent `tools: plan-manager`（非 null） | 外循环需要管理研究进度，plan 可见性对策略决策至关重要 |
| 新建 `prompt_worker_deep_research.yaml` | 单 agent prompt 与 sub-agent 角色存在根本错位，需要独立文件 |
| worker `summarize_prompt` 输出 Research Gaps | orchestrator 的 gap 评估需要明确的输入，不能靠推断 |
| gaps 从问题维度描述（非搜索视角） | 以搜索视角描述的 gaps 会低估缺口，导致主 agent 过早停止 |
| 主动覆盖率检查（非被动读 worker gaps） | worker 倾向于将剩余内容描述为"细节优化"，被动读取会导致 1 次 call 后停止 |
| 策略由模型自主决定（非硬编码流程） | 实际问题动态变化，固定流程无法适配所有场景 |
| 预算 N 为上限而非目标 | 防止模型把预算花完；够用就停 |
| max_worker_calls 参数化 | 不同场景可在 YAML 灵活调整，无需修改 prompt |
| plan 状态动态注入 system_prompt | 避免 get_plan 工具调用占用轮次，同时消除 message_history 中 plan 文本的重复堆积 |
| edit_plan 批量工具 | 将多次串行 plan 操作合并为单次调用，降低轮次消耗 |
| worker 子任务 plan 透明化 | 主 agent 可追踪 worker 内部搜索进度，同时主 agent 控制顶层 plan 不被 worker 污染 |
| max_turns 外30 内50 | 外循环：4次 worker call + plan 操作 + gap 分析 + 综合需约 25 轮；内循环：100 轮搜索缩减至 50（plan 工具开销补偿后） |
| worker 每次独立实例化（无状态） | MiroFlow 框架设计；每次 call 需携带完整上下文 |
| summary 作为 worker 返回值 | 压缩信息量，父 Agent 不需要子 Agent 的完整 message_history |
| eval_utils 识别 `summary` 为有效输出 | 研究配置使用 SummaryGenerator，结果写入 `summary` 而非 `final_boxed_answer`，旧逻辑误判为失败 |
| Response 3 合并评估 + edit_plan（不可拆分） | `IterativeAgentWithToolAndRollback` 在无工具调用时立即退出循环触发 SummaryGenerator，导致评估结论被忽视；强制 Part B 使循环保持运行 |
| worker 超时视为 partial delivery（非完成信号） | worker 被截断后其 Research Gaps 记录的缺口是直接 follow-up 目标，不能误判为"已完成，进入综合" |
| **[v4] Plan = 研究日志，非执行合同** | plan-driven 停止导致 worker 不断新增条目维持活跃，必然触发 max_turns 截断 |
| **[v4] scope-driven 停止条件** | 去除 plan-driven 语义后，worker 自主判断 scope 覆盖充分时停止，不依赖 plan 状态 |
| **[v4] 初始 add 限定 ≤4 个子条目** | 防止 worker 过早枚举过多搜索角度，保留灵活性 |
| **[v4] 写报告前 cleanup（cancel 未调查子条目）** | plan 快照只呈现已完成调查内容，避免主 agent 看到大量 pending 子条目后误判覆盖不足 |
| **[v4] WorkerLastMessageExtractor 替代 LastMessageExtractor** | max_turns 截断时最后一条 assistant 消息是中间过程，直接取会给主 agent 垃圾输入；强制 LLM 生成结构化报告保证输出质量 |
| **[v4] 主 agent 只管顶层 item** | worker cleanup 后 plan 呈现干净子条目（全 done），主 agent 模仿创建子条目会跳过调用 worker 的步骤 |
| **[v4] worker 禁止修改父条目** | 权责分离：主 agent 拥有顶层 item 的生命周期控制权，worker 只管自己的子任务 |

---

## 10. 使用方式

```bash
# 单 Agent 深度研究
python scripts/run_single_task.py \
  --config-path config/agent_deep_research.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"

# 两层 Multi-Agent 深度研究
python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"

# 网页轨迹展示
python scripts/trajectory_viewer.py
```

调整 worker 调用预算：修改 `config/agent_multi_deep_research.yaml` 中的 `input-message-generator.max_worker_calls`。

---

## 11. 可优化方向

- **外循环 LLM 选型**：外循环做策略规划和综合报告，对推理能力要求高，可考虑用更强模型（如 claude-opus）；内循环继续用当前模型
- ~~**并行多 sub-agent worker**~~ ✅ **已完成**：`BaseAgent.run_sub_agents_as_mcp_tools` 并发改造已落地（检测到 `ParallelWorkerMiddleware` 时走 `run_sub_agents_parallel` / `asyncio.gather`），框架与 prompt 层均就绪，详见 [harness.md §七](harness.md#七并行-worker多-sub-agent)
- **keep_tool_result 配置**：内循环搜索会积累大量 token，建议在 `base_custom.yaml` 或 agent-worker 中设置 `keep_tool_result: 10`
- **max_turns 外循环**：当前 max_turns=30，若调高 max_worker_calls 需同步调整
- **Evidence Buffer**：将工具结果先压缩为结构化 evidence pieces，进一步降低 worker 内 context 增长（计划态，未启动）
- **MCP 传输层可靠性**：超时兜底已默认生效、Session Pool 长连接已落地（默认关，灰度开关 `MCP_USE_SESSION_POOL`），见 [harness.md §八](harness.md#八mcp-传输层可靠性) 与 [../design/mcp_session_pool.md](../design/mcp_session_pool.md)

---

## 12. 延伸阅读

| 主题 | 文档 |
|------|------|
| Trace 记录格式（Event-Sourcing 事件流 / project 投影 / TRACE_EVENT_SOURCED 灰度） | [trace_format.md](trace_format.md) |
| Harness v5 架构（Middleware / Plan Schema / 工具调用并发 / 并行 Worker） | [harness.md](harness.md) |
| 工具串行化问题与 4-commit fan-out 解锁 | [../design/concurrent_tool_calls.md](../design/concurrent_tool_calls.md) |
| E2B Compute Sandbox 集成 | [compute_sandbox_e2b.md](compute_sandbox_e2b.md) |
| Docker Compute Sandbox 集成 | [compute_sandbox_docker.md](compute_sandbox_docker.md) |
| MCP Session Pool 长连接改造 | [../design/mcp_session_pool.md](../design/mcp_session_pool.md) |
