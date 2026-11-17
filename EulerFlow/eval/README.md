# EulerFlow 评测：模式、工具配置与启动方式

本文回答三件事：EulerFlow 有哪几种运行模式、每种模式下工具是怎么配的、怎么用脚本启动评测。

评测的统一入口是本目录的 `run_eval.sh`。架构细节见 `docs/architecture/phased_harness.md`。

---

## 一、有几种模式

评测时要选两样东西，彼此独立：

- **agent 模式**：用哪一套 agent 组织方式。共 4 种。
- **工具协议**：工具调用以什么格式与模型交换。共 2 种。

所以一共是 4 × 2 = 8 种组合。

### agent 模式

| 模式 | 是什么 | 配置文件（`config/eulerbench/` 下） |
|---|---|---|
| `review` | 多 agent，带 artifact 审查。**最终的参考 harness** | `agent_multi_deep_research_compute_harbor_review.yaml` |
| `none` | 多 agent，三层审查全部关闭（消融用） | `ablation/multi_deep_research_compute_phased_review_none.yaml` |
| `coordinator` | 多 agent，只关掉独立审查者（消融用） | `ablation/multi_deep_research_compute_phased_review_coordinator.yaml` |
| `baseline` | 单 agent，自己搜索加写代码 | `agent_baseline_search_code_harbor.yaml` |

`none` 和 `coordinator` 继承自 `review`，只改审查开关，其余（分派方式、预算、工具）完全相同。

另有一个组合模式 `ablation`：在同一批题上依次跑 `review`、`none`、`baseline`，并给出配对计分表。

### 工具协议

| 协议 | 行为 | 现状 |
|---|---|---|
| `text`（默认） | 请求里不声明工具；模型在回复正文里写 `<use_mcp_tool>` 块，框架解析 | 2026-11 审查消融的全部结果都是在它之下得到的 |
| `native` | 请求里声明工具；收发接口自带的结构化调用 | reviewer 一直在用；DeepSeek 角色只有单元测试覆盖，尚未对真实接口跑过 |

---

## 二、每种模式下工具怎么配

工具的配置分两层，写在不同的地方。

### 第一层：每个角色有哪些工具（由 agent 配置决定，与协议无关）

**多 agent 模式（`review` / `none` / `coordinator`）**

| 角色 | 挂载的工具服务器 | 被隐藏的工具 | 备注 |
|---|---|---|---|
| coordinator | plan 管理；代码沙盒（Harbor 容器） | 沙盒里的 `run_command`、`run_python_code`、`write_file`、上传、两个下载 | 另有 `agent-worker::execute_subtask`、`compute-worker::execute_subtask` 及对应的 `continue_subtask`，即把 worker 当工具调用 |
| agent-worker | 搜索（Serper）；网页抓取（Jina）；文件阅读；plan 管理（worker 版） | 无 | 没有沙盒，不能执行代码 |
| compute-worker | 代码沙盒（Harbor 容器）；搜索；plan 管理（worker 版） | `create_sandbox`、`write_report` | 沙盒由框架交给它；最终报告只能由 coordinator 写 |
| reviewer | 代码沙盒（Harbor 容器） | `create_sandbox`、`write_file`、`write_report`、上传、两个下载 | 只读和复跑，不改文件。仅 `review` 模式下会被启动 |

coordinator 的工具还按阶段开放，在不允许的阶段调用会被框架打回：

| 阶段 | 额外开放的工具 |
|---|---|
| plan、dispatch | `create_sandbox` |
| review | `review_bundle`、`read_artifact`、`list_artifacts` |
| revise | 无（只能调用 worker） |
| synthesize | `list_artifacts`、`read_artifact`、`write_report`（结束前必须成功调用一次） |

三种多 agent 模式的区别只在审查开关（配置顶层的 `review_layers`）：

| 模式 | 文件检查 | 独立审查者 | coordinator 审阅与返工 |
|---|---|---|---|
| `review` | 开 | 开 | 开 |
| `coordinator` | 开 | 关 | 开 |
| `none` | 关 | 关 | 关 |

**单 agent 模式（`baseline`）**

| 角色 | 挂载的工具服务器 | 被隐藏的工具 |
|---|---|---|
| 唯一的 agent | 搜索（Serper）；网页抓取（Jina）；文件阅读；代码沙盒（Harbor 容器） | 无 |

没有 plan 管理，没有 worker，没有阶段限制。

对应的配置项：`tools:` 挂载服务器（每项是一个 `config/tool/tool-*.yaml`），`sub_agents:` 把 worker 暴露成工具，`tool_blacklist:` 隐藏个别工具，`PhaseMachineMiddleware.phases.<阶段>.tools` 按阶段开放。

### 第二层：工具调用用什么协议（由 `tool_protocol` 决定）

