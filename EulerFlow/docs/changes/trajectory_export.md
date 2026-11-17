# Trajectory Export & Worker Runs 记录

> **⚠️ 已被取代**：本文档描述的 `worker_runs` 旁路归档方案已并入事件溯源（event-sourcing）记录格式。
> `worker_runs` 现为**派生投影**（由事件流 `project_events()` 重建），不再是磁盘上的权威存储。
> 当前权威格式见 [../architecture/trace_format.md](../architecture/trace_format.md)。本文档保留作历史背景。

## 背景

MiroFlow 多智能体系统（main orchestrator + 多次 worker 调用）在运行时，
`TaskTracer.save_agent_states()` 每次以 `node_name` 为 key 覆写 `agent_states`，
导致同一 worker agent 的历史调用记录被覆盖，最终 log 文件中只保留最后一次 worker 调用的 `message_history`。

这阻碍了：
- eval / fine-tuning：无法获得所有 worker 内部轨迹
- 调试：无法回溯每次 worker 调用的搜索过程
- 数据分享：轨迹格式非标准化，难以与外部工具对接

---

## 改动一览

### 1. `miroflow/logging/task_tracer.py` — 保存所有 worker 调用

**新增 Pydantic 模型 `WorkerRunEntry`：**

```python
class WorkerRunEntry(BaseModel):
    run_index: int = 0
    started_at: str = Field(default_factory=utc_iso)
    completed_at: str = Field(default_factory=utc_iso)
    state: Dict[str, Any] = Field(default_factory=dict)
```

**`TaskLogFile` 新增字段：**

```python
class TaskLogFile(BaseModel):
    ...
    worker_runs: Dict[str, List[WorkerRunEntry]] = Field(default_factory=dict)
```

**`save_agent_states()` 新增存档逻辑：**

在覆写 `agent_states` 之前，若满足以下两个条件则将本次状态追加到 `worker_runs`：
1. `node_name != "main_agent"`（非主 agent）
2. `states["summary"]` 非空（worker 已完成，生成了摘要）

```python
if node_name != "main_agent" and "summary" in states and states["summary"]:
    if node_name not in log_file.worker_runs:
        log_file.worker_runs[node_name] = []
    run_index = len(log_file.worker_runs[node_name])
    prev_entry = log_file.agent_states.get(node_name)
    started_at = prev_entry.updated_at if prev_entry else now
    log_file.worker_runs[node_name].append(
        WorkerRunEntry(run_index=run_index, started_at=started_at,
                       completed_at=now, state=_ensure_jsonable(states))
    )
```

**输出 log 文件结构变化：**

```json
{
  "task_meta": {...},
  "agent_states": {
    "main_agent": {...},
    "agent-worker": {...}   // 仍只保留最后一次（兼容已有代码）
  },
  "worker_runs": {          // 新增：所有 worker 调用按顺序存档
    "agent-worker": [
      {"run_index": 0, "started_at": "...", "completed_at": "...",
       "state": {"message_history": [...], "summary": "..."}},
      {"run_index": 1, ...},
      {"run_index": 2, ...},
      {"run_index": 3, ...}
    ]
  },
  "step_logs": [...]
}
```

**向后兼容：** `agent_states` 行为不变，旧代码无需修改。无 `worker_runs` 字段的旧 log 文件仍可正常读取。

---

### 2. `scripts/convert_to_qa_trajectory.py` — 标准化 QA-trajectory 转换

新脚本，将 MiroFlow 原生 log 转换为标准化 QA-trajectory 格式，用于 eval / fine-tuning / 数据分享。

**用法：**

```bash
# 单文件转换
python scripts/convert_to_qa_trajectory.py logs/.../task_xxx.json -o out.json --pretty

# 批量转换目录下所有 task_*.json
python scripts/convert_to_qa_trajectory.py logs/single_task_tests/ --batch --output-dir qa_data/
```

**输出格式：**

```json
{
  "question": "任务描述",
  "config": {"max_worker_calls": 4},
  "trajectory": {
    "orchestrator": [
      {
        "turn": 0,
        "reasoning": "主 agent 的推理文本",
        "tool_call": {
          "server": "mcp-server",
          "name": "execute_subtask",
          "arguments": {"subtask": "..."}
        },
        "tool_result": "worker 返回的摘要",
        "worker_trajectory": [
          {
            "turn": 0,
            "reasoning": "worker 推理",
            "tool_call": {"server": "...", "name": "web_search", "arguments": {...}},
            "tool_result": "搜索结果..."
          },
          ...
        ]
      },
      {
        "turn": 1,
        "reasoning": "...",
        "decision": "more_research",
        "decision_reason": "..."
      }
    ]
  },
  "final_answer": "最终答案或摘要",
  "plan_snapshot": [
    {"id": "1", "status": "done", "description": "...", "notes": ""}
  ],
  "metadata": {
    "task_id": "task_abc123",
    "status": "completed",
    "total_orchestrator_turns": 11,
    "total_worker_calls": 4,
    "worker_turns_per_call": [12, 15, 10, 10],
    "duration_s": 1423,
    "source_file": "task_xxx.json"
  }
}
```

