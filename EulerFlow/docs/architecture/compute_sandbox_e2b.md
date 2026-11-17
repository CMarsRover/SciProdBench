# Deep Research × E2B Sandbox 集成设计

> 在现有两层 multi-agent 深度研究架构（见 [deep_research.md](deep_research.md)）之上,
> 引入 sandbox 计算能力,使 agent 既能搜文献也能跑代码 / 做数据分析 / 数值验证。
> 设计原则:与原 search-only 配置完全平行,零侵入,通过新 yaml 启用。

---

## 1. 设计目标与边界

### 目标
- 让 deep research 多一条 **「verify-by-compute」** 的腿:不仅查文献,也能跑代码自证或自反驳
- 支持 **科学计算 + 数据分析** 两类核心场景(物理/化学/数学公式核对 + 金融/经济/生信数据分析)
- 跨 worker 数据共享:数据集下载一次、模型 fit 一次,后续 worker 直接读

### 非目标(本期不做)
- 多学科沙盒模板分流(单学科起步,留 `subject` 维度未来扩展)
- 跨 worker 类型同 turn fan-out(K2 约束,先硬禁)
- 给 main agent 直接执行代码的能力(只 create,不 run)

### 与原配置的关系
**完全平行,零侵入**:

| 文件 | 状态 |
|---|---|
| `config/agent_multi_deep_research.yaml` | 未修改 |
| `config/prompts/prompt_outer_deep_research.yaml` | 未修改 |
| `config/prompts/prompt_worker_deep_research.yaml` | 未修改(compute 配置直接复用) |
| `config/agent_multi_deep_research_compute.yaml` | **新增** |
| `config/prompts/prompt_outer_deep_research_compute.yaml` | **新增** |
| `config/prompts/prompt_compute_worker.yaml` | **新增** |
| `miroflow/*.py` 任何代码 | 未修改 |

原 search-only 路径行为完全不变。新能力通过指向新 yaml 启用。

---

## 2. 架构

```
main_agent (max_turns=40, plan-manager + create_sandbox-only)
  │
  ├─ agent-worker  (search worker, max_turns=50)        ← 完全复用现有
  │    tools: serper + jina + reading + plan-manager
  │    prompt: prompt_worker_deep_research.yaml
  │    output_processor: WorkerLastMessageExtractor
  │
  └─ compute-worker (新增, max_turns=50)
       tools: code-sandbox(无 create) + serper + plan-manager
       prompt: prompt_compute_worker.yaml
       output_processor: WorkerLastMessageExtractor  ← 复用,无需新 extractor
```

### Sub-agent 命名(server_name)
- `agent-worker::execute_subtask` — 搜文献
- `compute-worker::execute_subtask` — 跑代码

### Plan 共享
两类 worker 共用同一份 `plan.json`。Plan 顶层条目描述「研究目标」(angle),
**不标 worker 类型** —— dispatch 选择在 main agent 调用时即时决定,
让 main 保留按场景切换的灵活性。

Worker 创建的子条目(0.0, 0.1, ...)统一是「研究日志」,与 v4 worker 哲学一致。

---

## 3. 核心决策矩阵

| # | 决策点 | 选择 | 理由 |
|---|---|---|---|
| A2 | Worker 类型 | search-worker + compute-worker 平行 | 职责清晰,可独立调优;main 按场景 dispatch |
| B  | 多学科 | 单学科起步,code 留 `subject` 维度 | YAGNI;先验证架构,再做模板分流 |
| E2 | compute-worker 是否带 search | 带 `google_search` 单工具,**不带 jina/reading** | 「需要查一个常数/schema」是高频小动作,独立派 search-worker 杀鸡用牛刀;但禁止退化为搜索 worker |
| F2 | Sandbox 生命周期 | main 持有,任务级共享池(单沙盒) | 跨 worker 复用数据集/模型;F1 每次重建数据下载浪费太大 |
| H1 | Sandbox 创建权 | 只 main 能 `create_sandbox` | 严格 1 沙盒/任务,防 worker hallucination 多次创建 |
| I3 | Plan 不标 worker 类型 | 顶层条目只描述目标 | 给 main 现场切换 worker 的自由度 |
| J1 | 报告内嵌 code | 短片段直接嵌入,长产物 `[artifact:filename]` | 关键证据可追溯,长 code 不污染 context |
| K2 | 跨 worker 同 turn fan-out | **默认禁**,留 `{{ allow_cross_worker_parallel }}` 模板开关 | 先跑通基础路径,稳定后再开 |
| L1 | compute-worker 错误处理 | 自治 retry,失败如实写报告 | 对称于 search-worker 的 Research Gaps |

