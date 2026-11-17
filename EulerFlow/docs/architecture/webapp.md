# Webapp / 前端架构：消费事件流的 Trajectory 视图

> 本文档描述 EulerFlow web app（FastAPI 后端 + React 前端）**当前**的权威架构。它是 [trace_format.md](trace_format.md)（事件溯源 trace 格式）的消费端：把 append-only 事件流渲染成研究轨迹、面板与导出。
> 历史变更见 [../changes/webapp.md](../changes/webapp.md)。

---

## 1. 核心思想：一棵树，一个源

旧实现把多 agent 的对话压扁成一条 `messages` 流，前端再用 `seq+path` 把 `agent_states`/`step_logs` 两仓拼回时间线，并叠四路 fallback + content-hash 去重。代价是 4 类 UI bug：刷新轨迹消失、Debug 时间线空、worker 多次/并行调用丢失、导出与网页不一致。

现架构：

> **服务端从 `events` 构建一棵权威 `Trajectory` 树（唯一 builder），live（SSE）与持久化（刷新/导出）走同一 builder；前端单一数据源 hook + 纯渲染组件。**

```
events (append-only, 见 trace_format.md)
        │  build_trajectory(events)  ← 唯一纯函数 builder
        ▼
   Trajectory 树  ──HTTP──▶  GET /trajectory   ──▶ useTrajectory ─┐
        │                    GET /events (SSE)  ──▶ useEventStream ┘→ 单一数据源
        │                                                          │
        └────────────── 同一棵树 ────────────────────────────────┘
                                                ▼
                          TrajectoryView / 面板 / shareExport（同源渲染）
```

**核心不变量——历史 ≡ 实时**：running 读内存 events、completed/刷新读磁盘 events（`events` 始终写盘），过同一个 `build_trajectory` → `turns/worker_runs/contexts` 逐字节同构；前端 completed 与 live 复用同一 `TrajectoryView`/`ContextPanel`，区别仅 live 多 SSE 增量。这是 4 条 bug 的根治点。

---

## 2. 后端

### 2.1 模型 `web_app/models/trajectory.py`

判别式 Block 联合 + 树节点（Pydantic）：

| 类型 | 字段 |
|------|------|
| `TextBlock` | `{type:"text", text}` |
| `ThinkingBlock` | `{type:"thinking", thinking}` |
| `ToolUseBlock` | `{type:"tool_use", id?, name, input}` |
| `ToolResultBlock` | `{type:"tool_result", tool_use_id?, content, is_error}` |
| `Block` | `Annotated[Union[...], discriminator="type"]`（未知类型降级为 text，不丢信息）|
| `WorkerRun` | `{worker_name, run_index, status:done\|truncated\|running, started_at, completed_at, subtask, blocks[], sub_plan_ids[]}` |
| `TurnNode` | `{index, agent:"main_agent", blocks[], worker_runs[]}`（同轮并行 worker = 兄弟）|
| `ContextMessage` / `LiveContext` | 上下文窗口：`{agent, run_index, status, messages[], char_count, token_estimate, is_active}` |
| `Trajectory` | `{task_id, status, current_turn, step_count, final_answer?, summary?, error?, turns[], plan[], contexts[], context_tokens, truncated, last_seq}` |

### 2.2 唯一 builder `web_app/core/trajectory.py::build_trajectory(events, plan_items=None, *, task_id, status, final_answer, summary, error, step_count)`

