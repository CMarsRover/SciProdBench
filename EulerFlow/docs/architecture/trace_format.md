# Trace 记录格式：Event-Sourcing（事件溯源 span 树）

> 本文档描述 EulerFlow 的 trace/log 权威记录格式。它取代了早期「`agent_states` 覆盖式 + `worker_runs` 旁路归档」的双仓设计（见 [../changes/trajectory_export.md](../changes/trajectory_export.md)，已并入本格式）。
> 本次重构只动 harness 日志层；webapp 消费新格式的重构见 [webapp.md](webapp.md)。

---

## 1. 动机：结构与内容「离婚」

旧记录里，**结构骨架与内容是分开存的**：

- `step_logs` 已是一棵 span 树（`@span` 装饰器产出 `span_id / parent_span_id / path / seq`，见 `miroflow/logging/decorators.py`），有父子、有时间线——**但 payload 只有 path/计时，不含内容**。
- 内容散在两个仓：`agent_states[name].message_history`（`save_agent_states` 覆盖式快照）+ `worker_runs[name]`（归档）——**结构松散、worker 多次调用在 `agent_states` 里被后写覆盖**。

代价就是消费端（如 web 的 `buildChronologicalMessages`）要「用 seq+path 把两仓拼回去」。四类冗余全源于此：

| | 冗余 |
|---|---|
| (a) | 同一次 worker run 的完整 state 在 `agent_states[worker]` 与 `worker_runs[worker][-1]` 各存一份 |
| (b) | `web_app/sessions/*.json` 的扁平 `messages` 重复 tracer |
| (c) | `step_logs` 与 `message_history` 的工具 I/O 重叠 |
| (d) | `/status` 每轮把不断增长的同一数组整文件重写 |

---

## 2. 目标格式：单一权威事件流

> **一条 append-only 事件流为唯一权威源。结构来自 `parent_span_id`，时间线来自 `seq`，全部内容来自事件 `payload`。`agent_states / worker_runs / step_logs` 退化为派生投影。**

这是 OpenTelemetry / Langfuse 的 trace 模型；本仓库已有 span 树基础设施，本次只是把「内容搬上事件」并让旧形状变成投影。

### 统一事件 schema（`TaskLogFile.events: list[Event]`）

```jsonc
{
  "seq": 42,                  // 全局单调 → 时间线（与 step_logs 共用 _seq_map）
  "ts": "2026-06-04T...",
  "span_id": "sp_8f3",        // 本节点
  "parent_span_id": "sp_1a",  // 树边 → 结构；并行 worker = 同父兄弟
  "agent": "agent-worker",    // 谁产生
  "run_index": 1,             // worker 第几次调用（根治覆盖丢失）
  "kind": "message",          // agent_run | message | plan
  "phase": "append",          // start | end | append | pop
  "payload": { ... }
}
```

| kind | phase | payload |
|------|-------|---------|
| `agent_run` | start | `{subtask}` |
| `agent_run` | end | `{status, summary, summary_prompt}` |
| `message` | append | `{role, content}`（一条 message_history 消息；tool_use 块含 input、tool_result 块含 output 均在 content 内）|
| `message` | pop | `{}`（一次回滚弹出）|
| `plan` | — | `{items}`（plan 快照，可选）|

**关键点**：工具 I/O 无需独立事件——`tool_use` 块（含 input）在 assistant message 里、`tool_result` 块在随后的 user message 里，已由 `message` 事件承载。「turn / tool」是 build_trajectory 的投影语义，非存储层概念。

### 为什么满足「好的记录方式」5 要求

| 要求 | 如何满足 |
|------|---------|
| 保留全部信息 | payload 承载全部 LLM/工具/plan 内容，无删字段 |
| 体现结构特征 | `parent_span_id` 原生编码 main→worker→tool 树 + 并行兄弟 |
| 时间线清晰 | `seq` 全局单调，跨 main/并行 worker 正确交错 |
| CLI/web 共用一份 | 事件流是唯一源；旧形状走 `project_events()` 适配 |
| 兼容旧消费者 | 旧字段作为派生投影按需重建，旧 reader 零改动 |

**附带红利**：append-only + seq → SSE 可直接 `GET /events?since=<seq>` 推真增量（webapp 会话用）。

---

## 3. 写入：集中在 `save_agent_states` 一个收口点