---

## 4. Sandbox 生命周期

### 状态机

```
[任务开始]
    ↓
[main 评估问题,判断是否需要 compute]
    ↓
    ├─ 不需要(纯 search 任务)         → 沙盒永不创建,与原 search-only 路径等价
    └─ 需要(检测到 compute 信号)
           ↓
       [第一次需要 compute 的 turn]
           ↓
       create_sandbox()
           ↓
       parse "Sandbox created with sandbox_id: <ID>" 字符串提取 ID
           ↓
       下一 turn: edit_plan(update, notes="sandbox_id=<ID>") + dispatch compute-worker
       (同 turn 并行,因 plan update 与 worker call 无依赖)
           ↓
       [后续所有 compute-worker call 复用同一 sandbox_id]
           ↓
       [任务结束,沙盒由 E2B 按 timeout 自动回收]
```

### sandbox_id 的传递路径

```
create_sandbox 返回 "Sandbox created with sandbox_id: xxx"
    ↓ main agent parse
plan item notes: "sandbox_id=xxx"
    ↓ 通过 PlanContextMiddleware 注入到 main 的下一轮 system_prompt
    ↓ main 在 dispatch compute-worker 时把 ID 嵌入 subtask 文本
compute-worker 任务描述中包含 "sandbox_id=xxx"
    ↓ compute-worker prompt 强制要求复用,不允许 create
所有 sandbox 工具调用都带这个 sandbox_id
```

### 跨 worker 数据共享约定

`/home/user/task_<plan_item_id>/` 子目录命名规约:
- 每个 compute-worker call 在自己的 plan item ID 下建独立子目录
- 输出 (CSV, plot, model weights) 持久化为文件
- 在报告 Artifacts 段标 `[artifact:/home/user/task_<id>/<filename>]`
- 后续 compute-worker 可以直接读这些文件(无需重新下载/重新拟合)

---

## 5. 工具隔离(`tool_blacklist`)

**不写新 MCP server,不拆 tool yaml** —— 用现有 `tool_blacklist` 机制做硬隔离。

### main_agent 的工具与隔离

挂载 `tool-code-sandbox.yaml` 全套,blacklist 屏蔽除 `create_sandbox` 之外的:
```yaml
tool_blacklist:
  - { server: "tool-code-sandbox", tool: "run_command" }
  - { server: "tool-code-sandbox", tool: "run_python_code" }
  - { server: "tool-code-sandbox", tool: "upload_file_from_local_to_sandbox" }
  - { server: "tool-code-sandbox", tool: "download_file_from_internet_to_sandbox" }
  - { server: "tool-code-sandbox", tool: "download_file_from_sandbox_to_local" }
```

结果:main 只能 create,不能 run / upload / download。**orchestrator 不能变成 worker**。

### compute-worker 的工具与隔离

挂载 `tool-code-sandbox.yaml` 全套,blacklist 屏蔽 `create_sandbox`:
```yaml
tool_blacklist:
  - { server: "tool-code-sandbox", tool: "create_sandbox" }
```

结果:compute-worker 只能复用 main 创建的沙盒,**不能再开第二个**。

### 为什么不用 jina-scrape / reading?
- E2 决策:compute-worker 的搜索能力刻意保持轻量(`google_search` 单工具)
- 防退化:加 jina/reading 后 compute-worker 倾向于做长文献综述,而非快速查事实

---

## 6. Prompt 体系

### `prompt_compute_worker.yaml`(新)