1. 按 `(agent, run_index)` 分组、`seq` 全局定序回放 `message.append`/`pop`（pop 弹出末条，忠实 rollback）。
2. **main_agent → turns**：一次 assistant 响应 + 随后 tool_result 归一轮；过滤 system / 首条 user（任务 prompt）/ 框架内部 prompt（`EXECUTION MODEL` 等）——这些只进 Context 面板，不进叙事。
3. **worker 归轮**：worker run 的起始 `seq` 落在哪个 main turn 的 assistant 之后，就挂到那个 turn 的 `worker_runs`（`parent_span_id` 仅作校验，真实跑才有；**seq 是主信号**）。同轮多 run = 并行兄弟。
4. **truncated 判定**：emit 端 `agent_run` end 恒为 `status=done`，故启发式：非 main run 有消息但无 end 且任务终态 → `truncated`；无 end 且 running → `running`；有 end → `done`。
5. **contexts**：每个 run 产出一个 `LiveContext`（post-rollback message_history、`token_estimate=ceil(char/4)` 启发式）。`is_active` = running 且有 start 无 end（**可多个**：主 agent 委派期 + 在跑 worker 同时活跃）。`context_tokens` = 活跃 context 的 token 之和（无活跃则回落 main 末轮）。
6. **legacy 降级**：旧日志（无 events）经 `synthesize_events_from_legacy(agent_states)` 合成事件后走同一 builder，历史任务不炸。
7. **文本协议归一化**：OpenAI 兼容客户端（OpenRouter/GPT5/MiroThinker）不发原生块——工具调用是 assistant 字符串里的 `<use_mcp_tool>` XML、结果被压扁成一条 user 文本（`Valid tool call N result:…`）。`_normalize_text_protocol_messages` 把这种「assistant+紧邻结果」对投影回结构化 `tool_use`/`tool_result`（**复用 harness 解析器** `parse_llm_response_for_tool_calls` 使块数 ≡ 结果段数 ≡ 实际执行数，支持一次多工具），原生块/纯文本终答/框架注入原样透传。**仅作用于叙事 turns + worker；Context 面板保持裸文本**（＝真实 LLM 窗口，token 估算更准）。

### 2.3 路由 `web_app/api/routes/tasks.py`

| 端点 | 作用 |
|------|------|
| `GET /{id}/trajectory` | 权威树。running 读内存 events（`task_executor.get_task_events`），否则磁盘（`_load_disk_events`，选有内容的文件 + legacy 合成）；都过同一 builder。|
| `GET /{id}/events?since=<seq>` | **SSE 真增量**：`StreamingResponse(text/event-stream)`，循环推 `seq>since` 的新事件 + `status` 变更，终态发 `done` 关闭；终态任务直接回放磁盘剩余事件 + done（断线重连补齐）。|
| `GET /{id}/billing` | 读已存 `billing_{id}.txt`（MetricsPanel 用）。|
| `GET /{id}/status` | **slim**：只回 counters/final/summary/error，不再写/回扁平 messages（SSE 兜底）。|
| `GET /{id}/plan` `/logs` | 保留（plan.json；DebugPanel 原始 step_logs 视图）。|

`task_executor`：`get_task_events(task_id, since)` 从内存 tracer 取事件；完成/暂停不再向 session 写扁平 messages（trajectory 永从 events 派生）。

---

## 3. 前端目录

```
src/
  types/trajectory.ts          镜像后端 Block/WorkerRun/TurnNode/LiveContext/Trajectory + TraceEvent
  api/
    trajectory.ts              getTrajectory() / openEventStream()(EventSource) / getTaskBilling()
  hooks/
    useEventStream.ts          EventSource 生命周期：重连、终态关闭、错误降级轮询
    useTrajectory.ts           单一数据源：getTrajectory + SSE 触发节流 refetch；completed staleTime∞
    usePanelLayout.ts          openPanels Set + localStorage 持久化
    useMediaQuery.ts           窄屏判定
  components/
    layout/  AppShell(react-resizable-panels dock) · Sidebar · Header · DockResizeHandle · Wordmark
    trajectory/  TrajectoryView · TurnBlock · WorkerRunCard · BlockRenderer · ToolCallBlock
                 SearchResults(Serper 富结果) · ReadResultCard(Jina 阅读卡)
    task/  TaskComposer(输入+上传) · CompletedView(复用同一 TrajectoryView)
    common/  MarkdownRenderer · FileUpload · LoadingSpinner
  panels/
    types.ts                   PanelDef / PanelContext / Dock
    registry.tsx               PANELS 注册表（唯一扩展点）
    ContextPanel · MetricsPanel · WorkerDetailPanel · SandboxPanel(reserved)
    （Plan/Debug 复用 components/task/PlanPanel · DebugPanel(inline 形态)）
  utils/
    blocks.ts                  Block→文本、Serper/Jina 解析、token 标签等共享 helper
    markdown.ts                prepareReportMarkdown：KaTeX 公式 + [[n]] 引用预处理（网页/导出同源）
    shareExport.ts             导出 HTML（消费 Trajectory + blocks.ts，与网页同源）
  App.tsx                      ~310 行 wiring：useTrajectory + usePanelLayout + AppShell
```