`save_agent_states` 已是 message_history 快照的**唯一入口**（agent loop 的 4 个调用点：run start / assistant / tool 结果 / final 带 summary）。事件发射全部集中在这里（`_emit_state_events`），**不碰 agent loop、不碰 `@span`、不碰 tool manager**：

1. **run 识别**用 `CURRENT_SPAN_ID`（lazy import，避免循环依赖）——区分并行同名 worker（每个并发 run 拥有独立 span）。首见某 run → emit `agent_run` start + 分配 `run_index`（per agent 计数）。
2. **有 message_history** → 与上次快照按消息**指纹**做 delta：公共前缀之外的旧消息 emit `pop`、新消息 emit `append`。**忠实还原 rollback 的 pop / inject**（append-only 流里回滚不会留下幽灵消息）。
3. **有 summary** → emit `agent_run` end。

`parent_span_id`：`append_step_event` 见到 `span_start` 时记录 `_span_parent[key][span_id] = parent`，emit 时查表，把内容事件挂回 span 树。

---

## 4. 读取：投影与加载器

`miroflow/logging/task_tracer.py` 模块级函数：

| 函数 | 作用 |
|------|------|
| `project_events(events, step_logs)` | 按 `(agent, run_index)` 重放 `message` 事件重建 `message_history`；`agent_states`=各 agent 最后一次 run，`worker_runs`=非 main 且有 summary 的 run。输出与旧 `TaskLogFile` 完全同形 |
| `ensure_legacy_shape(data)` | 若 `data` 缺 `agent_states` 但有 `events` → 用 `project_events` 补全。作用于磁盘 dict 或 `TaskLogFile.model_dump()` |
| `load_task_log(path)` | 读 JSON + `ensure_legacy_shape`。事件源文件补全旧形状；旧文件（无 events）原样返回 |

---

## 5. 模式与灰度：`TRACE_EVENT_SOURCED`

`event_sourced_mode()` 读环境变量 `TRACE_EVENT_SOURCED`，每次调用读取（可运行时切换）：

| 模式 | 行为 |
|------|------|
| **ON（现为默认）** | `save_agent_states` 只发事件，**跳过** legacy 写入。磁盘只剩 `task_meta + events`（+ step_logs/current_span），(a)(b)(c) 从磁盘消除；消费者读时由 `project_events` 重建旧形状 |
| **OFF（设 `0`/`false`/`no`/`off`）** | 双写安全网：`events` + 旧 `agent_states/worker_runs` 都写，磁盘含两者，消费者读哪个都行 |

> 注：ON（默认）下磁盘上 `agent_states`/`worker_runs` 为空 `{}`，「直接 `data["agent_states"]`」的旧 reader 不会 KeyError，但只拿到空——必须走 `load_task_log` 才有内容。本仓所有消费方已收口到 `load_task_log`/`project_events`，故默认 ON 不破坏任何项目内读取。

---

## 5b. 磁盘格式：路 B append-only 三文件（已落地，默认）

§2 是**内存**事件模型；磁盘落盘**不再整文件重写**（旧 monolith 的 O(n²) 病根），而是路 B 三文件 append-only（完整设计见 [../design/run_output_layout.md](../design/run_output_layout.md) §4）：

| 内容 | 落点 | 写法 |
|------|------|------|
| `events`（含所有 agent，delta 编码） | `traces/trajectory.jsonl` | 逐行 append，O(1)（`tracer.bind_run_dir` 绑定后增量游标，只追加新切片） |
| `step_logs`（span 边 + 诊断） | `traces/steps.jsonl` | 逐行 append |
| `task_meta` + `current_span`（会变、小） | `traces/meta.json` | 原子整写（`model_dump_json(include=...)`，因 `Span` 是 dataclass 非 BaseModel） |
| `agent_states` / `worker_runs` | **不落盘** | 读时 `project_events` 派生 |

