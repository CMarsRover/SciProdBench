# EulerFlow 框架设计说明

## 概览

EulerFlow 是一个面向科研任务的多 agent 框架，核心采用**多 agent 协同 + 三层产物（artifact）审查**架构，适用于 Harbor 格式的科研评测任务（给定输入数据与任务要求，产出代码、结果文件及研究报告，并由隐藏测试集自动评分）。

核心设计原则为**“框架有状态，agent 相对无状态”**：流程编排、预算控制、交付校验与重试均由框架统一持有并执行；agent 仅在单次调用中专注推理判断与具体执行。

| 关注点 | 对应章节 / 文档 |
| --- | --- |
| 安装环境与运行评测 | 本文第一、二节 |
| 从启动命令追踪至 Python 主循环 | [启动调用链](#启动调用链) |
| 修改角色权限、派发契约与审查逻辑 | [角色分配](#角色分配) · [状态归属](#状态归属) · [阶段状态机](#阶段状态机) · [类型化派发](#类型化派发) · [审查闭环](#审查闭环) |
| 框架如何组织和调度 agent | 本文第三节；完整说明书见 [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) |
| 回合控制、工具并发与上下文缓存 | [回合与工具执行](#回合与工具执行) · [上下文与缓存](#上下文与缓存) |
| 配置项与环境变量开关 | 本文第四节 |
| 已知限制 | 本文第五节 |
| 网页端运行、断点恢复与排查 | 本文第六节 |
| 命令行运行自定义问题 | 本文第七节 |
| 评测模式、角色工具清单与启动后检查项 | [`eval/README.md`](eval/README.md) |

---

## 一、安装

EulerFlow 使用 `uv` 管理依赖（`uv.lock` 自动生成，无需手动维护）：

```bash
cd EulerFlow
uv sync          # 按 lock 文件安装依赖至 .venv
```

### 配置密钥

在 `EulerFlow` 目录下执行 `cp -n .env.template .env` 并编辑本机 `.env`；若文件已存在，对照[模板](.env.template)补齐缺失字段即可。

| 用途 | `.env` 字段 | 填写说明 |
| --- | --- | --- |
| 主模型 | `EULERFLOW_MODEL` | Harbor 默认为 `deepseek-v4-pro-0813`，单次运行可通过 `--model` 覆盖 |
| OpenAI 兼容服务 | `OPENAI_BASE_URL`、`OPENAI_API_KEY` | 所有角色共用；服务端须支持 Chat Completions 的 `tools` 与 `tool_calls` |
| 检索与网页抓取 | `SERPER_API_KEY`、`JINA_API_KEY` | 启用搜索或网页抓取工具时填写 |
| 网页摘要 | `SUMMARY_LLM_BASE_URL`、`SUMMARY_LLM_API_KEY`、`SUMMARY_LLM_MODEL_NAME` | 抓取网页并生成摘要时填写 |

单题评测、批量评测、审查重放与网页端启动共用[环境加载脚本](../../../harborformat/scripts/_llm_env.sh)和 [launch_env.py](eval/launch_env.py)，无需依赖仓库根目录的凭据文件。模型地址与密钥按对读取，且已导出的环境变量优先级高于 `.env`。在同一配置来源内，可选的 `EULERFLOW_OPENAI_BASE_URL` / `EULERFLOW_OPENAI_API_KEY` 优先于通用 `OPENAI_*`，供评测与网页端使用。开启默认完整审查时，同一服务需同时支持主模型与 reviewer 所用模型。

---

## 二、启动评测

### 选择 agent 配置

[eval/run_eval.sh](eval/run_eval.sh) 的首个参数用于指定 Harbor 任务的 agent 组织模式。下表同时列出了普通研究任务的配置（通过 [run_single_task.py](scripts/run_single_task.py) 的 `--config` 加载）：

| 模式 | Harbor 评测配置 | 普通研究配置 |
| --- | --- | --- |
| `single`（单 agent） | [搜索与代码执行](config/eulerbench/agent_baseline_search_code_harbor.yaml)：由单个 agent 完成检索、计算与报告撰写 | [基础搜索](config/agent_baseline_search.yaml) · [深度研究](config/agent_deep_research.yaml) · [带计划的深度研究](config/agent_deep_research_plan.yaml) |
| `multi`（多 agent） | [研究与计算](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml)：由 coordinator 拆解派发检索/计算任务并综合报告 | [多 agent 检索](config/agent_multi_deep_research.yaml) · [多 agent 检索与计算](config/agent_multi_deep_research_compute.yaml) |

`multi` 模式默认开启完整审查，可通过 `--review` 调整参与验收的角色（详见[角色分配](#角色分配)）。`ablation` 为批量对照实验命令，会在同一题单上并行对比“多 agent 完整审查”“多 agent 关闭审查”与“单 agent 基线”三组配置。

```bash
cd env/EulerMind/EulerFlow

# 单 agent：前台运行单题
eval/run_eval.sh single --task ../../../harborformat/chemistry/q_909fa571

# 多 agent：先预览题单，再后台启动
eval/run_eval.sh multi --tasks reviewtask --dry-run
eval/run_eval.sh multi --tasks reviewtask --name my_run

# 多 agent：指定 Claude 主模型
eval/run_eval.sh multi --tasks reviewtask \
    --model claude-opus-4-8 --name claude48_openai

# 批量对照实验预览
eval/run_eval.sh ablation --dry-run

# 查看运行状态、跟踪日志、停止任务
eval/run_eval.sh multi --name my_run --status
eval/run_eval.sh multi --name my_run --follow
eval/run_eval.sh multi --name my_run --stop
```

单题评测结果默认写入 `logs/eval/single/<配置名>/`，批量评测默认写入 `logs/eval/<name>/`，建议为每个批次指定独立的 `--name`。

| 日志 / 产物文件 | 内容说明 |
| --- | --- |
| `journal.md` | 每完成一题追加一行记录（测试通过数、耗时、成本） |
| `scoreboard.txt` / `.csv` | 评测计分汇总表 |
| `<臂>/<题>__a<n>/<试验>/agent/eulerflow.stdout` | 单题完整输出日志；执行 `grep '^\[EF '` 可提取事件流 |
| `launches.log` | 每次启动的完整参数记录 |

### 模型选择

主模型按以下优先级确定：`--model` > 已导出的 `MODEL` > `EULERFLOW_MODEL` > 默认值。适配器会依据[模型映射表](../../../harborformat/agents/eulerflow_search_code.py#L128)和 [_euler_llm_overrides](../../../harborformat/agents/eulerflow_search_code.py#L380)，统一覆盖单 agent 或 coordinator 及两个 worker 的模型配置。

| `--model` | 对应配置文件 | 接口协议 |
| --- | --- | --- |
| `deepseek-v4-pro` | `config/llm/base_deepseek.yaml` | OpenAI 兼容 |
| `claude-opus-4-8` | `config/llm/base_claude48.yaml` | OpenAI 兼容 |

reviewer 的模型由 [build_llm_client](miroflow/llm/factory.py#L31) 读取 `pin_base` 固定指定，不随 `--model` 联动，默认使用 `config/llm/base_claude48.yaml`。若当前服务端未提供该模型，可在 `.env` 中通过 `EULERFLOW_REVIEWER_LLM` 指定其他可用配置。

所有角色统一采用 OpenAI 函数调用协议：请求中通过 `tools` 声明工具，模型通过 `tool_calls` 发起调用，框架再以 `role: tool` 及匹配的 `tool_call_id` 回传结果。回复正文中的 XML 标签不会触发工具执行。

---

## 三、核心架构与运行机制

### 启动调用链

以下以 `eval/run_eval.sh multi` 的默认配置为例说明完整执行路径。`harborformat/` 位于工作区根目录，文中链接相对本 README 向上三级；若仅检出 `EulerMind` 子仓库，需在完整工作区中查看相关外部脚本。

| 阶段 | 代码入口 | 核心职责 |
| --- | --- | --- |
| 1. 选择配置 | [eval/run_eval.sh](eval/run_eval.sh#L77) | 根据 `single` / `multi` 与审查策略匹配配置；默认 MDR 批量实验臂为 `full` |
| 2a. 单题启动 | [单题分支](eval/run_eval.sh#L106) → [run_phased_review.sh](../../../harborformat/scripts/run_phased_review.sh#L48) | 导出 `EULERFLOW_HARBOR_CONFIG`，加载 `.env` 并校验所需模型凭据，前台执行 `harbor run` |
| 2b. 批量启动 | [题单分支](eval/run_eval.sh#L125) → [run_review_ablation.sh](../../../harborformat/scripts/run_review_ablation.sh#L154) → [_review_ablation_worker.sh](../../../harborformat/scripts/_review_ablation_worker.sh#L16) | 启动 tmux 前加载 `.env`；`arm_config` 按实验臂选择配置（`full` 使用[继承参考配置的 YAML](config/eulerbench/ablation/multi_deep_research_compute_phased_review_full.yaml)），`--parallel` 控制并发试验数 |
| 3. Harbor 适配 | [EulerFlowSearchCodeAgent.run](../../../harborformat/agents/eulerflow_search_code.py#L257) | 解析已有任务容器，注入 `HARBOR_SANDBOX_CONTAINER`，将题面、配置与模型覆盖项传入宿主机 EulerFlow 子进程，日志重定向至 `agent/eulerflow.stdout` |
| 4. 配置加载与建主 agent | [run_single_task.py 的 main](scripts/run_single_task.py#L416) → [load_config](config/__init__.py#L17) → [test_single_task](scripts/run_single_task.py#L47) → [build_agent_from_config](miroflow/agents/factory.py#L26) | Hydra 合并配置与命令行覆盖项；初始化运行目录及 `PLAN_FILE_PATH`，工厂按 `entrypoint: main_agent` 与 `type` 实例化 coordinator |
| 5. 进入主循环 | [run_single_task](miroflow/benchmark/task_runner.py#L396) → [run_single_retry](miroflow/benchmark/task_runner.py#L290) → [BaseAgent.run](miroflow/agents/base.py#L133) → [run_internal](miroflow/agents/iterative_agent_with_rollback.py#L101) | 每轮依次完成模型调用、工具调用校验、普通工具与子任务执行、结果处理及阶段状态提交 |
| 6. 交付与导出 | [write_report](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L574) → [适配器收尾](../../../harborformat/agents/eulerflow_search_code.py#L339) | 常规科研任务由 coordinator 生成 `/app/report.md`；子进程退出后，适配器按需检查/恢复报告、嵌入图表、导出产物并统计用量 |

> **提示**：核对审查依据时请优先查看 `agent/task_question.txt`。适配器在保留 Harbor 原始 `instruction.md` 的同时，会通过 [_euler_task_question](../../../harborformat/agents/eulerflow_search_code.py#L146) 过滤环境与评分等包装段落。下文所称“任务原文”均指传入 EulerFlow 的该文本。

网页端走独立入口：[run_review_web.sh](web_app/run_review_web.sh) 负责拉起容器与 Web 服务，[Runtime](web_app/core/runtime.py) 派生独立的 Python 执行进程，再由 [TaskExecutor](web_app/core/task_executor.py) 调用 [sandbox_prep](web_app/core/sandbox_prep.py) 准备任务输入。选用 [agent_review_harness.yaml](config/agent_review_harness.yaml) 时，自构建主 agent 起完全复用上述工厂与主循环。

### 设计立场

| 原则 | 含义 |
| --- | --- |
| 确定的事归代码 | 当前所处阶段、剩余预算、交付文件是否存在、缺陷如何路由，均由确定性代码判定 |
| 判断的事归模型 | 如何拆题、选用哪个 worker、如何编写代码、内容是否达标以及如何组织报告，交由模型决策 |
| 不轻信模型输出格式 | 所有需要代码解析的模型输出均配套宽容解析、单次格式修复机会及原文兜底机制 |
| 一切重试均有上限 | 达到重试上限后按策略推进、放行或如实上报，杜绝原地空转 |
| 检查者不经过被检查者 | 审查输入由框架直接组装，缺陷清单由框架原样送达，coordinator 不介入该数据通路 |

coordinator 贯穿整个任务生命周期；worker 与 reviewer 每次调用均创建全新实例，并在调用结束时关闭工具会话。worker 的续做能力依赖框架将已保存的历史对话注入新实例。

```
                         ┌──────────────── 框架（有状态）────────────────┐
                         │ 阶段状态机 │ 预算账本 │ plan 条目状态         │
                         │ 会话存储   │ 归属台账 │ 契约 │ 快照 │ 回合时钟 │
                         └───────────────────────────────────────────────┘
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

### 角色分配

以下四个角色均属于 `multi` 模式。可通过 `--review` 调整验收分工，而规划、派发与计算主流程保持不变。

| 多 agent 审查策略 | ① 文件检查 | ② 独立 reviewer | ③ coordinator 评审 |
| --- | --- | --- | --- |
| `--review full`（默认） | 开启 | 审查计算类交付 | 对未裁决条目给出评审并组织返工 |
| [`--review coordinator`](config/eulerbench/ablation/multi_deep_research_compute_phased_review_coordinator.yaml) | 开启 | 关闭 | 承担全部内容评审与返工调度 |
| [`--review none`](config/eulerbench/ablation/multi_deep_research_compute_phased_review_none.yaml) | 关闭 | 关闭 | 跳过评审与返工，直接综合报告 |

| 维度 | coordinator | agent-worker | compute-worker | reviewer |
| --- | --- | --- | --- | --- |
| 核心职责 | 任务拆解、派发调度、综合成报告 | 文献检索与阅读，产出带引用的调研发现 | 在沙盒内编写代码、执行计算并产出文件 | 对照任务原文独立审查单次交付物 |
| 角色配置 | [main_agent](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L84) | [agent-worker](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L240) | [compute-worker](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L291) | [reviewer](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L359) |
| 角色提示词 | [协调与综合](config/prompts/prompt_outer_deep_research_compute_harbor_phased.yaml) | [检索与引用](config/prompts/prompt_worker_deep_research.yaml) | [计算与交付](config/prompts/prompt_compute_worker_harbor.yaml) | [审查与取证](config/prompts/prompt_reviewer.yaml) |
| 工具与权限边界 | 管理计划、派发子任务、连接沙盒、查看产物、`write_report` | 搜索、抓取、[读取容器文件](miroflow/tool/mcp_servers/reading_mcp_harbor.py#L115)、管理子条目；无代码执行及写文件工具 | 搜索、管理子条目、执行代码、读写文件；不提供 `write_report` | 可查看产物、执行并复跑代码，无专用写文件工具；提示词约束仅在快照 `scratch/` 内写入 |
| 生命周期 | 整个任务共用单一实例 | 每次调用新建 | 每次调用新建 | 每次审查新建 |
| 回合上限 | 40 | 50 | 50 | 40 |

四个角色均基于 `IterativeAgentWithToolAndRollback` 实现。调整工具权限时，先检查各角色的 `tools` 与 `tool_blacklist`，再查看 [ToolManager.get_all_tool_definitions](miroflow/tool/manager.py#L325) 的过滤逻辑；coordinator 还额外受[阶段规则](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L173)约束。注意：仅两个 worker 注册在 [main_agent.sub_agents](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L120) 下，reviewer 由框架在派发循环内动态创建。

### 状态归属

| 追踪的状态 | 持有者与更新时机 | 代码位置 |
| --- | --- | --- |
| 当前阶段、常规/返工计数、待审条目、裁决与成功调用 | 主循环为每次运行创建 `middleware_session`；各中间件按实例隔离存储，阶段状态机在 `after_turn` 统一结算 | [BaseMiddleware._state](miroflow/middleware/base.py#L53) · [PhaseMachineMiddleware._init_state](miroflow/middleware/phase_machine.py#L183) |
| 任务原文、会话与交付归属 | 框架在 coordinator 实例上维护 `_task_description`、`_worker_sessions`、`_worker_session_counters` 和 `_contracts_by_item`，分别用于按会话恢复对话及按计划条目查询文件归属 | [保存任务文本](miroflow/agents/iterative_agent_with_rollback.py#L107) · [登记归属](miroflow/agents/base.py#L341) · [保存会话](miroflow/agents/base.py#L489) |
| 计划与进度 | `PLAN_FILE_PATH` 指向本次运行的 `plan.json`；coordinator 拆解顶层条目，worker 仅可修改子条目，阶段状态机负责更新顶层进度与缺陷备注 | [plan_file_path](miroflow/plan/schema.py#L35) · [计划权限校验](miroflow/tool/mcp_servers/plan_manager_mcp_server.py#L27) · [_set_item](miroflow/middleware/phase_machine.py#L209) |
| 沙盒与交付证据 | `create_sandbox` 连接 Harbor 容器，中间件缓存 `sandbox_id`；容器内持久化 `/app/coding`、`/app/results`、`/app/logs/exec` 与 `/app/logs/review_snapshots` | [连接容器](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L407) · [记录执行](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L490) · [生成快照](miroflow/agents/subtask_review.py#L147) |

三个核心标识符分工明确：`plan_item_id` 标识工作项，`session_id` 标识可续做的 worker 对话，`sandbox_id` 标识执行环境。`plan.json` 仅记录计划进度，进程重启后无法单靠该文件恢复 worker 会话。

### 阶段状态机

```
PLAN → DISPATCH → 派发循环返回
                    ├─ 仍有条目缺少裁决 → REVIEW → 汇总裁决
                    └─ 已有全部裁决 ─────────────→ 汇总裁决
汇总裁决
  ├─ 有缺陷且有额度 → REVISE → 再走派发循环
  ├─ 还有待派工作且有常规额度 → DISPATCH
  └─ 其余 → SYNTHESIZE → write_report
```

**独立审查在派发循环内部完成。** 因此日志中出现 reviewer 却跳过 coordinator 的 `REVIEW` 阶段属于正常流转。追踪单轮 coordinator 调用时，可按以下顺序阅读 [PhaseMachineMiddleware](miroflow/middleware/phase_machine.py#L145)：

1. [before_llm_call 与 after_model](miroflow/middleware/phase_machine.py#L457)：注入当前阶段说明，解析 `VERDICT`，并核对工具权限、计划条目与剩余额度；越界调用默认最多打回 3 次，超限后记录警告并放行。
2. [after_tool_calls_batch](miroflow/middleware/phase_machine.py#L489) 与 [after_turn](miroflow/middleware/phase_machine.py#L503)：前者按调用 ID 收集结构化结果，后者剔除派发前被拒调用后结算额度、更新计划并判定是否需要进入 `REVIEW`。
3. [_finish_review](miroflow/middleware/phase_machine.py#L265) 与 [_on_no_calls](miroflow/middleware/phase_machine.py#L395)：前者将通过项标记为 `done`、将未解决缺陷写入计划，满足返工条件则切入 `REVISE`，额度耗尽则将失败项标记为 `cancelled`；后者处理无工具调用的纯文本回复，校验是否已调用必需的 `compute-worker` 及是否成功执行 `write_report`（催促次数同样设有上限）。

### 回合与工具执行

模型单次回复可同时发起多个工具调用，合并计为一回合。回合上限按单次 agent 运行独立计数；worker 续做时虽恢复历史对话，但回合数重新起算。coordinator 派发 worker 的次数另行统计。

| 角色 | 默认上限 | [回合时钟](miroflow/middleware/turn_clock.py#L85)提醒策略 |
| --- | --- | --- |
| coordinator | 40 回合 | 不挂载回合时钟，由阶段状态机提示剩余派发额度 |
| 两个 worker | 每次运行 50 回合 | 首轮结束后告知总回合数及合并调用技巧；剩余 25、10、4 回合时分别提醒 |
| reviewer | 每次审查 40 回合 | 剩余 10、4 回合时提醒，不发送 worker 首轮通知 |

回合时钟将提醒追加在最近一次工具结果之后，不修改系统提示词。若 worker 或 reviewer 在最后一回合仍尝试调用工具，[after_model](miroflow/middleware/turn_clock.py#L104) 最多打回两次并要求提交最终报告或审查结论。[主循环](miroflow/agents/iterative_agent_with_rollback.py#L432)将末轮正常交卷记为 `completed`，仅当耗尽回合仍未收尾（或逼近上下文上限触发截断）时才记为 `reached_limit`。

**同轮并发执行机制**：[ToolManager.execute_tool_calls_batch](miroflow/tool/manager.py#L630) 默认并发执行同一批次内的普通工具调用（单批最多取前 10 个，结果仍按调用顺序返回）。worker 可在单轮内并发检索多个关键词或读取多个独立文件；若存在前后依赖（如先写脚本再运行），需将步骤串入同一条命令或等待下一轮获取结果后再继续。[首轮通知](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L65)会引导模型合并独立调用，但框架不会自动合并。coordinator 同时派发多个 worker 时，则走独立的[并发派发路径](miroflow/middleware/parallel_worker.py#L57)。

### 类型化派发

[BaseAgent.init_tool_definitions](miroflow/agents/base.py#L204) 通过调用 [expose_sub_agents_as_tools](miroflow/utils/tool_utils.py#L65)，将两个 worker 封装为工具暴露给 coordinator，并由工具名区分新建任务与恢复会话：

| 工具名 | 接口约定 | 框架处理流程 |
| --- | --- | --- |
| [execute_subtask](miroflow/agents/subtask_contract.py#L83) | 必填 `subtask`、`plan_item_id`、`deliverables`（纯检索填 `[]`）；派发提示词要求逐条列出 `acceptance`，接口层允许省略（默认 `[]`） | [注入 sandbox_id](miroflow/middleware/sandbox_autofill.py#L97) → [parse](miroflow/agents/subtask_contract.py#L136) 校验顶层条目、文件路径与计算沙盒 → [render_task](miroflow/agents/subtask_contract.py#L185) 渲染任务文本；契约非法直接返回 `rejected`，不启动 worker 且不扣减额度 |
| [continue_subtask](miroflow/utils/tool_utils.py#L50) | 必填 `session_id`（取自历史报告中的 `worker_session_id`）与 `instruction`；多项同时返工时需在指令中注明 `Plan item ID: <id>`，供[状态机定位条目](miroflow/middleware/phase_machine.py#L320) | [恢复会话](miroflow/agents/base.py#L295)时复用原契约、系统提示词与历史对话，追加未解决的阻断缺陷并新建 worker 实例继续执行 |

[run_sub_agents_as_mcp_tools](miroflow/agents/base.py#L529) 根据配置选择串行或[并发派发](miroflow/middleware/parallel_worker.py#L57)（参考配置单轮最多并发 4 个 worker），coordinator 等待整批返回。每次派发均经由 [_make_sub_agent_dispatch](miroflow/agents/base.py#L268) 内部的 `_dispatch`，串联起执行、补交、审查、修复与会话持久化全过程。

### 审查闭环

三层审查的职责划分如下：第一、二层在 worker 结果返回 coordinator 之前完成，第三层仅处理尚无确定裁决的条目。

| 审查层 | 代码入口 | 触发条件与流转去向 |
| --- | --- | --- |
| ① 文件检查 | [missing_deliverables](miroflow/agents/subtask_contract.py#L242) · [补交与送审分支](miroflow/agents/base.py#L389) | 校验契约声明的交付文件是否存在且非空；正常结束但缺文件时，默认令原会话补交 1 次；被截断提交按下方规则处理 |
| ② 独立审查 | [subtask_review 配置](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L143) · [run_review](miroflow/agents/subtask_review.py#L434) | 默认仅覆盖 `compute-worker`；[build_brief](miroflow/agents/subtask_review.py#L367) 组装任务原文、工作拆分、契约、快照与 worker 报告，交由 reviewer 对照原文核查本条目职责范围；快照不可用时提示 reviewer 以只读方式核查当前交付物 |
| ③ coordinator 评审 | [_framework_verdict](miroflow/middleware/phase_machine.py#L296) · [after_model](miroflow/middleware/phase_machine.py#L460) | 若 worker 失败、中止、缺文件或独立审查判返工，框架直接判定 `REVISE`；独立审查通过则判定 `PASS`；搜索类报告、审查异常等无裁决条目交由 coordinator 给出 `VERDICT[id]`，且已有框架裁决不可被覆盖 |

- **被截断提交的处理**：[派发循环](miroflow/agents/base.py#L404)首先执行文件检查。若状态为 `reached_limit` 且缺文件，则跳过自动补交与独立审查，直接由状态机判返工；若保留了会话、未检出缺失文件，且 `independent` 与 `independent_on_turn_limit` 均已开启，计算任务仍会送交独立审查，同时框架会[提示 reviewer](miroflow/agents/base.py#L430) 该报告为截断触发的强制总结。文件检查不可用时（`missing=None`）同样满足送审条件，并在结果块中标注 `NOT verified`。
- **缺陷如何回传 worker**：[parse_review](miroflow/agents/subtask_review.py#L314) 会校验阻断缺陷是否具备有效证据、引用片段能否匹配任务原文，不满足条件者降级为备注。[ReviewOutcome.followup](miroflow/agents/subtask_review.py#L196) 生成缺陷清单后，[派发循环](miroflow/agents/base.py#L472)将其原样送回原 worker 会话；修复完成后再次执行文件检查、快照冻结与 reviewer 复核。备注与 `req_gap` 则转交 coordinator 处理。
- **返工与派发额度扣减**：单次派发内默认包含 1 次缺文件补交与 1 轮独立审查驱动的修复，这两类操作消耗模型调用，但不额外扣减派发额度。[attach_outcome](miroflow/agents/subtask_contract.py#L274) 负责把结果封装为供 coordinator 阅读的 `[subtask_result]` 及供状态机消费的 `result["contract"]`。若交付仍未通过，进入 `REVISE` 后实际派出的调用优先消耗 1 次预留额度，用尽后再扣减 4 次常规额度中的余额。
- **沿日志排查问题**：在单题日志 `agent/eulerflow.stdout` 中，可按 `[EF ` 与会话编号（如 `compute-worker#1`）追踪 `dispatch → finished → file check → review → continue` 全链路。对应自动化测试覆盖了[阶段循环](tests/agents/test_phase_machine_loop.py)、[契约与补交](tests/agents/test_subtask_contract.py)、[阻断、修复与复核](tests/agents/test_subtask_review.py#L170)以及[各实验臂配置](tests/utils/test_review_harness_config.py)。

### 上下文与缓存

框架会持久化 worker 会话以支持续做；每次发起模型请求时，LLM 客户端会构造独立消息副本，精确控制本轮实际发送的上下文：

1. **分批裁剪**：[LLMClientBase._remove_tool_result_from_messages](miroflow/llm/base.py#L246) 始终保留首条任务消息。两个 worker 与 reviewer 对后续的 `user` / `tool` 消息进行计数（单条消息包含多个工具结果时仅计为 1 条）。默认保留阈值与裁剪步长均为 15：累计至 29 条时全量保留，第 30 条触发首次裁剪（将最早 15 条内容替换为占位文本），第 45 条再次替换 15 条。批次间隔内裁剪边界保持稳定，有利于提升请求前缀缓存命中率。该规则不裁剪 `assistant` 消息，且默认不对 coordinator 启用。
2. **调用与结果配对修复**：发送请求前，[配对修复逻辑](miroflow/llm/tool_protocol.py#L116)会为缺失结果的工具调用补齐占位内容，随后[转换为标准 OpenAI 消息格式](miroflow/llm/tool_protocol.py#L231)，同轮多个结果按调用 ID 分别回传。
3. **缓存统计**：分批裁剪降低了历史消息前缀的变动频率，实际缓存命中量取决于兼容服务端返回的用量字段，详见[费用摘要](miroflow/billing/tracker.py#L98)。

---

## 四、配置说明

参考 harness 采用单文件自包含配置：

```text
config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml
```

全局共享开关位于文件顶部；各角色的回合上限、工具并发、审查范围及修复轮数定义在对应角色配置块中。

| 配置项 | 默认值 | 作用说明 | 环境变量 |
| --- | --- | --- | --- |
| `tool_protocol` | `openai` | 为所有角色加载[统一工具协议](config/tool_protocol/openai.yaml)，客户端仅执行结构化函数调用 | 固定 |
| `worker_turns.clock` | `true` | 控制两个 worker 的回合通知、提醒与末轮收尾（关闭后回合上限依然生效；reviewer 单独配置） | `EULERFLOW_WORKER_TURN_CLOCK` |
| `worker_turns.remind_at` | `[25, 10, 4]` | worker 剩余对应回合数时触发提醒 | — |
| `worker_turns.announce` | 见配置文件 | 首轮结束后发送给 worker 的通知原文（说明总回合数、回合定义及合并调用方法） | — |
| reviewer 的 `TurnClockMiddleware.remind_at` | `[10, 4]` | reviewer 剩余回合提醒阈值 | — |
| 各角色 `tool_execution.parallel` | `true` | 同批普通工具并发执行开关（环境变量布尔值解析限制见第五节） | `PARALLEL_TOOL_EXECUTION` |
| `ParallelWorkerMiddleware.max_concurrency` | `4` | 单题内并发运行的 worker 上限 | — |
| worker / reviewer 的 `llm.keep_tool_result` | `15` | 除首条任务消息外，裁剪时至少保留的最近消息条数 | — |
| `keep_tool_result_batch` | `15` | 每次批量替换的旧消息条数（配合保留量形成 15–29 条滑动窗口；设为 `1` 时退化为逐条裁剪） | `EULERFLOW_TRIM_BATCH` |
| `review_layers.file_check` | `harbor` | 第 ① 层文件检查策略；设为 `none` 关闭 | — |
| `review_layers.file_check_resume` | `1` | 缺文件时允许原 worker 续做补交的次数 | — |
| `review_layers.independent` | `true` | 第 ② 层独立审查开关 | — |
| `review_layers.independent_on_turn_limit` | `true` | 允许满足[送审条件](#审查闭环)的 `reached_limit` 提交进入独立审查 | — |
| `main_agent.subtask_review.workers` / `rounds` | `[compute-worker]` / `1` | 独立审查覆盖的 worker 列表，以及单次派发内的修复轮数上限 | — |
| `review_layers.coordinator` | `true` | 第 ③ 层 coordinator `REVIEW` 阶段开关 | — |
| `review_layers.revision` | `true` | 评审不通过后进入 `REVISE` 返工阶段的开关 | — |

消融实验配置位于 `config/eulerbench/ablation/` 目录，均继承自该参考文件且仅覆盖 `review_layers`。单 agent 基线配置为 `config/eulerbench/agent_baseline_search_code_harbor.yaml`。

工具协议细节（各角色可用工具及 prompt 注入方式）可参阅 [`eval/README.md`](eval/README.md) 以及 `env/EulerMind/README.md` 中的“框架如何给模型配工具”一节。

---

## 五、已知限制

| 限制项 | 详细说明 |
| --- | --- |
| 网页抓取当前不可用 | `scrape_and_extract_info` 调用的摘要模型返回 `Invalid token`，需排查 `.env` 中的 `SUMMARY_LLM_*` 配置；抓取失败时，agent-worker 仅能依赖搜索摘要 |
| 带文件交付物的条目可能被派给 agent-worker | agent-worker 可读取容器文件但无写文件工具，目前契约校验尚未拦截此类错配派发，导致缺失文件无法由其补交 |
| compute-worker 仍倾向逐轮执行 | [计算提示词](config/prompts/prompt_compute_worker_harbor.yaml#L124)按“下一次沙盒调用”组织步骤（允许同时更新计划）；尽管回合通知鼓励合并独立调用，实际调用组合仍取决于模型决策 |
| 工具并发环境变量的布尔解析缺陷 | 参考 YAML 中的 `oc.env` 会将 `PARALLEL_TOOL_EXECUTION=false` 传入为非空字符串，被 [ToolManager](miroflow/tool/manager.py#L119) 误判为真；如需串行执行，请在对应角色 YAML 中显式设置布尔值 `tool_execution.parallel: false` |
| OpenAI 兼容接口原生协议未经端到端实测 | 目前仅具备单元测试覆盖 |
| 回合时钟与“缺文件禁止结束”校验可能冲突 | compute-worker 在末轮被拒绝工具调用后，若交付物仍缺失，另一道校验会再次要求其写文件；双方虽均有重试上限，最坏情况下仍会以截断结束 |
| 审查范围边界依赖模型判断 | 本条目职责范围内遗漏的要求仍可构成阻断缺陷，无人负责的要求仅记录为 `req_gap` 交由 coordinator 处理（参见[范围规则](config/prompts/prompt_reviewer.yaml#L49)） |
| reviewer 的只读约束非强隔离 | [文件查看工具](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L325)的可读目录未包含 `/app/data`；此外 reviewer 仍可执行命令，写入范围主要依赖提示词约束 |
| 超时重试存在两层叠加 | 框架层 3 次 × SDK 层 2 次；单次生成耗时过长时，单轮累计可能超过 45 分钟 |
| 资源限额仅控制回合数 | 尚未针对单个 worker 设置墙钟时间（wall-clock）上限与 token 上限 |
| 计费归因偏低 | reviewer 消耗的 token 目前计入 coordinator 账目并按其单价折算 |

完整限制清单请参见架构说明书第十三节。

---

## 六、网页端运行

网页端与 Harbor 评测共用同一套 agent 主循环，通过本地 Docker 容器提供 `/app` 工作区，默认同一时间仅运行一项研究。以下命令均在 `EulerFlow/` 目录下执行。

### 首次准备

运行环境要求 macOS 或 Linux，并已安装 Docker、`uv`、Node.js 与 npm。先确认依赖就绪、Docker 服务可访问且本地沙盒镜像存在：

```bash
uv sync
docker info
docker image inspect miroflow-sandbox:latest --format '{{.Id}}'
```

- 仅在 Docker 可用且镜像缺失时，执行 `bash docker/sandbox/build.sh` 构建镜像；若遇到 `permission denied`，请先排查当前用户的 Docker 访问权限。
- 按[配置密钥](#配置密钥)准备本机 `.env`（参见[环境模板](.env.template)）：模型地址与密钥须成对填写，优先级规则同第一节（环境变量高于 `.env`，同一来源内 `EULERFLOW_OPENAI_*` 高于 `OPENAI_*`）；启用文献检索与网页抓取时，需额外填写 `SERPER_API_KEY` 与 `JINA_API_KEY`。

### 启动与重连

```bash
bash web_app/run_review_web.sh
```

[启动脚本](web_app/run_review_web.sh)会自动构建前端并拉起 Web 服务（无需另开 Vite）。启动完成后访问 [http://127.0.0.1:8000/](http://127.0.0.1:8000/)；若端口被占用，可通过 `MIROFLOW_PORT=8001 bash web_app/run_review_web.sh` 切换端口并按终端提示地址访问。

| 终端提示 | 含义 |
| --- | --- |
| `Sandbox OK` | 已验证容器用户可写入代码与结果目录，且可读取产物快照 |
| `Reconnecting Web to active runner` | 独立执行进程仍在运行，脚本跳过容器初始化与自检；直接打开原会话即可继续查看，无需重新提交 |

> **注意**：升级前请先等待旧版进程内任务结束。新版任务由[独立进程](web_app/core/runner.py)承载，仅需重启 Web 服务时，在终端按 `Ctrl+C` 后重新执行上述启动命令即可（运行中的任务将继续沿用原配置）；但关闭 Docker、终止执行进程或重启电脑会中断任务。

### 提交研究

1. 点击「新建研究」，在「研究配置」中按需选择下表配置。
2. 输入研究问题，可通过回形针图标上传单个文件或 ZIP 工作区。使用 Harbor 沙箱时，上传内容默认置入 `/app/data/`（若 ZIP 仅含单一顶层目录，解压时会自动剥离该层）；可编辑代码副本存放于 `/app/coding/`，结果输出至 `/app/results/`，最终报告写入 `/app/report.md`。
3. 提交后，可在「研究轨迹」查看工具调用与返回、在「任务分工图」查看主 agent、计划与 worker 的拓扑关系（点击 worker 可展开详情），并在「计算沙箱」中预览、下载文件或切换历史版本。

| 配置 | 用途说明 |
| --- | --- |
| [agent_review_harness.yaml](config/agent_review_harness.yaml) | 网页端默认配置；继承参考 harness，可通过 `EULERFLOW_WEB_MODEL` 指定 coordinator 与两个 worker 的模型，reviewer 模型由 `EULERFLOW_REVIEWER_LLM` 指定 |
| [agent_multi_deep_research_compute_harbor_review.yaml](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml) | 「模拟计算」快捷入口，直接沿用参考配置中各角色的模型设置 |
| [agent_no_review.yaml](config/agent_no_review.yaml) | 关闭审查闭环，用于无审查对照运行 |

> **注意**：提交新任务会清空共享容器内的 `/app` 目录，请提前确认所需产物已归档或下载。仅在沙箱空闲时使用 `bash web_app/run_review_web.sh --reset`（清空工作区并重启服务）或 `bash web_app/run_review_web.sh --stop`（移除容器）；日常仅重启 Web 服务时请勿使用这两个参数。

### 断点与重试

- **自动断点与恢复**：主 agent 每完成一轮工具调用后，[断点模块](web_app/core/checkpoint.py)会自动保存对话、阶段状态、计划、worker 会话及沙箱输出。任务暂停或失败后，界面按钮显示「从断点继续」即可从最近一次完整断点恢复；显示「重新运行」则从头开始。
- **恢复前提与副作用**：断点恢复依赖原上传文件、兼容配置及相同镜像；恢复时未完成的轮次可能会重新发起工具与模型调用，产生重复操作及额外费用。
- **worker 请求重试与超时**：worker 的模型请求遇到连接错误、超时或 HTTP `408` / `500` / `502` / `503` / `504` 时，最多追加 2 次重试（退避间隔 2 秒、4 秒）；认证与计费类错误不触发重试。网页端默认模型调用超时为 300 秒，可通过 `LLM_CALL_TIMEOUT` 调整。

### 运行记录与排查

| 路径 | 内容说明 |
| --- | --- |
| `web_app/sessions/<id>.json` | 会话状态及本次运行目录 `log_path` |
| `web_app/sessions/.runtime/<id>/` | 独立进程日志 `runner.log` 与最近完整断点 `checkpoint.zip` |
| `logs/web_runs/<run>/` | 每次运行独立的任务轨迹、计划、报告、重试记录 `retries.jsonl` 与产物归档 `sandbox.zip`（按实际执行阶段生成） |

执行期间每约 15 秒更新一次沙箱快照，任务结束时执行最终归档。归档范围覆盖 `/app/coding/`、`/app/results/` 与 `/app/report.md` 下的普通非隐藏文件，上限为 500 个文件、总计 64 MiB；若快照不完整则保留上一份完整断点。删除网页会话不会自动清理磁盘上的日志、断点或归档文件。

**常见异常排查**

- **网页显示断线**：先检查 [Web 健康接口](http://127.0.0.1:8000/api/health)（自定义端口请替换对应地址）；若服务已退出，按[启动与重连](#启动与重连)步骤重新拉起。
- **主 agent 轮次停滞**：检查 worker 工具调用进展、最近事件时间与 `runner.log`（等待并行子任务期间主 agent 轮次保持不变属正常现象）；若出现 HTTP `402`，请核查当前模型账户的额度与付费状态。
- **沙箱显示零产物**：执行 `docker exec eulerflow-web-sandbox ls -lh /app/coding /app/results` 核对容器内实际文件（若自定义了容器名，替换为 `WEB_SANDBOX_NAME`）；若网页展示的是历史快照，请确认当前选中的是最新运行记录。

**开发调试（SSE 事件流）**

研究轨迹、任务分工图、计算沙箱与指标面板共用 `GET /api/tasks/{id}/events?since=N`：SSE 的 `event` 负责回放序号大于 `N` 的事件，`update` 触发各视图刷新，`status` 与 `done` 分别标志状态变更和本次运行结束。从断点恢复并开启新一次运行后，事件游标从 `0` 重新计数。

---

## 七、命令行自定义运行

除 Harbor 评测与网页端外，EulerFlow 也支持通过命令行直接运行自定义科研问题（需提前在 `.env` 中配置 `OPENAI_*`、`SERPER_*` 等字段）：

```bash
# 运行单个问题
.venv/bin/python scripts/run_single_task.py \
  --config config/agent_deep_research.yaml \
  --task-question "你的问题"

# 批量运行：将问题整理为 data/my_queries.jsonl
LLM_REQUEST_TIMEOUT=120 LLM_CALL_TIMEOUT=180 LLM_MAX_RETRIES=2 \
.venv/bin/python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --model config/llm/base_custom.yaml \
  --max-concurrent 1
```

输出默认保存在 `logs/single_task_tests/`，也可通过 `--output-dir` 自定义路径。

---

## 八、常见问题

| 现象 | 原因 | 处理方式 |
| --- | --- | --- |
| 启动后长时间卡在 `Starting MCP server 'plan-manager-mcp-server' ...` 无输出（代理环境） | `markitdown` 依赖的 `magika` 在 import 阶段会经 HTTP 代理联网初始化，代理握手异常时导致阻塞 | 代码已改为懒加载（`miroflow/tool/mcp_servers/utils/smart_request.py`、`miroflow/utils/file_content_utils.py`）；若仍复现，执行 `unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY` 或 `export NO_PROXY=127.0.0.1,localhost` |
| 报错 `Unknown option: --tasksenv/EulerMind/...` | 命令过长，复制粘贴时折行丢失了空格 | 先 `cd env/EulerMind/EulerFlow`，并使用短题单名 `--tasks reviewtask` |
| 修改代码后，正在运行的试验行为未生效 | 运行中的试验进程不会热重载代码 | 执行 `--stop` 停止后，更换新的 `--name` 重新启动 |
| 试验耗时异常偏长，且 `journal.md` 出现 `no log written for N min` | 本机进入休眠或网络中断 | 保持设备唤醒；将受影响的试验登记至 `<结果目录>/excluded_cells.tsv` 后重跑 |
| 日志中未出现 `starting independent reviewer` | worker 遭截断且交付文件不齐，或 `review_layers.independent` 被设为 `false` | 检查同一日志中的 `finished: status=` 与 `file check` 两行输出定位原因 |

网页端异常排查见第六节[运行记录与排查](#运行记录与排查)，更多评测排查案例见 [`eval/README.md`](eval/README.md) 中的“遇到过的问题”。

---

## 九、文档与维护

| 文档 | 内容概览 |
| --- | --- |
| [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) | 参考 harness 完整说明书：状态管理、四项框架职能、状态机、接口契约、异常处理与文件索引 |
| [`eval/README.md`](eval/README.md) | 评测模式、角色工具清单、启动方式与检查项 |
| `env/EulerMind/README.md` | 工具调用协议说明 |
| `docs/architecture/harness_overview.md`、`harness.md` | 分层架构鸟瞰；middleware 与 plan 实现细节 |

**维护约定**：修改框架核心逻辑或参考配置时，须同步更新本文第三节的运行机制、第四节的默认值、第五节的已知限制及架构说明书，并在架构说明书的更新记录中注明日期。