### 3.1 单一数据源

`useTrajectory(taskId, status)`：
- 用 React Query 拉 `/trajectory`。
- 任务 active 时打开 SSE（`useEventStream`），每个新事件/状态触发**节流（250ms）refetch**（idempotent，重放无害），`done` 时最后 refetch 一次。
- 终态 `staleTime: Infinity` → 刷新只取一次、内容不变。
- **已删除**：`accumulatedMessages` / `messagesCacheRef` / `completedTaskStatus.messages` / `logData` 四路 fallback、content-hash 去重、`buildChronologicalMessages`。

### 3.2 渲染：BlockRenderer 配对

`BlockList` 顺序遍历 blocks，把 `tool_use` 与其 `tool_result`（按 `tool_use_id`，否则下一个）配对成一个 `ToolCallBlock`。**统一形态：动作行常显一行摘要（图标 + 动作 + query/url/cmd），所有详情默认折叠**，点「查看详情」才展开——搜索/阅读/其它工具行为一致，长轨迹下叙事清爽：

- **搜索（Serper）** → 折叠内 `SearchResults`：`answerBox`（直接答案，Markdown）+ `knowledgeGraph`（标题/类型/描述/属性）+ 结果行（favicon·域名·日期 / 标题链接 / 两行摘要）。
- **网页阅读（Jina `scrape_and_extract_info`）** → 折叠内 `ReadResultCard`：卡头域名+原链接、「提取：<问题>」、`extracted_info` 渲染为 Markdown、失败红框、字数·tokens 脚注。
- 其它工具 → 折叠内参数/结果 `<pre>`。
- `thinking` → 折叠「推理」；`text` → Markdown。

> 导出 `shareExport` 同源：搜索/阅读/其它一律包进 `<details>` 折叠，与网页一致。

`utils/blocks.ts` 的 `parseSearch`/`parseScrape`/`unwrapContent` 兼容 tool_result 三种形态：字符串、原始对象、`[{type:'text',text}]` 块数组。

`utils/markdown.ts::prepareReportMarkdown` 是 `MarkdownRenderer`（唯一共享渲染组件）与 `shareExport` 共用的预处理层：KaTeX 把 `\(\)`/`\[\]`/`$$` 公式预渲染成静态 HTML（一次渲染、两端复用＝像素级一致），`[[n]]` 引用改写为可点上标 + 文末锚点，代码块内语法不动。故终答/摘要/检索答案/抓取正文公式与引用渲染全部同源；react-markdown 因此挂 `remark-gfm`+`rehype-raw`。

---

## 4. 面板系统（注册表 + resizable docks）

### 4.1 注册表 `panels/registry.tsx`（唯一扩展点）

```ts
interface PanelDef {
  id; title; icon; dock: 'left'|'right'|'bottom';
  defaultOpen?; order?; status?: 'ready'|'reserved';
  badge?(ctx): string|number|null;     // Header 开关在面板关闭时也常显此实时值
  render(ctx: PanelContext): ReactNode; // 面板只渲染 body，chrome 由 PanelHost 提供
}
interface PanelContext { taskId, trajectory, status, isRunning, selection, setSelection, openPanel }
```

首批面板：

| id | dock | 说明 |
|----|------|------|
| `plan` | right | 研究计划（层级缩进，复用 PlanPanel）|
| `metrics` | right | 轮次/步数/上下文 token/worker 数 + billing |
| `worker` | right | 点 WorkerRunCard 打开，渲染该 run 完整 blocks |
| `context` | bottom | **上下文窗口**，见 4.3，`badge` = `context_tokens` |
| `debug` | bottom | 原始 step_logs 时间线（DebugPanel inline 形态）|
| `sandbox` | bottom | reserved 占位，数据契约：沙箱产物 |

