# ResearchFish · Paper graphs and question generation / 论文构图与出题

[English](#english) · [中文](#中文)

## English

ResearchFish builds a graph from a paper’s sections, claims and citations. QaAgent samples parts of that graph to generate questions. It filters out questions that can be answered by a simple lookup and scores the rest across six dimensions.

[Install the dependencies](../README.md#installation), then run the [example](#1-prepare) from the repository root. It uses the [included paper](../NOTICE) and its MinerU parsing results. Replace `YOUR_MODEL` and the example path. Choose a new directory outside the repository for `RUN`. The generated `$RUN/config/model.yaml` contains your graph API key.

1. **Prepare the paper.** Set `GRAPH_API_KEY` and optionally `GRAPH_API_BASE_URL` for an OpenAI-compatible model. To parse the PDF again, set `MINERU_API_TOKEN` and follow the optional step below.
2. **Build the graph.** Set `CITATION_API_KEY` and `CITATION_MODEL`. Citation parsing uses Anthropic Messages. For a custom service, set `CITATION_MESSAGES_URL` to the full URL ending in `/v1/messages`. `S2_API_KEY` is optional. The pipeline skips nonempty outputs. Use `--dry-run` to preview pending work or `--force` to overwrite stage outputs.
3. **Generate questions.** Set `QA_API_KEY` and optionally `QA_API_BASE_URL`. QaAgent accepts a paper graph, a hierarchy or a file of epistemic units. The example requests eight questions. Use `--generator-config` and `--rewriter-config` to select separate models, or `--no-llm` to generate questions from templates without rewriting them.

`$RUN/questions.json` contains questions, quality scores and source subgraphs. Pass it to the [rubric generator](../researchrubrics/README.md#english). By default, QaAgent saves run memory and error logs beside the output. Override these locations with `--memory-dir` and `--error-log-dir`.

## 中文

ResearchFish 根据论文的章节、论点和引用构建图谱。QaAgent 从中采样子图生成科学问题，过滤可直接检索到答案的问题，再从六个维度评估问题质量。

按[安装说明](../README.zh-CN.md#安装)配置依赖后，从仓库根目录运行[下方示例](#1-prepare)。示例使用[随附论文](../NOTICE)及其 MinerU 解析结果。请替换 `YOUR_MODEL` 和示例路径。将 `RUN` 设为仓库外尚未创建的目录，生成的 `$RUN/config/model.yaml` 含有构图服务的密钥。

1. **准备论文。** 设置 `GRAPH_API_KEY`，使用兼容 OpenAI 接口的模型。自定义服务地址可用 `GRAPH_API_BASE_URL` 指定。如需重新解析 PDF，设置 `MINERU_API_TOKEN` 后执行下方可选步骤。
2. **构建图谱。** 设置 `CITATION_API_KEY` 和 `CITATION_MODEL`。引用解析使用 Anthropic Messages 协议。自定义服务需将 `CITATION_MESSAGES_URL` 设为以 `/v1/messages` 结尾的完整地址。`S2_API_KEY` 可选。程序跳过已有非空结果的阶段，`--dry-run` 预览待执行任务，`--force` 覆盖已有结果。
3. **生成问题。** 设置 `QA_API_KEY`，自定义服务地址可用 `QA_API_BASE_URL` 指定。QaAgent 可读取论文图谱、层级文件或认知单元文件。示例以生成 8 个问题为目标。`--generator-config` 和 `--rewriter-config` 分别指定生成与改写模型，使用 `--no-llm` 时只用模板生成问题，跳过改写。

`$RUN/questions.json` 包含问题、质量评分和来源子图，可直接交给[评分标准生成器](../researchrubrics/README.md#中文)。运行记忆和错误日志默认写在输出文件旁，可分别用 `--memory-dir` 和 `--error-log-dir` 指定目录。

## Commands / 命令

### 1. Prepare

```bash
export RUN=/absolute/path/to/new-run
uv run --project EulerFlow python ResearchFish/prepare_run.py --run-dir "$RUN" --model YOUR_MODEL
VLM="$RUN/inputs/paper/vlm"
CFG="$RUN/config/model.yaml"
```

**Optional / 可选** · To reparse the PDF, run the following command and copy the resulting `*_content_list.json` to `$VLM/paper_content_list.json`. 如需重新解析 PDF，请执行下方命令，并将生成的 `*_content_list.json` 复制到 `$VLM/paper_content_list.json`。

```bash
uv run --project EulerFlow python paper_parsing/parsing.py --input-dir "$VLM" --output-dir "$RUN/mineru"
```

For structured subject-specific text, see `python ResearchFish/src/build_pipeline_inputs.py --help`. 学科结构化文本的转换参数见该脚本的帮助信息。

### 2. Build the graph / 构图

```bash
uv run --project EulerFlow python ResearchFish/src/restore_ocr_sections.py \
  --input "$VLM/paper_content_list.json" --output "$VLM/paper_restored_sections.json"
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --dry-run
```

```bash
uv run --project EulerFlow python ResearchFish/src/citation_graph_builder_v2.py "$VLM/paper_content_list.json" \
  --out "$VLM/paper_citation_graph.json" --workers 1 --max-refs 100 --skip-search
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --workers 1 \
  --config-gemini "$CFG" --config-claude "$CFG" --config-gpt "$CFG" \
  --config-hierarchy "$CFG" --config-graph "$CFG"
```

**Output / 输出** · `$VLM/paper_paper_graph.json`

### 3. Generate questions / 出题

Save this model configuration to `$RUN/config/qa.yaml`. 将以下配置保存为 `$RUN/config/qa.yaml`。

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