与 `prompt_worker_deep_research.yaml` 同构,关键差异:

| 段 | 差异 |
|---|---|
| `task_guidance` | Compute Strategy 替代 Search Strategy:plan → acquire inputs → iterate small steps → sanity check → minimal search if needed |
| `plan_guidance` | 复杂度表换成 compute 维度(单一闭式 / 单步分析 / 多步 pipeline / N 个独立计算) |
| `system_prompt.task_strategy` | 「禁止 create_sandbox」明确写入,sandbox_id 复用规则 |
| `system_prompt.tool_chain` | download → run_python → run_command → upload → download_to_local 的递进 |
| `summarize_prompt` | **完全新写**:7 段 Computation Report |

### `summarize_prompt` 报告结构(7 段)

```
## Computation Scope     ← 本次算了什么(不重复原问题)
## Method                ← 算法/库/关键参数/数据源
## Results               ← 数值结果 + 内嵌短 code (≤30 行) 或 [artifact:path]
## Sanity Checks         ← 二次验证(替代方法/量纲/数量级),通过与否
## Limitations           ← 假设、样本量、参数默认、未做的检查
## Artifacts             ← /home/user/task_<id>/<filename> + 用途
## Open Questions        ← 未完成的计算角度,可派后续 call
```

**不写 Conclusion** —— 综合归 main agent。

### `prompt_outer_deep_research_compute.yaml`(新)

在原 outer prompt 基础上加 4 块:

#### (a) Two Worker Types 段
明确两个 sub-agent 的 server_name + 用途分工。

#### (b) Decision Signals 表
7 行表,把「sub-question 的信号词」映射到「推荐 worker」:

| 信号 | 推荐 worker |
|---|---|
| "文献说"/"谁首次声称"/"最新数据" | Search |
| "声称值是否正确"/"公式 F 给出 Z"/"数值再推导" | Compute |
| "数据集 D 的分布/相关/趋势" | Search 定位 D → Compute 分析 |
| "两篇论文报告不同数字,哪个对" | Search 双取 → Compute 独立再推 |
| "画图/可视化/制表支撑结论" | Compute |
| "定义/解释/对比观点" | Search |
| "方法 M 在数据 D 上是否产生效应 E" | Compute |

#### (c) Budget 决策表 + K2 约束
6 行决策,明确 **同 turn 只能一种 worker 类型** (K2):
- 同类型 N 个独立维度 → N call 并行
- 跨类型(部分 search + 部分 compute)→ 分 turn 串行
- 未来要开放跨类型 fan-out 时,InputMessageGenerator 加 `allow_cross_worker_parallel` 即可,prompt 模板位已留好

#### (d) Sandbox Lifecycle 段
四步工作流:create → parse → 写 plan notes → subtask 传递。
明确「Compute-first 启动」需要的 2.5-turn 序列:
- Response 1: init plan
- Response 2: 仅 `create_sandbox`(此 turn 不 dispatch worker)
- Response 2.5: `edit_plan(update, notes="sandbox_id=...")` + dispatch compute worker(同 turn 并发)
- Response 3: 评估 + close

---

## 7. YAML 装配要点

### `agent_multi_deep_research_compute.yaml` 的关键参数

| 参数 | 值 | 说明 |
|---|---|---|
| `main_agent.max_turns` | 40 | 原 30 + sandbox 生命周期 3-turn 启动 + 双 worker 评估开销 |
| `compute-worker.max_turns` | 50 | 与 search-worker 同 |
| `main_agent.tools` | `plan-manager` + `code-sandbox`(blacklist 后只剩 create_sandbox) | |
| `compute-worker.tools` | `code-sandbox`(blacklist 后无 create_sandbox) + `serper-search` + `plan-manager` | |
| `compute-worker.keep_tool_result` | 15 | 与 search-worker 同,防 context 膨胀 |
| `compute-worker.middleware` | PlanContext + Rollback + DuplicateDetection + ResultTruncation + Metrics | 与 search-worker 同 |
| `sub_agents` | `agent-worker` + `compute-worker` | dict 双 key |
| `input-message-generator.max_worker_calls` | 4 | 总预算(search + compute 合计) |

