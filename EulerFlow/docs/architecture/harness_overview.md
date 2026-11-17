# EulerFlow Harness 鸟瞰概括

> 一页看清整个 harness 的分层、数据流与**实际激活状态**。
> 详尽设计见 [harness.md](harness.md)（7 层 + Middleware + Plan + Context）、[deep_research.md](deep_research.md)（双层编排）、[../design/](../design/)（并发 / Session Pool 等专题）。
> 本文是"地图"，不是"说明书"——重点回答三个问题：**有哪些层 / 一条 task 怎么流过它们 / 现在到底哪些开着哪些没开**。

---

## 一、一句话哲学

> 模型权重固定，**harness 是可工程化的变量**。每一层都是一个可独立干预的旋钮，同一个失败 pattern 可以从任意层修复。

干预深度由浅到深分 7 层（advisory → 执行 → 持久），外加若干横切子系统。

---

## 二、分层栈（从浅到深）

```
┌─ L1 System Prompt ────────  行为规则 / 角色 / 工作流（改 yaml）
│  L2 Tool Description ──────  LLM 看到的工具元信息（yaml override）
├─ L3 Tool Implementation ──  真实工具能力（MCP server 子进程）
│  L4 Middleware ───────────  执行管道强制拦截（agent 绕不过）
│  L5 Skill ────────────────  按需加载的知识包
│  L6 Sub-Agent ────────────  隔离上下文的委托执行
└─ L7 Long-Term Memory ─────  跨 session 持久记忆

横切：Context 管理 │ Plan 系统 │ LLM/采样 │ IO/Answer │ 编排/Eval
```

---

## 三、一条 task 的执行流（双层编排主力配置）

```
task question
   │
   ▼
[InputMessageGenerator]  注入 max_worker_calls 预算 + 原始问题
   │
   ▼
main_agent (外循环, max_turns=30)
   │  每 turn:
   │   ① before_llm_call → PlanContextMiddleware 把 plan.json 快照注入 system_prompt
   │   ② LLM 出招（策略 / 派 worker / 维护顶层 plan）
   │   ③ after_model → Rollback / Duplicate 质量门
   │   ④ before_tool_calls →（预留 hook，当前 no-op）
   │   ⑤ 工具执行：plan-manager（同 turn 多调用并发）
   │              或 sub_agent 调用（ParallelWorkerMiddleware → 多 worker 并发）
   │
   ├──────────────► agent-worker (内循环, max_turns=50)  ← 伪装成 MCP 工具
   │                  │  search → scrape → reading 递进
   │                  │  自管子任务 plan（0.0 / 0.1 …）
   │                  │  ResultTruncation(20k) + keep_tool_result(15) 控 context
   │                  ▼
   │                [WorkerLastMessageExtractor]
   │                  正常完成 → 取最后 assistant 消息
   │                  超时(reached_limit) → 清理子 plan + 强制结构化 findings 报告
   │                  │
   │  ◄───────────────┘  只回传 summary 文本（非完整 history）
   │
   │   main 主动覆盖率检查 → 够了停 / 不够补派 worker
   ▼
[SummaryGenerator]  综合所有 worker 报告 → 最终答案
   │
   ▼
final answer（boxed / summary）
```

**两种并发粒度**（别混淆）：
- **同 turn 多 tool_call** 并发（`asyncio.gather`，如 plan_update + next_search）——L4 `tool_execution.parallel`
- **多 sub-agent** 并发（多 worker 实例）——L4 `ParallelWorkerMiddleware`

---

## 四、各层现状真相表

> ✅ 激活并按预期工作　⚠️ 部分生效 / 有坑　🟡 已实现但默认关 / 用不上　❌ 半成品 / 未实现

