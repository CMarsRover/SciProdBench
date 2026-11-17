# eval_batch — 批量深度研究评测脚本

`scripts/run_eval_batch.py`

## 功能概述

输入 JSONL query 列表，并发运行单 Agent 深度研究。支持 **多 config × 多 model 笛卡尔积**：每个 config × 每个 model 各跑一遍，按组合生成独立文件夹，每个文件夹包含完整研究报告、摘要索引、轨迹日志和 plan 文件。

默认 Agent 配置为 `config/agent_deep_research_plan.yaml`（单 agent + plan）：agent 用 `init_plan` 建立顶层研究维度、`edit_plan` 维护进度，plan 作为研究日志写入 `plans/{task_id}.json`。如需无 plan 的纯搜索 baseline，传 `--config config/agent_deep_research.yaml`；2×2 工具消融基线见 [§2×2 基线消融配置](#2x2-基线消融配置)。

**两种输出布局**（`--run-layout` 开关切换）：
- **category-major**（默认）：`batch_<ts>/<model>/{reports,console,traces,plans}/`，eval_batch 自己收拢产物（D5）。
- **run-layout**（`--run-layout`）：保留 single_task 的 **Path B / RunLayout 每任务目录树**，不做重构：`batch_<ts>/<config>/<model>/<task_id>/<run_id>/{traces,workspace,logs}`。脚本只负责批量调度，产物布局与轨迹格式和单任务完全一致。

---

## 使用方式

```bash
# 使用 .env 默认模型
uv run python scripts/run_eval_batch.py --queries data/my_queries.jsonl

# 指定单个模型
uv run python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --model config/llm/base_kimi.yaml

# 同时跑多个模型（顺序执行，每个模型内部并发）
uv run python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --model config/llm/base_kimi.yaml config/llm/base_custom.yaml \
  --max-concurrent 3 \
  --output-dir logs/eval_batch

# 2×2 工具消融：4 个基线 config × 1 个 model，保留 Path B 树
uv run python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --config config/agent_baseline_none.yaml config/agent_baseline_search.yaml \
           config/agent_baseline_code.yaml config/agent_baseline_search_code.yaml \
  --model config/llm/base_custom.yaml \
  --run-layout \
  --max-concurrent 1 \
  --output-dir logs/eval_batch_2x2
```

---

## 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--queries` | 必填 | JSONL 输入文件路径 |
| `--model` | 无（使用 env 默认） | LLM 配置文件，可多个空格分隔 |
| `--config` | `config/agent_deep_research_plan.yaml` | Agent 配置文件，**可多个空格分隔**；与 `--model` 做笛卡尔积。多 config 时输出加 `<config>/<model>/` 层防覆盖 |
| `--run-layout` | 关 | 保留 single_task 的 Path B / RunLayout 每任务树，不做 category-major 重构（见 [§输出结构](#输出结构)） |
| `--max-concurrent` | 3 | 每个组合的并发任务数 |
| `--pass-at-k` | 读 config | 每个 task 的外层尝试次数 |
| `--task-max-retry` / `--max-retry` | 读 env/config | 每个 task 的任务级运行次数 |
| `--skip-completed-from` / `--resume-from` | 无 | 续跑：跳过已完成的 task。category-major=新建 batch + 从旧 batch 跳；run-layout=原地写回同一棵树（不新建 batch）。详见 [§续跑](#续跑) |
| `--output-dir` | `logs/eval_batch` | 输出根目录 |

---

## 输入格式

JSONL，每行一个 JSON 对象：

```jsonl
{"query": "量子纠缠是什么？"}
{"query": "分析 GPT-5 的技术特点", "task_id": "gpt5"}
{"query": "比较 Claude 和 GPT", "ground_truth": "可选参考答案"}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `query` | ✓ | 研究问题 |
| `task_id` | | 自定义 ID，缺省自动生成 `eval_0000` |
| `ground_truth` | | 参考答案，留空则跳过评判 |
| `file_path` | | 附加文件路径 |

---

## 输出结构

### category-major（默认）

```
logs/eval_batch/batch_{timestamp}/
├── kimi/                                             ← 模型文件夹（多 config 时为 <config>/<model>/）
│   ├── summary.md                                    ← 元数据表 + Query 索引
│   ├── reports/                                      ← 每个 query 的完整研究报告
│   │   ├── eval_0000_report.md
│   │   └── eval_0001_report.md
│   ├── console/                                      ← 每个 task 独立的 stdout/stderr
│   │   ├── eval_0000.log
│   │   └── eval_0001.log
│   ├── traces/                                       ← 轨迹（flat monolith 或 Path B traces/<key>/）
│   │   ├── eval_0000_attempt_1_retry_0.json
│   │   └── eval_0001_attempt_1_retry_0.json
│   └── plans/                                        ← 每个 query 的 plan 文件
│       ├── eval_0000.json
│       └── eval_0001.json
└── custom/
    ├── summary.md
    └── ...
```

### run-layout（`--run-layout`，Path B 每任务树，与 single_task 同构）

```
logs/eval_batch/batch_{timestamp}/
└── <config>/<model>/                                 ← 单 config 时省略 <config> 层
    ├── summary.md                                    ← 组合级元数据表 + Query 索引
    └── <task_id>/<run_id>/                           ← 每任务一棵 RunLayout 树
        ├── metadata.json
        ├── traces/{trajectory.jsonl, steps.jsonl, meta.json}
        ├── workspace/
        │   ├── plan/plan.json
        │   ├── report/                               ← worker 自己写报告（非父端）
        │   └── artifacts/  (沙盒时才有，C/D)
        └── logs/console.log
```

> **run-layout 与 single_task 的差异**：脚本只负责批量调度（config×model×query 并发），每个 worker 复用 `RunLayout` 装配（设 `PLAN_FILE_PATH`/`EULER_TRACES_DIR`/`EULER_SANDBOX_EXEC_JSONL`/`EULER_CONSOLE_MD` + 绑定 tracer），产物布局/轨迹格式与 `run_single_task.py` 完全一致，可被 `load_task_log` / trajectory_viewer / webapp 直接读。**注意**：沙盒清理为 best-effort（按 task plan_file 隔离，不杀并发 task 的容器），但 `workspace/artifacts/` 的 manifest 采集不是完整 WorkspaceBackend 管线——需要严格 artifact 采集的 C/D 沙盒任务建议改用 `run_single_task.py`。

**子目录含义**（category-major）：

| 子目录 | 内容 |
|--------|------|
| `reports/` | 每个 query 的 markdown 研究报告 |
| `console/` | 每个 task 独立的 stdout/stderr（worker 子进程输出，避免并发时终端混杂） |
| `traces/` | tracer 写入的轨迹 |
| `plans/` | 每个 task 的 plan 文件 `{task_id}.json`（由 `PLAN_FILE_PATH` 指向，agent 用 plan-manager 工具写入） |

**文件夹命名规则**：从 LLM 配置文件名派生，去掉 `base_` 前缀。
- `config/llm/base_kimi.yaml` → `kimi/`
- `config/llm/base_custom.yaml` → `custom/`
- 未指定 `--model` 时 → `default/`

**并发时的输出隔离**：worker 子进程启动后会把自身 `sys.stdout` / `sys.stderr` 重定向到 `console/{task_id}.log`，所以多个 task 并发跑时父终端不再交叉显示各 task 的 `[Turn N]`、`[DEBUG]` 等信息。父进程只打印调度级别的简短状态（`[1/2] eval_0000 done`）。如需排查某个 task，直接看对应的 `console/{task_id}.log`。

---

## summary.md 格式

每个模型文件夹下的 `summary.md` 包含两部分：

**元数据表**（`项目 | 值`）：模型名、配置路径、并发数、总 Query 数、成功/失败数、耗时、生成时间。

**Query 索引表**：

| # | Task ID | 问题 | 状态 |
|---|---------|------|------|
| 1 | `eval_0000` | 量子纠缠是什么？ | ✓ |
| 2 | `eval_0001` | 分析 GPT-5… | ✓ |

---

## 模型优先级

```
--model 参数
    ↓ 设置 os.environ["ACTIVE_LLM_CONFIG"]，覆盖 .env
ACTIVE_LLM_CONFIG（.env）
    ↓ 决定加载哪个 llm yaml（factory.py:38）
yaml 内 _base_ 默认值
```

`OPENAI_API_KEY` / `OPENAI_BASE_URL` 是 API 凭证，由选中的 LLM client 通过 `${oc.env:...}` 插值读取，与模型选择独立。

---

## 2x2 基线消融配置

一组用于「加不加搜索 × 加不加代码」消融实验的最简单 agent 配置（单 agent，`IterativeAgentWithToolAndRollback`，`middleware: []` 即零中间件——无 Rollback/Duplicate/Metrics）。四个 config 除 `tools:` 与 `prompt:` 两行外**完全一致**（同 `base_custom` llm、同 `max_turns`、同 `benchmark` 占位），保证唯一自变量是工具可用性。

| Cell | config | 搜索查看 | 代码沙盒 | prompt | 依赖 |
|------|--------|:---:|:---:|--------|------|
| **A** | `config/agent_baseline_none.yaml` | ✗ | ✗ | `prompt_baseline_none.yaml`（闭卷推理，无工具机制、无 URL 引用） | 仅 `OPENAI_*` |
| **B** | `config/agent_baseline_search.yaml` | ✓ | ✗ | `prompt_baseline_search.yaml`（web 研究 + `[[n]]`/References） | `OPENAI_* + SERPER_* + JINA_*` |
| **C** | `config/agent_baseline_code.yaml` | ✗ | ✓ | `prompt_baseline_code.yaml`（代码优先，引用计算非 URL） | `OPENAI_*` + **Docker** |
| **D** | `config/agent_baseline_search_code.yaml` | ✓ | ✓ | `prompt_baseline_search_code.yaml`（web + 代码混合引用） | `OPENAI_* + SERPER_* + JINA_*` + **Docker** |

工具映射：「搜索查看」= `tool-serper-search` + `tool-jina-scrape` + `tool-reading` 三件套；「代码沙盒」= `tool-code-sandbox-docker`（本地 Docker，需 `miroflow-sandbox:latest` 镜像）。

**引用要求落在循环 system_prompt**：B/D 的 prompt 在循环层加了 `# Final Answer Format`（要求 `[[n]]` + `## References` 真实 URL）。这是因为 `SummaryGenerator` 在正常完成时会短路复用模型最后一条 ≥500 字的消息、不发 summarize_prompt——若只把引用要求写在 summarize_prompt 会失效。详见 `miroflow/io_processor/summary_generator.py` 短路逻辑。

四格批量跑（同一题集、可比 pass rate）：

```bash
uv run python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --config config/agent_baseline_none.yaml config/agent_baseline_search.yaml \
           config/agent_baseline_code.yaml config/agent_baseline_search_code.yaml \
  --model config/llm/base_custom.yaml \
  --run-layout --max-concurrent 1 \
  --output-dir logs/eval_batch_2x2
```

产出每格一棵 Path B 树：`logs/eval_batch_2x2/batch_<ts>/baseline_{none,search,code,search_code}/custom/<task_id>/<run_id>/`。报告在各自 `workspace/report/`。

---

## 设计说明

- **无 judge**：使用自定义 `_eval_worker`，传 `evaluator=None`，不调用 GAIA LLM judge，适用于无 ground_truth 的开放式研究任务。
- **query 级并发**：ProcessPoolExecutor，每个 worker 进程独立构建 agent，避免 tracer 单例冲突；并发作用于单个模型内的 queries，不是多模型并发。
- **多模型顺序执行**：模型间串行，每个模型内部 queries 并发，避免 `ACTIVE_LLM_CONFIG` 竞争写。
- **summary 提取**：优先取 `model_response["summary"]`（SummaryGenerator 路径），fallback 到 `model_boxed_answer`。
- **plan 文件按 task 隔离**：每个 task 的 `PLAN_FILE_PATH` 指向独立的 `plans/{task_id}.json`，并发 task 之间不共享 plan 文件，规避 `plan_manager` 子进程无文件锁的并发写冲突。

---

## 沙盒产物持久化（Defence in Depth）

> 完整架构设计见 [compute_sandbox_docker.md §3.2.1](../architecture/compute_sandbox_docker.md#321-三层产物持久化机制defence-in-depth)。

沙盒内产生的文件（CSV、图表、模型权重等）是计算任务最重要的输出。单一收集路径在异常场景下会失效（worker 被 SIGKILL、reaper TTL 抢先销毁容器），因此采用**三层递进防御**：

| 层 | 触发时机 | 核心代码位置 | 产物落地路径 |
|---|---|---|---|
| **L1: Agent 主动下载** | Agent 写报告前主动调用 `download_file_from_sandbox_to_local` | `prompt_compute_worker.yaml` **L63-68, L217** | `logs/tmpfiles/` |
| **L2: 任务清理管线** | Worker `finally` 块 | `sandbox_cleanup.py` **L315-408**; `run_eval_batch.py` **L279-303** (run-layout) | `<output_dir>/artifacts/task_*/` |
| **L3: 基础设施兜底** | MCP server `_destroy_sandbox` 在 `rm` 前自动归档 | `code_sandbox_docker.py` **L337-400, L412**; `run_eval_batch.py` **L315-397, L500-512** | `<model_dir>/sandbox_archives/{sid}/` → 搬移到 `artifacts/{task_id}/` |

**归档路径跟随 batch 输出**：`_eval_worker` 通过 env `SANDBOX_ARCHIVE_DIR`（`run_eval_batch.py` **L194**）让 MCP 子进程把兜底归档写到 `{batch_dir}/{model}/sandbox_archives/` 而非全局的 `logs/sandboxes/artifacts/`，避免多 batch 混杂。

**L2 与 L3 互补不重复**：正常路径下 L2 从活容器 `docker cp` → `docker rm`，L3 的 `sandbox_archives/` 为空、`_collect_sandbox_artifacts` 直接返回 0（零开销）。L3 仅在 L2 失效时（SIGKILL / reaper 抢先）才产出。

---

## 额度耗尽保护 / 停整批 / 续跑

> 解决「跑到一半模型余额或 jina/serper 额度耗尽」时，剩余任务空转成失败、白白拖时间、续跑不干净的问题。

### 旧行为（未加保护时）

额度耗尽时单任务失败被 `task_runner` 吞成 `STATUS_FAILED`、**继续下一题** → 剩余所有题逐个空转失败。模型 402 还会先经 tenacity 退避重试 3 次（每题最多 ~75s）才失败，拖时间。

### 现行为：检测到额度耗尽 → 立即停整批

三个来源统一抛 `QuotaExhaustedError`（`miroflow/llm/base.py`），冒泡到批次调度层触发停批：

| 来源 | 检测落点 | 说明 |
|---|---|---|
| **模型余额** | `gpt5_openai._create_message` except | 识别额度关键词 → 抛 `QuotaExhaustedError`，且 tenacity **不重试**（加入 `retry_if_not_exception_type`）。三模型共用 `GPT5OpenAIClient`，一处生效 |
| **jina / serper 额度** | `QuotaGuardMiddleware.after_tool_call`（middleware 层） | 检测工具结果文本里的额度标志 → 抛 `QuotaExhaustedError`。无需改每个 MCP server，符合 harness §三「执行管道强制拦截」定位 |

**传播链**（已逐层验证不被吞）：`agent.run` →（LLM try 只 catch ContextLimit/Timeout；middleware 循环无 try 包裹）→ `task_runner` 两处 except 放行、把 `TaskResult.error_message` 打上 `QUOTA_EXHAUSTED[source]` 前缀 → worker 正常返回（不依赖跨进程异常 pickle）→ `run_eval_tasks` 检测前缀 → `executor.shutdown(cancel_futures=True)` 停当前模型 + `main` `return 1` **停整批**（账号级额度，后续模型不再启动）。

停批时：已在跑的 `max_concurrent` 个 worker 跑完，排队中的取消；**已完成题的 report 已落盘**，退出码非 0，并打印续跑提示。

### 续跑

`--skip-completed-from`（别名 `--resume-from`）两种布局都支持，但**语义不同**：

#### category-major（默认）：新建 batch + 从旧 batch 跳已完成

```powershell
# 充值后续跑：指向上次 batch 目录，自动跳过已完成（report 存在且正文够长）的题
uv run python scripts/run_eval_batch.py `
  --queries <jsonl> --config config/agent_baseline_search.yaml `
  --model <models...> `
  --skip-completed-from logs/eval_batch_bio51_B/batch_<ts> `
  --max-concurrent 2 --output-dir logs/eval_batch_bio51_B
```

- 新建一个 `batch_<ts>`，从你指向的**旧** batch 读已完成 report，把重跑结果写进**新** batch → 结果分散在两个 batch 目录（报告是扁平文件、好聚合，所以无所谓）。
- 完成判定：report 存在、状态 completed、且正文 ≥ `--min-report-chars`（默认 200）。

#### run-layout：原地续跑、写回同一棵树（推荐用于多次断点重跑）

```powershell
# 指向上次那次 run-layout 的 batch_<ts> 目录，原地接着跑（不新建 batch）
uv run python scripts/run_eval_batch.py `
  --queries <jsonl> --config config/agent_baseline_search.yaml `
  --model <models...> `
  --run-layout `
  --skip-completed-from logs/eulerbench_search/biology/batch_<ts>
# 先加 --dry-run 看 skip/rerun 名单再正式跑
```

- `--run-layout` + `--skip-completed-from <batch_dir>` 时，**`base_output` 直接设成该 batch 目录、不新建 `batch_<ts>`**，续跑写回**同一棵树**；该学科目录下始终只有一个 batch_。续跑模式下 `--output-dir` 被忽略（base 即 `--skip-completed-from` 指向的目录）。
- **完成判定按「有没有生成 report」**，不看字数：报告文件存在且非空、状态 completed → 跳过；缺失（崩溃 / Ctrl-C / 额度中断前没写）或状态非 completed → 重跑。短但完成的报告不会被误判重跑。
- **删旧建新**：未完成的 `<task_id>/` 子树（含被 Ctrl-C 打断的半截）在重跑前整棵删除，保证每个 task 只留一棵干净树。`--dry-run` 只打印「would delete」名单、不动文件。
- 代码：`filter_tasks_for_rerun_run_layout` + `_run_layout_report_complete`（`scripts/run_eval_batch.py`）；category-major 的 `_is_completed_report`（带长度门槛）原样不动，互不影响。

> **Ctrl-C 全停**（Windows）：在跑批的 PowerShell 窗口按一次 Ctrl-C，控制台会广播给整个进程组（父 + 所有 worker），父进程取消排队任务、关进程池。注意 `_set_pdeathsig()` 只 Linux 生效——用关窗口 / `taskkill 父PID` 杀父时 Windows 子 worker 可能变孤儿，需 `taskkill /F /T`；卡在 LLM/docker 阻塞调用的 worker 可能要按第二次 Ctrl-C。

### 额度关键词词集（可热补，无需改码）

默认词集见 `_DEFAULT_QUOTA_MARKERS`（`base.py`）：`insufficient_quota`、`insufficient balance`、`insufficientbalanceerror`、`exceeded your current quota`、`not enough credits`、`payment required`、`arrearage`、`欠费`、`余额不足` 等。**不含裸 `401`**（鉴权失败 ≠ 额度，应正常失败而非停批）。

env `QUOTA_ERROR_MARKERS`（逗号分隔，大小写不敏感）整体**覆盖**默认词集：

```powershell
$env:QUOTA_ERROR_MARKERS="insufficient balance,not enough credits,<serper真实额度文案>"
```

> **待真实验证**：serper 额度耗尽的确切响应文案未抓到样本，首版用保守关键词。真跑时若 serper 挂了没停批，看 `console/<task_id>.log` 里 serper 的 error 文本，补进 `QUOTA_ERROR_MARKERS` 即可。模型余额与 jina 的标志是代码确认过的。

### config 接线

4 个 `agent_baseline_*.yaml` 的 `middleware:` 均为 `[QuotaGuardMiddleware]`（四格仍一致，QuotaGuard 是纯防护、不改研究流程，2×2 消融唯一自变量仍是 `tools`/`prompt`）。模型额度识别在 client 层，对所有 config 自动生效。其它 agent config 若要启用工具额度拦截，在 `middleware:` 列表加 `- type: QuotaGuardMiddleware` 即可（可加 `enabled: false` 关闭而不移除）。

相关单测：`tests/llm/test_quota_detection.py`、`tests/middleware/test_quota_guard_middleware.py`。
