# Five-Dimensional Rubric Generation

[English](README.md) | [简体中文](README.zh-CN.md)

The pipeline takes scientific questions, optional expert seed criteria, source subgraphs, and citation metadata. It performs task analysis → retrieval as needed → candidate generation across five dimensions → aggregation, deduplication, and quota control → checking and revision → final rubric export. The dimensions are EC, SI, CQ, IF, and RC, with a default target of 25 criteria.

See the [main README](../README.md#installation) for dependency installation. Run commands from the repository root. The task directory contains paired JSON files with matching names:

```text
TASKS/
  query_rubrics/example.json
  citation/example.json
```

The format of `query_rubrics/example.json` is:

```json
{
  "task_id": "example",
  "query": "Your scientific research question",
  "rubrics": [{"id": "R1", "criterion": "Optional expert seed criterion"}],
  "source_subgraph": {"nodes": {"evidence_1": {"text": "Source evidence text"}}}
}
```

`citation/example.json` maps citation IDs to metadata:

```json
{"ref_1": {"title": "Reference title", "doi": ""}}
```

A file can also hold multiple questions in a `records` array. Use `--record-index` to select one record or `--all-records` to process all records. Convert QaAgent's `questions.json` (containing `final_questions`) or a direct list of questions into the paired format:

```bash
uv run --project EulerFlow python researchrubrics_harness/tools/convert_questions.py \
  --input /absolute/path/to/questions.json --out-dir /absolute/path/to/TASKS
```

Conversion preserves source subgraphs and citation metadata. Additional citation information can be added to the corresponding citation file.

Place the model configuration in the run directory and set `RUBRIC_API_KEY`. For a custom endpoint, set `RUBRIC_API_BASE_URL`. Example model configuration:

```yaml
provider: openai
model_name: YOUR_MODEL
```

```bash
uv run --project EulerFlow python researchrubrics_harness/run_tasks.py --all --all-records \
  --task-root /absolute/path/to/TASKS --config /absolute/path/to/model.yaml \
  --traces-dir /absolute/path/to/runs --summary-file /absolute/path/to/summary.json
```

Search uses `SERPER_API_KEY`; web page reading can use `JINA_API_KEY`. Each run produces `final_rubrics.json`, `eval_report.json`, and event records.

Run tests and view command options:

```bash
uv run --project EulerFlow python -m unittest discover -s researchrubrics_harness/tests -v
uv run --project EulerFlow python researchrubrics_harness/run_tasks.py --help
```