### 为什么不需要写新代码

| 原计划新增 | 实际处理 | 原因 |
|---|---|---|
| `code_sandbox_main.py`(只暴露 create) | 不需要 | `tool_blacklist` 已实现工具级隔离 |
| `tool-code-sandbox-main.yaml` / `tool-code-sandbox-compute.yaml` | 不需要 | 同上 |
| `ComputeWorkerExtractor` | 不需要 | `WorkerLastMessageExtractor` 通过 prompt_manager 渲染对应 prompt 文件的 `summarize_prompt`,自动适配 |
| `code_sandbox.py` 加 `EXPOSED_TOOLS` env var | 不需要 | blacklist 比 env-var 更声明式,粒度也对 |
| InputMessageGenerator 加 `allow_cross_worker_parallel` 参数 | 暂不需要 | Jinja2 `is defined` 在缺变量时返回 False,模板位预留即可,未来真要开启时再改 |

**净改动:3 个新文件,0 行代码修改。**

---

## 8. 验证计划(3 阶段)

### 阶段 1 — 纯 search 路径(回归测试)
**题目示例**:
> 列出 2024 年 FDA 批准的所有 CRISPR-Cas9 基因疗法的适应症、批准日期、申办方,以及当前已知的关键不良反应。

**期望观察**:
- `create_sandbox` 调用次数:**0**
- `compute-worker::execute_subtask` 调用次数:**0**
- plan.json 中 notes 无 `sandbox_id=`
- 等价于原 `agent_multi_deep_research.yaml` 行为

**失败信号**:main 试图在无 compute 信号下创建沙盒 → Decision Signals 表设计有问题。

### 阶段 2 — 纯 compute 路径(沙盒生命周期)
**题目示例**:
> 用 SymPy 求二阶常微分方程 `y'' + 2y' + 5y = e^(-x)·sin(2x)` 的通解;
> 对得到的通解做数值代入验证(在 x ∈ [0, 5] 的 5 个采样点上代回原方程,给出残差量级)。

**期望观察**:
- `create_sandbox` 调用次数:**1**(仅一次)
- `agent-worker::execute_subtask` 调用次数:**0**
- plan.json 中至少一个 item 的 notes 含 `sandbox_id=`
- compute-worker 的 subtask 文本包含 `sandbox_id=xxx`
- compute-worker 报告含 7 段结构

**失败信号**:
- create_sandbox 被调用多次 → main prompt 沙盒生命周期段表述不清
- compute-worker 尝试 create_sandbox → 应被 blacklist 拦截,但若 prompt 让模型反复尝试也不健康

### 阶段 3 — 混合路径(dispatch 切换 + 跨 worker 数据共享)
**题目示例**:
> 找到 IEA 或 EDGAR 数据库中中国与美国 2015-2023 年的年度 CO2 排放数据(公开 CSV/JSON URL),
> 下载到 sandbox 后用 pandas 计算两国年均增长率,
> 并画一张两国排放量对比折线图保存为 PNG。

**期望观察**:
- 调用顺序:search-worker → create_sandbox → compute-worker(分 turn 串行)
- 同 turn **不混类型**(K2 约束)
- compute-worker 报告 Artifacts 段非空,含 csv 和 png 路径
- 最终 SummaryGenerator 报告既有 `[[n]]` 文献引用也有 `[artifact:...]` 计算产物引用

**失败信号**:
- 同 turn 同时 dispatch search + compute → K2 约束 prompt 表述失效
- compute-worker 重新搜索 URL 而不是用 search-worker 报告中的 → subtask 传递的「prior findings 摘要」机制需要调

### 跑题命令
```bash
python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute.yaml \
  --output-dir logs/single_task_tests \
  --task-question "<题目>"
```

---

## 9. 观测指标(每次跑完汇报)

