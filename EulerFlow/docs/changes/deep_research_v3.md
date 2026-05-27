# 深度研究功能更新记录 — v3

本文档记录在 v2（`deep_research_v2.md`）基础上的第三轮改动。

## 背景与问题

v2 引入了 plan 透明化机制，但观察到一个新的性能问题：

- **plan 工具调用轮次过多**：每轮 worker call 周期中，主 agent 需要调用 `init_plan` / `update_item`（in_progress）/ `get_plan` / `update_item`（done）/ `add_items`，合计 4-5 次；worker 内部每次搜索后还需 `get_plan` + N 次 `update_item`，多轮串行
- **plan 返回值累积上下文**：每次 `init_plan` / `update_item` / `add_items` 都在返回值中附带完整格式化 plan 文本（~200 token/次），随着对话轮次增加不断堆积，context 越来越长，推理越来越慢

---

## 核心设计

**Plan 状态作为动态注入的固定内容，工具调用只返回简短确认。**

- Plan 的源数据始终存储在 `plan.json` 文件（已有机制，不变）
- 每次 LLM 调用前，agent runner 从文件读取最新 plan 状态，追加到 system_prompt 末尾作为 `## Current Research Plan` 区块
- 所有 plan 工具调用返回极简确认（`"Plan updated."` 等），不再在 message_history 中堆积完整 plan 文本
- 新增 `edit_plan` 批量工具，一次调用可完成多项 init / add / update / delete 操作

---

## 1. Agent runner 动态注入

### 改动：`miroflow/agents/iterative_agent_with_rollback.py`

新增模块级辅助函数 `_read_plan_snapshot(plan_file)`：

- 读取 `plan.json`，以与 MCP server 相同的格式渲染层级 plan 文本
- 文件不存在、plan 为空、读取异常时均返回空字符串（静默降级）

在主循环内、每次 `llm_client.create_message` 之前注入：

```python
effective_system_prompt = system_prompt
if plan_file:
    plan_snapshot = _read_plan_snapshot(plan_file)
    if plan_snapshot:
        effective_system_prompt = (
            system_prompt + f"\n\n## Current Research Plan\n{plan_snapshot}"
        )
llm_output = await self.llm_client.create_message(
    system_prompt=effective_system_prompt, ...
)
```

**设计要点：**
- `system_prompt` 变量本身不被修改，每轮独立构造 `effective_system_prompt`
- `_summary_prompt_for_context_check` 的 token 估算逻辑不受影响
- `plan_file` 为空字符串时完全跳过，对其他 agent 零侵入

> **当前实现注**：此直接注入方式已重构为 `PlanContextMiddleware`（`miroflow/middleware/plan_context.py`），通过 `before_llm_call` 钩子调用 `miroflow/plan/schema.read_plan_snapshot`。`iterative_agent_with_rollback.py` 中不再有 `_read_plan_snapshot` 函数；agent 层 `plan_file` 字段现仅供 `WorkerLastMessageExtractor` 使用。

---

## 2. Plan file 配置字段（opt-in）

### 改动：`config/agent_multi_deep_research.yaml`

在 `main_agent` 和 `agent-worker` 下各新增一行：

```yaml
plan_file: "${oc.env:PLAN_FILE_PATH,./plan.json}"
```

- Hydra 在加载时解析 env var 插值，runner 拿到的是实际路径字符串
- 未配置此字段的 agent（如 quickstart 等）完全不受影响
- 两个 agent 共享同一个 `plan.json`，注入内容一致

> **当前实现注**：plan 注入由 `middleware: PlanContextMiddleware`（yaml 中 `main_agent.middleware` / `agent-worker.middleware`）完成，而非 agent loop 直接读取 `plan_file`。agent 层的 `plan_file` 字段现仅供 `WorkerLastMessageExtractor` 使用（截断时生成结构化报告前的 plan 清理）。

---

## 3. `edit_plan` 批量工具

### 改动：`miroflow/tool/mcp_servers/plan_manager_mcp_server.py`

新增 `edit_plan(operations: list[dict])` 工具，支持在单次调用中混合执行：

| op | 参数 | 效果 |
|----|------|------|
| `init` | `items: list[str]` | 重置 plan，创建新顶层条目 |
| `add` | `descriptions`, `parent_id`, `reason` | 添加条目（无 parent_id = 顶层，有 = 子条目） |
| `update` | `id`, `status`, `notes` | 更新条目状态 |
| `delete` | `id` | 删除条目 |

返回值示例：`"Plan updated: init(2), update(0→in_progress)."`

**同步将现有工具返回值改为简短确认：**

| 工具 | 旧返回值 | 新返回值 |
|------|----------|----------|
| `init_plan` | `"Plan initialized with N item(s):\n{完整 plan}"` | `"Plan initialized (N items)."` |
| `update_item` | `"Updated item X → status\n{完整 plan}"` | `"Plan updated."` |
| `add_items` | `"Added N item(s)...\n{完整 plan}"` | `"Plan updated."` |
| `get_plan` | 完整 plan（不变） | 完整 plan（不变，供显式查询） |

---

## 4. Prompt 更新

### 改动：`config/prompts/prompt_outer_deep_research.yaml`

`plan_guidance` 重写：

- 移除 `get_plan` 调用步骤（plan 始终可见于 `[Current Research Plan]` 区块）
- 将原来的 5 步流程精简为 4 步，并改为使用 `edit_plan`
- 每轮 worker call 的 plan 操作从 3-5 次工具调用降至 1-2 次

### 改动：`config/prompts/prompt_worker_deep_research.yaml`

`plan_guidance` 重写 + `Task Strategy` 步骤 2-3 更新：

- 步骤 2：`add_items(parent_id=...)` → `edit_plan` with `add` op
- 步骤 3：`get_plan` + N 次串行 `update_item` → 单次 `edit_plan` 批量更新
- 移除"multi-turn review"模式（原本每轮只能一个工具调用，需多轮才能更新多个条目）

---

## 5. 效果对比

| 指标 | v2 | v3 |
|------|----|----|
| 每轮 worker call 的主 agent plan 操作次数 | 3–5 次 | 1–2 次 |
| 每次搜索后 worker 的 plan 操作次数 | 2–4 次（含 get_plan） | 1 次（edit_plan 批量） |
| plan 工具返回内容大小 | ~200 token/次（完整文本） | ~5 token/次（简短确认） |
| LLM 获取当前 plan 的方式 | 调用 `get_plan` 工具（占一轮） | system_prompt 自动注入（零轮次） |

---

## 6. 改动文件汇总

| 文件 | 改动类型 |
|------|----------|
| `miroflow/agents/iterative_agent_with_rollback.py` | 新增 `_read_plan_snapshot`，loop 内动态注入 plan |
| `miroflow/tool/mcp_servers/plan_manager_mcp_server.py` | 新增 `edit_plan`，现有工具返回值简化 |
| `config/prompts/prompt_outer_deep_research.yaml` | `plan_guidance` 更新，改用 `edit_plan` |
| `config/prompts/prompt_worker_deep_research.yaml` | `plan_guidance` + Task Strategy 步骤 2-3 更新 |
| `config/agent_multi_deep_research.yaml` | 两个 agent 各新增 `plan_file` 字段 |
