# 设计方案：解除"虚构成本"导致的工具串行化

> 分支：`optimize/harness-v5`
> 状态：**4 个 commit 全部落地**（见下方"实施记录"）
> 目标：让模型在"已知独立"的情形下能并发发起多个工具调用，不破坏"按需而非贪婪"的策略判断
> 哲学：先修事实（framework）→ 再除虚构（prompt 错误声明）→ 再立判据（fan-out 规则）→ 再放约束（plan/search 同 turn）

## 实施记录

| Commit SHA | 描述 | 与计划的差异 |
|---|---|---|
| `2b1416d` | feat(harness): enable parallel tool execution via asyncio.gather | 严格按计划 |
| `8ccf6e2` | prompt: remove fabricated "discarded/ignored" warnings | 额外协调：worker `Tool-Use Guidelines` item 1 的悬空引用 `"see ... above"` 改为 `"Default to one tool call per turn"`，避免指向已被删除的段落 |
| `728fa25` | prompt: replace one-sided cost framing with decision tables | 额外协调：main `plan_guidance §Execution Sequence` 从单数描述（"Call the worker"）扩展为支持 N-fan-out 表述，否则与新 Budget 表格冲突 |
| `4a7e568` | prompt(worker): allow edit_plan + next search to share one turn | 额外同步改：worker `Task Strategy` item 3 也写了相同的分轮约束，一并放开 |

**关键差异共性**：每个 prompt commit 都发现了"配套段落"也有相同硬约束的情况——只改主段不改配套会让 prompt 自相矛盾。所以最小变更原则在 prompt 层往往意味着"一组语义相关的段落一起改"，不是"只改最显眼的一处"。

---

---

## 一、问题陈述

### Prompt 声明与代码行为不符

Main prompt（`prompt_outer_deep_research.yaml:170-172`）告诉模型：

> "only the first call executes; all subsequent calls in the same response are **discarded** and the results you assumed are wrong."

Worker prompt（`prompt_worker_deep_research.yaml:98`）告诉模型：

> "A second tool call in the same turn **will not execute — the environment ignores it**."

但代码的真实行为是：

- `parse_llm_response_for_tool_calls`（`miroflow/utils/parsing_utils.py:593`）用 `re.findall` 收集**所有** `<use_mcp_tool>` 标签
- `iterative_agent_with_rollback.py:184` 把它当 list 处理（`len(tool_and_sub_agent_calls)`）
- `execute_tool_calls_batch`（`miroflow/tool/manager.py:626-660`）会**全部执行**，但是 `for ... await ...` **严格串行**

从来不存在"second call 被丢弃"的事实。多 tool_call 全部会跑，只是串行。Prompt 是在用一个**虚构的失败模式**吓退模型。

### 成本先验的双重代价

即便修正虚构声明，prompt 里还有一系列"用尽可能少的 call"修辞（main:31 / main:46 / main:219），它们：

1. 削掉了模型的策略判断空间（独立维度也只能串行）
2. 过度内化成本 → 模型呈现"高比例单 worker"的行为时，无法区分"真的判断够了"还是"被成本劝退"
3. 判据缺位 → 模型只能按"少花总是对的"行事

---

## 二、4-commit 实施计划

### Commit 1: Framework 真并发（F1）

#### 失败证据
`manager.py:545-567` 的 `execute_tool_calls_batch` 函数签名叫 batch，但内部是 `for ... await ...` 严格串行。
- worker 即使在某一 turn 产出 3 个独立 search，墙钟也是 3× 单次时间
- 当前看不到这种情况是因为 prompt 禁止——下一个 commit 会放开

#### 根因
"伪 batch" 实现。整条调用链（解析→agent loop→manager）只有最后一步阻塞。

#### 接口设计
`miroflow/tool/manager.py`:

