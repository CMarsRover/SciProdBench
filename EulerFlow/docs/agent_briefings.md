# 模型交接背景材料（Agent Briefings）

> 给**接手某个工作板块的 AI 模型**的「开箱」背景包：先读什么、架构一句话、怎么跑、有哪些坑。
> 与 [docs/architecture/*](architecture/)（系统**怎么设计**）和 [docs/changes/*](changes/)（**改了什么**）互补——本文件回答的是「如何在 5 分钟内进入工作状态」。
>
> 用法：把某一节直接贴给新会话的模型，作为该板块的 onboarding prompt。每节自包含。

## 索引

| 板块 | 分支 | 状态 | 一句话 |
|------|------|------|--------|
| [Web 端（webapp）](#web-端eulerflow-webapp) | `optimize/harness-v5` | ✅ 在用 | FastAPI + React，消费事件流渲染研究轨迹/面板/导出 |
| [Harness（agent loop）](#harnessagent-loop待补) | `optimize/harness-v5` | 🚧 待补 | Middleware 层 / Plan Schema / 路由集合化（见 architecture/harness.md） |
| [Trace / 日志](#trace--日志) | `optimize/harness-v5` | ✅ 在用 | append-only 事件溯源 + 路 B 三文件落盘 + RunLayout（见 architecture/trace_format.md、design/run_output_layout.md） |
| [Compute Sandbox](#compute-sandbox待补) | — | 🚧 待补 | 双 worker（search+compute），main 独占 create_sandbox |

---

## Web 端（EulerFlow webapp）

**工作目录**：`d:\science\github\Deep-Research-Analysis-Agent\EulerFlow`（分支 `optimize/harness-v5`）
**任务范围**：解决 web app（FastAPI 后端 + React 前端）问题。

### 先读（权威参考，按顺序）

1. [docs/architecture/webapp.md](architecture/webapp.md) —— 前端当前架构（权威，最新）。
2. [docs/architecture/trace_format.md](architecture/trace_format.md) —— 后端事件流 trace 格式（前端的数据源）。
3. [docs/changes/webapp.md](changes/webapp.md) —— 变更日志（最新条目即最近一次重构/修复）。

### 架构一句话

tracer 产 append-only `events` → `web_app/core/trajectory.py::build_trajectory`（**唯一纯函数 builder**，live/磁盘共用）→ `GET /trajectory` + `GET /events`(SSE 真增量) → 前端 `hooks/useTrajectory`（**单一数据源**，已删旧四路 fallback）→ `components/trajectory/*` 渲染 + `panels/registry.tsx` **注册表面板系统**。

**核心不变量——历史 ≡ 实时**：running 读内存 events、completed/刷新读磁盘 events，过同一个 `build_trajectory`，前端 completed 与 live 复用同一 `TrajectoryView`/`ContextPanel`，区别仅 live 多 SSE 增量。

> ⚠️ 数据源现实：harness 实际跑 OpenAI 兼容「文本协议」客户端（OpenRouter/GPT5/MiroThinker），工具调用是 assistant 字符串里的 `<use_mcp_tool>` XML、结果被压扁成 `Valid tool call N result:` 文本。builder 的 `_normalize_text_protocol_messages` 已把这种形态投影回结构化 `tool_use`/`tool_result`（详见 trace_format.md §2.2 + changes/webapp.md 的 2026-06-05 条）。

### 运行 / 构建 / 测试

```powershell
# 后端（前端已打进 web_app/static，可直接开 :8000）。后端依赖用 uv。
uv run python -m web_app.main                 # http://localhost:8000

# 前端热更（SSE 走 vite 代理，已配 text/event-stream 不缓冲）
cd web_app\frontend; npm run dev              # http://localhost:5173

# 改前端、要看打包版（产物进 web_app/static）：
npm run build                                 # tsc && vite build

# 后端单测
python -m pytest web_app/tests/test_trajectory.py
```

### 约束 / 坑

- **`react-resizable-panels` 必须钉 `^2.1.7`**：直接 `npm install` 会装到 4.x（`Group/Separator` 新 API，不兼容）。当前用 `PanelGroup/Panel/PanelResizeHandle`。
- **uv 只管 Python 后端**；前端是独立的 npm/Node 工程，两套依赖各管各的。
- **加一个面板 = `panels/registry.tsx` 加一条 + 一个组件**，零骨架改动（Header 自动多开关、dock 自动归位）。
- 含 `$env:` / 反引号的命令用 **PowerShell 工具**（非 Bash 工具）。
- 数据/日志一律进 `logs/`，**别 `git add .`**（避免把数据/师姐文件一起提交）。
- 默认**不 spawn agent**，除非显式要求。
- 长 LLM 跑批由用户亲跑，模型只给**命令清单**。

---

## Harness（agent loop）（待补）

工作板块：`miroflow/agents/iterative_agent_with_rollback.py` 的 agent loop、Middleware 层、Plan Schema、路由集合化、Description Override。
先读：[docs/architecture/harness.md](architecture/harness.md)、[docs/architecture/harness_overview.md](architecture/harness_overview.md)、[docs/changes/deep_research_v5.md](changes/deep_research_v5.md)。

> 待补：运行命令、并行 worker 前提约束、`plan_file` 双重身份陷阱等。

---

## Trace / 日志

**工作目录**：`d:\science\github\Deep-Research-Analysis-Agent\EulerFlow`（分支 `optimize/harness-v5`）
**任务范围**：`miroflow/logging/` 的事件溯源 + 路 B append-only 落盘 + `RunLayout` 目录树 + `miroflow/workspace/` 沙盒产物采集/护栏。

### 先读（权威参考，按顺序）

1. [docs/architecture/trace_format.md](architecture/trace_format.md) —— 事件模型（§2）+ 路 B 磁盘格式（§5b）+ 默认开关（§5）。**权威、最新**。
2. [docs/design/run_output_layout.md](design/run_output_layout.md) —— 完整设计 + 决策 D1-D8 + **§12 运行参数一览** + §11 验证计划。
3. [docs/changes/trajectory_export.md](changes/trajectory_export.md) —— worker_runs 前身设计（现为派生投影）。

### 架构一句话

`save_agent_states` 是唯一写入收口点 → `_emit_state_events` 发 append-only `events`（单一权威源，`agent_states/worker_runs` 退化为 `project_events` 派生投影）→ **路 B 落盘**：`tracer.bind_run_dir(traces/)` 后增量写三文件（`trajectory.jsonl`/`steps.jsonl` 逐行 append + `meta.json` 原子整写）→ 所有消费方经 **`load_task_log(path_or_dir)`** 归一读（旧 monolith 与新 traces/ 都认）。路径由 **`RunLayout(root, task_id, run_id)`** 唯一解析（`runs/<task_id>/<run_id>/{traces,workspace,logs}`）。

**承重墙不变量**：`trajectory.jsonl` 逐行读出的 events 与内存 tracer **逐字节一致**（`parent_span_id` 写入时已从 step_logs 的 `span_start` 烤入，故两 jsonl 可独立读）。单测 `tests/logging/test_path_b_layout.py` round-trip 守。

**默认（最新）**：`TRACE_EVENT_SOURCED` 默认 ON（只写事件流）、`EULER_RUN_LAYOUT` 默认 ON（single_task 走 runs/ 树）。各设 `0`/`false` 回退旧双写 / 旧 flat。沙盒子树（`workspace/{input,scratch,artifacts}`、`console/`、`sandbox_exec.jsonl`、`file_manifest_*`）按 §3.2 **无沙盒不出现**。

### 运行 / 验证

```powershell
# 真实单题（路 B 默认）：产物落 <output_dir>/<task_id>/<ts>/{traces,workspace,logs}
python scripts/run_single_task.py --config-path <config.yaml> --task-question "..."
python scripts/trajectory_viewer.py                 # 已认 traces/ 新布局
$env:EULER_RUN_LAYOUT = "0"                          # 需要时回退旧 flat 布局
```
```bash
# 确定性单测（不依赖 LLM / 真 Docker），覆盖 §11 验证项 1-5 + 端到端
.venv/Scripts/python -m pytest \
  tests/logging/test_path_b_layout.py tests/logging/test_run_layout.py \
  tests/logging/test_trace_events.py tests/workspace/ \
  tests/benchmark/test_attempt_log_target.py tests/integration/test_run_layout_e2e.py \
  web_app/tests/test_trajectory.py
```

### 关键文件

- `miroflow/logging/task_tracer.py` —— tracer + `bind_run_dir`/`_flush_path_b`/`load_task_log`/`update_meta`/`project_events`/`event_sourced_mode`。
- `miroflow/logging/run_layout.py` —— `RunLayout`（task-major）+ `BatchTraceLayout`（category-major）路径解析器。
- `miroflow/workspace/` —— `backend.py`（WorkspaceBackend 三实现，Docker 包住 `cleanup_task_sandboxes` 零改 + 加 manifest）、`fs_backend.py`（bind/copy auto）、`manifest.py`（snapshot/diff）、`stream_guard.py`（字节护栏）、`console.py`（console.md/sandbox_exec.jsonl 投影）。

### 约束 / 坑

- **`Span` 是 dataclass 非 BaseModel**：meta.json 序列化必须 `log_obj.model_dump_json(include={"task_meta","current_span"})`，不能对 Span 直接 `.model_dump()`（会炸）。
- **`load_task_log` 只读**：要改 `task_meta`（如评分写 judge_result）走 `update_meta(run_dir, patch)`，别直接 json 读改写（路 B 下 task_meta 在 meta.json，trajectory 只追加）。
- **本仓所有 agent_states/worker_runs 磁盘读都过 `load_task_log`/`project_events`**——新增消费方务必收口于此，别裸 `json.load` 读旧字段（默认 event-sourced 下它们为空）。
- **路 B 默认 event-sourced**（不受 `TRACE_EVENT_SOURCED` 影响）；该开关只对旧 flat 布局有额外意义。
- **跨仓 D4 前置未决**：评分管线（师姐 researchrubrics_harness）若直读 `logs/.../task_*.json`，因默认进 runs/ 树需确认其读取路径。
- 含 `$env:` / 反引号的命令用 **PowerShell 工具**；数据/日志进 `logs/`，**别 `git add .`**；长 LLM 跑批用户亲跑。

---

## Compute Sandbox（待补）

工作板块：双 worker（search + compute）、main 独占 `create_sandbox`、`tool_blacklist` 硬隔离。
先读：[docs/architecture/compute_sandbox_docker.md](architecture/compute_sandbox_docker.md)、[docs/architecture/compute_sandbox_e2b.md](architecture/compute_sandbox_e2b.md)、[docs/design/concurrent_tool_calls.md](design/concurrent_tool_calls.md)、[docs/design/run_output_layout.md](design/run_output_layout.md)（产物采集 / 护栏 / manifest）。

> 产物采集已接 `RunLayout`（见 Trace/日志 节）：docker MCP server 每次 exec 经 `EULER_SANDBOX_EXEC_JSONL`/`EULER_CONSOLE_MD` env 落 `traces/sandbox_exec.jsonl`（有界）+ `workspace/console/console.md`（实时 append）；产物经 `WorkspaceBackend`（Docker 包住 `cleanup_task_sandboxes` 零改 + 加 `file_manifest_*`）落 `workspace/artifacts/`。**Docker 真跑路径、E2B 仅接口未跑过**；bind 挂载装配（§5.2）仅原生 Linux、尚未接容器创建。

> 待补：沙箱生命周期细节、E2B vs Docker 选择、§5.2 bind 挂载装配。
