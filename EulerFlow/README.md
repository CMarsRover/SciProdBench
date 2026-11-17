# EulerFlow

EulerFlow 是一个多 agent 科研任务框架。本文说明它的参考 harness：**多 agent + 三层 artifact 审查**，用于 Harbor 格式的科研任务（给定数据和要求，产出代码、结果文件和报告，由隐藏测试评分）。

核心设计一句话：**框架有状态，agent 相对无状态。** 流程、预算、检查、重试由框架持有和执行；agent 只在被调用的那一次里做判断和执行。

| 想了解 | 看哪里 |
|---|---|
| 怎么装、怎么跑 | 本文第一、二节 |
| 框架怎么组织 agent | 本文第三节；完整说明书 [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) |
| 有哪些配置开关 | 本文第四节 |
| 2026-11-17 修复的四个问题 | 本文第五节 |
| 实测结果与已知限制 | 本文第六、七节 |
| 评测模式、每个角色的工具清单、启动后的检查项 | [`eval/README.md`](eval/README.md) |

---

## 一、安装

依赖用 uv 管理（`uv.lock` 自动生成，不需要手工维护）。

```bash
cd EulerFlow
uv sync          # 按 lock 安装依赖到 .venv
```

需要准备的密钥：

| 文件 | 内容 | 谁用 |
|---|---|---|
| 仓库根目录 `tensior-dpsk-v4.yaml` | OpenAI 兼容接口的地址与密钥 | coordinator、worker、单 agent 基线（走 OpenAI 兼容客户端时） |
| 仓库根目录 `config-claude48.yaml` | Anthropic 接口的地址与密钥 | reviewer；以及 `--model claude-opus-4-8-anthropic` 时的全部角色 |
| `EulerFlow/.env` | `SERPER_*`（搜索）、`JINA_*` 与 `SUMMARY_LLM_*`（网页抓取与摘要）等工具密钥 | 搜索和抓取工具 |

评测脚本启动时读前两个文件并导出为 `OPENAI_*`、`ANTHROPIC_*` 环境变量；可用 `LLM_YAML`、`REVIEWER_YAML` 指向别的文件。

---

## 二、启动评测

统一入口是 `eval/run_eval.sh`。

```bash
cd env/EulerMind/EulerFlow

# 参考 harness，跑一道题（前台，实时显示事件）
eval/run_eval.sh review --task ../../../harborformat/chemistry/q_909fa571

# 参考 harness，跑一个题单（后台 tmux，可断点续跑）
eval/run_eval.sh review --tasks reviewtask --name my_run

# 换模型和工具协议：Claude 走 Anthropic 接口，原生工具调用
eval/run_eval.sh review --tasks reviewtask --protocol native \
    --model claude-opus-4-8-anthropic --name claude48_native

# 审查消融：同一批题上跑 full / none / baseline
eval/run_eval.sh ablation

# 看进度 / 跟日志 / 停止
eval/run_eval.sh review --name my_run --status
eval/run_eval.sh review --name my_run --follow
eval/run_eval.sh review --name my_run --stop
```

| 模式 | 含义 |
|---|---|
| `review` | 多 agent + 三层审查（参考 harness） |
| `none` | 多 agent，审查全关（消融用） |
| `coordinator` | 多 agent，只关独立审查者（消融用） |
| `baseline` | 单 agent，自己搜索加写代码 |
| `ablation` | `review` + `none` + `baseline` 跑同一批题，给出配对计分表 |

结果默认写到 `logs/eval/<name>/`：

| 文件 | 内容 |
|---|---|
| `journal.md` | 每完成一题记一行（测试通过数、耗时、成本） |
| `scoreboard.txt` / `.csv` | 计分表 |
| `<臂>/<题>__a<n>/<试验>/agent/eulerflow.stdout` | 单题完整日志；`grep '^\[EF '` 得到事件流 |
| `launches.log` | 每次启动的参数 |

跑批量时保持电脑不睡眠（接电、开盖，`caffeinate -dims -t 86400 &`）。

### 模型怎么选

`--model` 的名字决定用 `config/llm/` 下的哪个文件，作用于 coordinator 和两个 worker（映射表在 `harborformat/agents/eulerflow_search_code.py`）：

| `--model` | 配置文件 | 接口 |
|---|---|---|
| `deepseek-v4-pro`（默认） | `config/llm/base_deepseek.yaml` | OpenAI 兼容 |
| `claude-opus-4-8` | `config/llm/base_claude48.yaml` | OpenAI 兼容（经中转） |
| `claude-opus-4-8-anthropic` | `config/llm/base_claude48_anthropic.yaml` | Anthropic |

