# EulerFlow 评测配置与启动

## 一、选择 agent 配置

[run_eval.sh](run_eval.sh) 支持两种 Harbor 配置。模型和审查分工可分别配置，工具协议固定为 OpenAI。

| 命令 | agent 组织方式 | Harbor 配置 |
|---|---|---|
| `single` | 单 agent 负责检索、代码和报告 | [agent_baseline_search_code_harbor.yaml](../config/eulerbench/agent_baseline_search_code_harbor.yaml) |
| `multi` | 多 agent 深度研究与计算（MDR），由 coordinator 分派任务 | [agent_multi_deep_research_compute_harbor_review.yaml](../config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml) |

`multi` 的审查分工由 `--review full|coordinator|none` 控制，默认 `full`。详见第二节。批量对照命令 `ablation` 在同一题单上运行 `multi --review full`、`multi --review none` 和 `single`，生成配对计分表。

## 二、每种模式下工具怎么配

工具的配置分两层，写在不同的地方。

### 第一层：每个角色有哪些工具（由 agent 配置决定，与协议无关）

**多 agent（`multi`）**

| 角色 | 挂载的工具服务器 | 被隐藏的工具 | 备注 |
|---|---|---|---|
| coordinator | plan 管理；代码沙盒（Harbor 容器） | 沙盒里的 `run_command`、`run_python_code`、`write_file`、上传、两个下载 | 另有 `agent-worker::execute_subtask`、`compute-worker::execute_subtask` 及对应的 `continue_subtask`，即把 worker 当工具调用 |
| agent-worker | 搜索（Serper）；网页抓取（Jina）；文件阅读；plan 管理（worker 版） | 无 | [read_file](../miroflow/tool/mcp_servers/reading_mcp_harbor.py#L115) 能读取容器文件，无执行代码、写文件工具 |
| compute-worker | 代码沙盒（Harbor 容器）；搜索；plan 管理（worker 版） | `create_sandbox`、`write_report` | 沙盒由框架交给它；最终报告只能由 coordinator 写 |
| reviewer | 代码沙盒（Harbor 容器） | `create_sandbox`、`write_file`、`write_report`、上传、两个下载 | 仅 `--review full` 启用，默认只审 compute-worker。可执行命令，[提示词](../config/prompts/prompt_reviewer.yaml#L77)要求只在快照的 `scratch/` 中写入 |

coordinator 各阶段均可使用 plan 工具，其余工具由[阶段机](../miroflow/middleware/phase_machine.py#L145)按下表开放。越界调用默认最多打回 3 次，之后记录警告并放行。

| 阶段 | 额外开放的工具 |
|---|---|
| plan | `create_sandbox` |
| dispatch | `create_sandbox`、worker 的 `execute_subtask` |
| review | `review_bundle`、`read_artifact`、`list_artifacts` |
| revise | worker 的 `continue_subtask` 和 `execute_subtask` |
| synthesize | `list_artifacts`、`read_artifact`、`write_report`（正常退出前检查是否写入成功，催促次数有上限） |

审查分工由多 agent 配置中的 `review_layers` 控制。两个消融配置继承同一份 MDR 配置，只覆盖审查开关。

| `multi --review` | 文件检查 | 独立审查者 | coordinator 审阅与返工 |
|---|---|---|---|
| `full`（默认） | 开 | 开 | 开 |
| `coordinator` | 开 | 关 | 开 |
| `none` | 关 | 关 | 关 |

**单 agent（`single`）**

| 角色 | 挂载的工具服务器 | 被隐藏的工具 |
|---|---|---|
| 唯一的 agent | 搜索（Serper）；网页抓取（Jina）；文件阅读；代码沙盒（Harbor 容器） | 无 |

没有 plan 管理，没有 worker，没有阶段限制。

对应的配置项：`tools:` 挂载服务器（每项是一个 `config/tool/tool-*.yaml`），`sub_agents:` 把 worker 暴露成工具，`tool_blacklist:` 隐藏个别工具，`PhaseMachineMiddleware.phases.<阶段>.tools` 按阶段开放。

### 第二层：OpenAI 函数调用

所有角色使用 [openai.yaml](../config/tool_protocol/openai.yaml) 提供的工具说明。提示词通过 `{{ tool_use_instructions }}` 引入，模型服务须支持 OpenAI Chat Completions 的函数工具。

1. [GPT5OpenAIClient](../miroflow/llm/gpt5_openai.py) 在 `tools` 中声明该角色可用的函数，名称为 `服务器名__工具名`。
2. 模型用 `tool_calls` 返回调用 ID、函数名和 JSON 参数。框架只执行结构化调用。正文里的 XML、DSML 和代码块均不触发工具。
3. [消息转换](../miroflow/llm/tool_protocol.py) 将每个结果按 `tool_call_id` 写成一条 `role: tool` 消息。独立调用可同轮发出，有依赖的调用等上一轮结果。

---

## 三、怎么启动评测

### 准备

- Docker Desktop 在运行，`harbor` 命令行和 `tmux` 已安装。
- 在 EulerFlow 目录执行 `cp -n .env.template .env`，按[模板](../.env.template)填写 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`。评测专用的 `EULERFLOW_OPENAI_*` 可成对覆盖它们。
- [launch_env.py](launch_env.py) 校验凭据和启用的 reviewer 配置。完整审查默认需要服务同时提供 DeepSeek 和 Claude。可用 `EULERFLOW_REVIEWER_LLM` 指定该服务提供的其他模型配置。预览题单无需凭据。
- 长时间批量运行前，接上电源、保持开盖，并运行 `caffeinate -dims -t 86400 &` 防止系统睡眠。睡眠会让试验中断或超时。

### 命令

所有命令都从仓库根目录运行。

```bash
env/EulerMind/EulerFlow/eval/run_eval.sh single [选项]
env/EulerMind/EulerFlow/eval/run_eval.sh multi [--review full|coordinator|none] [选项]
env/EulerMind/EulerFlow/eval/run_eval.sh ablation [批量选项]
```

| 选项 | 作用 |
|---|---|
| `--review full\|coordinator\|none` | 仅 `multi` 使用，选择审查分工 |
| `--task <题目目录>` | 前台跑一道题，实时显示框架事件，结束时打印得分 |
| `--tasks <题单文件或名字>` | 后台（tmux）跑一批题，可断点续跑。不给则用默认的 12 道题。只写名字时指 `eval/tasks_<名字>.txt`，例如 `--tasks reviewtask` |
| `--protocol openai` | 可省略。旧参数 `native` 映射到 `openai`，`text` 和 `xml` 会报错 |
| `--model <模型名>` | 覆盖单 agent 或 coordinator 与 worker 的主模型，默认取 `EULERFLOW_MODEL`。独立 reviewer 单独配置 |
| `--parallel <n>` | 批量时同时跑几个试验，默认 2（本机 Docker 内存只够 2） |
| `--logs <目录>` | 结果根目录，默认 `env/EulerMind/EulerFlow/logs/eval` |
| `--name <名字>` | 批量运行在结果根目录下的子目录名 |
| `--status` / `--follow [-v]` / `--stop` / `--dry-run` | 查看计分表 / 看实时日志 / 停止 / 只列出要跑的试验 |

题单文件每行一个题目目录（相对仓库根目录），`#` 开头为注释。现成的题单：

| 题单 | 内容 |
|---|---|
| `harborformat/scripts/review_ablation_tasks.txt`（默认） | 审查消融的 12 道题，4 个学科各 3 道 |
| `env/EulerMind/EulerFlow/eval/tasks_reviewtask.txt` | `reviewtask/` 下 6 道修订过的题（需求清单更长、隐藏测试更多） |

`--model` 选择主模型，如 `deepseek-v4-pro-0813`、`gpt-5.5` 或 `claude-opus-4-8`。所有模型均通过 `GPT5OpenAIClient` 调用。reviewer 的模型单独指定。

### 常用例子

```bash
# 跑一道题，最终 harness
env/EulerMind/EulerFlow/eval/run_eval.sh multi --task harborformat/chemistry/q_909fa571

# 单 agent 基线，跑一批题
env/EulerMind/EulerFlow/eval/run_eval.sh single --tasks reviewtask

# Claude 做 coordinator 和 worker，原生工具调用，完整审查，跑 6 道修订题
env/EulerMind/EulerFlow/eval/run_eval.sh multi --tasks reviewtask \
    --model claude-opus-4-8 --name claude48_openai

# 仅由 coordinator 负责内容评审
env/EulerMind/EulerFlow/eval/run_eval.sh multi --review coordinator --tasks reviewtask --dry-run

# 批量对照，full、none、baseline 各跑默认的 12 道题
env/EulerMind/EulerFlow/eval/run_eval.sh ablation
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --status      # 进度与计分表
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --follow      # 实时日志
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --stop        # 停止
```

`--status`、`--follow`、`--stop` 要带上与启动时相同的模式、审查选项和 `--name`，这样才能找到同一个结果目录。

2026-11 那次 12 题审查消融是在这个入口出现之前跑的，结果在仓库根目录的 `logs/review_ablation/main`。查看它：

```bash
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --logs logs/review_ablation --name main --status
```

批量运行中断后，用同样的命令再启动一次即可续跑，已经出分的试验会被跳过。

### 结果在哪

结果根目录默认是 `env/EulerMind/EulerFlow/logs/eval/`，可用 `--logs` 改。

| 运行方式 | 结果目录 |
|---|---|
| `--task` 单题 | `<根目录>/single/<模式>/` |
| 批量 | `<根目录>/<名字>/`。默认名字为 `single`、`multi`、`multi_coordinator`、`multi_none` 或 `ablation` |

请为新批次指定独立的 `--name`，避免复用历史运行目录。批量目录结构如下。

| 路径 | 内容 |
|---|---|
| `journal.md` | 运行日志：每完成一个试验记一行（通过数、耗时、审查次数、费用），疑似中断时报警，全部完成后附完整计分表。批量启动时自动开始记录 |
| `worker_logs/w0.log`、`w1.log` | 每个 worker 依次跑了哪些试验、何时开始和结束 |
| `<臂>/<题目>__a<次数>.harbor.log` | Harbor 的控制台输出（建容器、评测） |
| `<臂>/<题目>__a<次数>/<试验>/verifier/` | 得分（`reward.txt`）和隐藏测试的逐项结果 |
| `<臂>/<题目>__a<次数>/<试验>/agent/eulerflow.stdout` | 完整运行日志 |
| `<臂>/<题目>__a<次数>/<试验>/agent/eulerflow/.../traces/trajectory.jsonl` | 逐条消息的轨迹 |
| `<臂>/<题目>__a<次数>/<试验>/artifacts/app/` | agent 交出的报告、结果文件和代码 |
| `scoreboard.csv` / `.json`、`launches.log`、`queue.tsv` | 计分表、每次启动的参数、试验队列 |

“臂”是计分表中的实验组名。单 agent 使用 `baseline`，多 agent 使用 `full`、`coordinator` 或 `none`。

旧命令 `baseline`、`review`、`coordinator`、`none` 仍可用，依次对应 `single`、`multi`、`multi --review coordinator`、`multi --review none`。旧命令保留原有默认目录名。查看或续跑旧批次时沿用原命令，或用 `--name` 指定旧批次名。

### 跑完之后

```bash
# 两臂对比表 + 多配置的 token / 调用次数 / 耗时 / 成本表，写到 <结果目录>/interim_report.md
python3 harborformat/scripts/review_ablation_report.py <结果目录>

# journal 在批量启动时自动运行；如果它被中断，可以这样补记（不会重复，也不会遗漏）
python3 harborformat/scripts/review_ablation_journal.py <结果目录>

# 重放某次交付的独立审查（只跑 reviewer，约十几分钟）
harborformat/scripts/replay_review.sh <试验目录> <计划条目编号>
```

被基础设施故障（睡眠、断网）破坏的试验，列在 `<结果目录>/excluded_cells.tsv` 里，报告会把它们按未运行处理。

### 常用环境变量

| 变量 | 作用 | 默认 |
|---|---|---|
| `EULERFLOW_REVIEWER_LLM` | reviewer 的 LLM 配置 | `config/llm/base_claude48.yaml` |
| `MAX_TURNS` | coordinator 的回合上限（基线为 200） | 40 |
| `AGENT_TIMEOUT_MULT` | 题目时限（1.5 小时）的倍数 | 批量 4，单题 5.33 |
| `VERBOSE=1` | 单题运行时同时显示每轮的工具调用 | 关 |

### 启动后先确认三件事

批量运行在后台，出了问题不会自己报出来。启动后几分钟内看一眼：

```bash
cd <结果目录>
grep -hE '^\[EF |ABORTED|RETRY' full/*/*/agent/eulerflow.stdout | tail -n 20
```

- 出现 `phase plan → dispatch` 和 `dispatch → <worker>`：规划和派发正常。
- 出现 `[compute-worker] [Turn 3] Starting` 之类的行：worker 真的在干活。
- 没有 `ABORTED`：worker 一启动就 `ABORTED` 说明是配置或代码问题，不是题目难，应该立刻停掉排查，不要等它跑完。

### 遇到过的问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `Unknown option: --tasksenv/EulerMind/...` | 命令太长，粘贴到终端时在 `--tasks` 后折行，空格丢失，选项和路径粘成了一个词 | 命令写短：先 `cd env/EulerMind/EulerFlow`，题单用短名 `--tasks reviewtask`；仍然太长就用 `\` 续行 |
| 旧配置启动时报协议错误 | 仍指定了文本调用或不兼容的客户端 | 删除旧的 `EULERFLOW_TOOL_PROTOCOL` 设置，使用 `GPT5OpenAIClient` 和 `tool_protocol: openai` |
| 修了代码，正在跑的试验仍然报同样的错 | 每个试验是一个已经启动的进程，不会重新加载代码 | `--stop` 停掉，删除结果目录（或换一个 `--name`），重新启动 |
| `--status` 显示的试验数比预期少 | 结果目录的 `queue.tsv` 记录的是最近一次启动的队列。用不同的模式或题单在同一个 `--name` 下再启动一次，队列就被换掉了；已有的结果文件不受影响，但计分表只看得到新队列里的试验 | 一个结果目录只用于一种“模式 + 题单”的组合；不同的运行用不同的 `--name` |
| 配了完整审查，但日志里没有 `starting independent reviewer`；worker 全部 `status=reached_limit` | worker 看不到自己的回合上限（50），一回合只发一个调用，做到第 50 回合被截断；而框架原来只对正常完成的 worker 启动独立审查员 | 已改为框架提醒 + 配置开关，都在 `agent_multi_deep_research_compute_harbor_review.yaml`，prompt 未改：① `worker_turns`：第一回合后告知总回合数和“独立调用合并到同一回合”，剩 25/10/4 回合时提醒，最后一回合拒绝工具调用、要求交报告（`EULERFLOW_WORKER_TURN_CLOCK=false` 关闭）。② `review_layers.independent_on_turn_limit: true`：被截断但交付文件齐全的 worker 也送审；文件不齐的仍交回协调者 |
| 试验耗时异常长，`journal.md` 里出现“no log written for N min” | 电脑睡眠，或网络中断 | 接电、开盖、`caffeinate -dims -t 86400 &`。受影响的试验写进 `<结果目录>/excluded_cells.tsv` 后重跑 |

---

## 四、`run_eval.sh` 背后调用的脚本

`run_eval.sh` 只负责选配置和协议，实际工作由仓库根目录 `harborformat/` 下的脚本完成。它们与 Harbor 适配器（`harborformat/agents/eulerflow_search_code.py`）绑定在仓库根目录，所以没有搬进本目录。

| 脚本 | 作用 |
|---|---|
| `harborformat/scripts/run_phased_review.sh` | 前台跑一道题并显示事件流（`--task` 走这里） |
| `harborformat/scripts/run_review_ablation.sh` | 在 tmux 里按“臂 × 题目”批量跑，可续跑（`--tasks` 和 `ablation` 走这里） |
| `harborformat/scripts/review_ablation_scoreboard.py` | 计分表 |
| `harborformat/scripts/review_ablation_report.py` | 报告 |
| `harborformat/scripts/review_ablation_journal.py`、`review_ablation_follow.py` | 监控、实时日志 |
| `harborformat/scripts/run_harbor_tmux.sh` | 按学科整套跑题的旧入口，也支持其他 harness（Claude Code、Codex 等） |

---

## 五、不经过 Harbor 的其他入口

以下入口用本地 Docker 或 E2B 沙盒，不走 Harbor 任务容器，也没有隐藏测试。这些入口同样使用 OpenAI 函数调用。

| 入口（在 `EulerFlow/` 下运行） | 用途 | 配置 |
|---|---|---|
| `scripts/run_single_task.py` | 对一个自定义问题跑一次 | `config/agent_*.yaml` |
| `scripts/run_eval_batch.py` | 一批问题 × 多个配置 × 多个模型，产出报告供人工或 rubric 评分 | 工具消融的四个基线：无工具、仅搜索、仅代码、搜索加代码 |
| `scripts/run_eulerbench_sandbox_eval.sh` | EulerBench 沙盒题按学科批量跑 | `config/eulerbench/agent_baseline_search_code.yaml` |

本目录下的 `strategy_eval/` 是早先的策略评测脚本，与上面的流程无关。
