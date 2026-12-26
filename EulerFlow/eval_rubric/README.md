# Rubric Judge 与评分

Judge 采用 `v6_hard_span_binary_noaux`：按维度发送报告正文及 criterion，逐条输出二值 pass/fail。level、来源图谱和辅助判据不传给 Judge。生产提示词保留在 `judge.py`。本模块独立于 Agent 执行，输入为已固定的 Rubric、报告及同次实验的 verifier。

## 输入

在仓库外保存评测清单 `manifest.json`。相对路径从清单所在目录解析。下面假设 `runs/` 和 `SciProdBench/` 位于同一目录，清单放在 `runs/` 中。

[题库清单](../../benchmarks/sciprodbench/tasks/manifest.json)提供题号、模式和 rubric 路径。将其中的 `qid` 填入 `query_id`，再加上你的模型名称、报告路径和验收结果。题库清单本身不包含模型输出。

```json
{
  "tasks": [
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_0f948913",
      "mode": "RR",
      "report_path": "reports/q_0f948913.md",
      "rubrics_path": "../SciProdBench/benchmarks/sciprodbench/tasks/physics/RR/q_0f948913/rubrics.json"
    },
    {
      "model": "model-name",
      "subject": "physics",
      "query_id": "q_23aa37fc",
      "mode": "RRE",
      "report_path": "reports/q_23aa37fc.md",
      "rubrics_path": "../SciProdBench/benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/tests/rubrics/report_rubrics.json",
      "verifier": 0
    }
  ]
}
```

`subject` 为 `biology`、`chemistry`、`computerscience` 或 `physics`。`mode` 为 `RR` 或 `RRE`。RRE 的 `verifier` 应替换为同次实验的实际结果，成功为 1，失败为 0。评分器读取该值，不执行隐藏测试。每个模型、学科、题号组合只允许出现一次。报告缺失时用布尔值 `"report_missing": true` 明确保留该任务名额。

Rubric 为数组或 `{"rubrics": [...]}`，每项必须包含唯一 `id`、`dimension_code` 或 `axis`（EC/SI/RC/IF/CQ）、`level`（must/nice）、`polarity`（positive/negative）和非空 `criterion`。

## 执行

在仓库根目录运行，输出目录必须在仓库外。Python 3.11–3.13 可直接检查清单、文件路径和 rubric 格式，无需 API 密钥或额外依赖。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --output-dir ../runs/judged --dry-run
```

### 对已有报告重新判定

此步骤会把报告和判据发给配置的 Judge，可能产生费用。设置环境变量 `JUDGE_API_KEY`。默认模型为 `openai/gemini-3.1-pro-preview`，可用 `JUDGE_MODEL` 指定服务提供的 Gemini 模型映射。使用 `openai/` 前缀时必须显式设置 `JUDGE_BASE_URL`，指向对应的 OpenAI 兼容服务。

用 uv 单独加载评分依赖，无需安装 Agent。这里使用 LiteLLM 1.75.9 和 OpenAI Python 1.99.5，避免历史版本 LiteLLM 1.75.3 在流式调用后因缺少可选日志依赖而报错。

```bash
uv run --no-project --python 3.11 --with litellm==1.75.9 --with json-repair==0.64.2 --with openai==1.99.5 \
  python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --output-dir ../runs/judged \
  --concurrency 5 --timeout 180 --max-attempts 3
```

结果为 `verdicts.jsonl`、`task_scores.json`、`summary.json`。缓存按报告内容、任务、模型、Rubric 和 Judge 提示词隔离。Judge 调用失败或判据缺项会终止评分，不能充当模型得零分。

### 用已有判定离线复算

使用原报告、rubric 和本工具生成的 `verdicts.jsonl`。保留判定时的 `JUDGE_MODEL` 和 `JUDGE_BASE_URL` 设置，无需密钥。评分器会校验报告、判据、模型、端点、提示词和采样配置。缺少来源指纹的旧版判定无法直接复用。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --verdicts ../runs/judged/verdicts.jsonl --output-dir ../runs/rescored
```

## 评分

五维权重为 EC 0.25、SI 0.35、RC 0.25、IF 0.05、CQ 0.10。任一 must 未通过则该维度为零；正向 must/nice 按 0.75/0.25 汇总，只有一组时该组占全部。负向 must/nice 失败率的扣分权重为 0.35/0.15，总扣分上限 0.45；维度得分限制在 0–1，缺失维度按实际存在的权重归一化。

RR 使用报告得分。RRE 为报告得分与二值 verifier 的均值；缺失报告或 verifier 的 RRE 任务记零。每个学科内先平均，再对四个学科等权平均。仅在四科学科齐全时返回 RR 或 RRE 总分；两种模式均齐全才返回两者等权的 Overall，否则为 `null`。输入 manifest 必须列全预期任务，程序不会推测未提供的任务名额。

离线契约测试：

```bash
python -B -m unittest discover -s EulerFlow/eval_rubric/tests -v
```