| 阶段 | 指标 | 期望值 |
|---|---|---|
| 1 | `create_sandbox` 调用次数 | 0 |
| 1 | `compute-worker::execute_subtask` 调用次数 | 0 |
| 1 | worker 总调用数 | 1-2 |
| 2 | `create_sandbox` 调用次数 | 1 |
| 2 | `agent-worker::execute_subtask` 调用次数 | 0 |
| 2 | plan.json 中 notes 含 `sandbox_id=` | True |
| 3 | 同 turn 出现两种 worker | False |
| 3 | search-worker 早于 compute-worker | True |
| 3 | compute-worker 报告 Artifacts 段非空 | True |
| 全部 | `tool_calls_per_turn.mean_width`(MetricsMiddleware) | ≥ 1.0 |
| 全部 | total turns | < max_turns |

---

## 10. 已知风险与待跟踪

### R1 — Compute-first 启动的 2.5-turn 复杂度
Compute-first 启动需要:
- Response 2: 仅 create_sandbox(此 turn 不 dispatch worker)
- Response 2.5: edit_plan + dispatch compute worker(同 turn 并发)

依赖 framework 的「单 turn 内 plan-manager 工具 + sub-agent 工具混合并发」行为。
v5+ 已支持同 turn N tool_call 并发,但跨 sub-agent + 普通工具混发在 `ParallelWorkerMiddleware` 下的具体行为需用阶段 2 题目压测确认。

**保底方案**:若 2.5-turn 模式出问题,prompt 改为更保守的 3-turn 显式分离:
- Turn A: create_sandbox
- Turn B: edit_plan(update, notes)
- Turn C: dispatch compute-worker

代价是 main 多花 1 个 turn,但行为更确定。

### R2 — sandbox_id 在 plan.json 中的可见性依赖
`PlanContextMiddleware` 在每个 LLM 调用前把 plan 快照注入 system_prompt。
sandbox_id 写到 notes 后,后续 turn 的 main 是从这里读 ID 再嵌入 subtask 文本。
若 plan 快照渲染省略了 notes 字段 → main 会丢失 sandbox_id。

**验证**:阶段 2 跑后,查 system_prompt 实际内容(在 message_history 里找 system role 消息),确认 `[Current Research Plan]` 段包含 `notes: sandbox_id=xxx`。

### R3 — 跨 worker 数据共享的命名冲突
约定用 `/home/user/task_<plan_item_id>/` 子目录,但:
- 子条目 ID 如 `0.0`、`0.1` 出现在文件名里时合法吗?(shell 路径,应 OK,但有 `.` 字符)
- 若两个 compute-worker 并发(未来 K1 开放后)写同一 plan_item 下的同一文件 → race condition

**保底**:阶段 3 跑通后,如果命名出问题,改用 `/home/user/task_<id_underscored>/`(把 `.` 换 `_`)。

### R4 — Sandbox timeout 与长任务
E2B sandbox `DEFAULT_TIMEOUT = 600s`。
若 deep research 任务跨多个 worker call 总耗时超过 10 分钟,sandbox 会过期。
代码里 `set_timeout(DEFAULT_TIMEOUT)` 是续命机制,但只在每次工具调用时续。
两次工具调用间隔超过 10 分钟(罕见但可能,如 main 一个 LLM call 慢)→ sandbox 死。

**验证**:阶段 3 总耗时若接近 10 分钟,需要把 `DEFAULT_TIMEOUT` 调高或 main 周期性 ping。

### R6 — MCP per-call 短连接偶发卡死 ✅ 已补防护(传输层,与后端无关)

E2B sandbox 同样经由 MCP stdio server 暴露,默认 per-call 短连接的偶发卡死对 E2B 路径一样适用。
已在 `ToolManager` 传输层补两层防护,**与 E2B/Docker 后端选择无关**:
- 超时兜底默认生效(`MCP_CALL_TIMEOUT=240` / `MCP_INIT_TIMEOUT=30`);
- Session Pool 长连接已落地,默认关(`MCP_USE_SESSION_POOL=1` 启用)。

