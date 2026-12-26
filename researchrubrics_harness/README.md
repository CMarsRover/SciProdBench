# Five-Dimensional Rubric Generation

[English](README.md) | [简体中文](README.zh-CN.md)

The pipeline takes scientific questions, optional expert seed criteria, source subgraphs, and citation metadata. It performs task analysis → retrieval as needed → candidate generation across five dimensions → aggregation, deduplication, and quota control → checking and revision → final rubric export. The dimensions are EC, SI, CQ, IF, and RC, with a default target of 25 criteria.

Use this generator to create criteria for new questions. To score saved reports with the [SciProdBench task criteria](../benchmarks/sciprodbench/tasks/manifest.json), go directly to the [report evaluator](../EulerFlow/eval_rubric/README.md).

## Prepare questions

Follow the [installation guide](../README.md#installation) and run the commands from the repository root. The [generator scripts](../researchrubrics/) read paired JSON files with matching names.

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

Save the question and evidence in `query_rubrics/example.json`.

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Source evidence text"}}}
}
```

`citation/example.json` maps citation IDs to metadata.

```json
{"ref_1": {"title": "Reference title", "doi": ""}}
```

A file can also hold multiple questions in a `records` array. The generator reads the first record by default. Use `--record-index` to select a zero-based index or `--all-records` for the entire array.

If you have QaAgent's `questions.json` (containing `final_questions`) or a list of questions, this offline command creates the paired files grouped by paper.

```bash
python researchrubrics/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

Conversion preserves source subgraphs and gathers citations from `source_subgraph.cited_papers`. Add missing citation metadata to the corresponding citation file.

## Generate criteria

Set `RUBRIC_API_KEY` and save the model configuration in the YAML file passed to `--config`. For a custom endpoint, set `RUBRIC_API_BASE_URL`. Replace `YOUR_MODEL` with your model name.

```yaml
provider: openai
model_name: YOUR_MODEL
```

```bash
uv run --project EulerFlow python researchrubrics/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

Search uses `SERPER_API_KEY`. Web page reading can use `JINA_API_KEY`. Each completed run writes `final_rubrics.json`, the quality checks in `eval_report.json`, and the event log `events.jsonl` under `<traces-dir>/<run_id>/`. The batch summary goes to `--summary-file`. Keep these outputs outside the repository.

## Offline checks

```bash
uv run --project EulerFlow python -m unittest discover -s researchrubrics/tests -v
uv run --project EulerFlow python researchrubrics/run_tasks.py --help
```
