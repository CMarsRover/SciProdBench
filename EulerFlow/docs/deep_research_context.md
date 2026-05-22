# MiroFlow Deep Research — 上下文摘要（最新设计，含 v4）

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

分流逻辑（`iterative_agent_with_rollback.py`）：
- `server_name` 含 `agent-worker` → sub_agent_calls
- `server_name` 含 `skills-worker` → skill_calls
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

---

## 3. 两层 Multi-Agent 深度研究（config/agent_multi_deep_research.yaml）

```
main_agent (外循环, max_turns=30)     ← 编排 + 质量评审 + plan 管理
│  tools: plan-manager
│  plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
│  sub_agents: agent-worker
│  prompt: prompt_outer_deep_research.yaml
│
└── agent-worker (内循环, max_turns=35)  ← 多轮搜索综合 + 子任务 plan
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
| agent-worker `max_turns` | 100 | 35 | 补偿 plan 工具调用开销（子任务 add + update） |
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

**`system_prompt` 更新**
- "Understanding the worker's output"段：明确说明 worker 各输出章节的用途，以及评估是否需要 follow-up call 时要以原始问题维度主动检查，而非只依赖 worker 自报 gaps
- 硬限使用 `{{ max_worker_calls }}`，与 `task_guidance` 一致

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

### Agent runner 动态注入（`iterative_agent_with_rollback.py`）

新增模块级辅助函数 `_read_plan_snapshot(plan_file)`：
- 读取 `plan.json`，以与 MCP server 相同格式渲染层级 plan 文本
- 文件不存在、plan 为空、读取异常时均返回空字符串（静默降级）
- `plan_file` 为空字符串时完全跳过，对其他 agent 零侵入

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
      "description": "Investigate angle A from Research Gaps",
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
           → _cancel_unfinished_plan_items(plan_file)   ← 清理 plan
           → 强制调用 summarize_prompt（task_failed=True）← 生成结构化研究报告
           → 返回 findings report 给主 agent
```

### 关键代码（`miroflow/io_processor/summary_generator.py`）

```python
def _cancel_unfinished_plan_items(plan_file: str) -> None:
    for item in data.get("items", []):
        if item.get("status") in ("pending", "in_progress") and item.get("parent_id"):
            item["status"] = "cancelled"
```

**关键约束**：只 cancel 有 `parent_id` 的 item（worker 创建的子任务，如 `0.0`, `0.1`）。顶层 item（如 `0`）没有 `parent_id`，**不会被 cancel，保持 `in_progress`**。

v4 同步在 `iterative_agent_with_rollback.py` 中，调 `output_processor.run()` 时在 `AgentContext` 中新增 `plan_file=plan_file`，使 `WorkerLastMessageExtractor` 能在 `reached_limit` 路径中获取 plan 文件路径做清理。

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
| `_cancel_unfinished_plan_items` | 无 | 只 cancel 有 `parent_id` 的子条目，不动顶层 |

---

## 8. 框架层 Bug 诊断与修复（Response 3 无工具调用导致循环提前终止）

### 问题现象

当 worker 超过 max_turns=35 被强制截断后，主 agent 收到 worker 的 findings report，做完覆盖评估（Response 3），正确输出"需要 follow-up 研究，精确目标为 X"——然后 SummaryGenerator 直接触发，输出最终综合报告，follow-up 从未执行。

### 根因（框架层，非模型层）

日志分析（`task_task_a0155eeb4716_attempt_1_retry_0.json`）：

```
seq 428  主 agent LLM Response：评估文本，无工具调用，结论"需要 follow-up"
seq 430  框架立即触发 SequentialAgent → SummaryGenerator
seq 438  SummaryGenerator 输出最终综合报告
```

`IterativeAgentWithToolAndRollback` 的终止条件是：**LLM 响应中无工具调用**。框架不读取响应文本，只检测工具调用是否存在。Response 3 是纯文本响应 → 框架认为 agent 已完成 → 退出循环 → SummaryGenerator 强制触发。

模型的文字结论（"需要 follow-up"）对框架完全透明，无法阻止循环终止。

### 修复（`prompt_outer_deep_research.yaml`）

将旧 Response 3（纯文本评估）+ Response 4（edit_plan 工具调用）合并为新 Response 3：

**改动前**：
- Response 3 = 评估文本，**无工具调用** → 框架退出循环
- Response 4 = edit_plan（模型从未有机会执行到这步）
- 每次 worker call = 3 个 response

**改动后**：
- Response 3 = 评估文本（Part A）+ **edit_plan 工具调用**（Part B，强制，不可省略）
- Response 4 = 若继续研究则调 worker；若研究完成则一句话无工具调用 → SummaryGenerator 正确触发
- 每次 worker call = 2 个 response

