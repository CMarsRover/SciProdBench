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

---

## 2026-06-04（前端全量重构：消费事件流的 Trajectory 视图）

消费 [trace_format.md](../architecture/trace_format.md) 的 append-only 事件流，把整套前端从「扁平 messages + 四路 fallback」重构为「唯一 Trajectory 树 + 单一数据源 + 注册表面板系统」。**权威架构文档见 [../architecture/webapp.md](../architecture/webapp.md)。**

要点（详见架构文档）：
- **后端**：新增 `web_app/models/trajectory.py`（Block 联合/WorkerRun/TurnNode/LiveContext/Trajectory）+ `web_app/core/trajectory.py::build_trajectory`（唯一纯函数 builder）；路由加 `GET /trajectory`、`GET /events`(SSE 真增量)、`GET /billing`，`/status` 瘦身、不再向 session 写扁平 messages；`task_executor.get_task_events`。
- **前端**：App.tsx 1732→~310 行 wiring；`useTrajectory`+`useEventStream` 单一数据源，**删** `accumulatedMessages`/`messagesCacheRef`/`completedTaskStatus.messages`/`logData` 四路 fallback + content-hash 去重 + `buildChronologicalMessages`；组件拆 `layout/`·`trajectory/`·`task/`·`panels/`。
- **面板系统**：`panels/registry.tsx` 注册表（加面板=加一条）+ react-resizable-panels（**钉 ^2.1.7**）dock；首批 Plan/Metrics/Worker/Context/Debug/Sandbox(reserved)。**Context 面板**实时显示主+各 worker（含已结束）上下文窗口与 token，Header 开关常显总 token 徽章。
- **Serper/Jina 富展示**：搜索结果（answerBox/知识图谱/带摘要结果行）、Jina 阅读卡（extracted_info 渲染 Markdown + 字数/tokens）。
- **导出同源**：`shareExport.ts` 改消费 Trajectory + 共享 `utils/blocks.ts`，与网页一致。
- **历史 ≡ 实时**：running/completed 共用同一 builder，根治旧 4 类 bug（刷新轨迹消失/Debug 空/worker 细节丢/导出不一致）。

**新增文件**：`web_app/models/trajectory.py`、`web_app/core/trajectory.py`、`web_app/tests/test_trajectory.py`、`src/types/trajectory.ts`、`src/api/trajectory.ts`、`src/hooks/{useTrajectory,useEventStream,usePanelLayout,useMediaQuery}.ts`、`src/components/{layout,trajectory}/*`、`src/components/task/{TaskComposer,CompletedView}.tsx`、`src/panels/*`、`src/utils/blocks.ts`。

---

## 2026-06-05（修复：文本协议工具调用裸文本展示）

**问题**：worker（及 main）的工具调用在前端仍是裸文本，如 `Valid tool call 2 result: {"organic":[...]}`，富展示（SearchResults/ReadResultCard）从不触发。

**根本原因**：架构假设消息是 Anthropic 原生结构化块（assistant 含 `tool_use`、user 含 `tool_result`），但本 harness 跑的是 OpenRouter/GPT5/MiroThinker 这类 **OpenAI 兼容「文本协议」客户端**——工具调用是 assistant 字符串里的 `<use_mcp_tool>` XML，工具结果被压扁成一条 user 文本消息（多工具：`I have processed N…\nValid tool call i result:\n{…}`；单工具：裸结果）。于是 `build_trajectory` 只产 `TextBlock`，配对渲染无对可配。

**修复**：在 `web_app/core/trajectory.py` 加「文本协议 → 结构化块」归一化投影（仅作用于叙事 turns + worker，**Context 面板保持裸文本**＝真实 LLM 窗口且 token 估算更准）：
- `_parse_assistant_tool_calls` **复用 harness 原解析器** `miroflow.utils.parsing_utils.parse_llm_response_for_tool_calls`，使「tool_use 块数 ≡ 结果段数 ≡ 实际执行数」按构造对齐（实测某 turn 3 个开标签但只 2 个完整块，结果也恰好 2 段——双方同规则丢弃 malformed）。
- `_split_tool_results` 按 `Valid/Failed tool call N result:` 标记切段、顺序配对（失败项作独立错误卡）；单工具走无标记裸文本分支。
- `_normalize_text_protocol_messages` 改写 assistant+紧邻结果对，原生块/纯文本终答/框架注入全部原样透传（零回归）。**支持一次多工具**（单 turn 混合 `edit_plan`+`google_search`、最多 4× `scrape` 并行）。

**前端**：`utils/blocks.ts::toolDisplay` 扩 `run_command`/`command`/`bash`/`shell`/`sandbox`→code、`jina`/`webpage`→read，提升「兼容所有工具」覆盖。