reviewer 的模型固定为 `base_claude48_anthropic.yaml`，不随 `--model` 变；用 `EULERFLOW_REVIEWER_LLM` 更换。

接口与工具协议的组合里，实跑过的有三种：OpenAI 兼容 + 文本协议（DeepSeek）、Anthropic + 文本协议、Anthropic + 原生协议。**OpenAI 兼容 + 原生协议只有单元测试，没有对真实接口跑过。**

---

## 三、框架怎么工作

### 设计立场

| 原则 | 含义 |
|---|---|
| 确定的事归代码 | 现在处于哪一步、还剩多少预算、文件在不在、缺陷送给谁，都由代码判定 |
| 判断的事归模型 | 怎么拆题、用哪个 worker、怎么写代码、内容是否达标、报告怎么写 |
| 模型输出不可信其形式 | 代码要解析的模型输出都有宽容解析、一次修复机会和原文兜底 |
| 一切重试都有上限 | 上限用尽后或推进、或放行、或如实上报，不会原地空转 |
| 检查者不经过被检查者 | 审查者的输入由框架组装，缺陷由框架送达，coordinator 不在这条路径上 |

"相对无状态"的含义：每个 agent 实例是一次性的，调用结束即销毁。worker 能"接着干"，是因为框架保存了它的对话，下一次调用时交给一个新建的实例。

```
                         ┌──────────────── 框架（有状态）────────────────┐
                         │ 阶段状态机 │ 预算账本 │ plan 条目状态        │
                         │ 会话存储   │ 归属台账 │ 契约 │ 快照 │ 回合时钟 │
                         └────────────────────────────────────────────────┘
                                 ▲ 读写                    ▲ 读写
   任务 ──► coordinator ── execute_subtask ──► 派发循环 ──► worker（一次性实例）
            （拆解/综合）                         │              │ 写文件、跑代码
                 ▲                                │◄─────────────┘ 报告
                 │                                │ ① 文件检查 ──缺失──► 同一 worker 续做
                 │                                │ ② 冻结快照
                 │                                │ ③ reviewer（一次性实例，独立模型）
                 │                                │      阻断缺陷 ──原样──► 同一 worker 修
                 │                                │      修完 ──► reviewer 复核
                 └──── 报告 + 结果块 + 审查结论 ──┘
```

### 四个角色

| | coordinator | agent-worker | compute-worker | reviewer |
|---|---|---|---|---|
| 职责 | 拆解、派发、综合成报告 | 搜索、阅读，产出带引用的发现 | 在沙盒里写代码、计算、产出文件 | 对照任务原文审一次交付 |
| 工具 | plan、只读查看、`write_report`，按阶段开放；把 worker 当工具调用 | 搜索、抓取、阅读 | 沙盒读写与执行、搜索 | 沙盒只读查看与执行 |
| 沙盒 | 只读 | 无 | 读写 | 只读（审的是冻结快照） |
| 生命周期 | 整个任务一个实例 | 每次调用新建 | 每次调用新建 | 每次审查新建 |
| 回合上限 | 40 | 50 | 50 | 40 |

### 阶段状态机

```
PLAN ──► DISPATCH ──► REVIEW ──► REVISE ──► SYNTHESIZE
             ▲           │          │
             └───────────┴──────────┘     还有未关闭条目且预算未尽
```

coordinator 每个阶段只能用该阶段开放的工具，越界的一轮会被打回。阶段切换只依据事实：已执行的调用、worker 结果里的结构化结论、plan 文件、剩余预算（默认 4 次 worker 调用加 1 次返工）。模型的叙述不参与判断。

### 类型化派发

coordinator 调 `execute_subtask` 时必须给出：`subtask`（目标）、`plan_item_id`（对应哪个计划条目）、`deliverables`（必须产出的文件路径）、`acceptance`（验收条件）。框架在创建 worker 之前校验，不合法就不运行 worker、不扣预算。沙盒由框架注入，不由模型填写。

### 三层审查

由便宜到昂贵，前一层不过就不进入后一层。

| 层 | 检查什么 | 谁判定 | 不通过时 |
|---|---|---|---|
| ① 文件检查 | 契约声明的每个交付物存在且非空 | 框架 | 缺失清单退回同一 worker |
| ② 独立审查 | 交付内容是否满足任务原文中属于本条目的要求 | reviewer：独立上下文、独立模型，审冻结快照 | 阻断缺陷原样退回同一 worker，修完复核 |
| ③ coordinator 评审 | 同上 | coordinator | 判 REVISE，占返工额度 |