```python
async def execute_tool_calls_batch(
    self,
    tool_calls: tuple,
    max_tool_calls: int = 10,
    parallel: bool | None = None,
) -> tuple[list[tuple[str, dict]], bool]:
    if len(tool_calls) > max_tool_calls:
        tool_calls = tool_calls[:max_tool_calls]
        exceeded = True
    else:
        exceeded = False

    use_parallel = self.parallel_execution if parallel is None else parallel

    if use_parallel and len(tool_calls) > 1:
        results_unordered = await asyncio.gather(
            *[self._execute_one_safe(tc) for tc in tool_calls]
        )
        results = list(zip([tc["id"] for tc in tool_calls], results_unordered))
    else:
        results = []
        for tc in tool_calls:
            results.append((tc["id"], await self._execute_one_safe(tc)))

    return results, exceeded
```

把现有 try/except 逻辑抽成 `_execute_one_safe(tool_call)`，保持错误转 dict 的兜底语义。

#### Config flag
`config/agent_multi_deep_research.yaml` 顶层加：

```yaml
tool_execution:
  parallel: ${oc.env:PARALLEL_TOOL_EXECUTION,true}
```

`ToolManager.__init__` 读这个，传给 `execute_tool_calls_batch`。环境变量 `PARALLEL_TOOL_EXECUTION=false` 可即时回退串行。

#### 验证
- 单测：同 turn 3 个 mock tool（每个 sleep 1s），并发 ≤1.2s 通过；串行 ≥3s
- 集成：故意让 prompt 在某 turn 发出 2 个 search，比较 latency
- 安全性：plan_manager 已有 filelock，2 个 plan op 并发不会损坏 plan.json

#### 风险
| 风险 | 缓解 |
|---|---|
| MCP subprocess 同时被多请求触发 race | 每个 MCP server 自己有 session，本来就是 async |
| Plan_manager 文件锁竞争延迟 | filelock 阻塞 < ms 级；长期 D3 修 in-process |
| 工具并发耗尽外部 quota | `max_tool_calls=10` 已有上限；P2 prompt 会进一步引导节制 |

---

### Commit 2: 删除虚构后果声明（P1）

#### 失败证据
- `prompt_outer_deep_research.yaml:170-172` 声称 "subsequent calls in the same response are discarded"
- `prompt_worker_deep_research.yaml:98` 声称 "A second tool call ... environment ignores it"

两条都与 manager.py 真实行为不符（即使 Commit 1 之前也不符——之前是"全部串行执行"而非"丢弃"）。

#### 根因
用 framework 限制的修辞作为"成本"杠杆。可能历史上有过 framework 真的丢弃的版本（待确认 git history），但当前不成立。

#### 改动（仅删除，不引入新引导）
**Main prompt** line 164-174 改为：

```yaml
basic_system_prompt: |
  # Execution Environment

  You are operating inside a turn-based loop:
  - Each turn: you reason, then issue tool calls
  - Tool results arrive as your next input
  - You cannot pre-compute future turns — each turn depends on what actually happened

  All multi-step workflows described in this prompt execute across multiple turns, never within one turn.
```

**Worker prompt** line 93-100 同样：删除 "at most ONE tool call" / "second ... ignored" 三行，保留 "turn-based loop" / "results arrive next turn" / "multi-step across turns"。

#### 验证（观测点 A）
跑 5 个现有典型任务的 baseline，记录 `tool_calls_per_turn` 分布。预期：删除前后基本一致，因为模型已经习惯了单 tool_call；只是不再被错误信息抑制。

#### 风险
- 模型可能立刻开始尝试多 tool_call → 这正是我们想观察的现象
- 若引发模型行为不稳，由 Commit 4 之前的 plan/search 分轮约束（worker:77）兜底

---

### Commit 3: 成本先验软化 + 表格判据（P2）

#### 失败证据
`prompt_outer_deep_research.yaml:46` "More calls are not better — they are a cost" + line 31 "use as few calls as needed" 单方面强调节省，没有给出"什么时候花更多是对的"的判据。

