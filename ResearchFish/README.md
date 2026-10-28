# Paper → 图谱 → 科学问题

输入为已有论文 PDF 或 MinerU `content_list.json`。流程为章节恢复 → 认知单元（EU）抽取 → 审校与修正 → 层级构建 → 引用对齐 → 完整 `paper_graph.json`。随后，QaAgent 从图谱采样子图、生成问题、进行规则过滤和 anti-retrieval 检查，并按六个质量维度筛选问题。

`examples/paper/` 只提供一篇论文及其解析输入。模型生成结果写入独立运行目录。Python 依赖见仓库根目录；MinerU 是可选的远程解析服务。

## 构图

从仓库根目录执行，`RUN` 必须为仓库外尚不存在的目录。先通过环境变量设置 `GRAPH_API_KEY` 和实际可用的模型标识；自定义接口可设置 `GRAPH_API_BASE_URL`。

```bash
export RUN=/absolute/path/to/new-run
python ResearchFish/prepare_run.py --run-dir "$RUN" --model YOUR_MODEL
VLM="$RUN/inputs/paper/vlm"
CFG="$RUN/config/model.yaml"
python ResearchFish/src/restore_ocr_sections.py \
  --input "$VLM/paper_content_list.json" --output "$VLM/paper_restored_sections.json"
python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --dry-run
```

引用解析使用 Anthropic Messages 协议。设置 `CITATION_API_KEY`、`CITATION_MODEL`；自定义服务设置包含 `/v1/messages` 的完整 `CITATION_MESSAGES_URL`。`S2_API_KEY` 可选。

```bash
python ResearchFish/src/citation_graph_builder_v2.py "$VLM/paper_content_list.json" \
  --out "$VLM/paper_citation_graph.json" --workers 1 --max-refs 100 --skip-search
python ResearchFish/src/run_pipeline.py --output-root "$RUN/inputs" --workers 1 \
  --config-gemini "$CFG" --config-claude "$CFG" --config-gpt "$CFG" \
  --config-hierarchy "$CFG" --config-graph "$CFG"
```

结果位于 `$VLM`，最终图谱为 `paper_paper_graph.json`。流水线按 `<paper_id>/vlm/<paper_id>_restored_sections.json` 发现输入，已有非空输出会跳过。`--force` 会覆盖已有阶段结果。模型和引用服务会产生网络请求与费用；`--dry-run` 仅展示待运行任务。

重新解析 PDF 时设置 `MINERU_API_TOKEN`：

```bash
python paper_parsing/parsing.py --input-dir "$VLM" --output-dir "$RUN/mineru"
```

检查生成的 `*_content_list.json`，再明确复制到对应论文的输入路径。学科结构化正文可使用 `src/build_pipeline_inputs.py` 转换；参数见 `--help`。

## 单篇图谱出题

唯一入口为 `QaAgent.cli`，输入可为 `paper_graph.json`、`hierarchy.json` 或 EU 文件。设置 `QA_API_KEY`；自定义接口设置 `QA_API_BASE_URL`。将以下无凭证配置保存到运行目录的 `qa.yaml`：

```yaml
model_name: YOUR_MODEL
temperature: 0.15
max_tokens: 16384
```

```bash
python -m ResearchFish.QaAgent.cli --input "$VLM/paper_paper_graph.json" \
  --file-type paper_graph --config "$RUN/config/qa.yaml" \
  --target 8 --output "$RUN/questions.json"
```

`--generator-config`、`--rewriter-config` 可分别指定模型。输出包含问题、质量评分及来源子图。运行记忆与失败详情默认写在输出文件旁，可用 `--memory-dir`、`--error-log-dir` 指定目录。`--no-llm` 使用模板和启发式路径，可离线检查数据格式，但不代表模型生成质量。问题质量评分与最终 benchmark 五维评分是不同环节。