- **承重墙不变量**：`trajectory.jsonl` 逐行读出的 `events` 与内存 tracer 逐字节一致（单测 `tests/logging/test_path_b_layout.py` round-trip 守）。`parent_span_id` 在**写入时**已从 step_logs 的 `span_start` 烤入事件，故两个 jsonl 可独立读、重组不需交叉引用。
- **读取收口**：`load_task_log(path_or_dir)` 既认旧 monolith `{key}.json`，也认 run/traces 目录（拼装三文件 + `project_events` 派生旧形状）。`task_meta` 的读改写经新 `update_meta(run_dir, patch)` writer（`load_task_log` 只读盖不住）。
- **共存（D4）**：路 B 默认开（single_task 经 `EULER_RUN_LAYOUT`，默认 ON）；未绑定 run 目录的上下文仍写旧 monolith。两者 `load_task_log` 都读。
- **沙盒 exec**：`traces/sandbox_exec.jsonl`（有界）+ `workspace/console/console.md`（人类可读、实时 append）由 docker MCP server 经 `EULER_SANDBOX_EXEC_JSONL`/`EULER_CONSOLE_MD` env 落盘，无沙盒则不出现。

---

## 6. 改动文件

| 文件 | 改动 |
|------|------|
| `miroflow/logging/task_tracer.py` | 新增 `Event` 模型 + `TaskLogFile.events`；`_seq_map` 与 step_logs 共用；`_run_tracker/_run_counters/_span_parent` 簿记；`_emit_state_events` 集中发射；`project_events/ensure_legacy_shape/load_task_log/event_sourced_mode`；`save_agent_states` 灰度跳过 legacy 写 |
| `scripts/trajectory_viewer.py` | 两处 task-log 读取改 `load_task_log` |
| `scripts/convert_to_qa_trajectory.py` | `convert_file` 读取改 `load_task_log` |
| `web_app/api/routes/tasks.py` | `/logs` 磁盘兜底改 `load_task_log`，选文件兼容 events |
| `web_app/core/task_executor.py` | 新增 `_iter_agent_states`（缺 agent_states 则投影），`get_task_progress`/`_get_all_messages_from_tracer`/`get_task_logs_data` 走它 → **现有 web 实时展示零改动不中断** |
| `tests/logging/test_trace_events.py` | 7 项等价/保真/灰度/回退单测 |

**本次（事件溯源）不需改动**（只读 `task_meta`）：`scripts/export_result_md.py`、`scripts/benchmark/check_progress/*`、`miroflow/benchmark/eval_utils.py`、`task_runner.py`。

> 但**路 B 落地后**（§5b）这几处被收口：`export_result_md`（改读 step_logs→收口 `load_task_log`）、`eval_utils.update_log_with_evaluation`（task_meta 读改写→`update_meta`）、`task_runner`（`_attempt_log_target` + `bind_run_dir`）。审计与改法见 [../design/run_output_layout.md](../design/run_output_layout.md) §4.3。

---

## 7. 验证

**单测** `tests/logging/test_trace_events.py`（tracer 自身做 oracle：P0 双写下 `project_events(log.events)` 应与 `log.agent_states/worker_runs` 的 message_history 等价）：

- 单 worker / 4 次顺序调用 / **并行同名 worker**（无串台）/ **rollback 弹出保真**（坏 turn 不残留）/ `load_task_log` 的 P2 round-trip / 事件树 `parent_span_id`+`seq` 单调 / **P2 灰度跳写**（legacy 空、events 满、可重建）。

**回归**：venv 全套 121 pass（4 skip）无回归（含路 B round-trip、RunLayout、WorkspaceBackend、console 投影、一题端到端集成）；真实旧日志 `load_task_log` 原样兼容。

**e2e（用户亲跑）**：路 B + event-sourced 现为默认，无需设开关：
```bash
python scripts/run_single_task.py --config-path config/agent_multi_deep_research.yaml \
  --output-dir logs/single_task_tests --task-question "..."
python scripts/trajectory_viewer.py          # 已认 traces/ 新布局
```
```powershell
# 回退到旧双写 / 旧 flat 布局（PowerShell）：
$env:TRACE_EVENT_SOURCED = "0"   # 恢复 agent_states/worker_runs 双写
$env:EULER_RUN_LAYOUT = "0"      # 恢复旧 single_task_<id>_<ts>/ flat 布局
```

---

## 8. 延伸

- worker_runs 的前身设计与 QA-trajectory 导出脚本：[../changes/trajectory_export.md](../changes/trajectory_export.md)（worker_runs 现为派生投影）
- Harness v5 架构：[harness.md](harness.md)
- Webapp 消费新事件流的重构（trajectory builder + SSE + 面板系统）：[webapp.md](webapp.md)（本格式为其前置依赖，已落地）