用户反馈："强调成本会让模型保守，主 agent 是被劝退的还是真的判断够了无法区分"。

#### 根因
软先验缺判据 → 模型只能默认保守，无法做权衡。

#### 改动 1：Worker §Tool-Use Guidelines 加入 fan-out 判据表

替换 `prompt_worker_deep_research.yaml:163-175`：

```yaml
## Tool-Use Guidelines

Each tool call costs an LLM round-trip. Be deliberate about whether to call one tool or several in a single turn.

Use this decision table:

| Situation | What to issue |
|---|---|
| Next search depends on this result (exploratory) | One tool call this turn |
| You already know N distinct, fully-specified queries and they won't inform each other | All N tool calls in this turn |
| You found K promising URLs in the last search and want their full content | All K scrape calls in this turn |
| You're hedging "in case one fails" | One tool call this turn (hedging is not a valid reason) |
| A plan update and an independent search don't depend on each other | Issue both in this turn |

Default: one tool call per turn for exploratory searches. Fan out only when the queries are already known and independent — not as a way to "be thorough" or to cover more ground faster.
```

#### 改动 2：Main §Budget 加入"何时花更多 worker call"判据

替换 `prompt_outer_deep_research.yaml:29-31`：

```yaml
## Budget

You may call the worker agent at most **{{ max_worker_calls }} times**.

How to decide how many calls to use:

| Situation | Number of worker calls |
|---|---|
| Single factual lookup; answer is likely directly retrievable | 1 |
| Multi-dimensional question, dimensions are not independent (each informs the next) | 1 broad, then follow up only if active coverage check finds gaps |
| Multi-dimensional question with N clearly independent sub-dimensions | N parallel worker calls in one turn |
| First call returned partial / cut-short / clear factual conflict | Follow-up targeted at the gap |
| First call covered everything the question asks | Stop at 1, proceed to synthesis |

A worker call is justified by an unaddressed dimension of the original question, not by the desire to "be thorough" or to use up budget.
```

注意第三行：**多个 worker call 可以在同一 turn 发出**——这要求 Commit 1 的并发 framework + Commit 2 的解除虚构声明都已就绪。

#### 改动 3：删除单方面成本修辞

- main:46 "More calls are not better — they are a cost." 保留前半 "More calls are not better"，删掉后半
- main:31 "use as few calls as needed" 改为 "use the right number of calls based on the table below"

#### 验证（观测点 B）
再跑同 5 个任务，对比指标：
- `tool_calls_per_turn` 分布（独立维度时是否出现 >1）
- `worker_calls_per_task` 分布（多维度任务是否出现 >1 且 fan-out）
- 任务总时长
- 最终答案质量（人工评分 or 与 baseline 对比）

通过条件：质量不降 + 速度有提升（哪怕只有部分任务受益）。

#### 风险
| 风险 | 缓解 |
|---|---|
| 模型把"独立"判断错（其实有依赖） | 表格里给反例："hedging is not a valid reason"；观测 B 识别错误案例 |
| 模型滥用 fan-out 一次发 10 个 | `max_tool_calls=10` 硬上限；MetricsMiddleware 报警 `tool_calls_per_turn > 5` |
| 表格让 prompt 变长 → token + cache miss | 控制在 ~10 行；与删除的虚构段落基本抵消 |

---

### Commit 4: 放开 plan/search 同 turn（P3）

#### 失败证据
`prompt_worker_deep_research.yaml:69-77` 强制 search turn 和 update turn 分开。一次 worker 任务平均 4-6 个 search → 4-6 个 update → 净增 4-6 个 turn。

#### 根因
Plan update 和接下来的 search 大多互不依赖（update 只是记账）。强制分轮纯属浪费。

#### 改动
替换 worker plan_guidance 的 "Turn sequence" 段：

