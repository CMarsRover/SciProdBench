# Deep Research Worker Prompt — v5 改动说明

> 分支：`optimize/harness-v5`
> 前置：v4（scope-driven 停止 + WorkerLastMessageExtractor）+ 4-commit fan-out 解锁（`2b1416d` / `8ccf6e2` / `728fa25` / `4a7e568`）

---

## 背景

4-commit fan-out A/B 验证（CLSI/MDR 同任务对照）已经证明：worker turns 从 30 降到 10（-67%），cost 降 50%，wall clock 降 21%，质量持平。但反向验证暴露出**两类剩余的浪费**，与"独立维度并发"无关：

### 失败证据 1：单事实任务被过度拆解（DOI 验证）

让 worker 验证一个明确的 DOI claim（"X paper has DOI Y, published in Z"）：

- 实际 turns：8
- 创建 plan items：4 个子条目（每个对应一种"角度"）
- 实际需要：1 次 search + 1 次 scrape 即可完成

**根因**：v4 plan_guidance 写的是"at most 4 items"——这个数字在模型眼里**像是 target 而不是 cap**。Task Strategy 步骤 2 的措辞 `your first turn is one edit_plan call with add op` 把 plan 创建写成了无条件的第一步，没有为"用不到 plan"的简单子任务留出口。

### 失败证据 2：synthesis 阶段输出过长（CLSI 任务）

A/B 数据中 worker 总 turns 已经压到 10，但每个 worker 的 summarize 报告输出仍维持在 17K tokens 量级，主 agent 拿到 5 份这样的报告后 input cache 被打散（122K input / 50K cached = 41% 命中率），最终 GPT-5 synthesis 单次跑 8-15 分钟。

**根因**：summarize_prompt 的 Required Report Structure 段只规定了**结构**（哪些 section、什么顺序），没有规定**密度**（每个 section 长什么样、什么是冗余）。模型默认按照"研究报告"的常见风格写——长引用、方法学解释、scope 复述——这些对 orchestrator 没有信息价值，但每个 token 都要进 cache。

---

## 设计原则

两类问题都在 worker prompt 层修复，**不动 framework 代码**，符合"修事实 → 除虚构 → 立判据 → 放约束"哲学的延续：

1. **立判据**：把"用不用 plan、写多长"从模型的隐式默认改为显式 decision rule
2. **保护证据**：压缩措辞只针对方法学/复述/冗长引用，**不动 Conflicting Information / Research Gaps** —— 这两节是 orchestrator 不能 re-search 恢复的内容

---

## 改动一览

仅一个文件：`config/prompts/prompt_worker_deep_research.yaml`

### 1. `plan_guidance`（initial_user_text）插入 Subtask complexity assessment 段

在 "Turn sequence" 之前新增：

```markdown
**Subtask complexity assessment (do this FIRST):**

Before adding any plan items, classify the subtask:

| Subtask shape | Plan items needed |
|---|---|
| Single fact lookup (one DOI / date / author / count, or verifying one specific claim) | **0** — skip plan, issue 1-2 search/scrape calls directly |
| Single concept needing one or two sources to confirm | 0-1 |
| Question with 2-3 distinct sub-angles that don't overlap | 2-3 |
| Multi-dimensional question with clearly independent sub-angles | up to 4 |

The "at most 4" limit below is a **cap for genuinely multi-dimensional subtasks**, not a target.
For simple subtasks, fewer items (or zero) is correct. Adding plan items just to fill the cap
wastes turns on bookkeeping with no research value.
```

**作用**：把"是否需要 plan"显式化为 4 行决策表。0-item 路径有了正式名分，不再依赖模型自发判断。

### 2. `plan_guidance` 的 Turn sequence 加入 0-item 分支

每个 turn 都补上"如果你没有 plan items 就跳过 edit_plan"的明文：

- **Turn 1** — 加入 "if you assessed 0 items, start with your first search or scrape call directly"
- **Subsequent turns** — 加入 "If you are not tracking plan items for this subtask, skip the `edit_plan` part — just issue the search."
- **Final turn before report** — 加入 "If you registered no plan items, skip this turn."

**作用**：消除 v4 prompt 里 plan-related step 看起来"必须执行"的隐式压力。

### 3. `system_prompt` Task Strategy 步骤 2 重写为 complexity-aware

原文：

```
2. **If a "Plan item ID" is provided in your task context**: your **first turn** is one
   `edit_plan` call with `add` op and `parent_id=<your item ID>`, registering your initial
   search angles (at most 4, broad strokes only). Your **second turn** begins your first
   search.
```

改为：

```
2. **If a "Plan item ID" is provided in your task context**: first classify the subtask
   by complexity (see "Subtask complexity assessment" in the Research Plan section below).
   For genuinely multi-dimensional subtasks, your **first turn** is one `edit_plan` call
   with `add` op and `parent_id=<your item ID>`, registering your initial search angles
   (at most 4, broad strokes only). For single-fact or single-source subtasks (e.g., look
   up one DOI, one date, one author), do not add plan items — go directly to your first
   search and skip plan tracking entirely for this subtask.
```

**作用**：与 plan_guidance 的复杂度表互为引用，避免出现"prompt 主流程要求 add，下面表格说不要 add"的自相矛盾。

### 4. `summarize_prompt` 插入 Output Style 段

在 Required Report Structure 之前新增：

