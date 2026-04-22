# 原项目改动记录 — 深度研究功能

## 1. `config/prompts/prompt_outer_deep_research.yaml`

### 1.1 职责 #4：删除过时的"至多一次"限制

旧版硬编码的 4 步流程将补充调用限制为至多一次。新设计改用 `max_worker_calls` 预算 + 模型自主选策略。

```diff
- 4. Commission targeted follow-up research only when gaps are genuinely significant (at most once)
+ 4. Commission targeted follow-up research only when gaps are genuinely significant and marginal value clearly justifies the cost
```

### 1.2 "must NOT do" 列表：删除孤立的 Step 3 / Step 4 引用

这些步骤编号在旧版硬编码流程中定义，在新 prompt 中已不存在。

```diff
- - Do NOT present a final answer until Step 4 synthesis is complete
- - Do NOT skip the Gap Analysis step — evaluate the worker report before deciding on Step 3
+ - Do NOT present a final answer before evaluating all worker reports and completing synthesis
+ - Do NOT skip the Gap Analysis step — evaluate each worker report before deciding whether to make another call
```

### 1.3 "Understanding the worker's output"：删除 Step 3 引用

```diff
- Read the **Research Gaps** and **Conflicting Information** sections first when evaluating whether Step 3 is needed.
+ Read the **Research Gaps** and **Conflicting Information** sections first when evaluating whether a follow-up call is needed.
```

### 1.4 删除 `system_prompt` 中的"Output format for final synthesis"块

报告格式在三处重复定义（`task_guidance`、`system_prompt`、`summarize_prompt`）。`summarize_prompt` 是正确且唯一的注入点——它在 agent 循环结束、模型真正写报告时才触发。`system_prompt` 中的块在研究/编排阶段是冗余噪声，且包含孤立的"Step 4"引用。

```diff
-     ## Output format for final synthesis
-
-     When writing the final report (Step 4, no tool call), structure it as:
-     ...
-     (完整模板块已删除)
```

### 1.5 `task_guidance` 中的"Final Synthesis"节精简为一句话

原因同 1.4——格式细节只属于 `summarize_prompt`。

```diff
- ## Final Synthesis
-
- When research is complete (no critical gaps remaining, or budget exhausted), synthesize all collected findings into a final comprehensive report:
- - Integrate findings from all worker calls — do not omit any collected information
- - Resolve conflicts where evidence is sufficient; flag them explicitly where it is not
- - Preserve all candidate answers with supporting evidence, even uncertain ones
- - Use clear Markdown headings (##, ###)
- - Include inline citations [[n]] drawn from the workers' References sections
- - Include a consolidated References section
+ ## Final Synthesis
+
+ When research is complete (no critical gaps remaining, or budget exhausted), synthesize all collected findings into a final comprehensive report.
```

### 1.6 新增 `plan_guidance` 组件

为 main agent 添加 plan 工具使用指引。要求每次任务都初始化 plan（即使只有一条），并在每次 worker 调用前后更新状态，在 worker 报告的 Research Gaps 触发新角度时扩展 plan。

```diff
+ plan_guidance: |
+   ## Research Plan
+
+   You have access to plan management tools: init_plan, get_plan, update_item, add_items.
+   Use them on every task — even simple single-call tasks get a 1-item plan.
+
+   **Workflow:**
+   1. Before your first worker call: `init_plan` — 1 item for focused questions, multiple items if you already see clear sub-dimensions
+   2. Before each worker call: `update_item` with status `in_progress`
+   3. After each worker call: `update_item` with status `done` and a 1-sentence note summarizing the key finding
+   4. If the worker's Research Gaps reveal angles worth pursuing: `add_items` with a reason
+   5. Before deciding whether to continue: `get_plan` to see remaining pending items
+
+   Keep item descriptions to 1 sentence. The plan is a tracking aid, not a report.
```

---

## 2. `miroflow/benchmark/eval_utils.py`

