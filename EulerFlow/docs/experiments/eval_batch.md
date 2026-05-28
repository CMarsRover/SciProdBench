# eval_batch — 批量深度研究评测脚本

`scripts/run_eval_batch.py`

## 功能概述

输入 JSONL query 列表，并发运行单 Agent 深度研究，支持一次指定多个模型，按模型生成独立文件夹，每个文件夹包含完整研究报告、摘要索引和 JSON 轨迹日志。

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
```

---

## 参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--queries` | 必填 | JSONL 输入文件路径 |
| `--model` | 无（使用 env 默认） | LLM 配置文件，可多个空格分隔 |
| `--max-concurrent` | 3 | 每个模型的并发任务数 |
| `--output-dir` | `logs/eval_batch` | 输出根目录 |
| `--config` | `config/agent_deep_research.yaml` | Agent 配置文件 |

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

```
logs/eval_batch/batch_{timestamp}/
├── kimi/                                             ← 模型文件夹（从配置文件名派生）
│   ├── summary.md                                    ← 元数据表 + Query 索引
│   ├── reports/                                      ← 每个 query 的完整研究报告
│   │   ├── eval_0000_report.md
│   │   └── eval_0001_report.md
│   ├── console/                                      ← 每个 task 独立的 stdout/stderr
│   │   ├── eval_0000.log
│   │   └── eval_0001.log
│   └── traces/                                       ← JSON 轨迹与 plan 文件
│       ├── task_eval_0000_attempt_1_retry_0.json
│       └── plan_eval_0000.json
└── custom/
    ├── summary.md
    └── ...
```

**子目录含义**：

| 子目录 | 内容 |
|--------|------|
| `reports/` | 每个 query 的 markdown 研究报告 |
| `console/` | 每个 task 独立的 stdout/stderr（worker 子进程输出，避免并发时终端混杂） |
| `traces/` | tracer 写入的 JSON 轨迹 + `plan_{task_id}.json` |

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

## 设计说明

- **无 judge**：使用自定义 `_eval_worker`，传 `evaluator=None`，不调用 GAIA LLM judge，适用于无 ground_truth 的开放式研究任务。
- **query 级并发**：ProcessPoolExecutor，每个 worker 进程独立构建 agent，避免 tracer 单例冲突；并发作用于单个模型内的 queries，不是多模型并发。
- **多模型顺序执行**：模型间串行，每个模型内部 queries 并发，避免 `ACTIVE_LLM_CONFIG` 竞争写。
- **summary 提取**：优先取 `model_response["summary"]`（SummaryGenerator 路径），fallback 到 `model_boxed_answer`。
