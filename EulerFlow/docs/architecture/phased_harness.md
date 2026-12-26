# Phased Harness 说明书

> 适用配置：`config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml`（带 artifact 审查的多 agent harness，Harbor 任务的参考配置）
> 它取代了此前的 `..._harbor.yaml`（协议写在 prompt 里）和 `..._harbor_phased.yaml`（在前者上打补丁），二者已删除。下文的"phased 配置"即指本配置。
> 配套阅读：[harness_overview.md](harness_overview.md)（分层鸟瞰）、[harness.md](harness.md)（middleware 与 plan 细节）
>
> 本文描述 phased 配置下的多 agent 编排方式：**流程、预算、检查、重试由框架持有和执行；agent 只在被调用的那一次里做判断和执行**。

> **维护约定**：本文是这套 harness 的 README，以代码和配置为准、随改随更。凡是改动下列任何一项，在同一次修改里更新本文对应章节，并在下面的更新记录里加一行：
> 配置文件（上面的 `..._harbor_review.yaml` 及 `ablation/` 各臂）→ 第九节；框架职能、状态机、契约、审查（`miroflow/agents/`、`miroflow/middleware/`）→ 第三至八节、第十一节；脚本与事件 → 第十节；新的实测结果或运行中发现的问题 → 第十二节；已知限制的增减 → 第十三节；新增或移动的文件 → 第十四节。
> 评测怎么启动见 [`eval/README.md`](../../eval/README.md)；工具协议见 `env/EulerMind/README.md` 的"框架如何给模型配工具"。

### 更新记录