每种协议是 `config/tool_protocol/` 下的一个文件，规定是否向接口声明工具，并提供 system prompt 里“如何调用工具”那一节的文字。prompt 模板本身不写调用格式，只有一行 `{{ tool_use_instructions }}`。

| 模式 | 受开关控制的角色 | 默认协议 | 切到 `native` 后 |
|---|---|---|---|
| `review` / `none` / `coordinator` | coordinator、agent-worker、compute-worker | `text` | 三个角色都改为原生调用 |
| 同上 | reviewer | `native`（固定，不受开关影响） | 不变 |
| `baseline` | 唯一的 agent | `text_harbor` | 改为原生调用 |

`text_harbor` 是 `text` 的一个变体，多两条说明：长脚本和报告正文放进 XML 子标签而不是 JSON。它与单 agent 基线一直以来使用的说明逐字相同。

开关在两份配置的顶层，写法相同，用同一个环境变量切换：

```yaml
# agent_multi_deep_research_compute_harbor_review.yaml
tool_protocol: ${oc.env:EULERFLOW_TOOL_PROTOCOL,text}

# agent_baseline_search_code_harbor.yaml
tool_protocol: ${oc.env:EULERFLOW_TOOL_PROTOCOL,text_harbor}
```

用 `run_eval.sh` 时不需要自己设环境变量，传 `--protocol native` 即可。更多细节（哪些客户端支持哪种协议、旧开关的含义）见仓库 `env/EulerMind/README.md` 的“框架如何给模型配工具”一节。

---

## 三、怎么启动评测

### 准备

- Docker Desktop 在运行，`harbor` 命令行和 `tmux` 已安装。
- 模型凭据：仓库根目录的 `tensior-dpsk-v4.yaml`（coordinator、worker、基线用）和 `config-claude48.yaml`（reviewer 用）；搜索用的 key 在 `EulerFlow/.env`。
- 长时间批量运行前，接上电源、保持开盖，并运行 `caffeinate -dims -t 86400 &` 防止系统睡眠。睡眠会让试验中断或超时。

### 命令

所有命令都从仓库根目录运行。

```bash
env/EulerMind/EulerFlow/eval/run_eval.sh <模式> [选项]
```

| 选项 | 作用 |
|---|---|
| `--task <题目目录>` | 前台跑一道题，实时显示框架事件，结束时打印得分 |
| `--tasks <题单文件或名字>` | 后台（tmux）跑一批题，可断点续跑。不给则用默认的 12 道题。只写名字时指 `eval/tasks_<名字>.txt`，例如 `--tasks reviewtask` |
| `--protocol text\|native` | 工具协议，默认 `text` |
| `--model <模型名>` | coordinator、worker、基线用的模型，默认 `deepseek-v4-pro-0813`。reviewer 固定为 Claude，不受影响 |
| `--parallel <n>` | 批量时同时跑几个试验，默认 2（本机 Docker 内存只够 2） |
| `--logs <目录>` | 结果根目录，默认 `env/EulerMind/EulerFlow/logs/eval` |
| `--name <名字>` | 批量运行在结果根目录下的子目录名 |
| `--status` / `--follow [-v]` / `--stop` / `--dry-run` | 查看计分表 / 看实时日志 / 停止 / 只列出要跑的试验 |

题单文件每行一个题目目录（相对仓库根目录），`#` 开头为注释。现成的题单：

| 题单 | 内容 |
|---|---|
| `harborformat/scripts/review_ablation_tasks.txt`（默认） | 审查消融的 12 道题，4 个学科各 3 道 |
| `env/EulerMind/EulerFlow/eval/tasks_reviewtask.txt` | `reviewtask/` 下 6 道修订过的题（需求清单更长、隐藏测试更多） |

模型名同时决定用哪个客户端：

| `--model` | 客户端 | 接口 |
|---|---|---|
| `deepseek-v4-pro-0813`（默认）、`gpt-5.5`、`grok-4.6` 等 | `GPT5OpenAIClient` | OpenAI 兼容接口，凭据取自 `tensior-dpsk-v4.yaml` |
| `claude-opus-4-8-anthropic` | `ClaudeAnthropicClient` | Anthropic 接口，凭据取自 `config-claude48.yaml` |
| `claude-opus-4-8` | `GPT5OpenAIClient` | 把 Claude 当 OpenAI 兼容模型调用，需要中转支持并把 `LLM_YAML` 指向对应凭据 |

### 常用例子

```bash
# 跑一道题，最终 harness
env/EulerMind/EulerFlow/eval/run_eval.sh review --task harborformat/chemistry/q_909fa571

# 同一道题，改用原生工具调用
env/EulerMind/EulerFlow/eval/run_eval.sh review --task harborformat/chemistry/q_909fa571 --protocol native

# 单 agent 基线，跑一批题
env/EulerMind/EulerFlow/eval/run_eval.sh baseline --tasks my_tasks.txt

# Claude 做 coordinator 和 worker，原生工具调用，完整审查，跑 6 道修订题
env/EulerMind/EulerFlow/eval/run_eval.sh review --tasks reviewtask \
    --protocol native --model claude-opus-4-8-anthropic --name claude48_native

# 审查消融：review、none、baseline 各跑默认的 12 道题
env/EulerMind/EulerFlow/eval/run_eval.sh ablation
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --status      # 进度与计分表
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --follow      # 实时日志
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --stop        # 停止
```

