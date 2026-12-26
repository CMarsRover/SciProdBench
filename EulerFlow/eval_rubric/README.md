# Rubric Judge 与评分

评分器读取已生成的 Markdown 报告，支持重新判定和离线复算，无需运行 Agent。[SciProdBench 数据集](../../benchmarks/sciprodbench/tasks/)含 154 道 RR 和 30 道 RRE，共 184 道题、3,581 条评分标准。

Judge 采用 `v6_hard_span_binary_noaux`，按维度发送报告正文、判据 ID、维度、正负标签和 `criterion`，逐条输出 pass/fail。评分级别、来源图谱、参考判决和辅助判据不会发给 Judge。提示词见 [judge.py](judge.py)。

## 输入

在仓库外建立 `runs/` 目录，将评测清单保存为 `runs/manifest.json`。以下示例假设 `runs/` 与 `SciProdBench/` 位于同一目录。请替换模型名、报告路径和验收结果。相对路径从评测清单所在目录解析。

[题库清单](../../benchmarks/sciprodbench/tasks/manifest.json)提供题号、模式和 rubric 路径。将其中的 `qid` 填入 `query_id`，再加上你的模型名称、报告路径和验收结果。题库清单本身不包含模型输出。

将自己的评测清单传给 `--manifest`。下面的示例显式给出两种任务的评分文件路径。使用内置题库时可以省略两处 `rubrics_path`。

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

省略 `rubrics_path` 时，评分器使用学科、题号和模式查找任务，再按清单中的 `path` 和 `rubric_file` 定位文件。以上两道题分别使用 [RR 评分标准](../../benchmarks/sciprodbench/tasks/physics/RR/q_0f948913/rubrics.json)和 [RRE 报告评分标准](../../benchmarks/sciprodbench/tasks/physics/RRE/q_23aa37fc/tests/rubrics/report_rubrics.json)。如果三项信息不匹配，评分器会在调用 Judge 前报错。

自定义任务可以显式填写 `rubrics_path`，直接使用指定的文件。Rubric 为数组或 `{"rubrics": [...]}`，每项必须包含唯一 `id`、`dimension_code` 或 `axis`（EC/SI/RC/IF/CQ）、`level`（must/nice）、`polarity`（positive/negative）和非空 `criterion`。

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

输出目录包含逐条判定 `verdicts.jsonl`、逐题报告分与验收结果 `task_scores.json`、分学科和总体汇总 `summary.json`。缓存按报告内容、任务、模型、Rubric 和 Judge 提示词隔离。Judge 调用失败或判据缺项会终止评分。

### 用已有判定离线复算

使用原报告、rubric 和本工具生成的 `verdicts.jsonl`。保留判定时的 `JUDGE_MODEL` 和 `JUDGE_BASE_URL` 设置，无需密钥。评分器会校验报告、判据、模型、端点、提示词和采样配置。缺少来源指纹的旧版判定无法直接复用。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --verdicts ../runs/judged/verdicts.jsonl --output-dir ../runs/rescored
```

## 评分

五维权重为 EC 0.25、SI 0.35、RC 0.25、IF 0.05、CQ 0.10。任一 must 未通过则该维度为零；正向 must/nice 按 0.75/0.25 汇总，只有一组时该组占全部。负向 must/nice 失败率的扣分权重为 0.35/0.15，总扣分上限 0.45；维度得分限制在 0–1，缺失维度按实际存在的权重归一化。

RR 使用报告得分。RRE 为报告得分与二值 verifier 的均值。缺失报告或 verifier 的 RRE 任务记零。每个学科内先平均，再对四个学科等权平均。仅在四科齐全时返回 RR 或 RRE 总分，两种模式均齐全才返回两者等权的 Overall。上面的两题示例只覆盖物理，因此可查看逐题得分和物理分，三项总分均为 `null`。输入清单必须列全预期任务，程序不会推测未提供的任务名额。

离线契约测试：

```bash
python -B -m unittest discover -s EulerFlow/eval_rubric/tests -v
```