### `AttemptResult.update_from_response`：将 `summary` 识别为有效输出

研究配置使用 `SummaryGenerator` 作为 output processor，结果写入 `AgentContext` 的 `summary` 键，而非 `final_boxed_answer`。旧版状态判断逻辑将缺少 `final_boxed_answer` 视为失败，导致深度研究任务即使正常完成也报告 `Status: failed`。

```diff
- self.status = STATUS_COMPLETED if self.model_boxed_answer else STATUS_FAILED
+ has_output = bool(self.model_boxed_answer or response.get("summary", ""))
+ self.status = STATUS_COMPLETED if has_output else STATUS_FAILED
```

使用 `FinalAnswerExtractor` 并产出 `final_boxed_answer` 的 benchmark 任务不受影响。

---

## 3. `scripts/run_single_task.py`

### 控制台输出：无 boxed answer 时回退到 `summary`

配合 `eval_utils.py` 的修复——若不做此改动，状态修复后控制台仍会打印 `Final Answer: N/A`。

```diff
- print(f"Final Answer: {result.model_boxed_answer or 'N/A'}")
+ summary = result.model_response.get("summary", "") if isinstance(result.model_response, dict) else ""
+ print(f"Final Answer: {result.model_boxed_answer or summary or 'N/A'}")
```

### 任务输出目录：注入 `PLAN_FILE_PATH` 环境变量

为 plan_manager MCP server 指定 per-task 的 plan 文件路径，与任务日志文件放在同一目录。

```diff
  output_dir = Path(cfg.output_dir) / f"single_task_{task.task_id}_{timestamp}"
  output_dir.mkdir(parents=True, exist_ok=True)
+ os.environ["PLAN_FILE_PATH"] = str(output_dir / "plan.json")
```

---

## 4. `miroflow/benchmark/task_runner.py`

### `run_single_retry`：注入 `PLAN_FILE_PATH` 环境变量

benchmark 场景下为每个任务设置独立的 plan 文件路径，避免多任务（顺序执行）之间的 plan 文件互相覆盖。

```diff
+ os.environ["PLAN_FILE_PATH"] = str(
+     Path(cfg.output_dir) / f"plan_{task.task_id}.json"
+ )
```

---

## 5. `config/agent_multi_deep_research.yaml`

### main_agent：`tools: null` → plan 工具；`max_turns: 10` → `30`

main agent 新增 plan_manager 工具访问权限。max_turns 从 10 提升到 30，原因：每次 worker call 现在额外消耗约 4 个 turns（get_plan + update in_progress + worker call + update done），4 次 worker call 需约 20-25 turns，留 buffer 取 30。

```diff
- tools: null
+ tools:
+   - config/tool/tool-plan-manager.yaml

- max_turns: 10
+ max_turns: 30
```

---

## 6. 新增文件

| 文件 | 说明 |
|------|------|
| `miroflow/tool/mcp_servers/plan_manager_mcp_server.py` | Plan Manager MCP server，提供 `init_plan` / `get_plan` / `update_item` / `add_items` 四个工具 |
| `config/tool/tool-plan-manager.yaml` | Plan Manager 工具配置，通过 `PLAN_FILE_PATH` 环境变量确定 per-task 存储路径 |

### Plan 文件存储位置

```
# 单任务
logs/single_task_tests/single_task_{id}_{ts}/
├── task_{id}_attempt_0_retry_0.json   ← 运行记录（已有）
└── plan.json                          ← plan 文件（新增）

# Benchmark
logs/
├── task_{id}_attempt_0_retry_0.json   ← 运行记录（已有）
└── plan_{id}.json                     ← plan 文件（新增）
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
      "id": "1",
      "description": "Investigate angle A from Research Gaps",
      "status": "pending",
      "notes": "Added: Worker found unexpected angle A"
    }
  ]
}
```

**状态值：** `pending` | `in_progress` | `done` | `cancelled`