**加一个面板 = 注册表加一条 + 一个组件**，Header 自动多一个开关、dock 自动归位，零骨架改动。

### 4.2 布局 `AppShell`（react-resizable-panels **^2.1.7**）

root 横向 `PanelGroup(autoSaveId)` = center（永不关，内含纵向 center-content + bottom dock）| right dock。某 dock open 数为 0 → 不渲染（center 自动 flex 补位）。尺寸经 `autoSaveId` 持久化。窄屏（`max-width:1100px`）右/底 dock 转单浮层 drawer。

> ⚠️ **依赖坑**：`react-resizable-panels` 直接 `npm install` 会装到 4.x（`Group/Separator` 新 API，不兼容）。必须钉 `^2.1.7`（`PanelGroup/Panel/PanelResizeHandle`）。

### 4.3 Context 面板（上下文实时显示）

展示**所有有内容的 run** 的真实 LLM 上下文窗口（post-rollback 当前 message_history，含 system）：主 agent 与各 worker（含**已结束**的，带各自 token + 状态图标）；活跃的高亮（转圈）并默认展开、main 默认展开。顶部大字显 `context_tokens` 总数（= 当前活跃 LLM 占用），Header 开关在面板关闭时也常显该 token 徽章。

---

## 5. 导出同源

`utils/shareExport.ts` 消费 `Trajectory` + 共享 `utils/blocks.ts`，生成自包含 HTML：可滚动布局、`<details>` 折叠 Plan/Context、搜索富行 + answerBox/KG、Jina 阅读卡（Markdown）。因与网页同源同 builder → 导出与网页一致。

---

## 6. 运行与验证

```powershell
# 后端（前端已打进 web_app/static，可直接开 :8000）。后端依赖用 uv。
uv run python -m web_app.main          # http://localhost:8000

# 前端热更（SSE 走 vite 代理，已配 text/event-stream 不缓冲）
cd web_app\frontend; npm run dev        # http://localhost:5173
npm run build                           # tsc && vite build → 产物进 web_app/static
```

测试：`python -m pytest web_app/tests/test_trajectory.py`（builder + 路由磁盘路径「历史≡实时」round-trip）。

验收要点：运行中 SSE 实时不断、Context 主+worker 窗口与 token 实时跳动、worker 卡片可钻入、**刷新/重开历史任务内容逐项一致**、导出与网页一致、空 dock 塌缩 + 尺寸持久化 + 窄屏浮层。

---

## 7. 关键文件

| 文件 | 作用 |
|------|------|
| `web_app/models/trajectory.py` | Trajectory 树模型 |
| `web_app/core/trajectory.py` | `build_trajectory`（唯一 builder）+ legacy 合成 |
| `web_app/api/routes/tasks.py` | `/trajectory` `/events`(SSE) `/billing`，slim `/status` |
| `web_app/core/task_executor.py` | `get_task_events`；不再写扁平 messages |
| `web_app/tests/test_trajectory.py` | builder + 路由磁盘路径 + contexts + round-trip 单测 |
| `src/hooks/useTrajectory.ts` `useEventStream.ts` | 前端单一数据源 |
| `src/panels/registry.tsx` | 面板注册表（加面板的唯一入口）|
| `src/components/trajectory/` | 轨迹与工具结果渲染（含 Serper/Jina 富展示）|
| `src/utils/blocks.ts` `shareExport.ts` | 共享渲染 helper + 同源导出 |

## 8. 延伸
- 事件流格式（本架构的前置依赖）：[trace_format.md](trace_format.md)
- Harness 架构：[harness.md](harness.md)
- 历史变更日志：[../changes/webapp.md](../changes/webapp.md)
- 接手本板块的开箱背景包（onboarding）：[../agent_briefings.md](../agent_briefings.md)
