# ResearchFish 自动化科研分析全流程概览

ResearchFish 是一个基于大语言模型（LLM）的科研自动化流水线。它将长篇论文的理解分为了“图谱构建”、“知识初筛”、“AI交叉审查”、“知识修正定稿”、“跨节点语义对齐”以及“下游应用生成”数个解耦的连续步骤。

为方便运行，现已将原目录下的拆分脚本统一按 `step01` 到 `step10` 的逻辑串联顺序重命名，你可以直接将上一步处理后的文件夹传递给下一步来执行。

## 流水线核心脚本作用一览

### 阶段一：文献收集与基础引用图谱构建 (Data Gathering)
* **`step01_citation_graph_builder.py` / `step01_citation_graph_builder_v2.py`**
  * **作用**：负责解析目标论文（Anchor Paper），通过 API（Semantic Scholar/Crossref 等）或者内置 Web Search 工具爬取该论文的所有引用文献数据和摘要。
* **`step01_batch_process_papers.py`**
  * **作用**：上述获取脚本的“批量执行外壳”。全自动化读取整个文件夹，利用多线程为多篇论文并发构建引用图谱（即生成 `v1_graph.json` 和 `v2_graph.json`）。

### 阶段二：原文结构化还原 (Text Restoring)
* **`step02_restore_ocr_sections.py`**
  * **作用**：负责核心排版清洗。当拿到原始 PDF 处理出的一堆无格式或者排版错乱的 OCR 文本时，脚本调用 AI 自动将它还原成标准的这篇论文原本的树状学术段落结构（如：Intro, Methods, Results），为提取扫清障碍。生成文件：`_restored_sections.json`。

### 阶段三：认识论逻辑节点初提取 (Initial Knowledge Extraction)
* **`step03_extract_epistemic_units_gemini.py`**
  * **作用**：作为“知识初级挖掘员”（主要由 Gemini 驱动）。读取清洗好的正文，基于大模型从中提取出结构化的“认识论逻辑单元（Epistemic Units）”。将长文本转化为论文的“核心主张（Claim）”、“机制原理（Mechanism）”、“证据（Evidence）”、“边界限制（Boundary）”等一个个积木块。生成文件：`_epistemic_units.json`。

### 阶段四：跨模型同行评审查错 (AI Peer Review)
* **`step04_validate_epistemic_units_claude.py`**
  * **作用**：极其严苛的审稿专家（Claude 驱动）。带着查询工具（Tool calling）返回原文里反查证据。找出“阶段三”中由于 AI 幻觉导致的伪造节点、过度推断、或常识遗漏，给出“挑错报告”和“具体修改指令”。
* **`step04_batch_review_claude.py`**
  * **作用**：上述审查专家的批量并发外壳脚本。生成文件：`_review_claude.json`。

### 阶段五：根据审查意见修正定稿 (Correction & Finalization)
* **`step05_decoupled_epistemic_review.py`**
  * **作用**：底层修复执行引擎（由 GPT 驱动）。读取“阶段三的粗糙初稿”和“阶段四的挑错报告”，化身编辑直接改代码，剔除错误，补全需要的内容。
* **`step05_batch_correction_gpt.py`**
  * **作用**：修复引擎的批量并发外壳。它的产出代表了系统最高水准的一篇论文逻辑剖析。生成文件：`_epistemic_units_corrected.json`。

### 阶段六：语义引用对齐连线 (Semantic Alignment)
* **`step06_align_cognitive_nodes.py`**
  * **作用**：将外圈引用图谱拉通。把第一阶段获取的几百篇“相关引文”，与第五阶段获得的论文“核心逻辑点”进行点准连线。AI 负责判断这篇被引用文献到底是“支撑（Supportive）”还是“反驳（Contrastive）”了其中的哪一个机制/主张。

---

## 下游终端应用组件 (Downstream Applications)
拿到阶段六那份完美对齐的复杂立体知识库后，你就可以随意启动以下几个脚本产生实际终端科研效益了：

* **`step10_generation.py`**
  * **作用**：全自动研究报告撰写 Agent。根据用户的科研追溯问题，基于现成的结构化知识库自主规划大纲，结合外部搜查能力写出带真实引用的科研综述长报告。
* **`citation_relation/mindmap_builder.py` 及 `step10_xmind_builder.py`**
  * **作用**：将死板的 JSON 引文对齐拓扑图生成精美的、可互动的“网页版文献树思维导图（HTML）”或原生 XMind 文档，在浏览器中直观追踪论文的分支网络。
* **`step10_graphrag.py`**
  * **作用**：图数据库大本营。通过转化 Cypher 语句将海量关系节点存入 Neo4j 图数据库平台，赋能你的复杂 GraphRAG 全局查询系统。
* **`step10_graph_sampler.py`**
  * **作用**：大模型训练燃料厂。基于算法策略在整张图谱上进行随机游走的高价值采样，专门产出用于训练大模型在科研专业领域能力的数据集（SFT 结构微调数据）。

## 其他外围支持组件
* **`analyze_output_stats.py`**：全管线质量抽检统计器。扫描你的输出目录集，提供解析成功率、覆盖率、文献年份等分布报表和异常项警告。
* **`backup_output_files.py`**：各个环节产生的 JSON 临时文件的热备份工具。