| 层 | 现状 | 真相（代码层面） |
|---|---|---|
| **L1 System Prompt** | ✅ | 三套 prompt，决策表 / scope-driven 停止 / 主动覆盖率检查 / budget 均落地 |
| **L2 Tool Description** | ⚠️ | `description_override` yaml 支持改描述不改码；但默认描述未针对刷榜调优 |
| **L3 Tool Implementation** | ✅ | serper + jina + reading + plan-manager + sandbox(E2B/Docker)；传输层有超时 + Session Pool |
| **L4 Middleware** | ✅ | 6 个 middleware 激活；但 `before_tool_calls` / `after_tool_call` 两个 hook **业务侧基本没用** |
| **L5 Skill** | ❌ | **半成品**：`execute_skill_command` 是 `NotImplementedError`，调用只注入 SKILL.md 正文、不真执行 |
| **L6 Sub-Agent** | ⚠️ | search-worker + compute-worker 平行；`return_ctx_key` 永远取默认（D1）；返回纯文本 summary |
| **L7 Long-Term Memory** | ❌ | 未实现 |

### 横切子系统现状

| 子系统 | 现状 | 真相 |
|---|---|---|
| **Context 管理** | ⚠️ | 文档写"三层"，实际**主动预检 `ensure_summary_context` 因 `max_context_length=-1` 整体失效**；worker 靠 `keep_tool_result=15` + `ResultTruncation(20k)`，main 完全裸奔；summary 只在撞模型上限被动触发 |
| **Plan 系统** | ⚠️ | `edit_plan` 批量 + filelock 并发安全；但仍是独立子进程 + 文件 IPC（D3） |
| **LLM / 采样** | ✅ | main / worker 同吃 `base_custom`（gpt-5.4，`reasoning_effort=medium`，单路采样，无投票） |
| **IO / Answer** | 🟡 | `SummaryGenerator` / `WorkerLastMessageExtractor` 激活；**failure-experience 重试链路已实现但被 `exceed_max_turn_summary=false` 关闭** |
| **MCP 传输层** | ⚠️🟡 | 超时兜底 ✅ 默认生效；Session Pool 长连接 🟡 已落地默认关（`MCP_USE_SESSION_POOL=0`） |

---

## 五、当前激活状态总账（刷榜前必读）

**真正在跑的能力**：双层编排 + plan 注入 + 同 turn 并发 + 多 worker 并发 + worker 端 context 控制 + Rollback/Duplicate 质量门 + 超时兜底。

**写了但没在跑 / 假的**：
- Context 主动预检（被 `max_context_length=-1` 短路）
- failure-experience 重试（被 `exceed_max_turn_summary=false` 关闭）
- Session Pool 长连接（默认关）
- Skill 执行（半成品，只能注入文本）
- `before_tool_calls` 拦截 hook（预留无业务）

**根本不存在**：Long-Term Memory、Evidence Buffer、verifier / critic / ensemble、多采样投票、多源搜索、多模态 / 附件工具。

---

## 六、已知债务索引

| 编号 | 债务 | 位置 |
|---|---|---|
| D1 | `return_ctx_key` 配置位置错误，永远取默认 | [harness.md §九](harness.md#九已知设计债务) |
| D3 | `plan_manager` 仍是独立子进程 + 文件 IPC | 同上 |
| D4 | Session Pool 无自动重连 | 同上 |
| — | Skill 执行能力未实现 | `miroflow/skill/manager.py` |
| — | Context 主动预检失效 | `config/llm/base_custom.yaml: max_context_length` |

---

## 七、延伸阅读

| 主题 | 文档 |
|---|---|
| 7 层 + Middleware + Plan + Context 详解 | [harness.md](harness.md) |
| **Phased 配置：框架持有流程、预算、检查、重试** | [phased_harness.md](phased_harness.md) |
| 双层 multi-agent 编排 + prompt 分工 | [deep_research.md](deep_research.md) |
| 工具串行化 → fan-out 解锁 | [../design/concurrent_tool_calls.md](../design/concurrent_tool_calls.md) |
| MCP 传输层可靠性 | [../design/mcp_session_pool.md](../design/mcp_session_pool.md) |
| Compute Sandbox（E2B / Docker） | [compute_sandbox_e2b.md](compute_sandbox_e2b.md) / [compute_sandbox_docker.md](compute_sandbox_docker.md) |
| **优化方向头脑风暴（只谈思想）** | [../design/harness_optimization_directions.md](../design/harness_optimization_directions.md) |
