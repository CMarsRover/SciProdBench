# Deep Research Multi-Agent — v4 改动说明

## 背景

v3 存在两个问题：
1. **Worker plan 无限增长**：worker 的停止条件是"plan 中无 pending 条目"，导致模型不断新增 plan 条目来维持活跃，最终触发 `max_turns=35` 被强制截断。
2. **max_turns 截断后无有效输出**：`LastMessageExtractor` 直接取最后一条 assistant 消息，但 max_turns 触发时该消息是中间过程（tool call 或分析），不是结构化研究报告，主 agent 收到的是垃圾输入。

根本设计问题：plan 被设计为透明度工具（记录实际调查了什么），但 prompt 把它当成执行合同（必须跑完所有条目）。

---

## 改动一览

### 1. `miroflow/io_processor/summary_generator.py`

新增两个组件：

**`_cancel_unfinished_plan_items(plan_file)`**
- 直接写 plan.json，将所有有 `parent_id` 的条目（worker 的子条目）中 `pending`/`in_progress` 状态改为 `cancelled`
- 只处理子条目，顶层条目（无 `parent_id`）不动，保留主 agent 的管理权

**`WorkerLastMessageExtractor`**（注册为 `WorkerLastMessageExtractor`）
- `reached_limit=False`（正常完成）：直接取最后一条 assistant 消息，零额外 LLM 调用，与原 `LastMessageExtractor` 行为相同
- `reached_limit=True`（max_turns 截断）：
  1. 调用 `_cancel_unfinished_plan_items` 清理 plan
  2. 以 `task_failed=True` 渲染 `summarize_prompt`，调用 LLM 强制生成结构化研究报告

### 2. `miroflow/agents/iterative_agent_with_rollback.py`

调 `output_processor.run()` 时在 `AgentContext` 中新增 `plan_file=plan_file`，使 `WorkerLastMessageExtractor` 能在 `reached_limit` 路径中获取 plan 文件路径做清理。

### 3. `config/agent_multi_deep_research.yaml`

- 新增 `output-worker-summary` 配置项，`type: WorkerLastMessageExtractor`
- worker 的 `output_processor` 从 `output-worker-last-message` 改为 `output-worker-summary`
- 原 `output-worker-last-message` 配置保留，未删除

### 4. `config/prompts/prompt_worker_deep_research.yaml`

**设计哲学变更**：plan = 研究日志，而非执行合同。停止条件从 plan-driven（无 pending 条目）改为 scope-driven（自主判断覆盖度充分）。

**`plan_guidance`（initial_user_text）完全重写**
- 明确"plan 是研究日志，不是必须完成的清单，停止由自主判断 scope 覆盖度决定"
- 操作权限限定：只管理自己的子条目（如 `0.0`, `0.1`），**禁止修改父条目**（如 `0`），父条目由主 agent 管理
- Workflow 步骤 3 新增：写报告前先做一次 `edit_plan` cleanup，cancel 或 delete 不会调查的子条目，最终 plan 只呈现 `done` 条目
- 删除末尾冗余句"Only create sub-items under your own assigned item ID"（已在上方覆盖）
- 删除 `init_plan` 禁止声明

**`system_prompt` Task Strategy 调整**
- 步骤 2：初始 `add` 限定为"at most 4 items"
- 步骤 3：拆出 cleanup 指令，独立成步骤 5，避免埋在长段话末尾被忽略
- 步骤 5（新增）：scope 覆盖后，写报告前做 cleanup，明确"不修改父条目，留给 orchestrator"
- Tool-Use Communication Rules 步骤 2：`"all planned research is complete"` → `"you judge the assigned scope is adequately covered"`（消除 plan-driven 语义残留）
- `task_guidance`：`"Exhaust the assigned scope"` → `"Cover the assigned scope thoroughly"`（去除绝对化表述，与 scope-driven 停止逻辑一致）
- `research_worker_objective`：删除 `"If a 'Plan item ID' is provided: follow the Research Plan Updates workflow in your task instructions above."` —— Task Strategy 已完整描述，引用含糊且冗余

### 5. `config/prompts/prompt_outer_deep_research.yaml`

**`plan_guidance` 新增权责边界说明**
- 开头加：`"You manage top-level items only. Sub-items (e.g., 0.0, 0.1) are created and managed by the worker — do not add, update, or delete them."`
- `add` 操作注释补充：`always parent_id: ""`，防止主 agent 误用非空 parent_id 创建子条目
- 步骤 3："add new dimensions" → "add new **top-level** items"，消除歧义

**修复原因**：worker cleanup 后 plan 快照呈现干净的子条目（全 done），主 agent 开始模仿此模式，直接创建子条目并将顶层条目标 done，跳过了调用 worker 的步骤。

---

## 行为变化对比

| 场景 | v3 | v4 |
|------|----|----|
| Worker 正常完成 | `LastMessageExtractor` 取最后消息 | 同上，无变化 |
| Worker 触发 max_turns | 取最后一条 assistant 消息（中间过程） | 程序清理 plan → LLM 强制生成结构化报告 |
| Worker plan 停止条件 | "无 pending 条目"（plan-driven） | 自主判断 scope 覆盖（scope-driven） |
| Worker 写报告前 | 无 cleanup | 先 cancel/delete 未调查的子条目 |
| Worker 修改父条目 | 未明确限制 | 明确禁止，父条目归主 agent 管理 |
| 主 agent 添加条目 | 未明确限定层级 | 明确只允许添加顶层条目（`parent_id: ""`） |
| `_cancel_unfinished_plan_items` | 无 | 只 cancel 有 `parent_id` 的子条目，不动顶层 |