prompt 中显式注明：
> "A Response 3 without a tool call will prematurely terminate the loop — do not skip Part B."

### 同步修复：forced early termination 处理

`task_guidance` 新增段落：若 worker Research Gaps 中注明"max turns reached / cut short"等，视为 partial delivery，不能作为停止研究的信号，DECISION 必须为"more research"（除非预算耗尽）。

---

## 9. 设计决策汇总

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
| max_turns 外30 内35 | 外循环：4次 worker call + plan 操作 + gap 分析 + 综合需约 25 轮；内循环：100 轮搜索缩减至 35（plan 工具开销补偿后） |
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
| **[v5+] 删除"second tool_call 被丢弃"虚构声明** | 与 framework 实际行为不符；模型被错误信息抑制 fan-out 即便场景合理 |
| **[v5+] 单方面"成本"修辞 → 决策表判据** | 缺判据的成本先验只能让模型默认保守，无法判断"何时多花"；表格给出"独立维度并发 / 探索串行 / 不要 hedging fan-out"等明确规则 |
| **[v5+] worker plan_update + next_search 同 turn 允许** | 两者无语义依赖；framework 已 gather 并发执行；每任务节省 4-6 个 update-only turn |
| **[v5+] main Execution Sequence 支持 N-worker fan-out** | Response 1 init 时声明 N 项、Response 2 同 turn 发 N 个 worker call、Response 3 一次性 close N 项；与 Budget 表格的"独立维度并行"行对齐 |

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
- **并行多 sub-agent worker**：framework 与 prompt 引导已就绪（见 §12 v5+ 段落），但 `BaseAgent.run_sub_agents_as_mcp_tools` 仍走串行路径；需挂入 `ParallelWorkerMiddleware` 并改造 dispatch 函数才能让 fan-out 真正并行
- **keep_tool_result 配置**：内循环搜索会积累大量 token，建议在 `base_custom.yaml` 或 agent-worker 中设置 `keep_tool_result: 10`
- **max_turns 外循环**：当前 max_turns=30，若调高 max_worker_calls 需同步调整
- **Evidence Buffer**：将工具结果先压缩为结构化 evidence pieces，进一步降低 worker 内 context 增长（计划态，未启动）

---

## 12. Harness 架构重构（optimize/harness-v5）

### 新增 Middleware 层

`miroflow/middleware/` 是可插拔的执行管道拦截层，对应 AHE 框架的 Middleware 概念。

**Hook 执行顺序（每轮）**：
```
on_run_start
└─ loop:
    before_llm_call → [LLM call] → after_model
    → before_tool_calls → [tool exec] → after_tool_call (per tool)
    → after_tool_calls_batch → after_turn
on_run_end
```

**已实现的 Middleware**：

| 类 | Hook | 替代的硬编码逻辑 |
|---|---|---|
| `PlanContextMiddleware` | `before_llm_call` | agent runner 里的 plan snapshot 注入 |
| `RollbackMiddleware` | `after_model` | `_should_rollback()` + 连续回滚计数 |
| `DuplicateDetectionMiddleware` | `after_model` + `after_tool_calls_batch` | `_check_duplicate_tool_calls()` + `used_queries` |

**配置方式（yaml）**：
```yaml
main_agent:
  middleware:
    - type: PlanContextMiddleware
      plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
    - type: RollbackMiddleware
      max_consecutive: 3
    - type: DuplicateDetectionMiddleware
      max_duplicate_rollbacks: 3
```

**向后兼容**：若 yaml 无 `middleware:` 字段，自动从旧参数（`max_consecutive_rollbacks` / `max_duplicate_rollbacks`）注入等价的默认 middleware，旧配置无需修改。

**添加新 Middleware**：
1. 在 `miroflow/middleware/` 新建 `.py` 文件
2. 继承 `BaseMiddleware`，用 `@register_middleware("MyMiddleware")` 装饰类
3. 覆盖需要的 hook 方法（其余保持 no-op 默认）
4. 在 yaml 的 `middleware:` 列表里声明

### Plan Schema 统一（`miroflow/plan/schema.py`）

原来三个组件各自直接读写 `plan.json`，现在统一通过 `miroflow/plan/schema.py`：

| 函数 | 用途 |
|---|---|
| `load_plan / save_plan` | 文件 I/O |
| `format_plan` | 渲染为 system prompt 文本（唯一实现） |
| `read_plan_snapshot` | load + format + 异常兜底，供 middleware 调用 |
| `cancel_child_items` | 只 cancel 有 `parent_id` 的子任务（顶层归 orchestrator 管） |
| `cancel_child_items_in_file` | 文件级封装，供 `WorkerLastMessageExtractor` 调用 |

### `plan_file` 的双重身份

`plan_file` 在 agent config 里**必须保留**，原因：

