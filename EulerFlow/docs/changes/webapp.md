# Webapp 变更记录

## 2026-04-23

### 1. Plan 右边栏始终保留（修复布局跳动）

**问题**：plan 右边栏在 `planItems.length === 0` 时不渲染，任务刚开始时面板不存在，有数据后突然出现造成布局跳动 bug。

**修改文件**：
- `web_app/frontend/src/App.tsx`
  - 顶部切换按钮条件从 `planItems.length > 0` 改为 `selectedTaskId`
  - 右侧面板渲染条件从 `planItems.length > 0 && planPanelOpen` 改为 `selectedTaskId && planPanelOpen`
- `web_app/frontend/src/components/task/PlanPanel.tsx`
  - 删除 `if (items.length === 0) return null`，改为空状态显示 "Waiting for plan..." loading 占位
  - 进度计数栏只在 `items.length > 0` 时渲染，避免空 div

---

### 2. 修复 usePolling 多链并行导致的请求刷屏

**问题**：服务器日志中 `/api/tasks/.../plan` 每秒被请求数次，远超设定的 2s interval。

**根本原因**：
- `usePolling` 的 `poll` 函数通过 `useCallback` 创建，依赖数组包含 `fetcher`
- App.tsx 中 `fetcher` 是每次 render 都新建的箭头函数（如 `() => getTaskPlan(selectedTaskId!)`），引用每次都变
- 导致 `poll` 每次 render 重新创建 → `useEffect([enabled, poll])` 每次 render 重新执行 → 每次都立即发起新 poll 链
- 多条 poll 链叠加并行运行，请求频率 = render 次数 × 链数

**修改文件**：
- `web_app/frontend/src/hooks/usePolling.ts`
  - 将 `fetcher` / `shouldStop` / `onUpdate` / `interval` 全部存入 `useRef`，每次 render 同步更新 ref 值
  - `poll` 改为 `useCallback([], [])` 零依赖，整个生命周期只创建一次（stable reference）
  - `poll` 函数内部通过 ref 读取最新的回调和配置，避免 stale closure
  - `useEffect([enabled, poll])` 中启动新链前先 `clearTimeout` 防止新旧链叠加
  - mount/unmount 管理拆分为独立 effect

---

## 2026-04-23（第二批）

### 3. 修复 Web 端主 agent 自导自演（不真正调用 worker）

**问题**：通过 Web 端运行 `agent_multi_deep_research` 时，主 agent 在一条消息里把"规划 + 执行 + worker 结果 + 标记 done"全部自导自演，从不发出真实的 `execute_subtask` 工具调用。通过脚本 `run_single_task.py` 运行则正常。

**根本原因**：
- 脚本始终通过 `run_single_task()` 运行，该函数负责完整的多 agent 编排（注册 sub-agent、绑定 plan 文件、初始化 InputMessageGenerator / PromptManager）
- 原 `task_executor.py` 直接调用 `agent.run(ctx)`，跳过了上述编排层，主 agent 没有真实的 worker 调度通道，模型只能在文本中模拟整个流程

**修改文件**：
- `web_app/core/task_executor.py`
  - `_run_task` 内将 `agent.run(ctx)` 替换为 `run_single_task(cfg, agent, task_obj, ...)`，与脚本执行路径完全对齐
  - 自动从 `cfg.benchmark.execution` 读取 `max_retry` / `exceed_max_turn_summary`，无该字段时使用默认值
  - 正确处理 `is_final_retry`、`TaskContextVar`、tracer 生命周期

---

### 4. 修复 Web 端主界面只显示 thinking、消息不更新

**问题**：换用 `run_single_task` 后，主界面在 running 期间只能看到 thinking 状态，对话上下文、MCP 工具调用、搜索结果均不显示。

**根本原因**：
- `run_single_task` 内部调用 `run_single_retry`，后者在 agent 运行前调用 `set_current_task_context_var(task_context_var)`，将 tracer 的写入 key 切换为 `{task_id}_1_0`
- 原 `task_executor._run_task` 在没有设置 task context var 的情况下调用 `agent.run`，消息写入 `root_0_0`；修复后消息写入 `{task_id}_1_0`
- `get_task_progress` 和 `_get_all_messages_from_tracer` 对 `_active_tasks` 取第一个 entry 就直接 return，`root_0_0`（空壳）先于 `{task_id}_1_0` 插入，导致永远读到空消息

**修改文件**：
- `web_app/core/task_executor.py`
  - `_get_all_messages_from_tracer`：加 `if not agent_states: continue`，跳过空壳 entry
  - `get_task_progress`：加 `if not agent_states and not step_logs: continue`，跳过空壳 entry，找到有实际数据的 `{task_id}_1_0` 再返回

---

### 5. 修复 plan 文件有内容但界面不显示

**问题**：plan.json 文件已被 plan manager MCP server 正确写入，但 Web 界面的 plan 右边栏始终不显示任何内容。

**根本原因**：
- `selectedTask`（来自 React Query `useQuery`）只在任务进入终态（completed/failed/cancelled）时才被 refetch
- 任务从 `pending` 变为 `running` 时，`selectedTask.status` 仍为 `'pending'`
- plan polling 的 `enabled` 条件为 `selectedTask?.status !== 'pending'`，因此整个 running 期间 plan 从未被轮询
- 任务完成 → `refetchSelectedTask()` 被调用 → `selectedTask.status` 直接跳到 `'completed'` → `shouldStop` 立刻返回 true → plan polling 刚启动就停止
- 结果：plan 文件写入正确，但前端从未读取

**修改文件**：
- `web_app/frontend/src/App.tsx`
  - 新增 `effectivePlanStatus = statusUpdate?.status ?? selectedTask?.status`
  - plan polling 的 `enabled` 改为 `!!selectedTaskId && !!effectivePlanStatus && effectivePlanStatus !== 'pending'`
  - 使用实时 `statusUpdate` 的状态而非 stale 的 `selectedTask.status`，任务一进入 running 状态 plan polling 即启动