```markdown
## Output Style

Aim for an information-dense report. Length should match the assigned scope's evidence content.
Compress aggressively where compressing does not lose evidence; never compress evidence itself.

- **Research Scope**: 1-2 sentences. Do not restate the original question or the orchestrator's instructions.
- **Key Findings**: One entry per distinct claim. Include only the specifics needed for follow-up — numbers, conditions, source anchors, dates. Skip methodology lectures, generic background, and verbatim long quotes (use brief quote anchors with `[[n]]` instead). Keep all distinct findings even if you have 10+; cut verbosity, never evidence.
- **Conflicting Information**: Do NOT compress this section. Present each conflict in full with both sides cited — this is information the orchestrator cannot recover by re-searching.
- **Unverified Claims**: Be specific. "X (cited only in [[n]], not corroborated elsewhere)" rather than "some claims are unverified".
- **Research Gaps**: One per uncovered dimension of the original question. Specific enough that the orchestrator could phrase a follow-up subtask query directly from the gap text.
- **References**: All cited sources, no commentary.

Avoid: verbose scope restatements, "this is a complex topic" framing, methodology tutorials, redundant context repeated across sections.
```

**作用**：把"长度合理"从一句话扩成 6 条具体规则。每条规则锁定**一种典型冗余形式**（复述、长引用、方法学、冗余 context），并显式标注 Conflicting Information / Research Gaps 为不可压缩节点。

### 关于"动态注入 vs static prompt"的讨论

用户在讨论中提出过：summarize_prompt 是 synthesis 阶段才用的，内容如果一直挂在 system_prompt 里就是 token 浪费，应该用 push-mode skill 在最后一步前才注入。

**核实结论**：summarize_prompt 在当前实现中**已经是 phase-gated** 的——只在 `WorkerLastMessageExtractor` 触发 reached_limit 路径或 `SummaryGenerator.render_prompt("summarize_prompt", ...)` 调用时渲染，**不在 system_prompt 里**。所以 Edit 4 放在 summarize_prompt 是已经最优的位置。

**真正的 push-mode 场景**是 Edit 1-3——它们位于 plan_guidance 和 system_prompt 内部，每轮都在 cache 里。这部分作为 **D4 设计债务** 留给后续：用 PhaseAwarePromptMiddleware 把 plan_guidance 拆成"early phase 注入 / late phase 替换"。本次先不做。

---

## 行为变化对比

| 场景 | v4 | v5 |
|------|----|----|
| 单事实子任务（DOI/date/author 验证） | 习惯创建 4 个 plan items | 显式跳过 plan，直接 1-2 次 search/scrape |
| 多维独立子任务 | 创建 ≤4 plan items | 同左（无变化） |
| Task Strategy 步骤 2 | 无条件 first turn = edit_plan add | 先做复杂度判断；简单任务直接 search |
| Summarize 报告 Key Findings | 长引用 + 方法学解释常见 | 引用替换为 `[[n]]` 锚点；只保留可执行 specifics |
| Summarize 报告 Conflicting Information | 无压缩保护 | **明确标注：do NOT compress** |
| Summarize 报告平均长度（CLSI 量级任务） | ~17K tokens | 预期 8-10K（待验证） |

---

## 为什么不加硬 token 上限

讨论早期版本提议过 `Total ≤ 4000 tokens, Key Findings ≤ 250 tokens each`，被否决。原因：

1. **任务 scope 差异巨大**：单事实任务 1K 就够了，多冲突的争议性话题 8-12K 才放得下证据。一刀切的 token 上限要么把简单任务撑大、要么把复杂任务砍残。
2. **会引导模型"删证据凑长度"**：硬限制下，模型会在 Conflicting Information 这种压缩成本最高的段落上动刀，正是我们最不想发生的情况。
3. **判据已经够细**：每个 section 给了"留什么、删什么"的具体指令；模型能据此自适应，不需要数字红线。

替代方案：监控 summarize 报告平均长度（指标 to add）。如果发现某些任务类型仍然超长，再针对该类型加 prompt 引导。

---

## 验证计划

| 任务类型 | 期望信号 | 验证方式 |
|---|---|---|
| 单事实查找（DOI/date/author 验证） | total_turns ≤ 4；plan items = 0；external calls ≤ 3 | 跑 1 个 DOI 验证子任务，看 plan.json 和 turn 计数 |
| 多维独立（CLSI/MDR 量级） | plan items ≈ 4；mean_width 维持 ~2.3；summarize 输出降到 8-10K | 重跑 CLSI 任务 A/B 对照 |
| 多维依赖（dimensions inform each other） | 主 agent 不 fan-out N workers，复杂度仍旧 1 broad → 1 follow-up | 用户提供任务跑 1 次确认 |

通过条件：质量不降；DOI 任务 turns 大幅下降；CLSI synthesis 时间下降（17K → 10K 报告输入意味着主 agent input 从 122K 降到约 100K，cache 命中率回升）。

---

## 落地节奏

| Stage | Commit | 状态 |
|---|---|---|
| Stage 1-4 | 4-commit fan-out 解锁 | ✅ 已落地 |
| Stage 5 | v5 worker prompt（本文） | ✅ 已落地 |
| Stage 6 | DOI 验证 + CLSI 重跑对照 | ⬜ 待跑 |
| Stage 7 | PhaseAwarePromptMiddleware（D4） | ⬜ 设计阶段 |

回滚路径：单 commit `git revert` 即可，与 v4 行为完全兼容（v5 是 superset of v4，没有改 plan schema、没有改 framework 接口）。

---

## 关联文档

- v4 设计：[`docs/changes/changes_deep_research_v4.md`](changes_deep_research_v4.md)
- 4-commit 并发实施：[`docs/design_concurrent_tool_calls.md`](../design_concurrent_tool_calls.md)
- 7 层架构：[`docs/harness_architecture.md`](../harness_architecture.md)
