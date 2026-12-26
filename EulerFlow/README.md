# EulerFlow

[English](#english) · [中文](#中文)

## English

EulerFlow can search the literature, run computations and write a research report. For an existing Markdown report, use the [standalone evaluator](eval_rubric/README.md) to score it or recompute scores from saved verdicts.

### Setup

Use Python 3.11–3.13 and `uv`. Start at the repository root and run the remaining commands from `EulerFlow/`.

```bash
cd EulerFlow
uv sync --locked
cp -n .env.template .env
```

Edit your local `.env` using the [template](.env.template). The copy command preserves an existing file.

| Feature | Settings |
| --- | --- |
| Model | Set `OPENAI_BASE_URL` and `OPENAI_API_KEY` together. The endpoint must support OpenAI Chat Completions with function calling. |
| Literature search | Set `SERPER_API_KEY` for search and `JINA_API_KEY` for page retrieval. |
| Page summaries | Set `SUMMARY_LLM_BASE_URL`, `SUMMARY_LLM_API_KEY` and `SUMMARY_LLM_MODEL_NAME`. |

### Run a research question

Set `model_name` in [base_custom.yaml](config/llm/base_custom.yaml) to a model available at your endpoint. The [literature search configuration](config/agent_multi_deep_research.yaml) uses this model for the coordinator and research workers. This example needs no Docker. Requests to model and search services may incur charges.

```bash
uv run --locked python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "Compare two methods for detecting exoplanets. Cite sources and explain each method's limitations." \
  --output-dir "$HOME/eulerflow-runs/exoplanets"
```

Find the report and logs under `--output-dir`. Use `--file-path` to attach a file. The default output directory is `logs/single_task_tests/`.

For a batch, put one JSON object per line in `queries.jsonl`, for example `{"task_id":"stars","query":"How are stellar ages estimated?"}`. The [batch runner](scripts/run_eval_batch.py) writes to `logs/eval_batch/` unless you supply `--output-dir`.

```bash
uv run --locked python scripts/run_eval_batch.py \
  --queries queries.jsonl --config config/agent_multi_deep_research.yaml \
  --model config/llm/base_custom.yaml --max-concurrent 1
```

### Evaluate Harbor tasks

The [launcher](eval/run_eval.sh) supports two modes. In [single](config/eulerbench/agent_baseline_search_code_harbor.yaml) mode one agent handles search, computation and reporting. In [multi](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml) mode a coordinator assigns research and computation to workers, reviews their files and writes the report.

| Option for `multi` | Review steps |
| --- | --- |
| `--review full` (default) | File checks, independent review of compute submissions, coordinator review and revisions |
| `--review coordinator` | File checks, coordinator review and revisions |
| `--review none` | All three checks disabled |

A single-task preview checks that `task.toml` and the selected configuration file exist. Replace the path with a Harbor task directory.

```bash
task_dir=/path/to/harbor-task
bash eval/run_eval.sh single --task "$task_dir" --dry-run
```

**External dependencies.** Running Harbor requires Docker, the Harbor CLI and a separate workspace containing `harborformat/` three levels above `EulerFlow/`. This repository does not include the adapter `agents/eulerflow_search_code.py` or the scripts `scripts/_llm_env.sh`, `scripts/run_phased_review.sh` and `scripts/run_review_ablation.sh` under that directory. Batch previews also require the external launcher. Batch runs use `tmux`.

Choose the main model with `--model` or `EULERFLOW_MODEL`. Full review uses a separate reviewer configuration, set by `EULERFLOW_REVIEWER_LLM` (default `config/llm/base_claude48.yaml`). The endpoint must serve both models. For Harbor and the web app, [credential loading](eval/launch_env.py) prefers exported variables over `.env` and, within a source, the `EULERFLOW_OPENAI_BASE_URL` and `EULERFLOW_OPENAI_API_KEY` pair over `OPENAI_*`.

Use one absolute task directory per line in the batch list. Give each new batch a unique `--name`. To resume a batch, repeat its launch command with the same name and options.

```bash
bash eval/run_eval.sh single --task "$task_dir"
task_list=/path/to/tasks.txt
bash eval/run_eval.sh multi --tasks "$task_list" --name my_run
bash eval/run_eval.sh multi --name my_run --status
bash eval/run_eval.sh multi --name my_run --follow
```

Use `--stop` to stop a batch. To compare full review, no review and a single agent on the same list, run `bash eval/run_eval.sh ablation --tasks "$task_list" --name comparison`.

Results go to `logs/eval/single/<mode>/` for a single task or `logs/eval/<name>/` for a batch. Override the root with `--logs`. Check `journal.md` and `scoreboard.csv` for batch progress. Each trial stores logs in `agent/eulerflow.stdout`, scores in `verifier/` and submitted files in `artifacts/app/`.

### Web app

The [web launcher](web_app/run_review_web.sh) requires macOS or Linux, Docker, Node.js, npm and the external `harborformat/scripts/_llm_env.sh` described above. Set `EULERFLOW_WEB_MODEL` for the coordinator and workers. The [default web configuration](config/agent_review_harness.yaml) uses the same reviewer setting as Harbor.

Install Docker support with `uv sync --locked --extra sandbox-docker`. If the `miroflow-sandbox:latest` image is missing, build it with `bash docker/sandbox/build.sh`. Start the server with `bash web_app/run_review_web.sh`.

Open [the web app](http://127.0.0.1:8000/) and submit a question with an optional file or ZIP archive. **Download your results before starting another task.** Each new submission clears `/app` in the shared container. Only one task runs at a time. The runner saves logs and available artifacts in `logs/web_runs/` and checkpoints in `web_app/sessions/.runtime/<id>/`.

### Troubleshooting

- For tool errors, check that the endpoint supports `tools` and `tool_calls`. For page summary authentication errors, check `SUMMARY_LLM_*`.
- If a compute submission skips independent review, check the selected review mode and the file checks in `agent/eulerflow.stdout`.
- If the web page disconnects, check [service health](http://127.0.0.1:8000/api/health). Restart the launcher without `--reset` to reconnect to an active runner. Resuming a checkpoint may repeat requests and incur additional charges.

---

## 中文

EulerFlow 可检索文献、运行计算并撰写研究报告。已有 Markdown 报告时，可以直接用[独立评分器](eval_rubric/README.md)评分，或使用已保存的判定文件离线复算。

### 安装与配置

准备 Python 3.11–3.13 和 `uv`。从仓库根目录开始，进入 `EulerFlow/` 后在该目录执行后续命令。

```bash
cd EulerFlow
uv sync --locked
cp -n .env.template .env
```

复制命令会保留已有的 `.env`。请对照[环境变量模板](.env.template)填写本机配置。

| 用途 | 设置 |
| --- | --- |
| 模型 | 成对填写 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`。服务须支持 OpenAI Chat Completions 函数调用。 |
| 检索与网页读取 | 搜索使用 `SERPER_API_KEY`，读取网页使用 `JINA_API_KEY`。 |
| 网页摘要 | 填写 `SUMMARY_LLM_BASE_URL`、`SUMMARY_LLM_API_KEY` 和 `SUMMARY_LLM_MODEL_NAME`。 |

### 运行研究问题

将 [base_custom.yaml](config/llm/base_custom.yaml) 中的 `model_name` 改为服务端提供的模型 ID。以下[文献检索配置](config/agent_multi_deep_research.yaml)让协调者和检索智能体共用这个模型，无需 Docker。调用模型和搜索服务可能产生费用。

```bash
uv run --locked python scripts/run_single_task.py \
  --config config/agent_multi_deep_research.yaml \
  --task-question "比较两种探测系外行星的方法，引用资料并说明各自的局限。" \
  --output-dir "$HOME/eulerflow-runs/exoplanets"
```

报告和日志写入 `--output-dir` 指定的目录，默认目录为 `logs/single_task_tests/`。可用 `--file-path` 添加附件。

批量运行时，在 `queries.jsonl` 中每行写入一个 JSON 对象，例如 `{"task_id":"stars","query":"如何估算恒星年龄？"}`。[批量脚本](scripts/run_eval_batch.py)默认输出到 `logs/eval_batch/`，也可以用 `--output-dir` 指定目录。

```bash
uv run --locked python scripts/run_eval_batch.py \
  --queries queries.jsonl --config config/agent_multi_deep_research.yaml \
  --model config/llm/base_custom.yaml --max-concurrent 1
```

### Harbor 评测

[启动脚本](eval/run_eval.sh)支持两种模式。[单智能体模式](config/eulerbench/agent_baseline_search_code_harbor.yaml)（`single`）由一个智能体完成检索、计算和报告。[多智能体模式](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml)（`multi`）由协调者分派检索和计算任务，审查交付文件并撰写报告。

| `multi` 选项 | 审查流程 |
| --- | --- |
| `--review full`（默认） | 检查文件，独立审查计算任务的交付物，由协调者复核并安排返工 |
| `--review coordinator` | 检查文件，由协调者复核并安排返工 |
| `--review none` | 关闭上述三层检查 |

单题预检只确认任务目录中的 `task.toml` 和所选配置文件是否存在。请换成实际的 Harbor 任务目录。

```bash
task_dir=/path/to/harbor-task
bash eval/run_eval.sh single --task "$task_dir" --dry-run
```

**外部依赖。** 正式运行需要 Docker、Harbor 命令行工具和外部工作区。启动脚本从 `EulerFlow/` 向上三级查找 `harborformat/`，其中的适配器 `agents/eulerflow_search_code.py` 和启动脚本 `scripts/_llm_env.sh`、`scripts/run_phased_review.sh`、`scripts/run_review_ablation.sh` 均未随本仓库提供。批量预览也需要外部脚本，批量运行还需安装 `tmux`。

用 `--model` 或 `EULERFLOW_MODEL` 指定主模型。完整审查通过 `EULERFLOW_REVIEWER_LLM` 单独指定审查模型配置，默认为 `config/llm/base_claude48.yaml`。同一服务须提供两种模型。Harbor 和网页端[加载凭据](eval/launch_env.py)时优先读取已导出的环境变量，其次读取 `.env`。同一来源中，`EULERFLOW_OPENAI_BASE_URL` 与 `EULERFLOW_OPENAI_API_KEY` 这组配置优先于 `OPENAI_*`。

题单中每行填写一个任务目录的绝对路径。新批次使用独立的 `--name`。中断后按原名称和参数再次执行启动命令即可续跑。

```bash
bash eval/run_eval.sh single --task "$task_dir"
task_list=/path/to/tasks.txt
bash eval/run_eval.sh multi --tasks "$task_list" --name my_run
bash eval/run_eval.sh multi --name my_run --status
bash eval/run_eval.sh multi --name my_run --follow
```

用 `--stop` 停止批次。如需在同一题单上比较多智能体完整审查、关闭审查和单智能体三种配置，运行 `bash eval/run_eval.sh ablation --tasks "$task_list" --name comparison`。

单题结果默认写入 `logs/eval/single/<模式>/`，批量结果写入 `logs/eval/<名称>/`，可用 `--logs` 更换根目录。打开 `journal.md` 和 `scoreboard.csv` 查看批次进度。每次试验目录中的 `agent/eulerflow.stdout` 是运行日志，`verifier/` 保存验收得分，`artifacts/app/` 保存交付文件。

### 网页端

[网页启动脚本](web_app/run_review_web.sh)需要 macOS 或 Linux、Docker、Node.js、npm 和上文的外部脚本 `harborformat/scripts/_llm_env.sh`。用 `EULERFLOW_WEB_MODEL` 指定协调者与执行任务的智能体所用的模型。[网页默认配置](config/agent_review_harness.yaml)沿用 Harbor 的审查模型设置。

先运行 `uv sync --locked --extra sandbox-docker` 安装 Docker 相关依赖。如果缺少 `miroflow-sandbox:latest` 镜像，运行 `bash docker/sandbox/build.sh` 构建。随后用 `bash web_app/run_review_web.sh` 启动服务。

打开[网页端](http://127.0.0.1:8000/)提交研究问题，可附带文件或 ZIP 压缩包。**开始下一项任务前请先下载结果。** 每次提交新任务都会清空共享容器的 `/app` 目录，同一时间只能运行一项任务。运行日志与产物归档位于 `logs/web_runs/`，断点保存在 `web_app/sessions/.runtime/<id>/`。

### 常见问题

- 工具调用失败时，检查模型服务是否支持 `tools` 和 `tool_calls`。网页摘要认证失败时，检查 `SUMMARY_LLM_*` 配置。
- 计算任务未进入独立审查时，核对审查模式，并在 `agent/eulerflow.stdout` 中查看交付文件是否齐全。
- 网页断线时，先查看[服务状态](http://127.0.0.1:8000/api/health)。重新启动网页脚本时不要加 `--reset`，以便重连仍在运行的任务。从断点继续可能重复发出请求并产生额外费用。