1. `WorkerLastMessageExtractor`（output_processor）在 worker 超时时需要通过 `AgentContext.plan_file` 路径调用 `cancel_child_items_in_file`
2. `PlanContextMiddleware` 的 `plan_file` 是 middleware 自己的 config，两处引用的是同一个环境变量 `PLAN_FILE_PATH`，但配置路径不同

**正确配置**（两处都要填）：
```yaml
main_agent:
  plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"   # 给 output_processor 用
  middleware:
    - type: PlanContextMiddleware
      plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}" # 给 system prompt 注入用
```

### 并行 Worker 的前提约束

⚠️ **实现并行 sub-agent worker 前必须先解决 plan.json 并发写问题。**

`plan_manager_mcp_server` 以独立子进程运行，通过文件 I/O 读写 `plan.json`。短期方案已落地：`filelock` 文件锁；长期方案：将 plan_manager 改为 in-process 服务（非子进程），用 asyncio 锁替代文件锁（设计债务 D3）。

> 注意：v5+ 已经解锁的是**同 LLM response 内多 tool_call 并发**（asyncio.gather），与"多 sub-agent worker 并发"是不同粒度 —— 后者仍依赖 `BaseAgent.run_sub_agents_as_mcp_tools` 改造。详见 `harness_architecture.md §六（工具调用并发）` 与 `§七（并行 Worker）` 的区分。

---

## 13. Harness 进一步演进（v5+：解除虚构成本导致的工具串行化）

完整设计与落地详情见 `docs/design_concurrent_tool_calls.md`。本节给出与 deep research 配置直接相关的摘要。

### 起因

调研发现 prompt 中"second tool_call is discarded/ignored"是**虚构声明**——framework 实际会执行所有 tool_call，只是 `execute_tool_calls_batch` 内部是 `for ... await ...` 串行。这个虚构声明 + 单方面的"成本"修辞共同把模型推向"永远只发 1 个 tool_call"的保守路径，即便面对"3 个明显独立的 search"也无法 fan-out。

### 4-commit 路线（已全部落地）

| Commit | 范围 | 核心改动 |
|---|---|---|
| `2b1416d` framework | `manager.py` / `base.py` / yaml / `metrics.py` / 单测 | `asyncio.gather` 并发执行；`tool_execution.parallel` 三层 fallback；`MetricsMiddleware` 增加 `tool_calls_per_turn` 分布 |
| `8ccf6e2` prompt-虚构 | outer + worker | 删除"discarded/ignored"段落；worker §Tool-Use Guidelines item 1 改 "Default to one tool call per turn" |
| `728fa25` prompt-判据 | outer + worker | worker §Tool-Use 加 5 行 fan-out 决策表；main §Budget 加 5 行 worker_call 决策表（含"N parallel calls in one turn"）；main §plan_guidance Execution Sequence 协调 N-fan-out |
| `4a7e568` prompt-轮数 | worker | plan_guidance Turn sequence + Task Strategy item 3 允许 plan_update + next_search 同 turn |

### 对 deep research 配置的影响

`config/agent_multi_deep_research.yaml`：
- `main_agent` 与 `agent-worker` 各加 `tool_execution.parallel: ${oc.env:PARALLEL_TOOL_EXECUTION,true}`
- 其余配置不变（max_turns、middleware 链、tools 列表）

`config/prompts/prompt_outer_deep_research.yaml`：
- §EXECUTION MODEL 摘要："at most one tool call" → "tool call(s)"
- §Budget 重写为表格（5 行决策）
- §Before Your First Call 加入并行评估检查项
- §plan_guidance Execution Sequence 支持 Response 2 同 turn 发 N 个 worker call

`config/prompts/prompt_worker_deep_research.yaml`：
- §Execution Environment 删除"second tool call ignored"
- §Tool-Use Guidelines 拆为 "How many tool calls per turn"（决策表）+ "Per-call rules"
- §plan_guidance Turn sequence + §Task Strategy item 3 同步放开 plan/search 同 turn

### 观测指标

`MetricsMiddleware` 在 `on_run_end` 打印：
- `tool_calls_per_turn: turns_with_calls=N mean_width=X.XX max_width=Y fanout_turns=Z`
- `total_turns=N`

观测要点：
- `mean_width > 1.0` → 模型在用 fan-out（commit 3-4 生效证据）
- worker `total_turns` 是否下降（commit 4 plan/search 同 turn 收益）
- main 的 `worker_calls_per_task` 分布是否在多维独立场景出现 >1（commit 3 main 表格收益）

⚠️ 若发现质量退化，按设计文档的回滚路径处置：
- 软回退所有 commit 的并发部分：`PARALLEL_TOOL_EXECUTION=false`
- 单独回滚某 commit：`git revert <SHA>`