第 ③ 层只在前两层没有给出结论时发生。reviewer 的阻断缺陷必须逐字引用任务原文，框架核对引用确实存在，核对不上的降级为备注。

### 回合预算由框架告知

`max_turns` 是 agent 看不到的硬上限。回合时钟（`TurnClockMiddleware`）把它放进对话：第一回合后告知总回合数；剩余回合到达设定值时提醒；最后一回合拒绝工具调用，要求交出结论。worker 和 reviewer 都挂了回合时钟。通知追加在工具结果之后，不改 system prompt。

---

## 四、配置

参考 harness 是一个自包含的文件：

```
config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml
```

所有开关集中在文件顶部，下面各块通过插值引用。

| 配置项 | 默认 | 作用 | 环境变量 |
|---|---|---|---|
| `tool_protocol` | `text` | 工具调用的交换方式：`text`（模型在正文里写 `<use_mcp_tool>`）或 `native`（向接口声明工具，收发结构化调用）。对应 `config/tool_protocol/` 下的文件 | `EULERFLOW_TOOL_PROTOCOL` |
| `worker_turns.clock` | `true` | 是否给 worker 开回合时钟 | `EULERFLOW_WORKER_TURN_CLOCK` |
| `worker_turns.remind_at` | `[25, 10, 4]` | 剩余这些回合时各提醒一次 | — |
| `worker_turns.announce` | 见文件 | 第一回合后发给 worker 的通知原文：总回合数、一回合的定义、合并调用的做法 | — |
| `keep_tool_result_batch` | `15` | worker 和 reviewer 保留最近 15 个工具结果；本项决定裁剪位置每多少个结果移动一次。取 1 为逐条裁剪 | `EULERFLOW_TRIM_BATCH` |
| `review_layers.file_check` | `harbor` | 第 ① 层；`none` 关闭 | — |
| `review_layers.file_check_resume` | `1` | 缺文件时让 worker 续做的次数 | — |
| `review_layers.independent` | `true` | 第 ② 层：独立审查 | — |
| `review_layers.independent_on_turn_limit` | `true` | worker 被回合上限截断但交付物齐全时，是否同样送审 | — |
| `review_layers.coordinator` | `true` | 第 ③ 层：coordinator 的 REVIEW 阶段 | — |
| `review_layers.revision` | `true` | 判不通过后的 REVISE 阶段 | — |

消融配置在 `config/eulerbench/ablation/` 下，继承自本文件，只覆盖 `review_layers`。单 agent 基线是 `config/eulerbench/agent_baseline_search_code_harbor.yaml`。

**复现 2026-11 审查消融时的行为**（下一节的修复全部关闭）：把 `independent_on_turn_limit` 改为 `false`，并在启动时加

```bash
EULERFLOW_WORKER_TURN_CLOCK=false EULERFLOW_TRIM_BATCH=1 eval/run_eval.sh review ...
```

工具协议的细节（每个角色有哪些工具、prompt 里如何插入调用说明）见 [`eval/README.md`](eval/README.md) 和 `env/EulerMind/README.md` 的"框架如何给模型配工具"。

---

## 五、2026-11-17 修复的四个问题

起因是第一次用 Claude 做全部角色、走原生工具协议的运行（`logs/eval/claude48_native`）：3 道题里 10 次 worker 运行全部被回合上限截断，独立审查一次都没启动，第一题成本 $61.67。DeepSeek 运行时这些问题没有暴露，因为它的 worker 平均 16 回合就结束。

四项修复都是框架行为加配置开关，**没有改任何 prompt**。

| # | 问题 | 原因 | 修复 | 开关 |
|---|---|---|---|---|
| 1 | worker 全部做到第 50 回合被截断 | worker 看不到自己的回合上限，没有理由提前收尾 | 框架在第一回合后告知总回合数，剩 25、10、4 回合时提醒，最后一回合拒绝工具调用、要求交报告 | `worker_turns` |
| 2 | 一回合只发一个工具调用，回合消耗快 | 没有人告诉 worker 一回合可以放多个调用 | 写进同一条框架通知：独立的调用放进同一回合，有依赖的步骤串在一条命令或一个脚本里 | `worker_turns.announce` |
| 3 | 配了完整审查，但独立审查没有运行 | 框架只对正常结束的 worker 启动 reviewer，被截断的直接交回 coordinator | 被截断但交付物齐全的提交也送审，并告知 reviewer 这份报告是截断时的强制总结；交付物不齐的仍交回 coordinator | `review_layers.independent_on_turn_limit` |
| 4 | 成本异常高，输入 token 近半按全价计费 | 两处让 prompt 缓存失效：① 原生协议下工具结果那一轮只有 `tool_result` 块，缓存断点原来只打在文本块上，对话部分从未被缓存；② 每回合替换掉最早的一个工具结果，请求前缀每回合都变 | ① 断点也打在 `tool_result` 块上；② 成批裁剪，每 15 个结果才移动一次裁剪位置，其间前缀不变 | `keep_tool_result_batch` |