**验证**：`test_trajectory.py` 加 6 项文本协议单测（单/多工具配对、失败错误、纯文本不动、Context 保持裸文本、**真实 4.2MB 日志集成 smoke**），全绿；`tests/logging` 7 项无回归；前端构建通过。

**修改文件**：`web_app/core/trajectory.py`、`web_app/frontend/src/utils/blocks.ts`、`web_app/tests/test_trajectory.py`。

### 工具结果统一折叠

**问题**：搜索（SearchResults）与阅读（ReadResultCard）富结果是直接展开渲染，其它工具才折叠；长轨迹下叙事被大块搜索结果撑得很长。

**修改**：`ToolCallBlock` 改为统一形态——**动作行常显一行摘要**（图标 + 动作 + query/url/cmd），**所有详情默认折叠**（含搜索富结果、阅读卡、参数/结果 `<pre>`），点「查看详情」展开。`showDetail` 放宽为 `!!d.detail`，使折叠态下动作行仍带 query/url，行可辨识。导出 `shareExport.ts::renderToolCall` 同步：搜索/阅读/其它一律包进 `<details>`，维持「导出同源」。

**修改文件**：`web_app/frontend/src/components/trajectory/ToolCallBlock.tsx`、`web_app/frontend/src/utils/shareExport.ts`。

---

## 2026-06-05（修复：最终报告 LaTeX 公式 + `[[n]]` 引用不渲染）

**问题**：最终报告里的数学公式（LaTeX 原生分隔符 `\( \)` 行内、`\[ \]` / `$$` 块级）与引用标记（行内 `[[1]][[2]]`、文末 `[[1]] Title … url` 文献列表）在网页和导出 HTML 中都原样显示为纯文本，不渲染。GFM 表格在网页端也不渲染。

**根本原因**：Web 端 `MarkdownRenderer` 用裸 `<ReactMarkdown>`（无 `remark-gfm`/数学插件）、导出 `shareExport.ts` 用裸 `marked`，两者都不认这三类语法：
- 公式用 LaTeX 原生分隔符 `\(\)\[\]`，而非 `remark-math` 默认的 `$`，**必须先归一化分隔符**；
- `[[n]]` 是非标准双括号，CommonMark 当字面量；
- Web 端未装 `remark-gfm`，表格/自动链接不渲染（导出端 marked 已开 gfm，是「导出与网页不一致」的一个面）。

**修复**：抽共享纯函数 `utils/markdown.ts::prepareReportMarkdown`，**Web 端与导出共用同一份预处理**，从根上消除渲染漂移：
- **公式**：用 KaTeX `renderToString` 把 `\[…\]`/`$$…$$`→块级、`\(…\)`→行内**预渲染成静态 HTML**（一次渲染、两端复用＝像素级一致；`throwOnError:false` 失败回退原文）。单个 `$…$` **不**当公式，避免误伤 `$5`/`$x`。
- **引用**：行首 `[[n]] … url`→`<a id="ref-n">` 锚点 + `**[n]**` + url 链接化；行内 `[[n]]`→可点上标 `<sup class="cite"><a href="#ref-n">`。
- **代码保护**：先按围栏 ```` ``` ````/行内 `` ` `` 切段，代码段内的公式/引用语法一律不动。
- 公式预渲染为 HTML，故两端渲染器都需放行 raw HTML（react-markdown 挂 `rehype-raw`；marked 默认透传）。

**Web 端**：`MarkdownRenderer` 内容先过 `prepareReportMarkdown`（`useMemo`），`ReactMarkdown` 挂 `remarkPlugins={[remarkGfm]}`+`rehypePlugins={[rehypeRaw]}`；`main.tsx` 引入 `katex/dist/katex.min.css`。因 `MarkdownRenderer` 是唯一共享渲染组件，终答/摘要/检索答案/抓取正文全部一并生效，`remark-gfm` 顺带补齐 Web 端缺失的表格/自动链接。

**导出端**：`shareExport.ts::md()` 复用 `prepareReportMarkdown`；用 Vite `?inline` 把 KaTeX CSS 内联进导出 HTML（离线自包含）+ 上标引用/锚点样式。

**验证**：单元级验证 `prepareReportMarkdown` 对真实报告片段——块级/行内公式产 `katex`、`[[1]][[2]]`→可点上标、文献行→锚点+链接、`$5` 与代码内 `` `[[1]]` `` 不被误伤；`npm run build`（tsc+vite）全绿，KaTeX 字体打进 `static`。

**修改文件**：`web_app/frontend/src/utils/markdown.ts`（新）、`web_app/frontend/src/components/common/MarkdownRenderer.tsx`、`web_app/frontend/src/main.tsx`、`web_app/frontend/src/utils/shareExport.ts`、`web_app/frontend/src/index.css`、`web_app/frontend/package.json`（新增 `katex`/`remark-gfm`/`rehype-raw`/`@types/katex`）。