| 日期 | 改动 |
|---|---|
| 2026-11-17 | 整理为自包含的最终配置，`review_layers` 集中三层审查开关；记录 12 题审查消融结果 |
| 2026-11-17 | 工具协议改为配置项（`tool_protocol`：`text` / `native`） |
| 2026-11-17 | 加入 worker 回合时钟、截断送审、批量裁剪与 Claude 缓存断点，记录 Claude 原生协议首轮问题。后续验证见第十二节 |
| 2026-11-17 | 网页端入口：`web_app/run_review_web.sh` + `config/agent_review_harness.yaml` |
| 2026-12-26 | 新增 [README 启动调用链与源码导航](../../README.md#启动调用链)，校正角色权限、会话生命周期和截断后的审查分支 |
| 2026-12-26 | 将回合、工具并发、截断送审和缓存策略同步到运行机制与配置，另存[2026 年 11 月 Harbor 实测结果](../experiments/2026-11_harbor_evaluation.md)，涵盖 Claude 验证与 DeepSeek 审查消融。[四项修复及复现设置](../changes/2026-11-17_phased_harness.md)单独存档 |
| 2026-12-26 | 统一从 EulerFlow 的 `.env` 加载服务凭据。Harbor 配置按 `single` 和 `multi` 选择，独立审查与 coordinator 评审由 `--review` 配置 |
| 2026-12-26 | 所有角色统一使用 OpenAI 函数调用，清理 XML 协议和无引用的配置。reviewer 改用 OpenAI 兼容的 Claude 配置 |

---

## 一、设计立场

一句话：**框架有状态，agent 相对无状态。**

| 原则 | 含义 |
|---|---|
| 确定的事归代码 | 现在处于哪一步、还剩多少预算、文件在不在、缺陷送给谁，这些都能由代码判定，就不交给模型 |
| 判断的事归模型 | 怎么拆题、用哪个 worker、怎么写代码、内容是否达标、报告怎么写 |
| 模型输出不可信其形式 | 凡是代码要解析的模型输出，都要有宽容的解析、一次修复机会和原文兜底，格式错误不能导致内容丢失 |
| 一切重试都有上限 | 每种重试各有计数，上限用尽后或推进、或放行、或如实上报，不会原地空转 |
| 检查者不经过被检查者 | 审查者的输入由框架组装，缺陷由框架送达，coordinator 不在这条路径上 |

coordinator 贯穿整个任务。worker 和 reviewer 按调用新建实例，调用结束后关闭工具会话。worker 续做时，框架把保存的对话交给新实例。

---

## 二、总览

```
                         ┌──────────────── 框架（有状态）────────────────┐
                         │ 阶段状态机 │ 预算账本 │ plan 条目状态        │
                         │ 会话存储   │ 归属台账 │ 契约 │ 快照 │ 结果块  │
                         └────────────────────────────────────────────────┘
                                 ▲ 读写                    ▲ 读写
   任务 ──► coordinator ── execute_subtask ──► 派发循环 ──► worker（一次性实例）
            （拆解/综合）                         │              │ 写文件、跑代码
                 ▲                                │◄─────────────┘ 报告
                 │                                │ ① 文件检查 ──缺失──► 同一 worker 续做
                 │                                │ ② 冻结计算交付快照，启动 reviewer
                 │                                │      阻断缺陷 ──原样──► 同一 worker 修
                 │                                │      修完 ──► reviewer 复核
                 └──── 报告 + 结果块 + 审查结论 ──┘
                 └──── ③ 仅对尚无裁决的条目给出 VERDICT
```

四类 agent 共用同一个主循环类 `IterativeAgentWithToolAndRollback`，区别只在 prompt、工具集、middleware 和生命周期。

---

## 三、状态放在哪里

### 框架持有的状态

| 状态 | 内容 | 存放位置 | 生命周期 |
|---|---|---|---|
| 当前阶段 | plan / dispatch / review / revise / synthesize | `PhaseMachineMiddleware` 的运行状态 | 一次任务 |
| 预算账本 | 常规 worker 调用数、返工调用数 | 同上 | 一次任务 |
| 待评审与已裁定 | 哪些条目在等结论；哪些已由文件检查或独立审查裁定 | 同上 | 一轮评审 |
| plan 条目状态 | 顶层条目的 pending / in_progress / done / cancelled 及缺陷备注 | `plan.json`（框架写入） | 一次任务 |
| 任务原文 | 运行开始时保存的任务描述 | coordinator 实例上的 `_task_description` | 一次任务 |
| 会话存储 | 每个 worker 会话的完整对话、system prompt、契约、未解决的审查缺陷 | coordinator 实例上的 `_worker_sessions` | 一次任务 |
| 会话编号 | 每类 worker 一个计数器，派发时预留 | `_worker_session_counters` | 一次任务 |
| 归属台账 | 条目 → 由哪个 worker 做、声明了哪些交付物 | `_contracts_by_item` | 一次任务 |
| 交付快照 | 交付时刻的文件副本和 sha256 清单 | sandbox 内 `snapshot_root/` | 随 `/app/logs` 导出 |
| 执行记录 | 每次 sandbox 命令的输入、输出、退出码 | sandbox 内 `/app/logs/exec/` | 随 `/app/logs` 导出 |

### agent 持有的状态

| agent | 持有什么 | 何时消失 |
|---|---|---|
| coordinator | 自己的对话历史 | 任务结束 |
| worker | 本次调用的对话历史、middleware 运行状态 | 调用结束。对话被框架存入会话存储；middleware 状态丢弃 |
| reviewer | 本次审查的对话历史 | 解析失败时可用原对话重发一次结论。下一次复核使用新上下文 |

### 三条通信通道

| 通道 | 方向 | 内容 |
|---|---|---|
| 工具调用的参数与返回值 | coordinator ⇄ 框架 ⇄ worker | 契约（结构化）、任务文本、报告、结果块 |
| `plan.json` | coordinator 管理顶层条目，worker 可读计划并编辑子条目，框架更新顶层进度。reviewer 从审查任务中获取工作拆分 | 任务清单、进度、缺陷备注 |
| sandbox 文件系统 | worker 写，reviewer 读快照，coordinator 用只读工具读 | 代码、结果、图、执行记录、快照 |

agent 之间没有直接通信。worker 与 reviewer 的往返全部经框架中转，不经过 coordinator。

> **实现注意**：`plan.json` 的路径必须在使用时从环境变量 `PLAN_FILE_PATH` 读取（`plan/schema.py: plan_file_path`）。配置里的 `${oc.env:PLAN_FILE_PATH,./plan.json}` 在加载时就会被解析成默认值，而运行目录是之后才创建的。

---

## 四、四项框架职能

### 4.1 分发

**框架做什么**

1. **阶段把关**。只有 DISPATCH 和 REVISE 阶段允许调用 worker；本轮调用数不得超过剩余预算；每次调用必须指向一个未关闭的顶层条目。不满足则整轮打回并说明原因。
2. **契约校验**（`agents/subtask_contract.py: parse`）。在创建 worker 之前检查：
   - `subtask` 非空；
   - `plan_item_id` 是当前 plan 的顶层条目；
   - `deliverables` 必须给出，可以为空列表；相对路径按 `workdir` 解析并规范化，必须落在 `roots` 内，不能是目录；
   - `acceptance` 是字符串列表；
   - 需要 sandbox 的 worker 必须已有 sandbox。

   校验失败时不运行 worker，返回带原因的错误，状态机不扣预算。
3. **注入 sandbox**。`SandboxAutofillMiddleware` 记住 `create_sandbox` 的返回值并写入 worker 调用。模型自己写的值会被覆盖。
4. **登记**。预留会话编号，写入归属台账。
5. **渲染任务文本**交给 worker：目标、`Plan item ID`、`sandbox_id`、交付物清单、验收条件。
6. **并发**。同一轮的多个 worker 调用由 `ParallelWorkerMiddleware` 并发执行。

**agent 做什么**：coordinator 决定派给谁，写目标与背景，列交付物和验收条件。

### 4.2 执行

**框架做什么**

- 每次调用新建 worker 实例（LLM client、工具管理器、MCP 子进程），结束后关闭。
- 主循环的 middleware 负责单轮质量：格式残缺或截断时重试（Rollback）、完全相同的调用拦截（Duplicate）、单条工具结果截断（ResultTruncation）、配额耗尽停批（QuotaGuard）。
- worker 结果与普通工具结果走同一套 `after_tool_call` / `after_tool_calls_batch`。
- [回合时钟](../../miroflow/middleware/turn_clock.py#L85)把通知追加到最近一次工具结果后。两个 worker 每次运行限 50 回合，首轮后告知预算和多调用策略，剩 25、10、4 回合时提醒。reviewer 限 40 回合，剩 10、4 回合时提醒。两者末轮仍调用工具时最多被打回两次。coordinator 由阶段机管理派发额度，不挂时钟。
- 一次模型回复中的多个调用共占一回合。[普通工具](../../miroflow/tool/manager.py#L630)默认同批并发执行前 10 个调用，按原顺序返回。独立查询可合并，依赖前一步输出的操作应串入同一脚本或分轮执行。该并发与上节的 worker 并发独立。
- [主循环](../../miroflow/agents/iterative_agent_with_rollback.py#L432)将末轮正常交卷记为 `completed`。回合用尽仍未收尾或提前触及上下文限制时，记为 `reached_limit`，按下一节分流。
- worker 抛异常时转成一条错误结果交还 coordinator，状态记为 `aborted`，不拖垮整个任务。
- 工具参数解析对长文本宽容：文件内容可用标签形式原样给出；JSON 中长文本字段转义出错时按位置恢复（`utils/parsing_utils.py`）。

**agent 做什么**：worker 决定怎么完成任务，写代码、运行、自查、写报告。

### 4.3 检查

文件检查和独立审查在派发循环中完成，coordinator 只评审没有裁决的条目。默认独立审查仅覆盖 compute-worker。

| 层 | 检查什么 | 谁判定 | 不通过时 |
|---|---|---|---|
| ① 文件检查 | 契约声明的每个交付物存在且非空 | 框架，在 sandbox 内执行 | 正常结束且有对话历史时，默认让原会话补交一次 |
| ② 独立审查 | 交付内容是否满足任务原文中属于本条目的要求 | reviewer，独立上下文、独立模型 | 阻断缺陷原样退回同一 worker |
| ③ coordinator 评审 | 同上 | coordinator | 给出 `VERDICT[id]: REVISE` |

第 ③ 层只在前两层没有给出结论时才发生：独立审查未启用、不覆盖该 worker、或审查运行出错。前两层给出的结论是最终的，coordinator 不能把审查者判不通过的改判为通过。

[截断送审分支](../../miroflow/agents/base.py#L404)要求有会话历史，`independent` 和 `independent_on_turn_limit` 开启，worker 在审查范围内，且未查出缺失。框架标注截断时的强制总结。若文件检查不可用，`missing=None` 也可进入此分支，结果块标记 `NOT verified`。若确认缺文件，跳过补交与独立审查，状态机判返工。

**独立审查的输入由框架组装**（`agents/subtask_review.py: build_brief`）：

| 部分 | 来源 | 给审查者的定位 |
|---|---|---|
| 任务原文 | 框架保存的副本 | 唯一的规格 |
| 工作拆分 | plan 文件加归属台账 | 本条目负责什么，哪些要求归别的条目 |
| coordinator 对本条目的要求 | 契约 | 待审计的计划，不是规格 |
| 交付快照与执行记录 | 交付时冻结的副本 | 证据，需自行打开 |
| worker 报告 | worker 的返回 | 待核查的说法，最后读 |
| 上一轮缺陷与变更文件 | 仅复核时 | 逐条确认是否解决 |

**对审查结论的机械约束**

- 阻断缺陷必须引用任务原文子句。框架核对该引用确实出现在任务文本中（忽略空白，允许部分匹配），核对不上或没有证据的降级为备注。
- 只有阻断缺陷送达 worker。备注和 REQ 缺口附在给 coordinator 的报告末尾。
- 审查者按范围规则区分三类要求：本条目的（未满足即缺陷）、别的条目的（不算缺陷）、没人负责的（只记为 REQ 缺口，交 coordinator）。

**流程层面的检查**（状态机的退出门）

- `required_workers`：指定的 worker 至少运行过一次才能进入 SYNTHESIZE。
- `require_calls`：指定的工具调用成功过才能结束运行，例如 `write_report`。

### 4.4 重试

每一种重试都回答四个问题：什么触发、重做的是谁、上限多少、占不占预算。

| 层级 | 触发 | 重做的对象 | 上限 | 占 worker 预算 |
|---|---|---|---|---|
| 单轮 | 输出截断、工具调用格式残缺、拒答 | 当前 agent 的这一轮 | `RollbackMiddleware.max_consecutive` | 否 |
| 单轮 | 与已执行过的调用完全相同 | 当前 agent 的这一轮 | `DuplicateDetectionMiddleware.max_duplicate_rollbacks` | 否 |
| 单轮 | 调用了当前阶段不允许的工具、超预算、未指明条目 | coordinator 的这一轮 | `max_gate_retries`，用尽后放行并记日志 | 否 |
| 单轮 | 该调工具却只写了文字 | coordinator 的这一轮 | `max_gate_retries`，用尽后强制进入下一阶段 | 否 |
| worker | 正常结束但交付物缺失 | 同一 worker，恢复原对话 | `subtask_contract.auto_resume` | 否 |
| worker | 独立审查给出阻断缺陷 | 同一 worker，恢复原对话 | `subtask_review.rounds` | 否 |
| reviewer | 结论块无法解析 | 同一 reviewer，只重发结论块 | 1 次，仍失败则原文交 coordinator | 否 |
| 条目 | 文件检查或审查留下未解决问题，或 coordinator 判 REVISE | coordinator 发 `continue_subtask`，恢复原 worker | 返工额度 `revision_calls`，其后占常规额度 | 是 |
| 请求 | LLM 接口错误 | 同一请求 | `LLM_MAX_RETRIES` | 否 |

要点：

- **恢复的是对话，不是实例。** 每次续做都新建 worker 实例，把保存的对话加上一条追加消息交给它。middleware 运行状态不随对话恢复。
- **缺陷跟随后续返工。** 审查留下的未解决缺陷存在会话里。coordinator 之后再发 `continue_subtask` 时，框架把这份清单原样附在它的指令后面。
- **被截断的 worker 不自动补交。** `reached_limit` 且缺文件时交给状态机判返工。参考配置开启 `independent_on_turn_limit`，保留对话且未查出缺失的 compute-worker 仍可送审，见[派发循环](../../miroflow/agents/base.py#L404)。
- **返工后的交付同样经过文件检查和独立审查。**

---

## 五、Agent Runtime

| | coordinator | agent-worker | compute-worker | reviewer |
|---|---|---|---|---|
| 职责 | 拆解、派发、综合成报告 | 搜索、阅读，产出带引用的发现 | 在 sandbox 里写代码、计算、产出文件 | 对照任务原文审一次交付 |
| 由谁启动 | 任务入口 | coordinator 的工具调用 | coordinator 的工具调用 | 框架，在派发循环内 |
| 输入 | 任务原文 | 渲染后的契约 | 渲染后的契约，含 sandbox | 框架组装的审查任务 |
| 工具 | plan、`create_sandbox`、只读查看、`write_report`，按阶段开放 | 搜索、抓取、读取容器文件、plan 子条目，无代码执行和写文件工具 | sandbox 读写与执行、轻量搜索、plan 子条目 | 查看文件、执行命令，提示词限制写入快照的 `scratch/` 目录 |
| 模型 | 随运行指定 | 随运行指定 | 随运行指定 | 固定，默认 Claude |
| 生命周期 | 整个任务一个实例 | 每次调用新建 | 每次调用新建 | 每次审查新建 |
| 跨调用的连续性 | 自身对话 | 框架保存对话，可续做 | 框架保存对话，可续做 | 无；复核时由框架给出上一轮清单 |
| 产出 | `/app/report.md` | 报告文本 | 文件与报告文本 | 结构化缺陷清单 |
| 能看到的 | worker 报告、结果块、审查结论、plan | 自己的任务 | 自己的任务与 sandbox 中已有文件 | 任务原文、工作拆分、契约、快照、执行记录、worker 报告 |

reviewer 的模型通过 `llm.pin_base: true` 固定，不受 `ACTIVE_LLM_CONFIG` 或 Harbor `--model` 的全局覆盖影响。可用环境变量 `EULERFLOW_REVIEWER_LLM` 更换。

### 请求历史与缓存

- [LLMClientBase](../../miroflow/llm/base.py#L246) 在发给模型的消息副本上裁剪，保留原会话供续做。首条任务消息始终保留，之后按 `user` / `tool` 消息计数，一条消息中的多个结果只计一次。worker 和 reviewer 在第 30 条时替换最早 15 条内容，此后每增加 15 条再替换一批。默认 coordinator 不做这项裁剪。
- [OpenAI 客户端](../../miroflow/llm/gpt5_openai.py)修复历史中的调用与结果配对，转换为 `tool_calls` 和 `role: tool` 消息。批量裁剪减少历史前缀变化，实际缓存命中量由服务端返回。

---

## 六、阶段状态机

实现见 [PhaseMachineMiddleware](../../miroflow/middleware/phase_machine.py#L145)，分支图见 [README 阶段状态机](../../README.md#阶段状态机)。独立审查在派发循环内运行，只有尚无裁决的条目才进入 coordinator 的 REVIEW 阶段。

| 阶段 | 可用工具（phased 配置） | 何时离开 |
|---|---|---|
| PLAN | plan 工具、`create_sandbox` | plan 中出现未关闭的顶层条目 |
| DISPATCH | plan 工具、`create_sandbox`、各 worker 的 `execute_subtask` | 本轮派出了 worker；或 coordinator 不再调用工具且退出门满足 |
| REVIEW | plan 工具、`review_bundle`、`read_artifact`、`list_artifacts` | 每个待评审条目都有结论 |
| REVISE | plan 工具、各 worker 的全部工具 | 本轮派出了返工调用 |
| SYNTHESIZE | plan 工具、`list_artifacts`、`read_artifact`、`write_report` | `require_calls` 满足后的无工具回复，运行结束 |

**阶段切换的依据**全部是事实：已执行的调用、worker 结果里的结构化结论、plan 文件、剩余预算。模型的叙述不参与判断。

**一轮 worker 调用结束后的去向**

| 情况 | 去向 |
|---|---|
| 所有条目都已由文件检查或独立审查裁定 | 跳过 REVIEW，直接按结论处理 |
| 部分条目没有结论 | REVIEW，只对这些条目要求 `VERDICT` |
| 有条目不通过且还有返工或常规额度 | REVISE |
| 有条目不通过但额度用尽 | 条目置为 cancelled 并保留缺陷备注 |
| 都通过，仍有未关闭条目或未满足的 `required_workers`，且有额度 | DISPATCH |
| 其余 | SYNTHESIZE |

**plan 顶层条目的状态由框架写入**：派发后 in_progress，通过后 done，缺陷未解决 cancelled。coordinator 只新增条目、取消不需要的条目、写备注。

**每一轮**，状态机把当前阶段的说明、可用工具、预算、待处理条目追加到 system prompt 末尾。benchmark 相关的内容写在配置的 `phases.<阶段>.guidance` 里，不在框架代码中。

---

## 七、接口契约

### 7.1 `execute_subtask`（coordinator → 框架）

| 字段 | 必填 | 说明 |
|---|---|---|
| `subtask` | 是 | 目标、背景、操作边界 |
| `plan_item_id` | 是 | 顶层条目编号 |
| `deliverables` | 是，可为 `[]` | 必须产出的文件路径 |
| `acceptance` | 否 | 验收条件，逐条字符串，由审查判断 |

`sandbox_id` 不在 schema 中，由框架注入。

### 7.2 结果块（框架 → coordinator）

worker 报告之前由框架写入，不是 worker 的自述：

```
[subtask_result]
status: completed | reached_limit | failed | aborted
plan_item_id: 2
deliverables: 11/11 present (checked by the framework)
missing: <路径>                         # 有缺失时逐行列出
auto_resume: ...                        # 发生过自动续做时
independent_review: pass | revise | error (N review run(s), M fix round(s))
unresolved blocking findings (already sent to the worker, verbatim):
- [F3] <问题> ...
[/subtask_result]
```

报告之后可能附有 `[review_notes]`（备注与 REQ 缺口）或 `[review_unparsed]`（无法解析的审查原文）。

同样的信息以结构化形式放在结果的 `contract` 字段里，状态机读取的是这一份：`status`、`plan_item_id`、`deliverables`、`missing`、`auto_resumes`、`review`。

### 7.3 审查结论（reviewer → 框架）

```
<review>
<finding id="F1" severity="blocking">
<task_clause>任务原文的逐字引用</task_clause>
<evidence>快照中的文件路径与观察到的内容</evidence>
<problem>问题</problem>
<fix>应当如何</fix>
</finding>
<req_gap>未被任何条目覆盖、或本条目要求中遗漏的任务子句</req_gap>
</review>
```

标签内为纯文本，无需转义。无缺陷时写 `<review><no_findings/></review>`。解析器同时接受严格 JSON 和字符串内含未转义引号的 JSON。

### 7.4 coordinator 的评审结论（仅第 ③ 层）

每个待评审条目一行：`VERDICT[<id>]: PASS` 或 `VERDICT[<id>]: REVISE - <缺陷>`。

---

## 八、一次 compute 任务的时序

```
coordinator          框架                          compute-worker         reviewer
    │ execute_subtask ─►│ 阶段把关、契约校验、注入 sandbox、登记
    │                   │────────── 渲染后的任务 ──────►│ 写代码、运行
    │                   │◄───────── 报告 ───────────────│
    │                   │ ① 文件检查
    │                   │     缺失 ─── 缺失清单 ───────►│ 续做（至多 auto_resume 次）
    │                   │ ② 冻结快照
    │                   │────────── 审查任务 ──────────────────────────────►│ 独立取证
    │                   │◄───────── 结论 ───────────────────────────────────│
    │                   │     无法解析 ─ 请重发结论块 ─────────────────────►│（1 次）
    │                   │ 校验引用；阻断缺陷原样 ──────►│ 修复（至多 rounds 轮）
    │                   │ 再次文件检查、再冻结快照 ────────────────────────►│ 复核
    │◄─ 报告 + 结果块 + 审查结论 ─│
    │                   │ 状态机按结论：关闭条目 / 进入 REVISE / 进入 REVIEW
```

---

## 九、配置参考

配置文件是自包含的，自上而下依次是：审查开关、coordinator、两个 worker、reviewer、公共处理器。

使用方式：

```bash
export EULERFLOW_HARBOR_CONFIG=config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml
```

Harbor 的 `--model` 会同时作用于 coordinator 和两个 worker（适配器只对文件名含 `multi_deep_research_compute` 的配置这样做，派生配置须保留这一段名字）；reviewer 的模型是固定的，默认 Claude，可用 `EULERFLOW_REVIEWER_LLM` 指向其他 `config/llm/base_*.yaml`。

所有角色固定使用 `tool_protocol: openai`。提示词从 [openai.yaml](../../config/tool_protocol/openai.yaml) 加载工具说明。请求用 `tools` 声明函数，只执行模型返回的 `tool_calls`，每个结果带对应的 `tool_call_id`。历史文本协议仅见实验记录。

三层审查的开关集中在顶层的 `review_layers`，下面各块通过插值引用它，消融配置只需覆盖这一块：

```yaml
review_layers:
  file_check: harbor          # 第 ① 层：harbor | local | none，框架检查交付物是否存在
  file_check_resume: 1        # 缺文件时让 worker 续做的次数
  independent: true           # 第 ② 层：独立审查者
  independent_on_turn_limit: true   # worker 被轮数上限截断但交付物齐全时，同样送审
  coordinator: true           # 第 ③ 层：coordinator 的 REVIEW 阶段
  revision: true              # REVIEW 判不通过后的 REVISE 阶段
```

| 配置 | `review_layers` |
|---|---|
| `agent_multi_deep_research_compute_harbor_review.yaml` | 全开（即消融的 `full` 臂） |
| `ablation/multi_deep_research_compute_phased_review_coordinator.yaml` | 关闭 `independent` |
| `ablation/multi_deep_research_compute_phased_review_none.yaml` | 全关：`file_check: none`，其余为 `false` |

以下各块都在 coordinator（`main_agent`）上。

```yaml
subtask_contract:              # 有此块即启用类型化契约
  workdir: /app                # 相对路径的基准
  roots: [/app, /workspace]    # 交付物必须位于其中之一
  check: harbor                # harbor | local | none，存在性检查的方式
  auto_resume: 1               # 缺文件时自动续做的次数
  require_sandbox: [compute-worker]

subtask_review:                # 有此块即启用独立审查（依赖 subtask_contract）
  agent: ${reviewer}           # 审查者的 agent 配置，自带 llm 块
  workers: [compute-worker]    # 审哪些 worker 的交付；留空为全部
  rounds: 1                    # 审查驱动的修复轮数
  on_turn_limit: true          # 被轮数上限截断、交付物齐全的提交也审（取自 review_layers）
  dirs: [/app/results, /app/coding, /app/logs/exec]   # 快照包含的目录
  snapshot_root: /app/logs/review_snapshots

middleware:
  - type: SandboxAutofillMiddleware
    worker_servers: [compute-worker]     # 向这些 worker 的调用注入 sandbox
  - type: PhaseMachineMiddleware         # 须排在其他 after_model 类 middleware 之后
    workers: [agent-worker, compute-worker]
    max_worker_calls: 4
    revision_calls: 1
    review: true                # false：不评审，直接接受交付
    revision: true              # false：只记录缺陷，不返工
    required_workers: [compute-worker]
    max_gate_retries: 3
    phases:
      <阶段>:
        tools: [...]            # 该阶段额外开放的工具，支持通配
        guidance: |             # 该阶段的任务相关说明
        require_calls: [...]    # 仅 synthesize：结束前必须成功的调用
```

`worker_continuation: true` 需保持开启，否则没有 `continue_subtask`，也不保存 worker 会话。

两个 worker 的回合预算由框架告知，不写在 prompt 里。`max_turns`（50）是 worker 看不到的硬上限，顶层的 `worker_turns` 通过回合时钟把它放进对话：

```yaml
worker_turns:
  clock: ${oc.env:EULERFLOW_WORKER_TURN_CLOCK,true}   # false：不提醒（2026-11-17 之前的行为）
  remind_at: [25, 10, 4]       # 剩余这些轮数时各提醒一次
  announce: |                  # 第一轮结束后发一次：总轮数、一轮的定义、
    ...                        # 独立的调用合并进同一轮、有依赖的步骤串在一条命令里
```

两个 worker 的 `TurnClockMiddleware` 引用上述开关。关闭时钟会同时停用首轮通知、提醒和末轮拦截，保留 `max_turns` 上限，reviewer 的独立时钟照常运行。

两个 worker 和 reviewer 配置 `llm.keep_tool_result: 15`，共享 `keep_tool_result_batch`（默认 15，环境变量 `EULERFLOW_TRIM_BATCH`）。达到保留量后，每次请求保留最近 15–29 条符合条件的消息。批量设为 1 时逐条裁剪。

reviewer 是顶层的独立 agent 块。除常规 middleware 外同样带一个回合时钟，防止它一直调查到轮数用尽而没有结论：

```yaml
reviewer:
  max_turns: 40
  middleware:
    - type: TurnClockMiddleware
      max_turns: ${reviewer.max_turns}
      remind_at: [10, 4]        # 剩余这些轮数时提醒一次
      conclude_turns: 1         # 末轮请求工具时要求交卷，最多打回两次
      deliverable: "your review in the required <review> format"
  llm:
    _base_: ${oc.env:EULERFLOW_REVIEWER_LLM,config/llm/base_claude48.yaml}
    tool_protocol: ${tool_protocol}
    pin_base: true              # Harbor --model 不改变 reviewer 的模型
```

普通工具并发由各角色的 `tool_execution.parallel` 控制，默认开启。`ParallelWorkerMiddleware.max_concurrency: 4` 单独控制同题并发 worker 数。

---

## 十、可观测性与工具

### 进度事件

框架在关键节点向标准输出打印以 `[EF 时:分:秒]` 开头的事件行（`logging/progress.py`），同时写入 tracer。`grep '^\[EF '` 即可得到一次运行的完整经过。

| 事件 | 含义 |
|---|---|
| `coordinator: phase A → B (worker calls x/N, revision y/M)` | 阶段切换与当时的预算 |
| `coordinator: <阶段> gate rejected the turn: ...` | 一轮被阶段把关打回 |
| `coordinator: <阶段> stalled (...)` | 该调工具而未调，被催促 |
| `dispatch → <worker> [会话] item=.. deliverables=.. acceptance=..` | 派发 |
| `dispatch → <worker> REJECTED before run: ...` | 契约校验未通过 |
| `continue → <worker> [会话]` | 返工调用 |
| `<worker> [会话] finished: status=...` | worker 结束 |
| `file check ...` | 文件检查结果及是否自动续做 |
| `review ...: starting independent reviewer` | 审查开始 |
| `review ...: <状态> — blocking=.. notes=.. req_gaps=..` | 审查结论，其后逐条列出阻断缺陷 |
| `review ...: blocking findings sent verbatim ...` | 缺陷送达 worker |

每轮开头另有一行 `[<agent 名>] [Turn n] Starting`，用于分辨当前是哪个 agent 在工作。

### 脚本

| 脚本 | 用途 |
|---|---|
| [eval/run_eval.sh](../../eval/run_eval.sh) | 单 agent 用 `single`，多 agent 用 `multi`，审查角色由 `--review` 控制。`ablation` 执行批量对照，见[评测说明](../../eval/README.md) |
| [eval/launch_env.py](../../eval/launch_env.py) | 从 EulerFlow 的 `.env` 读取启动配置，按主模型与独立 reviewer 的接口校验地址和密钥，字段见[模板](../../.env.template) |
| `harborformat/scripts/run_phased_review.sh [任务目录]` | 用 phased 配置跑一道 Harbor 题，实时显示事件流，结束时打印奖励与失败项 |
| `harborformat/scripts/replay_review.sh <trial 目录> <条目>` | 重放某次交付的独立审查：只运行 reviewer，使用当前代码与 prompt，约十几分钟 |
| `scripts/replay_review.py` | 重放的 Python 部分，可单独使用，`--dry-run` 只生成审查任务文本 |
| `harborformat/scripts/run_review_ablation.sh` | 批量跑审查消融：按题单对 `full` / `none` / `baseline`（可选 `coordinator`）逐格运行，可断点续跑；`--status` 看计分表，`--follow` 看实时日志，`--stop` 停止 |
| `harborformat/scripts/review_ablation_scoreboard.py` | 消融计分表：逐格成绩、各臂汇总、配对比较 |
| `harborformat/scripts/review_ablation_journal.py` | 批量运行期间的监控：每完成一格记一行，疑似中断时报警 |
| `harborformat/scripts/review_ablation_report.py` | 生成消融报告（两臂对比表、多配置的 token / 调用次数 / 耗时 / 成本表） |

批量评测整套题目时用 `harborformat/scripts/run_harbor_tmux.sh`，运行前导出上面的 `EULERFLOW_HARBOR_CONFIG`。

重放常用开关：`DRY_RUN=1`（不调用模型）、`NO_BREAKDOWN=1`（不带工作拆分，用于对比范围规则）、`EULERFLOW_REVIEWER_LLM=`（更换审查模型）。

---

## 十一、异常情况处理一览

| 情况 | 框架的处理 |
|---|---|
| 契约不合法 | 不运行 worker，返回原因；不扣预算；停留在当前阶段 |
| worker 正常结束但缺文件 | 自动续做；仍缺则在结果块中列出，状态机直接进入 REVISE |
| worker 到达轮数上限 | 回合时钟先在最后一轮拒绝工具调用、要求交报告；仍被截断则强制总结，状态 `reached_limit`，不自动续做。交付物齐全且 `independent_on_turn_limit` 开启时照常送独立审查（审查者被告知报告是截断时的强制总结）；有缺失则不审查，进入 REVISE |
| worker 运行崩溃 | 状态 `aborted`，错误信息交 coordinator；状态机进入 REVISE |
| 审查结论无法解析 | 让同一 reviewer 重发一次；仍失败则原文附给 coordinator，由其评审 |
| 审查运行崩溃 | 记为 `error`，由 coordinator 评审；worker 的结果不受影响 |
| 阻断缺陷的引用在任务原文中找不到 | 降级为备注，不送达 worker |
| 修复轮数用尽仍有阻断缺陷 | 在结果块中列为未解决；状态机进入 REVISE；清单随后续返工原样送达 |
| 返工额度与常规额度都用尽 | 条目置为 cancelled 并保留缺陷备注，进入后续阶段 |
| coordinator 反复调用不允许的工具 | 打回至多 `max_gate_retries` 次，之后放行并记警告 |
| coordinator 该调工具而不调 | 催促至多 `max_gate_retries` 次，之后强制进入下一阶段 |
| 结束前 `require_calls` 未满足 | 催促；用尽后允许结束 |
| 配额耗尽 | 异常上抛，停止整批 |

---

## 十二、实测情况

### 修复后验证（Claude，原生协议）

`logs/eval/claude48_native_v2` 的[最终计分表](../../logs/eval/claude48_native_v2/scoreboard.csv)包含 6 个 trial，解出 1 题，测试共通过 129/188，逐题通过率均值 68.9%。每题平均 142 分钟，计分表平均成本 $25.93。`q_0c3df0f7` 使用第 2 次尝试的产物补评分。36 次 worker 运行中 1 次截断，确认缺文件。27 次独立审查中 10 次判返工。详见 [独立修复记录](../changes/2026-11-17_phased_harness.md#修复验证)。

### 审查消融（2026-11，DeepSeek，修复前）

在 12 道题上（4 个学科各 3 道）对比修复前的三种配置。coordinator 与 worker 为 `deepseek-v4-pro-0813`，reviewer 为 `claude-opus-4-8`。两组多 agent 配置共用 40 回合的 coordinator、每次 50 回合的 worker 和 4 次常规派发加 1 次返工。单 agent 基线上限为 200 回合。

- `full`：本配置。
- `none`：三层审查全部关闭，规划、派发、汇总不变。
- `baseline`：单 agent search+code（`agent_baseline_search_code_harbor.yaml`）。

有 3 格因系统睡眠和断网无效，下表是其余 10 道题的结果：

| 配置 | 解出 | 测试通过数 | 平均通过率 | token (M) | LLM 调用 | 耗时 (min) | 成本 ($) |
|---|---|---|---|---|---|---|---|
| full | 6/10 | 173/224 | 84.8% | 6.71 | 156 | 136 | 3.90 |
| none | 2/10 | 166/224 | 81.4% | 4.07 | 120 | 126 | 1.04 |
| baseline | 6/10 | 182/224 | 87.7% | 2.33 | 57 | 37 | 3.22 |

结论：

- **多 agent 框架内，审查是必要的。** 关闭审查后解出数从 6 降到 2；有 4 道题在无审查时各差 1–3 个测试，有审查时全部通过。无审查时解出的 2 道题，有审查时同样解出。
- **审查的作用集中在"最后几个测试"。** 通过率只差 3.4 个百分点，解出率差 40 个百分点。
- **本配置没有超过单 agent。** 解出数相同，通过率略低，耗时约 3.7 倍。
- 31 次独立审查中 10 次判返工，没有出错；reviewer 都在 40 轮内给出了结论。
- 3 道审查题上审查没有带来提升（一正、一平、一负），其中 `q_029f2a3b` 上两个多 agent 臂（11/34、9/34）都远低于单 agent（21/34）。

读这些数字时需要注意：样本小且未做显著性检验；reviewer 用的是比 worker 更强的模型，`full` 的收益不能完全归因于审查流程本身。

完整数据：`logs/review_ablation/main/interim_report.md`、`scoreboard.csv`。

### 运行中观察到的问题

| 现象 | 说明 |
|---|---|
| coordinator 把带交付物的计算项派给了 search worker | search worker 没有沙盒，只能在回复里"写"文件，生成极长、反复超时。契约目前不拒绝这种派发 |
| 单次生成过长导致请求超时 | worker 在一次回复里写完整个大脚本，超过 300 秒被切断后原样重试；两层重试叠加，一轮可耗 45 分钟以上 |
| coordinator 把整道题塞进一个计划项 | `q_029f2a3b` 的 `full` 臂把 7 个交付物交给一个 worker，只用了 1 次 worker 调用；独立审查判通过，最终 34 项只过 11 项 |
| 旧版审查遗漏验收条件之外的要求 | 当前 [reviewer 提示词](../../config/prompts/prompt_reviewer.yaml#L49)要求对照任务原文核查本条目范围内的要求 |
| `read_artifact` 读不到 `/app/data` | 输入目录在该工具的可读范围之外。reviewer 仍可执行命令 |
| Claude 做 worker 时全部撞轮数上限，独立审查一次未启动（2026-11-17，`logs/eval/claude48_native`） | worker 看不到 50 轮的上限，一轮只发一个调用；当时框架只审正常结束的 worker。3 道题 10 次 worker 运行全部 `reached_limit`。已改：`worker_turns` 回合时钟、`independent_on_turn_limit` |
| 同一次运行单题成本 $61.67，输入 token 近半按全价计费 | 原生协议下工具结果那一轮只有 `tool_result` 块，原来的缓存断点只打在文本块上，对话部分从未被缓存；逐条裁剪又使前缀每轮变化。已改：断点也打在 `tool_result` 块上，成批裁剪 |
| 网页抓取全部失败 | `scrape_and_extract_info` 的摘要模型返回 `Invalid token`（`.env` 里的 `SUMMARY_LLM_*`）。消融批次里同样如此。search worker 因此只能依靠搜索摘要。未修，属环境配置 |


### 更早的单次运行

消融之前，本配置只有一次完整运行（`q_029f2a3b`）：34 项通过 30 项，2 小时 42 分。当时独立审查因解析缺陷未生效，该缺陷已修复，并在上面的消融中得到验证。

---

## 十三、已知限制

| 限制 | 说明 |
|---|---|
| 历史裁剪范围有限 | 批量裁剪只替换旧的 `user` / `tool` 消息内容，长篇 `assistant` 消息仍占上下文，默认 coordinator 不使用该裁剪策略 |
| 运行限额只有轮数 | 没有单个 worker 的墙钟上限和 token 上限，没有任务级总预算 |
| 派发是同步阻塞的 | coordinator 在 worker 返回前不能做任何事，不能中途取消 |
| search worker 不经过独立审查 | 没有工具层的搜索证据记录可供核查 |
| 没有派发前的 REQ 充分性审查 | REQ 缺口只在交付时由审查者顺带报告 |
| 验收条件不可执行 | `acceptance` 是字符串，由审查判断；除文件存在性外没有程序化的内容检查 |
| 范围判定仍靠模型 | 条目描述只有一句话，尚未派发的条目没有交付物清单可查 |
| reviewer 可执行命令 | 写文件工具已禁用，但 `run_command` 无法限制；"只在快照的 scratch 目录内写入"仅由 prompt 约束 |
| 预算上限不是绝对的 | 阶段把关在重试用尽后放行 |
| 轮数截断不自动续做 | 主循环无法区分轮数用尽与上下文撞限 |
| 契约不校验 worker 是否有沙盒 | 带交付物的条目可以被派给 search worker（见第十二节） |
| 超时重试有两层 | 框架 3 次 × SDK 2 次，且不会提示 worker 分段写文件 |
| 回合时钟与"文件未写完不许结束"可能相互作用 | compute worker 最后一轮被拒绝工具调用后，若交付物仍缺，StallGuard 会再要求它写文件；两边各有重试上限，最坏情况仍以截断结束。未经真实运行验证 |
| 合并调用由模型决定 | 框架建议合并独立调用，计算 worker 的提示词仍倾向每轮执行下一次沙盒调用 |
| 并发环境变量的布尔解析 | 参考 YAML 将 `PARALLEL_TOOL_EXECUTION=false` 解析为非空字符串，`ToolManager` 仍启用并发。串行执行需在角色配置中直接设置布尔值 `tool_execution.parallel: false` |
| 计费汇总偏低 | reviewer 的 token 计入 coordinator 的计数并按其单价计算 |
| 文件修改需整份重写 | 没有按片段修改文件的工具 |
| 只适配了 Harbor sandbox | 文件检查与快照的 `harbor` 模式依赖任务容器；Docker、E2B 版工具未同步 |

---

## 十四、文件索引

| 文件 | 内容 |
|---|---|
| `miroflow/middleware/phase_machine.py` | 阶段状态机：把关、预算、plan 状态、切换、退出门 |
| `miroflow/agents/subtask_contract.py` | 类型化契约：校验、渲染、文件检查、结果块 |
| `miroflow/agents/subtask_review.py` | 独立审查：快照、审查任务组装、结论解析与引用校验、修复请求 |
| `miroflow/agents/base.py` | 派发循环：契约、自动续做、审查、会话存储、归属台账 |
| `miroflow/agents/iterative_agent_with_rollback.py` | 主循环；worker 结果进入结果 hook；保存任务原文 |
| `miroflow/middleware/sandbox_autofill.py` | 向 worker 调用注入 sandbox |
| `miroflow/plan/schema.py` | `plan_file_path`：运行时解析 plan 文件路径 |
| `miroflow/utils/parsing_utils.py` | 长文本工具参数的宽容解析 |
| `miroflow/llm/factory.py` | `pin_base`：固定某个 agent 的模型 |
| `miroflow/logging/progress.py` | `[EF]` 进度事件 |
| `miroflow/llm/tool_protocol.py`、`config/tool_protocol/openai.yaml` | OpenAI 函数声明、提示词、历史配对与消息转换 |
| `miroflow/middleware/turn_clock.py` | worker 首轮预算通知，worker 与 reviewer 的余量提醒和末轮收尾 |
| `miroflow/llm/base.py`、`miroflow/llm/gpt5_openai.py` | 历史裁剪（`keep_tool_result`、`keep_tool_result_batch`）和请求构造 |
| `eval/run_eval.sh`、`eval/README.md` | 评测统一入口与说明 |
| `.env.template`、`eval/launch_env.py`、`tests/utils/test_eval_launcher.py` | 模型和工具环境配置、按角色校验及离线启动测试 |
| `web_app/run_review_web.sh`、`config/agent_review_harness.yaml` | 网页端运行本配置：本地常驻沙盒容器代替 Harbor 任务容器 |
| `tests/llm/test_history_trim_cache.py`、`tests/middleware/test_turn_clock.py` | 裁剪与缓存前缀；回合时钟 |
| `config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml` | 本配置（自包含） |
| `config/eulerbench/ablation/multi_deep_research_compute_phased_review_*.yaml` | 审查消融的各臂，只覆盖 `review_layers` |
| `config/prompts/prompt_outer_deep_research_compute_harbor_phased.yaml` | coordinator prompt（不含流程协议） |
| `config/prompts/prompt_reviewer.yaml` | reviewer prompt（不含 benchmark 专用内容） |
| `scripts/replay_review.py` | 审查重放 |
| `tests/middleware/test_phase_machine.py`、`tests/agents/test_phase_machine_loop.py` | 状态机 |
| `tests/agents/test_subtask_contract.py` | 契约与自动续做 |
| `tests/agents/test_subtask_review.py` | 独立审查；含真实审查输出的用例 |
| `tests/utils/test_long_text_tool_arguments.py` | 长文本参数解析；含真实失败调用的用例 |