```yaml
**Turn sequence:**
- **Turn 1** — one `edit_plan(add)` call to register initial search angles (at most 4).
- **Subsequent turns** — issue your next search; if you also need to record results
  from the previous search (mark done / cancel / add), include that `edit_plan` call
  in the same turn. They run concurrently and don't depend on each other.
- **Final turn before report** — one `edit_plan` cleanup call to cancel or delete any
  sub-items you will not investigate.
```

#### 验证（观测点 C）
同 5 个任务再跑一遍。期望指标：worker 平均 turn 数下降 30%+。质量应不受影响（plan 状态最终一致）。

#### 风险
- 极少数情况下，模型把 update 写错（如把上一搜索的 cancel 和本搜索的 add 混淆）→ Plan 状态可能短暂不一致，但每个 update 是独立 op，最终落盘是确定的

---

## 三、全局观测增强（与 Commit 1 同步落地）

`miroflow/middleware/metrics.py` 加几个指标：

```python
# 在 after_tool_calls_batch hook 中
state = self._state(session)
if tool_calls:
    state["tool_calls_per_turn"].append(len(tool_calls))

# 在 on_run_end 中输出
dist = state["tool_calls_per_turn"]
if dist:
    logger.info(
        f"tool_calls_per_turn: turns_with_calls={len(dist)} "
        f"mean_width={sum(dist)/len(dist):.2f} max_width={max(dist)}"
    )
logger.info(f"total_turns={state['turn_count']}")
```

这是 A/B 对照的核心数据来源。

---

## 四、落地节奏

| Stage | Commit | 状态 |
|---|---|---|
| Stage 1 | `2b1416d` framework + flag + metrics | ✅ 已落地（表面行为无变化，仅打开通道） |
| Stage 2 | `8ccf6e2` 删虚构声明 | ✅ 已落地（观测点 A） |
| Stage 3 | `728fa25` 表格判据 | ✅ 已落地（观测点 B） |
| Stage 4 | `4a7e568` plan/search 同 turn | ✅ 已落地（观测点 C） |
| Stage 5 | baseline 对照 | ⬜ 待跑 |

回滚路径：
- 软回退 Stage 1：环境变量 `PARALLEL_TOOL_EXECUTION=false` 强制串行
- 硬回退任意 stage：`git revert <SHA>` 单独可逆
- baseline 锚点：Stage 1 之前最后一个 commit `fc2a126`

---

## 五、设计原则

1. **观测先于优化** — 每个改动都伴随可观测指标，不靠"感觉变快了"判断
2. **最小变更** — 4 个 commit 互不耦合，可单独 revert
3. **修事实 → 除虚构 → 立判据 → 放约束** — 不混合多种意图于单 commit
4. **保留模型判断空间** — 用判据表替代硬规则，让模型仍能自主决策
5. **prompt 改动需扫配套段落** — 一处硬约束在 prompt 中往往出现 2-3 处（如 task_guidance 摘要、Tool-Use Guidelines、plan_guidance Execution Sequence），改单处会引入自相矛盾

---

## 六、验证手段总览

| 信号 | 来源 | 用途 |
|---|---|---|
| `tool_calls_per_turn` 分布 | `MetricsMiddleware.on_run_end` 日志 | 检测 worker 内是否出现 fan-out（width>1） |
| `total_turns` | 同上 | 衡量 Commit 4 的 turn 节省幅度 |
| `worker_calls_per_task` | 同上（`agent-worker::execute_subtask` 计数） | 衡量主 agent 是否在多维独立场景 fan-out |
| 单测 `tests/tool/test_parallel_tool_execution.py` | `pytest` | 守护 framework 的并发/串行/错误隔离/顺序保持 |
| Plan 一致性 | 任务后 `plan.json` | Commit 4 后 plan 状态应与改前一致 |

完整 baseline 对照建议覆盖 5 个任务：① 单事实查找 ② 多维独立 ③ 多维依赖 ④ 已知会触发截断 ⑤ 含冲突信息源。
