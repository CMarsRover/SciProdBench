# Paper → Graph → Scientific Questions

[English](README.md) | [简体中文](README.zh-CN.md)

Input can be an existing paper PDF or a MinerU `content_list.json`. The pipeline restores sections → extracts epistemic units (EUs) → reviews and revises them → builds a hierarchy → aligns citations → produces a complete `paper_graph.json`. QaAgent then samples subgraphs, generates questions, applies rule-based filters and anti-retrieval checks, and selects questions across six quality dimensions.

`examples/paper/` contains one paper and its parsing inputs. Generated outputs are saved to a separate run directory. See the [main README](../README.md#installation) for dependency installation. MinerU provides remote PDF parsing.

## Graph Construction

Run from the repository root. Set `RUN` to a path outside the repository that does not yet exist. Set `GRAPH_API_KEY` and specify the model name in the command. Set `GRAPH_API_BASE_URL` for a custom endpoint.

```bash
export RUN=/absolute/path/to/new-run
uv run --project EulerFlow python ResearchFish/prepare_run.py --run-dir "$RUN" --model YOUR_MODEL
VLM="$RUN/inputs/paper/vlm"
CFG="$RUN/config/model.yaml"
uv run --project EulerFlow python ResearchFish/src/restore_ocr_sections.py \
  --input "$VLM/paper_content_list.json" --output "$VLM/paper_restored_sections.json"
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --dry-run
```

Citation parsing uses the Anthropic Messages protocol. Set `CITATION_API_KEY` and `CITATION_MODEL`. For a custom service, set `CITATION_MESSAGES_URL` to the full endpoint URL, including `/v1/messages`. `S2_API_KEY` is optional.

```bash
uv run --project EulerFlow python ResearchFish/src/citation_graph_builder_v2.py "$VLM/paper_content_list.json" \
  --out "$VLM/paper_citation_graph.json" --workers 1 --max-refs 100 --skip-search
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --workers 1 \
  --config-gemini "$CFG" --config-claude "$CFG" --config-gpt "$CFG" \
  --config-hierarchy "$CFG" --config-graph "$CFG"
```

Outputs are saved to `$VLM`, with the final graph in `paper_paper_graph.json`. The pipeline discovers inputs matching `<paper_id>/vlm/<paper_id>_restored_sections.json` and skips existing nonempty outputs. `--force` overwrites existing stage outputs; `--dry-run` previews pending tasks.

To parse the PDF again, set `MINERU_API_TOKEN`:

```bash
uv run --project EulerFlow python paper_parsing/parsing.py --input-dir "$VLM" --output-dir "$RUN/mineru"
```

Copy the generated `*_content_list.json` to the input path for the corresponding paper. Use `ResearchFish/src/build_pipeline_inputs.py` to convert structured subject-specific text; see `--help` for arguments.

## Question Generation from a Paper Graph

Use `QaAgent.cli` with a `paper_graph.json`, `hierarchy.json`, or EU file. Set `QA_API_KEY` and, for a custom endpoint, `QA_API_BASE_URL`. Save the following configuration to `$RUN/config/qa.yaml`:

```yaml
model_name: YOUR_MODEL
temperature: 0.15
max_tokens: 16384
```

```bash
uv run --project EulerFlow python -m ResearchFish.QaAgent.cli --input "$VLM/paper_paper_graph.json" \
  --file-type paper_graph --config "$RUN/config/qa.yaml" \
  --target 8 --output "$RUN/questions.json"
```

`--generator-config` and `--rewriter-config` specify the generation and rewriting models, respectively. Outputs include questions, quality scores, and source subgraphs. Run memory and failure details are saved alongside the output file by default; use `--memory-dir` and `--error-log-dir` to specify other directories. `--no-llm` enables template-based and heuristic generation.
