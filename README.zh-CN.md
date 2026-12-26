<h1 align="center">
  <img src="benchmarks/sciprodbench/assets/sciprodbench-title.svg" alt="SciProdBench" width="272" height="48">
</h1>

<p align="center"><em>Evaluating and Improving Scientific Research by AI Agents</em></p>

<p align="center">
  <strong><a href="#sciprodbench-基准">基准与数据</a> &nbsp;·&nbsp; <a href="#eulerflow">EulerFlow</a> &nbsp;·&nbsp; <a href="#实验结果">实验结果</a> &nbsp;·&nbsp; <a href="#安装">快速开始</a> &nbsp;·&nbsp; <a href="#数据">发布数据</a></strong>
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md">简体中文</a>
</p>

![sciprodbench-RRE-example · 9 秒预览，30 帧/秒](benchmarks/sciprodbench/assets/sciprodbench-RRE-example.gif)

<p align="center">
  <a href="benchmarks/sciprodbench/assets/sciprodbench-RRE-example.mp4">▶ sciprodbench-RRE-example（59 秒，MP4）</a>
</p>

## 概述

AI Agent 已能检索文献、设计实验并撰写研究报告，但报告中的结论是否建立在充分的证据综合与正确的计算之上，仍然难以评估。

**SciProdBench** 包含生物、化学、计算机科学和物理四个学科的 **184 个研究任务**，覆盖问题提出、文献研究、实验设计、分析与报告撰写。报告 rubric 评估证据综合和科学推理，隐藏的可执行测试验证计算产物。任务与评分标准由同一科学证据子图生成。

论文的三项贡献是：

- **SciProdBench 基准**：通过报告 rubric 和可执行测试，在需要计算的同一研究任务上分别评估证据综合与计算正确性。
- **任务与验证器的联合构建**：从共享科学证据图生成任务和可追溯的验证器，经审计、独立求解尝试与专家审查迭代完善。
- **EulerFlow 研究框架**：按交付物分配研究与计算工作，在接受结论前检查产物及执行记录，在两个基础模型上同时改善 RR 与 RRE 的平均表现。

![SciProdBench 总览](benchmarks/sciprodbench/assets/overview.png)

## SciProdBench 基准

### 任务概览

论文评测包含 **153 个 RR 任务**和 **31 个 RRE 任务**，覆盖 **23 个子领域**。

| 模式 | 任务要求 | 评价对象 |
|---|---|---|
| Retrieval and Reasoning（RR） | 检索证据、综合研究发现，并形成研究报告 | 报告中的科学推理与证据支持 |
| Retrieval, Reasoning, and Execution（RRE） | 在 RR 基础上完成科学计算，提交代码和可验证产物，并将结果纳入报告 | 报告，以及计算产物的正确性 |

论文中的任务采用 Harbor 格式，包含容器化环境、工作目录与隐藏验证器。

### 科学证据图

构建语料包含 **868 篇论文**，其中 139 篇关联代码仓库，另有 1,048 项数据产物。系统从论文中提取实验、证据、结论、机制、假设、适用边界、形式化表述、与既有工作的对比及开放问题，组织为带有来源信息的科学证据图，并通过检索补充相关证据。

证据子图的节点属性分为公开与保留两类：例如，实验设置和输入数据对 Agent 公开，参考结果保留用于构建验证器。

