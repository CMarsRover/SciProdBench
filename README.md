# SciProdBench

本仓库提供从已有论文构建图谱、生成科学问题与评估标准，以及使用 EulerFlow 执行任务和评分的代码。

## 流程

```text
已有论文 PDF
  → PDF 解析 → 论文图谱 → 单篇问题生成
  → 五维 Rubric 生成 → 固定任务与评估标准
  → EulerFlow single / multi 执行 → 报告及计算结果
  → Rubric Judge → RR / RRE / Overall 汇总
```

图谱与问题生成使用论文内容；执行研究任务时仅向 Agent 提供题目及允许的附件。来源图谱、Rubric 和 Judge 结果只供生成或评估阶段使用。

| 部分 | 目录 | 使用说明 |
|---|---|---|
| 1. PDF 解析与完整图谱 | `paper_parsing/`、`ResearchFish/src/` | [构图说明](ResearchFish/README.md#构图) |
| 2. 单篇图谱出题 | `ResearchFish/QaAgent/` | [出题说明](ResearchFish/README.md#单篇图谱出题) |
| 4. 五维 Rubric 生成 | `researchrubrics_harness/` | [Rubric 说明](researchrubrics_harness/README.md) |
| 6. Judge 与评分汇总 | `EulerFlow/eval_rubric/` | [评分说明](EulerFlow/eval_rubric/README.md) |
| 7. 实验 Agent 与 WebUI | `EulerFlow/` | [实验 CLI](EulerFlow/README.md) · [WebUI](EulerFlow/web_app/README.md) |

仓库包含一篇论文案例，以及[184道正式题的原始题干与Rubric](benchmarks/sciprodbench/original/README.md)和[审查记录](benchmarks/sciprodbench/reviews/README.md)。批量论文、完整可执行任务环境与实验结果由使用者在仓库外准备。论文检索下载、学科采集、人工筛选平台和历史批次脚本不属于这里的运行入口。

## 目录

```text
benchmarks/sciprodbench/
  original/                   原始题干、Rubric与哈希清单
  reviews/                    按日期保存的审查与确认记录
paper_parsing/                 已有 PDF 的解析入口
ResearchFish/
  src/                         章节、认知单元、层级与引用图构建
  prompts/                     构图运行提示词
  examples/paper/              单篇论文案例
  QaAgent/                     通用单篇图谱出题
researchrubrics_harness/
  harnessruntime/              五维标准生成与任务输入契约
  evaluators/                  生成标准的质量检查
  tools/                       工具映射及出题结果转换
  agentmake/、prompts/          生成步骤配方与提示词
  hook/、memory/               运行轨迹与记忆
  tests/                       生成与转换接口测试
EulerFlow/
  eulerflow/                   Agent、工具、计划与执行核心
  config/、scripts/            实验配置与命令行入口
  web_app/                    WebUI 前后端
  eval_rubric/                 独立 Judge 与最终评分
  docker/、tests/              计算镜像与核心测试
```

`ResearchFish/QaAgent/rubrics/` 检查生成问题的质量，`researchrubrics_harness/evaluators/` 检查生成标准的质量，`EulerFlow/eval_rubric/` 对研究报告进行最终评分。三者分别服务于不同阶段。提示词目录中的 Markdown 是运行资源。

## 安装

使用 Python 3.11–3.13 与 uv。在仓库根目录执行：

```bash
uv sync
```

运行生成模块时，在下述命令前加 `uv run`。需要 EulerFlow 和 Judge 时安装可选依赖：

```bash
uv sync --extra harness --extra dev
```

使用 Docker 或 E2B 计算后端时，再添加 `--extra sandbox-docker` 或 `--extra sandbox-e2b`。WebUI 前端依赖和 Docker 镜像按 EulerFlow 使用说明另行安装。各模块 README 中的 Python 命令均从注明的工作目录执行。

## 输入和配置

已冻结的审查题目位于`benchmarks/sciprodbench/original/`。新生成输入、运行配置和所有实验结果保存在仓库外的独立目录。通过环境变量分别配置 `MINERU_*`、`GRAPH_*`、`CITATION_*`、`QA_*`、`RUBRIC_*`、Agent 和 `JUDGE_*` 凭证，具体变量见对应模块说明。模型与服务地址须替换为实际可用配置。

先运行各入口的 `--help` 和支持的 `--dry-run` 检查输入，再执行需要外部服务的流程。模型、检索、远程 PDF 解析和计算沙箱会访问外部服务。

Judge 采用固定的逐维二值标准，评分与 Agent 执行分离。重新运行时使用相同任务、模型、预算、Rubric 和同一次实验的 verifier。这里提供运行及评分程序；论文表格的逐项复核还需要相应的冻结输入、报告和 verifier 记录。

## 许可证

本项目采用 [Apache-2.0 许可证](LICENSE)。EulerFlow 在 MiroFlow 的基础上对核心组件进行了重构与扩展，上游来源及版权声明见 [NOTICE](NOTICE)。论文案例的来源与权利说明见案例目录。
