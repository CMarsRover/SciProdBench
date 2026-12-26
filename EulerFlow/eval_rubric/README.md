# 独立报告评分器

评分器直接读取 Markdown 报告，无需重跑 Agent。首次评分由评审模型逐条判断报告是否满足评分标准。已有判定文件时可离线复算。

## 输入

在仓库旁新建 `runs/`，把评测清单保存为 `runs/manifest.json`。将示例中的模型、报告路径和验收结果换成实际值。相对路径从清单所在目录解析。

```json
{
  "tasks": [
    {
      "model": "model-name", "subject": "physics", "query_id": "q_0f948913",
      "mode": "RR", "report_path": "reports/q_0f948913.md"
    },
    {
      "model": "model-name", "subject": "physics", "query_id": "q_23aa37fc",
      "mode": "RRE", "report_path": "reports/q_23aa37fc.md", "verifier": 1
    }
  ]
}
```

- `query_id` 对应[题库清单](../../benchmarks/sciprodbench/tasks/manifest.json)中的 `qid`。评分器按学科、题号和模式查找评分标准。自定义任务可用 `rubrics_path` 指定文件。
- RRE 需提供同一次运行的验收结果。所有必需测试通过填 `1`，否则填 `0`。也可以用 `verifier_log_path` 指向该次完整的 pytest 日志，二选一。
- 缺少报告的题也要列入清单，用 `"report_missing": true` 替代 `report_path`。未列出的题不参与平均。

## 执行

以下命令均从仓库根目录运行，输出目录须在仓库外。使用 Python 3.11–3.13 检查输入，无需密钥，不生成判定文件。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --output-dir ../runs/judged --dry-run
```

### 首次评分

设置 `JUDGE_API_KEY` 和 `JUDGE_BASE_URL`，指向支持 Gemini 的 OpenAI 兼容服务。默认模型为 `openai/gemini-3.1-pro-preview`，可用 `JUDGE_MODEL` 指定。此步骤会将报告正文和评分标准发给评审服务，可能产生费用。

```bash
uv run --no-project --python 3.11 --with litellm==1.75.9 --with json-repair==0.64.2 --with openai==1.99.5 \
  python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json --output-dir ../runs/judged
```

输出包括逐条判定 `verdicts.jsonl`、逐题报告分和验收结果 `task_scores.json`，以及汇总分 `summary.json`。

### 离线复算

使用与判定时相同的报告、评分标准、`JUDGE_MODEL` 和 `JUDGE_BASE_URL`。无需密钥。

```bash
python -m EulerFlow.eval_rubric.run --manifest ../runs/manifest.json \
  --verdicts ../runs/judged/verdicts.jsonl --output-dir ../runs/rescored
```

## 评分规则

按论文附录 A.5，任一正向或负向 `must` 未通过，该维度得 0 分。否则，按 0.75 和 0.25 加权计算正向 `must` 和正向 `nice` 的通过率。只有一组时取该组通过率，两组都没有时取 1。再减去负向 `nice` 未通过比例的 0.15 倍，结果限制在 0–1。没有负向 `nice` 时不扣分。

报告分按 EC、SI、RC、IF、CQ 五个维度加权，权重依次为 0.25、0.35、0.25、0.05、0.10。缺少维度时，按其余权重归一化。RR 取报告分，RRE 取报告分与验收结果的平均值。缺少报告或 RRE 验收结果的题记 0 分。

两种模式分别先在学科内取平均，再对四科等权平均。Overall 为 RR 和 RRE 的均值。缺少学科时，相应模式的总分和 Overall 为 `null`。