[构图与出题说明](ResearchFish/README.md#中文) · [Rubric 生成说明](researchrubrics/README.md#中文)

### 数据构成

论文评测的 184 个任务覆盖 23 个子领域，每个子领域有 3–15 个任务。其中 11 个子领域包含 RRE 任务，相关论文提供了可运行的代码和可供核验的参考结果。

<table>
  <tbody>
    <tr>
      <th align="left">学科</th>
      <th align="right">RR</th>
      <th align="right">RRE</th>
      <th align="right">合计</th>
      <td rowspan="6" width="60%" align="center" valign="middle">
        <a href="benchmarks/sciprodbench/assets/fig_task_distribution.pdf"><img src="benchmarks/sciprodbench/assets/fig_task_distribution.png" width="100%" alt="各子领域的任务数量，斜线部分表示 RRE 任务"></a>
      </td>
    </tr>
    <tr>
      <td align="left">生物</td>
      <td align="right">40</td>
      <td align="right">5</td>
      <td align="right">45</td>
    </tr>
    <tr>
      <td align="left">化学</td>
      <td align="right">35</td>
      <td align="right">10</td>
      <td align="right">45</td>
    </tr>
    <tr>
      <td align="left">计算机科学</td>
      <td align="right">43</td>
      <td align="right">7</td>
      <td align="right">50</td>
    </tr>
    <tr>
      <td align="left">物理</td>
      <td align="right">35</td>
      <td align="right">9</td>
      <td align="right">44</td>
    </tr>
    <tr>
      <td align="left"><strong>合计</strong></td>
      <td align="right"><strong>153</strong></td>
      <td align="right"><strong>31</strong></td>
      <td align="right"><strong>184</strong></td>
    </tr>
  </tbody>
</table>

## EulerFlow

**EulerFlow** 是论文提出的多 Agent 研究框架。

- **协作架构**：Coordinator 将任务分配给负责检索与证据综合的 Research Agent，以及负责沙箱计算的 Coding Agent。同类任务可并行执行，Agent 返回结构化报告并将产物写入共享文件系统。
- **共享计划**：共享计划记录任务范围、预期产物、状态和交付说明。执行者报告完成情况，由 Coordinator 决定是否接受交付。
- **检查与修订**：Coordinator 打开提交文件，对照保存的结果与执行日志核验报告中的数值和结论，将证据缺失或结果不一致的提交退回修订。

### 安装

准备 Python 3.11–3.13 和 `uv`。下方的多智能体文献检索示例无需 Docker。

```bash
git clone https://github.com/CMarsRover/SciProdBench.git
cd SciProdBench/EulerFlow
uv sync --locked
cp -n .env.template .env
uv run --locked python scripts/run_single_task.py --help
```

最后一条命令显示帮助信息，无需 API 密钥。`cp -n` 会保留已有的 `.env`。

### 快速开始

在 `EulerFlow/` 目录下配置两个文件。

1. 参照 [环境变量模板](EulerFlow/.env.template)填写本地 `.env`。将 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY` 设为同一服务的地址和密钥。该服务须支持 OpenAI 兼容的 Chat Completions 工具调用。
2. 在 [模型配置](EulerFlow/config/llm/base_custom.yaml)中将 `model_name` 设为服务提供的模型 ID。此示例的协调器和研究智能体共用该配置。

本例使用 `SERPER_API_KEY` 搜索文献，使用 `JINA_API_KEY` 读取网页。请在 `.env` 中填写这两个密钥，并配置网页摘要服务的 `SUMMARY_LLM_BASE_URL`、`SUMMARY_LLM_API_KEY` 和 `SUMMARY_LLM_MODEL_NAME`。

```bash
uv run --locked python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "比较两种系外行星探测方法，列出各自的局限并引用来源。" \
  --output-dir "$HOME/eulerflow-runs/exoplanets"
```

在 `$HOME/eulerflow-runs/exoplanets` 查看报告和运行记录。可用 `--file-path` 添加附件。使用 Docker 计算后端时，执行 `uv sync --locked --extra sandbox-docker`。更多配置见 [EulerFlow 中文指南](EulerFlow/README.md#中文)。

## 实验结果

论文在统一基础 harness 下评测九个模型，并比较 Claude Code、Codex 和 EulerFlow。Claude Code 使用 Claude-Opus-4.8，Codex 使用 GPT-5.5；EulerFlow 分别使用 Claude-Opus-4.8 与 DeepSeek-V4-Pro。

结果来自论文主表。

![SciProdBench 主结果表](benchmarks/sciprodbench/assets/main-results.png)

### RRE 配对评测结果

报告分和可执行测试通过率来自同一批 31 个 RRE 任务的相同运行记录。只有全部检查项通过，任务才算通过。

箭头表示从基础框架切换到对比框架。Δ 为对比框架减去基础框架，通过率差值以百分点计。95% 置信区间按任务配对重采样 10,000 次计算。W/L 分别表示仅对比框架通过和仅基础框架通过的任务数。

| 模型 | 对比框架 | 报告分（Δ [95% CI]） | 通过率 %（Δ [95% CI]） | W/L |
|---|---|---:|---:|---:|
| Claude-Opus-4.8 | EulerFlow | 40.8 → 49.2 (+8.4 [+2.5, +17.2]) | 51.6 → 58.1 (+6.5 [−9.7, +22.6]) | 4/2 |
| DeepSeek-V4-Pro | EulerFlow | 45.5 → 38.6 (−6.9 [−17.8, −1.2]) | 22.6 → 41.9 (+19.4 [+3.2, +35.5]) | 7/1 |
| Claude-Opus-4.8 | Claude Code | 40.8 → 56.0 (+15.2 [+1.7, +22.9]) | 51.6 → 45.2 (−6.5 [−22.6, +9.7]) | 2/4 |
| GPT-5.5 | Codex | 49.8 → 61.3 (+11.5 [+3.6, +19.8]) | 64.5 → 61.3 (−3.2 [−16.1, +9.7]) | 2/3 |


## 数据

[发布版任务清单](benchmarks/sciprodbench/tasks/manifest.json)列出 184 个任务、3,581 条评分标准及相关文件的路径和哈希值。

| 模式 | 提供给 Agent 的输入 | 评测文件 |
|---|---|---|
| [RR 示例](benchmarks/sciprodbench/tasks/physics/RR/q_0f948913/) | 只读取 `text.json` 的 `query` 字段 | `rubrics.json` |
| [RRE 示例](benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/) | `instruction.md` 和 Harbor 环境提供的输入文件 | `tests/rubrics/report_rubrics.json` 和 `tests/` 中的可执行测试 |

请勿把评分标准、参考解法和测试文件提供给被测 Agent。评估 RRE 时，报告与程序验收结果必须来自同一次运行。

## 评估

### 运行一道 RR 任务

按上方快速开始配置 EulerFlow 后，回到仓库根目录运行以下示例。已有报告时可直接跳到评分步骤。

```bash
task=benchmarks/sciprodbench/tasks/physics/RR/q_0f948913
question=$(python -X utf8 -c 'import json, sys; print(json.load(sys.stdin)["query"])' < "$task/text.json")
output_dir="$PWD/../runs/q_0f948913"
(
  cd EulerFlow || exit 1
  uv run --locked python scripts/run_single_task.py \
    --config config/agent_multi_deep_research.yaml \
    --task-question "$question" \
    --output-dir "$output_dir"
)
```

终端会在 `Report:` 后打印 Markdown 报告路径。评测时将该路径与题号 `q_0f948913` 配对。

### 使用 Harbor 运行一道 RRE 任务

RRE 任务采用 **Harbor 标准任务格式**。将[完整任务目录](benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/)传给 Harbor。Harbor 构建运行环境，将 `instruction.md` 和输入数据提供给智能体，待智能体提交产物后执行 `tests/test.sh` 验收。

本例使用 Harbor 内置的 Codex 智能体。启动 Docker，运行 `uv tool install harbor==0.20.0` 安装 Harbor，在当前终端导出 `OPENAI_API_KEY` 和 `CODEX_MODEL`（模型 ID），然后从仓库根目录运行以下命令。

```bash
task=benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc
harbor run --path "$task" --env docker --force-build \
  --agent codex --model "$CODEX_MODEL" \
  --artifact /app/report.md --artifact /app/results \
  --jobs-dir "$PWD/../runs/harbor"
```

在 `../runs/harbor/<job>/<trial>/` 下，取**同一次运行**的报告 `artifacts/app/report.md` 和验收结果 `verifier/reward.txt`。全部必需检查通过时验收结果为 `1`，否则为 `0`。按下方清单单独评估报告。报告分和验收结果均按 0–1 计分，两者的平均值即 RRE 得分。

如需使用 EulerFlow，请参阅 [EulerFlow 的 Harbor 评测指南](EulerFlow/README.md#harbor-评测)。其适配器和启动脚本依赖单独的 `harborformat/` 工作区。

### 评估已有报告

[独立评分器](EulerFlow/eval_rubric/README.md)可读取任意 Agent 生成的 Markdown 报告。将清单保存为 `../runs/manifest.json`。只保留实际运行的任务，按实际结果替换模型名、报告路径和 RRE 的 `verifier` 值。

```json
{
  "tasks": [
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_0f948913",
      "mode": "RR",
      "report_path": "/absolute/path/to/rr/report.md"
    },
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_23aa37fc",
      "mode": "RRE",
      "report_path": "harbor/<job>/<trial>/artifacts/app/report.md",
      "verifier": 1
    }
  ]
}
```

从仓库根目录运行以下命令检查输入，此操作不会调用模型。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --output-dir ../runs/judged --dry-run
```

检查通过后，可按[首次评分](EulerFlow/eval_rubric/README.md#首次评分)运行评审模型。已有 `verdicts.jsonl` 时，可直接[离线复算](EulerFlow/eval_rubric/README.md#离线复算)。

## 许可与致谢

代码采用 [Apache-2.0 许可证](LICENSE)。EulerFlow 基于 MiroFlow 开发。上游项目与示例论文的来源及权利说明见 [NOTICE](NOTICE)。发布范围见[数据](#数据)。
