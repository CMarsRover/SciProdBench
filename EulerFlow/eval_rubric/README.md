# Rubric Judge 与评分

Judge 采用 `v6_hard_span_binary_noaux`：按维度发送报告正文及 criterion，逐条输出二值 pass/fail。level、来源图谱和辅助判据不传给 Judge。生产提示词保留在 `judge.py`。本模块独立于 Agent 执行，输入为已固定的 Rubric、报告及同次实验的 verifier。

## 输入

在仓库外保存一个 JSON manifest；相对路径以 manifest 所在目录为基准。

```json
{
  "tasks": [
    {
      "model": "model-name",
      "subject": "biology",
      "query_id": "example",
      "mode": "RR",
      "report_path": "reports/example.md",
      "rubrics_path": "rubrics/example.json"
    }
  ]
}
```

`subject` 为 `biology`、`chemistry`、`computerscience` 或 `physics`。`mode` 为 `RR` 或 `RRE`；RRE 额外需要同次实验产生的 `verifier: 0` 或 `1`。每个模型、学科、题号组合只允许出现一次。明确缺失的报告需声明 `report_missing: true`，仍保留该任务名额。

Rubric 为数组或 `{"rubrics": [...]}`，每项必须包含唯一 `id`、`dimension_code`（EC/SI/RC/IF/CQ）、`level`（must/nice）、`polarity`（positive/negative）和非空 `criterion`。

## 执行

从仓库根目录运行，输出目录必须在仓库外。先只检查 manifest：

```bash
uv run --extra harness python -m EulerFlow.eval_rubric.run \
  --manifest /absolute/path/to/manifest.json \
  --output-dir /absolute/path/to/judge-run --dry-run
```

设置 `JUDGE_API_KEY`；自定义服务设置 `JUDGE_BASE_URL`。`JUDGE_MODEL` 默认 `openai/gemini-3.1-pro-preview`，应使用实际可访问的对应 Gemini 模型映射。Judge 使用独立凭证，不读取 Agent 凭证。

```bash
uv run --extra harness python -m EulerFlow.eval_rubric.run \
  --manifest /absolute/path/to/manifest.json \
  --output-dir /absolute/path/to/judge-run \
  --concurrency 5 --timeout 180 --max-attempts 3
```

结果为 `verdicts.jsonl`、`task_scores.json`、`summary.json`。缓存按报告内容、任务、模型、Rubric 和 Judge 提示词隔离。Judge 调用失败或判据缺项会终止评分，不能充当模型得零分。

使用已有 verdict 离线汇总：

离线汇总也需设置与生成 verdict 时一致的 `JUDGE_MODEL` 和 `JUDGE_BASE_URL`（无需 API key）；模型、端点、提示词或采样配置不匹配的旧结果会被拒绝。

```bash
uv run --extra harness python -m EulerFlow.eval_rubric.run \
  --manifest /absolute/path/to/manifest.json \
  --verdicts /absolute/path/to/verdicts.jsonl \
  --output-dir /absolute/path/to/rescored
```

## 评分

五维权重为 EC 0.25、SI 0.35、RC 0.25、IF 0.05、CQ 0.10。任一 must 未通过则该维度为零；正向 must/nice 按 0.75/0.25 汇总，只有一组时该组占全部。负向 must/nice 失败率的扣分权重为 0.35/0.15，总扣分上限 0.45；维度得分限制在 0–1，缺失维度按实际存在的权重归一化。

RR 使用报告得分。RRE 为报告得分与二值 verifier 的均值；缺失报告或 verifier 的 RRE 任务记零。每个学科内先平均，再对四个学科等权平均。仅在四科学科齐全时返回 RR 或 RRE 总分；两种模式均齐全才返回两者等权的 Overall，否则为 `null`。输入 manifest 必须列全预期任务，程序不会推测未提供的任务名额。

离线契约测试：

```bash
python -B -m unittest discover -s EulerFlow/eval_rubric/tests -v
```
