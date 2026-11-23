# 五维 Rubric 生成

输入为科学问题、可选专家种子标准、来源子图和可见引用。流程为任务分析 → 按需检索 → 五维候选生成 → 聚合去重与配额控制 → 检查与修订 → 固定标准导出。维度为 EC、SI、CQ、IF、RC；默认目标为 25 条标准。

从仓库根目录运行。任务目录包含同名配对 JSON：

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

`query_rubrics/example.json` 可使用以下格式；图节点与引用仅提供来源证据，不构成答案边界。

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Visible soft evidence"}}}
}
```

`citation/example.json` 为引用 ID 到可见元数据的映射：

```json
{"ref_1": {"title": "Visible reference title", "doi": ""}}
```

一个文件也可用 `records` 数组存放多个问题。`--record-index` 选取一条，`--all-records` 遍历全部。QaAgent 的 `questions.json`（含 `final_questions`）或直接问题列表可转换成配对格式：

```bash
python researchrubrics_harness/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

转换保留已有来源子图与引用元数据；缺少可见引用时可另行补充对应的 citation 文件。没有有效问题时转换会报错。

将模型配置放在运行目录，设置 `RUBRIC_API_KEY`；自定义接口设置 `RUBRIC_API_BASE_URL`。配置文件仅需模型标识：

```yaml
provider: openai
model_name: YOUR_MODEL
```

```bash
python researchrubrics_harness/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

生成流程会调用模型 API；按需搜索使用 `SERPER_API_KEY`，浏览可选 `JINA_API_KEY`。主结果为每次运行目录中的 `final_rubrics.json`、`eval_report.json` 和可追踪事件。检查报告中的失败或降级状态再采用标准。

离线检查不会调用模型或检索服务：

```bash
python -m unittest discover -s researchrubrics_harness/tests -v
python researchrubrics_harness/run_tasks.py --help
```
