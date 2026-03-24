# Citation Graph Builder - 使用指南

这里总结了你在使用 [citation_graph_builder.py](file:///d:/science/github/Deep-Research-Analysis-Agent/ResearchFish/citation_graph_builder.py) (V1) 和 [citation_graph_builder_v2.py](file:///d:/science/github/Deep-Research-Analysis-Agent/ResearchFish/citation_graph_builder_v2.py) (V2) 这两个构建引用图谱的核心脚本时的最佳实践和调用方法。

## 方案 1：独立运行 V1（基础元数据提取 + 匹配回填）

如果你只需要构建引用的基础框架（提取 DOI、标题），并且借助免费数据库（OpenAlex, CrossRef, PubMed）来获取大量摘要，推荐单独调用 V1。

### 核心参数：
* `[第一参数]`：MinerU 解析出的原始 PDF 结构化 JSON（必填）。
* `--skip-s2`：跳过速度慢/受限的 Semantic Scholar 的 API 查询。
* `--min-year 0`：禁止按参考文献年份过滤掉过早的文章（0 代表抓取所有年份，默认为 2017）。
* `--out`：指定输出路径。

### 命令示例：
```bash
python ResearchFish/citation_graph_builder.py \
  ResearchFish/parsed_paper_list/10.1101_2020.05.04.075119_content_list_v2.json \
  --skip-s2 \
  --min-year 0 \
  --out Output_v1_graph.json
```

---

## 方案 2：运行并行的 V2（深度 AI 阅读分析 + 引用意图判断）

V2 脚本的核心强项是**使用大语言模型（Claude）进行深度的上下文分析和文献之间的意图分类（引用是为了支持论点还是衍生扩展等）**。

虽然 V2 本身也自带了摘要回填网页搜素机制，但出于速度和防封（Rate Limit）的考虑，**最佳实践是“使用 V1 提前抓取的静态数据来喂给 V2”，也就是我们最后使用的双入参模式：**

### 核心参数：
* `[第一参数]`：**MinerU 提取出的原始 PDF 结构化文件（必填）**。V2 必须用它来在正文段落中搜集 `[1-3]` 这样引用出现的上下文环境，以供分类判断。
* `--ref-abstracts-json`：**V1 脚本提取并跑完的产物（必填缓存包）**。有了它，V2 就能直接免查网络，秒速读取里面几百篇文献的摘要和 DOI 。
* `--claude-key`：传入大模型 API 密钥，用来执行最重要的意向推理逻辑。
* `--skip-s2`：同上，跳过无用且易断的 S2 库。

### 命令示例：
```bash
python ResearchFish/citation_graph_builder_v2.py \
  ResearchFish/parsed_paper_list/10.1101_2020.05.04.075119_content_list_v2.json \
  --ref-abstracts-json Output_v1_graph.json \
  --claude-key sk-YourSuperSecretKeyGoesHere \
  --skip-s2 \
  --out Output_v2_graph_Final.json
```

> [!TIP]
> **串联工作流**
> 在全套自动化运行体系中，你通常应当先用 V1 无需付费 API 的形式低配清扫全网数据库提取基础 Meta 数据，然后把它的输出和原始 PDF JSON 一同传给 V2，让 V2 全力运转 AI 大模型去攻坚上下文和意图推理部分。
