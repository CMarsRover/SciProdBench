# Paper → 图谱 → 科学问题

[English](README.md) | [简体中文](README.zh-CN.md)

输入为已有论文 PDF 或 MinerU `content_list.json`。流程为章节恢复 → 认知单元（EU）抽取 → 审校与修正 → 层级构建 → 引用对齐 → 完整 `paper_graph.json`。随后，QaAgent 从图谱采样子图、生成问题、进行规则过滤和 anti-retrieval 检查，并按六个质量维度筛选问题。

`examples/paper/` 包含一篇论文及其解析输入，生成结果写入独立运行目录。依赖安装见[主 README](../README.zh-CN.md#安装)；MinerU 用于远程 PDF 解析。

## 构图

从仓库根目录执行，将 `RUN` 设置为仓库外尚未创建的目录。设置 `GRAPH_API_KEY`，并在命令中指定模型名称；自定义接口设置 `GRAPH_API_BASE_URL`。

```bash
export RUN=/absolute/path/to/new-run
uv run --project EulerFlow python ResearchFish/prepare_run.py --run-dir "$RUN" --model YOUR_MODEL
VLM="$RUN/inputs/paper/vlm"
CFG="$RUN/config/model.yaml"
uv run --project EulerFlow python ResearchFish/src/restore_ocr_sections.py \
  --input "$VLM/paper_content_list.json" --output "$VLM/paper_restored_sections.json"
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --dry-run
```

引用解析使用 Anthropic Messages 协议。设置 `CITATION_API_KEY`、`CITATION_MODEL`；自定义服务设置包含 `/v1/messages` 的完整 `CITATION_MESSAGES_URL`。`S2_API_KEY` 可选。

```bash
uv run --project EulerFlow python ResearchFish/src/citation_graph_builder_v2.py "$VLM/paper_content_list.json" \
  --out "$VLM/paper_citation_graph.json" --workers 1 --max-refs 100 --skip-search
uv run --project EulerFlow python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --workers 1 \
  --config-gemini "$CFG" --config-claude "$CFG" --config-gpt "$CFG" \
  --config-hierarchy "$CFG" --config-graph "$CFG"
```

结果位于 `$VLM`，最终图谱为 `paper_paper_graph.json`。流水线按 `<paper_id>/vlm/<paper_id>_restored_sections.json` 发现输入，已有非空输出会跳过。`--force` 覆盖已有阶段结果，`--dry-run` 预览待运行任务。

重新解析 PDF 时设置 `MINERU_API_TOKEN`：

```bash
uv run --project EulerFlow python paper_parsing/parsing.py --input-dir "$VLM" --output-dir "$RUN/mineru"
```

将生成的 `*_content_list.json` 复制到对应论文的输入路径。学科结构化正文可使用 `ResearchFish/src/build_pipeline_inputs.py` 转换；参数见 `--help`。

## 单篇图谱出题

使用 `QaAgent.cli`，输入可为 `paper_graph.json`、`hierarchy.json` 或 EU 文件。设置 `QA_API_KEY`；自定义接口设置 `QA_API_BASE_URL`。将以下配置保存为 `$RUN/config/qa.yaml`：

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

`--generator-config`、`--rewriter-config` 分别指定生成与改写模型。输出包含问题、质量评分及来源子图。运行记忆与失败详情默认写在输出文件旁，可用 `--memory-dir`、`--error-log-dir` 指定目录。`--no-llm` 启用模板与启发式生成。
