# Research Rubrics · Rubric generation / 评分标准生成

[English](#english) · [中文](#中文)

## English

Generate criteria for new research questions across five dimensions (EC, SI, CQ, IF and RC). The default target is 25 criteria per question. For saved reports, use the [report evaluator](../EulerFlow/eval_rubric/README.md).

[Install the dependencies](../README.md#installation) and run the [commands](#1-input) from the repository root. Keep the model configuration and outputs outside the repository.

1. **Prepare questions.** Convert [QaAgent](../ResearchFish/README.md#english) output containing `final_questions` or a list of questions into paired files grouped by paper. The offline converter preserves source subgraphs and collects references from `source_subgraph.cited_papers`. If you prepare the files manually, use matching filenames and include any missing citation metadata. Expert criteria are optional.
2. **Configure the model.** Set `RUBRIC_API_KEY` and replace `YOUR_MODEL` in the YAML example. Set `RUBRIC_API_BASE_URL` for a custom endpoint. Search uses `SERPER_API_KEY`. Page retrieval can use `JINA_API_KEY`.
3. **Generate criteria.** Replace the example paths. A file can store multiple questions in a `records` array. The command below processes all records with `--all-records`. Omit that flag to read the first record or replace it with `--record-index N` to select a record by its zero-based index.

Each run writes its criteria (`final_rubrics.json`), quality checks (`eval_report.json`) and events (`events.jsonl`) under `<traces-dir>/<run_id>/`. The batch summary goes to `--summary-file`.

## 中文

为新的科学问题生成 EC、SI、CQ、IF、RC 五个维度的评分标准，默认每题 25 条。如需评估已有报告，请使用[独立评分器](../EulerFlow/eval_rubric/README.md)。

按[安装说明](../README.zh-CN.md#安装)配置依赖后，从仓库根目录运行[下方命令](#1-input)。请将模型配置和输出保存在仓库外。

1. **准备问题。** 可以将 [QaAgent](../ResearchFish/README.md#中文) 输出的 `questions.json`（含 `final_questions`）或问题列表按论文分组，离线转换为配对文件。转换时保留来源子图，并从 `source_subgraph.cited_papers` 汇总引用。手动准备时，问题文件和引用文件应同名。可补充缺失的引用信息，也可提供专家编写的评分标准。
2. **配置模型。** 设置 `RUBRIC_API_KEY`，并将 YAML 示例中的 `YOUR_MODEL` 换成实际模型名称。自定义接口可用 `RUBRIC_API_BASE_URL` 指定。搜索服务使用 `SERPER_API_KEY`，读取网页时可配置 `JINA_API_KEY`。
3. **生成标准。** 先替换命令中的示例路径。一个文件可在 `records` 数组中存放多个问题。示例使用 `--all-records` 遍历全部记录。去掉此参数时默认读取第一条，换成 `--record-index N` 可按从 0 开始的索引选取一条。

每次运行的评分标准 `final_rubrics.json`、质检结果 `eval_report.json` 和事件日志 `events.jsonl` 均保存在 `<traces-dir>/<run_id>/` 下。批次汇总写入 `--summary-file` 指定的文件。

## Commands / 命令

### 1. Input

**Convert QaAgent output / 转换 QaAgent 输出**

```bash
python researchrubrics/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

**Manual input / 手动准备输入**

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

`query_rubrics/example.json`

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Source evidence text"}}}
}
```

`citation/example.json`

```json
{"ref_1": {"title": "Reference title", "doi": ""}}
```

### 2. Model configuration / 模型配置

`model.yaml`

```yaml
provider: openai
model_name: YOUR_MODEL
```

### 3. Generate criteria / 生成评分标准

```bash
uv run --project EulerFlow python researchrubrics/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

### Offline checks / 离线检查

```bash
uv run --project EulerFlow python -m unittest discover -s researchrubrics/tests -v
uv run --project EulerFlow python researchrubrics/run_tasks.py --help
```