`--status`、`--follow`、`--stop` 要带上与启动时相同的模式、`--protocol` 和 `--name`，这样才能找到同一个结果目录。

2026-11 那次 12 题审查消融是在这个入口出现之前跑的，结果在仓库根目录的 `logs/review_ablation/main`。查看它：

```bash
env/EulerMind/EulerFlow/eval/run_eval.sh ablation --logs logs/review_ablation --name main --status
```

批量运行中断后，用同样的命令再启动一次即可续跑，已经出分的试验会被跳过。

### 结果在哪

结果根目录默认是 `env/EulerMind/EulerFlow/logs/eval/`，可用 `--logs` 改。

| 运行方式 | 结果目录 |
|---|---|
| `--task` 单题 | `<根目录>/single/<模式>/`，`native` 时为 `<模式>_native/` |
| 批量 | `<根目录>/<名字>/`。默认名字是模式名，`native` 时加 `_native` 后缀 |

不同协议的结果默认分在不同目录里，不会混在一起。批量目录的结构：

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

这里的“臂”是批量脚本对模式的叫法：`review` 模式对应的臂叫 `full`，其余同名。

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
| `EULERFLOW_REVIEWER_LLM` | reviewer 的 LLM 配置 | `config/llm/base_claude48_anthropic.yaml` |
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
| `compute-worker ... ABORTED: ValueError: The system prompt teaches the <use_mcp_tool> text format but the LLM's tool protocol is native` | 框架有一道检查：协议是 `native` 时 system prompt 里不应再教文本格式。最初的实现检查的是整段 system prompt，而工具清单也在里面；`write_file` 工具自己的说明提到了 `<use_mcp_tool>`，于是凡是能看到 `write_file` 的角色（compute-worker）都被误拦 | 已修：检查时去掉工具清单，只看 prompt 自己的文字（`miroflow/io_processor/input_message_generator.py`）。如果在别的 prompt 上再遇到这条报错，说明那个 prompt 模板确实把文本格式写死了，把那一段换成 `{{ tool_use_instructions }}` |
| 修了代码，正在跑的试验仍然报同样的错 | 每个试验是一个已经启动的进程，不会重新加载代码 | `--stop` 停掉，删除结果目录（或换一个 `--name`），重新启动 |
| `--status` 显示的试验数比预期少 | 结果目录的 `queue.tsv` 记录的是最近一次启动的队列。用不同的模式或题单在同一个 `--name` 下再启动一次，队列就被换掉了；已有的结果文件不受影响，但计分表只看得到新队列里的试验 | 一个结果目录只用于一种“模式 + 题单”的组合；不同的运行用不同的 `--name` |
| Claude 原生模式成本异常高（一题 $60 以上，输入 token 大半按全价计费） | 两处都让提示缓存失效。① 原生模式下工具结果那一轮只有 `tool_result` 块，原来的代码只给文本块打缓存断点，对话部分从未被缓存。② worker 只保留最近 15 个工具结果，每回合替换掉最早的一个，请求前缀每回合都变 | 已修：① 断点也打在 `tool_result` 块上（`miroflow/llm/claude_anthropic.py`）。② 成批裁剪：`keep_tool_result_batch: 15`，每 15 个结果才移动一次裁剪位置，窗口内保留 15–29 个结果。`EULERFLOW_TRIM_BATCH=1` 恢复逐条裁剪 |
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

以下入口用本地 Docker 或 E2B 沙盒，不走 Harbor 任务容器，也没有隐藏测试。它们的 prompt 仍把文本协议写在模板里，只能用 `text`。

| 入口（在 `EulerFlow/` 下运行） | 用途 | 配置 |
|---|---|---|
| `scripts/run_single_task.py` | 对一个自定义问题跑一次 | `config/agent_*.yaml` |
| `scripts/run_eval_batch.py` | 一批问题 × 多个配置 × 多个模型，产出报告供人工或 rubric 评分 | 工具消融的四个基线：无工具、仅搜索、仅代码、搜索加代码 |
| `scripts/run_eulerbench_sandbox_eval.sh` | EulerBench 沙盒题按学科批量跑 | `config/eulerbench/agent_baseline_search_code.yaml` |
| `config/benchmark_*.yaml` | GAIA、BrowseComp、HLE 等公开基准 | 各自的配置 |

本目录下的 `strategy_eval/` 是早先的策略评测脚本，与上面的流程无关。