**关键函数：**

| 函数 | 作用 |
|------|------|
| `parse_tool_call_xml(content)` | 从 assistant content 字符串中分离推理文本和 `<use_mcp_tool>` XML |
| `convert_worker_messages(messages)` | worker `message_history` → turn 列表 |
| `convert_orchestrator(main_messages, worker_runs_all, ...)` | main agent history → orchestrator turns，按调用顺序嵌入对应 worker 轨迹 |
| `parse_decision(reasoning)` | 提取 `DECISION: more research needed / sufficient coverage` |
| `extract_plan_from_system_prompt(messages)` | 从 system prompt 中解析最终 plan 快照 |

**兼容旧格式：** 若 log 无 `worker_runs` 字段（旧版本生成），退回到 `agent_states["agent-worker"]` 中的最后一次轨迹，并在对应 turn 注明其余调用轨迹未保存。

---

### 3. `scripts/trajectory_viewer.py` — Worker Runs 标签页

新增 **Worker Runs** 标签页，在 Web UI 和静态导出 HTML 中均支持展开每次 worker 调用的完整消息历史。

**API 变更：**

`/api/runs/{run_name}/trajectory` 和 `/api/runs/{run_name}/export` 均新增 `worker_runs` 字段：

```json
"worker_runs": {
  "agent-worker": [
    {
      "run_index": 0,
      "started_at": "...",
      "completed_at": "...",
      "summary": "...",
      "message_history": [...]
    }
  ]
}
```

**UI 新增内容：**

- **Worker Runs 标签页**：位于 Trajectory 和 Report 之间
- **折叠卡片**：每次 worker 调用一张，显示调用编号、消息数、耗时、摘要预览
- **消息详情**：展开后逐条显示 assistant / user / system 消息
  - assistant 消息中的 `<use_mcp_tool>` XML 自动解析，以 `server::tool_name + arguments` 格式高亮显示
  - system 消息默认隐藏，可点击 "Show system message" 切换
- **CSS 类**（同时写入 live HTML 和 `_SHARED_CSS`，静态导出同样生效）：
  `.worker-run-card`, `.worker-run-header`, `.worker-run-body`, `.worker-msg`, `.worker-tool-call`, `.show-system-toggle`

**新增 JS 函数：**

| 函数 | 作用 |
|------|------|
| `renderWorkerRuns(el)` | 渲染 Worker Runs 标签页主体 |
| `toggleWorkerRun(bodyId, toggleId)` | 折叠/展开单次 worker 调用卡片 |
| `renderWorkerMessages(msgs, prefix)` | 渲染消息列表，含 XML tool call 解析 |
| `toggleSystemMsgs(prefix)` | 切换 system 消息显示/隐藏 |

---

### 4. `miroflow/utils/report_utils.py` — 统一报告生成逻辑

**背景：** CLI（`scripts/run_single_task.py`）和 Web App（`web_app/core/task_executor.py`）各自维护了一份结构相同的 markdown 报告生成代码，后续修改需同步两处。

**新增工具函数：**

```python
def save_task_report(
    output_dir: Path,
    task_id: str,
    status: str,
    full_answer: str,
    *,
    model_info: str = "unknown",
    ground_truth: str | None = None,
    judge_result: str | None = None,
    error_message: str | None = None,
) -> Path:
```

写入 `output_dir/report_{task_id}.md`，返回文件路径。

**生成的报告结构：**

```markdown
# Task Report

**Date:** 2026-05-08 12:34:56
**Model:** gpt-4o
**Task ID:** task_abc123
**Status:** completed

## Final Answer

<full_answer>

## Ground Truth          ← 仅 ground_truth 非空时写入（CLI 场景）

<ground_truth>
**Correct:** correct

## Error                 ← 仅 error_message 非空时写入
```

**调用方变化：**

| 文件 | 改动 |
|------|------|
| `scripts/run_single_task.py` | 删除 20 行内联逻辑，改为调用 `save_task_report(..., ground_truth=task.ground_truth, judge_result=result.judge_result)` |
| `web_app/core/task_executor.py` | 删除 20 行内联逻辑，改为调用 `save_task_report(...)`（`ground_truth`/`judge_result` 传 `None`） |

两个调用方的 `datetime`/`CST` 定义保留，因为仍用于 `output_dir` 时间戳命名。
