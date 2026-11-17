# 五维 Rubric 生成

[English](README.md) | [简体中文](README.zh-CN.md)

输入为科学问题、可选专家种子标准、来源子图和引用元数据。流程为任务分析 → 按需检索 → 五维候选生成 → 聚合去重与配额控制 → 检查与修订 → 固定标准导出。维度为 EC、SI、CQ、IF、RC；默认目标为 25 条标准。

依赖安装见[主 README](../README.zh-CN.md#安装)。从仓库根目录运行。任务目录包含同名配对 JSON：

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

`query_rubrics/example.json` 格式如下：

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Source evidence text"}}}
}
```

`citation/example.json` 为引用 ID 到元数据的映射：

```json
{"ref_1": {"title": "Reference title", "doi": ""}}
```

一个文件也可用 `records` 数组存放多个问题。`--record-index` 选取一条，`--all-records` 遍历全部。QaAgent 的 `questions.json`（含 `final_questions`）或直接问题列表可转换成配对格式：

```bash
uv run --project EulerFlow python researchrubrics_harness/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

转换保留来源子图与引用元数据。引用信息可在对应的 citation 文件中补充。

将模型配置放在运行目录，设置 `RUBRIC_API_KEY`；自定义接口设置 `RUBRIC_API_BASE_URL`。模型配置示例：

```yaml
provider: openai
model_name: YOUR_MODEL
```

```bash
uv run --project EulerFlow python researchrubrics_harness/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

搜索服务使用 `SERPER_API_KEY`，网页读取可配置 `JINA_API_KEY`。每次运行输出 `final_rubrics.json`、`eval_report.json` 和事件记录。

运行测试与查看命令参数：

```bash
uv run --project EulerFlow python -m unittest discover -s researchrubrics_harness/tests -v
uv run --project EulerFlow python researchrubrics_harness/run_tasks.py --help
```
