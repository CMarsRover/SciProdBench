# EulerFlow

EulerFlow 是科学研究 Agent 系统，提供任务编排、研究与计算 Worker、工具执行、运行记录和评估接口。核心实现位于 `eulerflow/` Python 包中。

本目录提供论文使用的单 Agent baseline、多 Agent 研究与计算流程，以及 WebUI。题目与 rubric 数据由用户另外提供，报告生成和评分分别运行。

## 安装与配置

需要 Python 3.11–3.13 和 uv。按[仓库安装说明](../README.md)使用根项目环境；在本目录执行：

```bash
uv sync --project .. --extra harness --extra dev
```

Docker 计算流程还需安装对应依赖并构建镜像：

```bash
uv sync --project .. --extra harness --extra sandbox-docker
bash docker/sandbox/build.sh
```

使用 E2B 后端时安装 `--extra sandbox-e2b`，并配置 `E2B_API_KEY`。

通过环境变量或本地 `.env` 提供配置：

```dotenv
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=your-model-name
SERPER_API_KEY=your-serper-key
JINA_API_KEY=your-jina-key
```

`config/llm/base_custom.yaml` 使用 OpenAI 兼容接口。具体模型需要支持所选流程的上下文长度与输出长度；可在该文件中调整采样和 token 参数。配置模板不预设论文中的模型身份或价格。

## 流程

| 配置 | 用途 |
| --- | --- |
| `config/agent_baseline_search.yaml` | 单 Agent baseline，使用搜索、网页抓取和文档阅读 |
| `config/agent_multi_deep_research.yaml` | Coordinator 分解任务并调度研究 Worker，汇总报告 |
| `config/euler_deep_research_compute_docker.yaml` | 多 Agent 研究与计算，使用 Docker 沙盒 |
| `config/agent_multi_deep_research_compute.yaml` | 多 Agent 研究与计算，使用 E2B 沙盒 |

多 Agent 研究配置的外层最多 30 轮，研究 Worker 最多 50 轮，并行上限为 4。Coordinator 维护任务计划，研究 Worker 负责检索与证据综合；计算流程另由 Compute Worker 在共享沙盒中运行代码。

## 生成一个报告

以下命令会调用已配置的模型和检索服务：

```bash
uv run --project .. python scripts/run_single_task.py \
  --config config/agent_baseline_search.yaml \
  --task-question "Compare two numerical methods for solving this scientific problem." \
  --output-dir /absolute/path/to/runs/eulerflow-example
```

将 `--config` 换为表中的多 Agent 配置即可切换流程。附带文件使用 `--file-path`，多个文件以空格分隔。

## 批量生成

准备 JSONL 输入，每行一个任务：

```json
{"task_id":"example-1","query":"Compare two numerical methods for solving this scientific problem."}
```

先检查任务分派，不发起模型调用：

```bash
uv run --project .. python scripts/run_eval_batch.py \
  --queries queries.jsonl \
  --config config/agent_multi_deep_research.yaml \
  --output-dir /absolute/path/to/runs/eulerflow-batch \
  --dry-run
```

正式运行：

```bash
uv run --project .. python scripts/run_eval_batch.py \
  --queries queries.jsonl \
  --config config/agent_multi_deep_research.yaml \
  --max-concurrent 1 \
  --pass-at-k 1 \
  --task-max-retry 1 \
  --output-dir /absolute/path/to/runs/eulerflow-batch \
  --run-layout
```

批量脚本只生成报告与执行记录。`--pass-at-k` 和 `--task-max-retry` 控制不同层次的重试，比较模型时应保持一致。使用 `--run-layout` 时，每个任务的目录包含 `traces/`、`workspace/` 和 `logs/`；最终报告位于 `workspace/report/`。

## 评分

使用独立的 [rubric 评测器](eval_rubric/README.md) 对生成报告评分，并接入计算任务的 verifier 结果。生成 Agent 不读取 rubric 或隐藏测试。重新运行得到的结果与论文归档结果应分别记录。

## 离线测试

```bash
uv run --project .. pytest tests -q -p no:cacheprovider --basetemp /tmp/eulerflow-tests
```

测试覆盖计划存储、Worker 调度、工具调用、轨迹、计费以及模型适配器；不要求真实 API。

## 许可证与来源

EulerFlow 在 MiroMind 的 [MiroFlow](https://github.com/MiroMindAI/MiroFlow) 基础上开发并改造。上游 Apache-2.0 许可证与版权声明保留在 [LICENSE](LICENSE) 及源码中，完整署名见仓库根目录 [NOTICE](../NOTICE)。