### 实跑验证

修复后的运行是 `logs/eval/claude48_native_v2`（同样 6 道题，2026-11-17 14:19 启动）。截至 15:17，两道题在跑，**尚无题目出分**，以下是运行过程中能确认的：

| # | 修复前（`claude48_native`） | 修复后（`claude48_native_v2`，进行中） | 结论 |
|---|---|---|---|
| 1 | 10 次 worker 运行，10 次被截断 | 7 次 worker 运行，0 次被截断 | 生效 |
| 2 | compute-worker 200 回合中 5 回合是多调用 | agent-worker 约九成回合是多调用；compute-worker 仍基本一回合一个调用 | 部分生效 |
| 3 | reviewer 启动 0 次 | reviewer 启动 4 次，已给出"通过"和"需修改（3 个阻断缺陷）"两种结论 | 审查恢复运行。这是因为 worker 不再被截断；"被截断也送审"这条路径本身还没有被触发过 |
| 4 | 整题缓存命中占输入的 52% | 运行中途的费用摘要里命中占 79%–95% | 方向正确，整题成本待出分后确认 |

第 2 项没有完全生效的原因：compute-worker 的 prompt 里写着每回合发下一个沙盒调用，它听的是 prompt。按"不改 prompt"的约定没有动。

修复对应的测试：`tests/middleware/test_turn_clock.py`、`tests/agents/test_subtask_review.py`、`tests/llm/test_history_trim_cache.py`。

---

## 六、实测结果

### 审查消融（2026-11，DeepSeek，文本协议）

12 道题（4 个学科各 3 道），每题每臂运行 1 次。coordinator 与 worker 为 `deepseek-v4-pro-0813`，reviewer 为 `claude-opus-4-8`；各臂的回合数、worker 调用次数、时限、沙盒资源相同。有 3 格因系统睡眠和断网无效，下表是其余 10 道题：

| 配置 | 解出 | 测试通过数 | 平均通过率 | 每题耗时 (min) | 每题成本 ($) |
|---|---|---|---|---|---|
| `review`（三层审查全开） | 6/10 | 173/224 | 84.8% | 136 | 3.90 |
| `none`（审查全关） | 2/10 | 166/224 | 81.4% | 126 | 1.04 |
| `baseline`（单 agent） | 6/10 | 182/224 | 87.7% | 37 | 3.22 |

- **多 agent 框架内，审查是必要的。** 关闭审查后解出数从 6 降到 2；有 4 道题在无审查时各差 1–3 个测试，有审查时全部通过。
- **审查的作用集中在"最后几个测试"。** 通过率只差 3.4 个百分点，解出率差 40 个百分点。
- **参考 harness 没有超过单 agent。** 解出数相同，通过率略低，耗时约 3.7 倍。
- 31 次独立审查中 10 次判返工，没有出错。

读这些数字时注意：样本小、未做显著性检验；reviewer 用的是比 worker 更强的模型，收益不能完全归因于审查流程本身。这批结果是在第五节的修复之前得到的。

完整数据：仓库根目录 `logs/review_ablation/main/interim_report.md`、`scoreboard.csv`。

---

## 七、已知限制

| 限制 | 说明 |
|---|---|
| 网页抓取当前不可用 | `scrape_and_extract_info` 的摘要模型返回 `Invalid token`，需检查 `.env` 的 `SUMMARY_LLM_*`。消融批次和 Claude 运行里都是全部失败，agent-worker 只能依靠搜索摘要 |
| 带交付物的条目可以被派给 agent-worker | agent-worker 没有沙盒，写不了文件；契约目前不拒绝这种派发，文件检查会一直报缺失 |
| compute-worker 不合并调用 | 见第五节第 2 项 |
| OpenAI 兼容接口的原生协议未实测 | 只有单元测试 |
| 回合时钟与"文件未写完不许结束"可能相互作用 | compute-worker 最后一回合被拒绝工具调用后，若交付物仍缺，另一道检查会再要求它写文件。两边都有重试上限，最坏情况是仍以截断结束 |
| 审查只对照 coordinator 写的验收条件 | 验收条件漏掉的题目要求，reviewer 只能作为缺口上报 |
| reviewer 读不到 `/app/data` | 输入数据目录不在只读工具的可读范围内 |
| 超时重试有两层 | 框架 3 次 × SDK 2 次；单次生成过长时一轮可耗 45 分钟以上 |
| 运行限额只有回合数 | 没有单个 worker 的墙钟上限和 token 上限 |
| 计费汇总偏低 | reviewer 的 token 计入 coordinator 的计数并按其单价计算 |

