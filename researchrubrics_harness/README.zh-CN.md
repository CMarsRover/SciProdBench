# 五维 Rubric 生成

[English](README.md) | [简体中文](README.zh-CN.md)

输入为科学问题、可选专家种子标准、来源子图和引用元数据。流程为任务分析 → 按需检索 → 五维候选生成 → 聚合去重与配额控制 → 检查与修订 → 固定标准导出。维度为 EC、SI、CQ、IF、RC，默认目标为 25 条标准。

本工具用于给新问题生成评分标准。使用 [SciProdBench 题库](../benchmarks/sciprodbench/tasks/manifest.json)中的标准评测已有报告时，可直接使用[报告评分器](../EulerFlow/eval_rubric/README.md)。

## 准备问题

按[安装说明](../README.zh-CN.md#安装)配置依赖后，从仓库根目录运行命令。[生成脚本](../researchrubrics/)按文件名配对读取两个目录中的 JSON 文件。

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

将问题和证据保存到 `query_rubrics/example.json`。

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Source evidence text"}}}
}
```

`citation/example.json` 将引用 ID 映射到对应的元数据。

```json
{"ref_1": {"title": "Reference title", "doi": ""}}
```

一个文件也可以用 `records` 数组存放多个问题。生成器默认读取第一条，`--record-index` 指定从 0 开始的索引，`--all-records` 遍历全部。

已有 QaAgent 的 `questions.json`（含 `final_questions`）或问题列表时，可用以下离线命令按论文分组并生成配对文件。

```bash
python researchrubrics/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

转换时保留来源子图，并从 `source_subgraph.cited_papers` 汇总引用信息。缺失的引用元数据可在对应的 citation 文件中补充。

## 生成评分标准

设置 `RUBRIC_API_KEY`，并将模型配置保存到 `--config` 指定的 YAML 文件。自定义接口还需设置 `RUBRIC_API_BASE_URL`。将示例中的 `YOUR_MODEL` 替换为实际模型名称。

```yaml
provider: openai
model_name: YOUR_MODEL
```

```bash
uv run --project EulerFlow python researchrubrics/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

搜索服务使用 `SERPER_API_KEY`，网页读取可配置 `JINA_API_KEY`。每次运行完成后，`<traces-dir>/<run_id>/` 中会保存评分标准 `final_rubrics.json`、质检结果 `eval_report.json` 和事件日志 `events.jsonl`。批次汇总写入 `--summary-file` 指定的文件。请将这些输出保存在仓库外。

## 离线检查

```bash
uv run --project EulerFlow python -m unittest discover -s researchrubrics/tests -v
uv run --project EulerFlow python researchrubrics/run_tasks.py --help
```
