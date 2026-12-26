# SciProdBench

[English](README.md) | [简体中文](README.zh-CN.md)

**Evaluating and Improving Scientific Research by AI Agents**

[基准与数据](#sciprodbench-基准) · [EulerFlow](#eulerflow) · [实验结果](#实验结果) · [快速开始](#快速开始) · [原始题目包](benchmarks/sciprodbench/original/README.md)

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

基准包含 **153 个 RR 任务**和 **31 个 RRE 任务**，覆盖 **23 个子领域**。

| 模式 | 任务要求 | 评价对象 |
|---|---|---|
| Retrieval and Reasoning（RR） | 检索证据、综合研究发现，并形成研究报告 | 报告中的科学推理与证据支持 |
| Retrieval, Reasoning, and Execution（RRE） | 在 RR 基础上完成科学计算，提交代码和可验证产物，并将结果纳入报告 | 报告，以及计算产物的正确性 |

论文中的任务采用 Harbor 格式，包含容器化环境、工作目录与隐藏验证器。

### 科学证据图

构建语料包含 **868 篇论文**，其中 139 篇关联代码仓库，另有 1,048 项数据产物。系统从论文中提取实验、证据、结论、机制、假设、适用边界、形式化表述、与既有工作的对比及开放问题，组织为带有来源信息的科学证据图，并通过检索补充相关证据。

证据子图的节点属性分为公开与保留两类：例如，实验设置和输入数据对 Agent 公开，参考结果保留用于构建验证器。

[构图与出题说明](ResearchFish/README.zh-CN.md) · [Rubric 生成说明](researchrubrics_harness/README.zh-CN.md)

### 数据构成

| 学科 | 任务数 |
|---|---:|
| 生物 | 45 |
| 化学 | 45 |
| 计算机科学 | 50 |
| 物理 | 44 |
| **合计** | **184** |

各子领域包含 3–15 个任务；31 个 RRE 任务分布于 11 个子领域，其来源论文提供了可运行代码和可用于核验的参考结果。

## EulerFlow

**EulerFlow** 是论文提出的多 Agent 研究框架。

- **协作架构**：Coordinator 将任务分配给负责检索与证据综合的 Research Agent，以及负责沙箱计算的 Coding Agent。同类任务可并行执行，Agent 返回结构化报告并将产物写入共享文件系统。
- **共享计划**：共享计划记录任务范围、预期产物、状态和交付说明。执行者报告完成情况，由 Coordinator 决定是否接受交付。
- **检查与修订**：Coordinator 打开提交文件，对照保存的结果与执行日志核验报告中的数值和结论，将证据缺失或结果不一致的提交退回修订。

## 实验结果

论文在统一基础 harness 下评测九个模型，并比较 Claude Code、Codex 和 EulerFlow。Claude Code 使用 Claude-Opus-4.8，Codex 使用 GPT-5.5；EulerFlow 分别使用 Claude-Opus-4.8 与 DeepSeek-V4-Pro。

结果来自论文主表。

![SciProdBench 主结果表](benchmarks/sciprodbench/assets/main-results.png)

## 数据

[原始题目包](benchmarks/sciprodbench/original/README.md)包含 184 个任务的题干与 3,595 条 rubric，文件路径与哈希见[任务清单](benchmarks/sciprodbench/original/manifest.json)。

**待补充：** 完整可执行环境、任务附件和隐藏 verifier。

## 安装

需要 Python 3.11–3.13 和 uv。

```bash
git clone --branch release/sciprodbench-clean https://github.com/CMarsRover/SciProdBench.git
cd SciProdBench
uv sync --project EulerFlow
```

使用 Docker 计算后端时，添加 `--extra sandbox-docker`；E2B 已包含在常规依赖中。后端配置见 [EulerFlow 文档](EulerFlow/README.md#一安装)。

## 快速开始

在[模型配置](EulerFlow/config/llm/base_custom.yaml)中设置 `model_name`，并配置模型接口和检索服务。将下面的凭证和输出路径替换为实际配置，输出目录使用仓库外路径。

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_BASE_URL="https://api.openai.com/v1"
export SERPER_API_KEY="your-serper-key"
export JINA_API_KEY="your-jina-key"

cd EulerFlow
uv run python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "你的研究问题" \
  --output-dir /absolute/path/to/runs/eulerflow-example
```

附带文件可通过 `--file-path` 传入。批量任务、计算配置和 WebUI 分别见 [EulerFlow 文档](EulerFlow/README.md)与 [WebUI 文档](EulerFlow/docs/architecture/webapp.md)。

## 评估

[独立评分器](EulerFlow/eval_rubric/README.md)直接读取已有报告，无需重跑 EulerFlow。从仓库根目录运行 `python -m EulerFlow.eval_rubric.run --help` 查看参数。评测清单按题指定模型、报告和 rubric 路径，RRE 还需提供同一次运行的二值验收结果。

用 `--dry-run` 检查输入，或用 `--verdicts` 读取匹配的判定文件离线复算。这两种模式只需 Python 标准库。重新调用 Judge 的依赖和配置见评分器说明。

## 许可与致谢

代码采用 [Apache-2.0 许可证](LICENSE)。EulerFlow 基于 MiroFlow 重构与扩展，上游来源及版权声明见 [NOTICE](NOTICE)。论文案例的来源与权利说明见 [案例目录](ResearchFish/examples/paper/README.md)；数据来源与发布范围见[原始题目包说明](benchmarks/sciprodbench/original/README.md)。