完整设计见 [../design/mcp_session_pool.md](../design/mcp_session_pool.md),架构概览见 [harness.md §八](harness.md#八mcp-传输层可靠性)。

### R5 — K2 单方向不可逆
K2(禁跨类型同 turn)硬写进 prompt,模板有 `allow_cross_worker_parallel` 开关位但 InputMessageGenerator 未传。
**未来开 K1 的 minimal change**:
1. `InputMessageGenerator.run_internal` 添加 `allow_cross_worker_parallel=self.cfg.get("allow_cross_worker_parallel", False)` 注入两处 render
2. yaml `input-message-generator` 加 `allow_cross_worker_parallel: true`
3. 评估开 K1 后是否需要观察跨 worker race(compute 的 sandbox 资源争抢、plan 并发写)

---

## 11. 使用方式

### 启用 compute 路径(新 yaml)
```bash
python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research_compute.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"
```

### 仍用原 search-only 路径(零影响)
```bash
python scripts/run_single_task.py \
  --config-path config/agent_multi_deep_research.yaml \
  --output-dir logs/single_task_tests \
  --task-question "你的研究问题"
```

### 调整 worker 调用预算
修改 `config/agent_multi_deep_research_compute.yaml` 中 `input-message-generator.max_worker_calls`(默认 4,search + compute 合计)。

### 关闭并发工具执行(应急回退)
```bash
PARALLEL_TOOL_EXECUTION=false python scripts/run_single_task.py ...
```

---

## 12. 文件清单(实际落地)

### 新增(3 个)
- `config/agent_multi_deep_research_compute.yaml` — 主装配
- `config/prompts/prompt_outer_deep_research_compute.yaml` — main 新 prompt
- `config/prompts/prompt_compute_worker.yaml` — compute-worker 新 prompt

### 未改动(0 个)
所有 `miroflow/*.py` 代码、所有原 yaml、所有原 prompt 文件均未触碰。

---

## 13. 决策汇总表

| 决策 | 选择 | 实现位置 |
|---|---|---|
| 沙盒挂载层 | A2:双 worker 平行 | yaml `sub_agents` dict 双 key |
| 多学科 | 单学科起步,留 `subject` 维度 | `code_sandbox.py` 现有 `DEFAULT_TEMPLATE_ID` |
| compute-worker 是否带 search | E2:带 `google_search`,无 jina/reading | yaml tools 列表 + prompt 「单查询」约束 |
| 沙盒生命周期 | F2:main 持有,共享池 | main prompt §Sandbox Lifecycle + plan notes 注入 |
| 创建权 | H1:仅 main | tool_blacklist 在 main / compute 上双向硬隔离 |
| Plan 是否标 worker 类型 | I3:不标 | outer prompt 显式禁止 |
| 报告 code 引用 | J1:短内嵌 + 长 artifact | compute-worker `summarize_prompt` 模板固化 |
| 跨类型同 turn fan-out | K2 默认禁,K1 留开关 | outer prompt 硬约束 + `{{ allow_cross_worker_parallel }}` 模板位 |
| 错误处理 | L1:worker 自治 | compute-worker prompt 「retry once → 如实报告」 |
| Decision Signals 表 | 写进 main task_guidance | 对应 v5+ 「判据表替代成本修辞」哲学 |
| 不写新 mcp server | tool_blacklist 已够用 | 净减一组新文件 |
| 不写新 Extractor | WorkerLastMessageExtractor 通过 prompt 渲染自适应 | 净减一份代码改动 |
| 不改 InputMessageGenerator | Jinja2 `is defined` 缺变量返回 False | 模板位预留,延迟到开 K1 时再改 |

---

## 14. 与现有文档的关系

- 本文档与 [deep_research.md](deep_research.md) 平行;后者描述 search-only 双层架构,本文档描述其上的 compute 扩展层
- 沿用 [../design/concurrent_tool_calls.md](../design/concurrent_tool_calls.md) 的 v5+ fan-out 哲学(决策表 vs 成本修辞)
- 沿用 [harness.md](harness.md) 的 middleware 链(PlanContext + Rollback + DuplicateDetection + ResultTruncation + Metrics)
- Sandbox 工具集来自 [code_sandbox.py](../miroflow/tool/mcp_servers/code_sandbox.py)(E2B 封装),未修改