完整清单见说明书第十三节。

---

## 八、其他用法

参考 harness 之外，EulerFlow 也可以直接跑自定义问题（需已配置 `.env` 中的 `OPENAI_*`、`SERPER_*` 等）。

```bash
# 单个问题
.venv/bin/python scripts/run_single_task.py \
  --config config/agent_deep_research.yaml \
  --task-question "你的问题"

# 一批问题：把题目组织成 data/my_queries.jsonl
LLM_REQUEST_TIMEOUT=120 LLM_CALL_TIMEOUT=180 LLM_MAX_RETRIES=2 \
.venv/bin/python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --model config/llm/base_custom.yaml \
  --max-concurrent 1
```

结果在 `logs/single_task_tests/`，或 `--output-dir` 指定的目录。

### 网页端运行参考 harness

参考 harness 在任务容器的 `/app` 下工作。评测时容器由 Harbor 提供；网页端用 `web_app/run_review_web.sh` 从本地沙盒镜像起一个常驻容器来代替，并导出模型密钥。

```bash
# 终端 A：沙盒容器 + 后端（8000）
web_app/run_review_web.sh
# 终端 B：前端（5173）
cd web_app/frontend && npm install && npm run dev
```

打开 http://localhost:5173 ，配置选 `config/agent_review_harness.yaml`（排在第一个）。它与参考 harness 完全相同，只是多指定了模型名（`EULERFLOW_WEB_MODEL`，默认取 `tensior-dpsk-v4.yaml` 里的模型）。原生协议在启动前加 `EULERFLOW_TOOL_PROTOCOL=native`。

每个网页任务开始前，后端自动清空容器的 `/app`，并把随任务上传的文件放进 `/app/data`（`.zip` 会解压，一次上传即可带一整套数据），再把文件清单附在题目后面交给 agent（`web_app/core/sandbox_prep.py`）。所有任务共用这一个容器，所以一次只跑一个任务。`web_app/run_review_web.sh --stop` 删除容器。

首次使用本地 Docker 沙盒时需要先构建镜像：

```bash
chmod +x docker/sandbox/build.sh
set -a && source .env && set +a
./docker/sandbox/build.sh
```

---

## 九、常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 启动后停在 `Starting MCP server 'plan-manager-mcp-server' ...` 长时间无输出（代理环境） | `markitdown` 依赖的 `magika` 在 import 时经 HTTP 代理联网初始化，代理握手异常时卡死 | 代码里已改为懒加载（`miroflow/tool/mcp_servers/utils/smart_request.py`、`miroflow/utils/file_content_utils.py`）。仍遇到时 `unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY`，或 `export NO_PROXY=127.0.0.1,localhost` |
| `Unknown option: --tasksenv/EulerMind/...` | 命令太长，粘贴时折行丢了空格 | 先 `cd env/EulerMind/EulerFlow`，题单用短名 `--tasks reviewtask` |
| 改了代码，正在跑的试验行为不变 | 试验是已启动的进程，不会重新加载代码 | `--stop` 后换一个 `--name` 重新启动 |
| 试验耗时异常长，`journal.md` 里出现 "no log written for N min" | 电脑睡眠或断网 | 保持唤醒；受影响的试验写进 `<结果目录>/excluded_cells.tsv` 后重跑 |
| 日志里没有 `starting independent reviewer` | worker 被截断且文件不齐，或 `review_layers.independent` 为 `false` | 看同一日志里 `finished: status=` 和 `file check` 两行 |

更多见 [`eval/README.md`](eval/README.md) 的"遇到过的问题"。

---

## 十、文档与维护

| 文档 | 内容 |
|---|---|
| [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) | 参考 harness 的完整说明书：状态、四项框架职能、状态机、接口契约、异常处理、文件索引 |
| [`eval/README.md`](eval/README.md) | 评测模式、每个角色的工具、启动与检查 |
| `env/EulerMind/README.md` | 工具协议 |
| `docs/architecture/harness_overview.md`、`harness.md` | 分层鸟瞰；middleware 与 plan 细节 |

**维护约定**：改动参考 harness 的配置或框架代码时，在同一次修改里更新本文和说明书的对应章节，并在说明书的更新记录里加一行。本文第五节的实跑验证表和第六节的结果，在 `claude48_native_v2` 出分后需要补全。
