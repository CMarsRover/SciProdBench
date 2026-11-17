# 深度研究功能更新记录 — v2

本文档记录在 v1（`deep_research_v1.md`）基础上的第二轮改动。

## 背景与问题

v1 实现后观察到两个行为问题：

1. **主 agent 几乎总是在 1 次 worker call 后停止**：主 agent 在没有任何研究数据的情况下预判问题为"单维度"，初始化 1 个 plan item，委托一次 comprehensive worker；worker 完成后将 Research Gaps 描述为"细节优化"，主 agent 据此判断"无重大缺口"，停止调用。对于本身复杂、高关联度的问题，这导致覆盖不足。

2. **worker 的研究计划在黑盒里**：worker 内部有自己的搜索策略（文本形式），但对主 agent 完全不可见，无法追踪 worker 的研究进度。

---

## 1. 主 agent gap 评估逻辑重构

### 根因分析

旧逻辑是被动的：主 agent 读取 worker 的 Research Gaps 章节，判断其重要性，决定是否继续。问题在于：
- worker 从"我搜索了什么"的视角写 gaps，倾向于把剩余内容描述为"锐化细节"
- 主 agent 的停止标准是"不改变结论"，对多维度问题过于宽松
- Budget 部分和 system_prompt 的措辞都强化了"停止"偏置

### 改动：`config/prompts/prompt_outer_deep_research.yaml`

**`task_guidance` — Budget 部分**

```diff
- Make an additional call only when the worker's Research Gaps section reveals genuinely
-  critical missing information and the marginal value clearly justifies the cost.
+ Make an additional call when your active coverage check reveals significant dimensions of
+  the original question with thin or absent coverage, or when a critical factual conflict
+  needs resolution.
```

**`task_guidance` — After Each Worker Call 部分（完整重写）**

新增两步评估框架：

- **Step 1（主动检查）**：主 agent 重读原始问题，枚举关键维度，逐一检查 worker 的 Key Findings 覆盖情况（充分 / 不足 / 缺失）。这是主 agent 的独立判断，不依赖 worker 自报。
- **Step 2（补充信号）**：读 worker 的 Research Gaps 和 Conflicting Information 作为参考。

停止条件从模糊的"无重大缺口"改为"所有重要维度都有充分覆盖"。明确禁止仅因 worker 列出"锐化细节"类 gap 而发起跟进调用。

**`system_prompt` — Understanding the worker's output**

```diff
- Read the Research Gaps and Conflicting Information sections first when evaluating
-  whether a follow-up call is needed.
+ When evaluating whether a follow-up call is needed, first compare the worker's Key
+  Findings against the original question's key dimensions — do not rely solely on the
+  worker's self-reported Research Gaps. The worker writes gaps from its own search
+  perspective, not from the perspective of the full question's scope.
```

**`system_prompt` — 责任列表 #4**

```diff
- Commission targeted follow-up research only when gaps are genuinely significant and
-  marginal value clearly justifies the cost
+ Commission targeted follow-up research when your coverage check finds significant
+  dimensions of the original question inadequately addressed, or when a critical factual
+  conflict needs resolution
```

### 改动：`config/prompts/prompt_worker_deep_research.yaml`

**`summarize_prompt`** — 告知 worker orchestrator 的评估方式已改变：

```diff
- Your most critical sections are Research Gaps and Conflicting Information — the
-  orchestrator uses these to decide whether follow-up research is needed.
+ Your most critical sections are Research Gaps and Conflicting Information. The
+  orchestrator performs an independent coverage check against the original question's
+  dimensions — write gaps relative to what the question asks, not just relative to
+  what you searched for.
```

这使 worker 以原始问题的维度来描述 gaps，而非以自身搜索范围。

---

## 2. Worker 研究计划透明化

### 设计

Worker 可以在主 agent 为其创建的 plan item 下，创建自己的子任务（搜索角度），并逐条更新状态。最终 plan 呈层级结构：

```
[→] 0. Research X comprehensively           ← 主 agent 管理
  [✓] 0.0. Search strain persistence         ← worker 创建 + 更新
  [✓] 0.1. Search hit generalizability       ← worker 创建 + 更新
  [→] 0.2. Cross-verify conflicting claims   ← worker 创建 + 更新
[○] 1. Investigate follow-up angle B        ← 主 agent 管理（如需要）
```

### 改动：`miroflow/tool/mcp_servers/plan_manager_mcp_server.py`

**`add_items`** — 新增 `parent_id` 参数：

- 不传 `parent_id`：创建顶层 item（主 agent 用）
- 传入 `parent_id`：在指定 item 下创建子 item，ID 格式为 `{parent_id}.{index}`（如 `0.0`, `0.1`）

**`_format`** — 层级渲染：子 item 缩进显示在父 item 下方

**`update_item`** — 支持子 item ID（如 `"0.0"`），无需额外改动

### 改动：`config/prompts/prompt_outer_deep_research.yaml`

**`task_guidance` — Each Worker Call**：新增第 3 条，要求主 agent 在 worker call 中携带 `Plan item ID: <id>`

**`plan_guidance`** — 步骤 3 更新：主 agent 调用 `get_plan` 查看 worker 子任务进度，自行标记顶层 item 为 done

### 改动：`config/prompts/prompt_worker_deep_research.yaml`

新增 `plan_guidance` 组件（`initial_user_text`）及系统层指令（`system_prompt`）：

- **Task Strategy 第 2 步**：有 Plan item ID 时，第一个动作是 `add_items(parent_id=<id>)` 注册搜索角度为子任务
- **What you must do** 最后一条：逐条更新子任务状态，标 done 时附一句 key finding
- **plan_guidance**：禁止调用 `init_plan`，只操作自己的 item ID

### 改动：`config/agent_multi_deep_research.yaml`

- **worker tools**：新增 `config/tool/tool-plan-manager.yaml`
- **worker `max_turns`**：`30` → `35`（补偿 plan 工具调用开销：1 次 `add_items` + N×2 次 `update_item`）
  > 注：当前实际值已进一步升至 `50`（v5 后续调整，见 `config/agent_multi_deep_research.yaml`）

---

## 3. 改动文件汇总

| 文件 | 改动类型 |
|------|----------|
| `config/prompts/prompt_outer_deep_research.yaml` | gap 评估逻辑、plan 工作流、worker call 格式 |
| `config/prompts/prompt_worker_deep_research.yaml` | 子任务 plan 工作流、summarize_prompt gap 描述视角 |
| `miroflow/tool/mcp_servers/plan_manager_mcp_server.py` | `add_items` 支持 `parent_id`，`_format` 层级渲染 |
| `config/agent_multi_deep_research.yaml` | worker 挂载 plan-manager 工具，`max_turns` 调整 |
