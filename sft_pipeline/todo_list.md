# Deep Research SFT Pipeline — 任务清单

> 模块定义详见 [`project_background.md`](./project_background.md)

---

## Module 00 — 文件转换器 File Converter ✅ 已完成

- [x] 设计 AnchorBundle 数据结构
- [x] 实现文件发现、合并、校验逻辑
- [x] 实现 CLI 入口（单篇 / 批量转换）
- [x] 编写 README 文档

---

## Module 01 — 图谱分析与置信度引擎 Graph & Confidence Engine ✅ 已完成

- [x] 设计 Module 01 的详细方案（输入输出、算法、数据结构）→ `plans/module01_design.md`
- [x] 实现引用节点权重计算（入度、共现、类型加权、置信度继承）→ `scorers.py`
- [x] 实现标签策略（Core_Must_Find / Optional_Enhance 分类）→ `labeler.py`
- [x] 定义 `enriched_bundle.json` 输出格式 → `engine.py`
- [x] 编写单元测试（19 tests, all passed）→ `tests/test_engine.py`
- [x] 编写 README 文档 → `module01_confidence_engine/README.md`

---

## Module 02 — 动态采样引擎 Sampling Engine ✅ 已完成

- [x] 设计 Module 02 的详细方案（策略体系、输入输出、算法、数据结构）→ `plans/module02_design.md`
- [x] 实现 `SamplingConfig` 配置类 → `config.py`
- [x] 实现 `BaseSampler` 基类和 6 个采样器 → `samplers.py`
  - [x] FullCoverageSampler（全图覆盖）
  - [x] CoreNodeSampler（核心节点优先）
  - [x] ArgumentChainSampler（论证链采样）
  - [x] CrossDimensionSampler（跨维度组合）
  - [x] SingleDimensionSampler（单维度深入）
  - [x] KnowledgeBoundarySampler（知识边界探测）
- [x] 实现 `SeedDeduplicator` 去重合并逻辑 → `dedup.py`
- [x] 实现 `SamplingEngine` 主引擎（串联采样 → 去重 → 质量校验 → 输出）→ `engine.py`
- [x] 实现 CLI 入口（单篇 / 批量 / 策略选择）→ `cli.py` + `__main__.py`
- [x] 编写单元测试（30 tests, all passed）→ `tests/test_engine.py`
- [x] 编写 README 文档 → `module02_sampling_engine/README.md`

---

## Module 03 — 规划与查询生成智能体 Planner & Query Agent ✅ 已完成

- [x] 设计 Module 03 的详细方案（树状查询、分簇驱动层级、LLM 抽象层）→ `plans/module03_design.md`
- [x] 实现统一 LLM 抽象层（OpenAI 兼容 API + MockLLM）→ `llm_interface.py`
- [x] 实现引用分簇逻辑（TF-IDF + 层次聚类 + 确定性分数）→ `clustering.py`
- [x] 实现关键词查询构建器（TF-IDF top-k 提取）→ `query_builder.py`
- [x] 实现 LLM Prompt 模板（主查询 + 语义查询 + 反思查询）→ `prompts.py`
- [x] 实现 `PlannerEngine` 主引擎（串联分簇 → 查询生成 → 输出）→ `engine.py`
- [x] 定义 `query_tasks.json` 输出格式（树状查询结构）→ `engine.py`
- [x] 实现 CLI 入口（单篇 / 批量 / Mock 模式）→ `cli.py` + `__main__.py`
- [x] 编写单元测试（27 tests, all passed）→ `tests/test_engine.py`
- [x] 编写 README 文档 → `module03_planner_agent/README.md`

---

## Module 04 — 混合检索工具链 Hybrid Search Skills

- [x] 设计 Module 04 的详细方案（工具链架构、适配器接口、数据结构）→ `plans/module04_design.md` ✅
- [x] 实现 `SearchConfig` 配置类 → `config.py`
- [x] 实现 `BaseSearchAdapter` 基类和适配器 → `adapters.py`
  - [x] `SerperAdapter`（Google 搜索，默认）
  - [x] `TavilyAdapter`（Tavily AI 搜索）
  - [x] `MockAdapter`（测试用，确定性输出）
- [x] 实现 `SearchDispatcher`（路由查询到对应适配器）→ `dispatcher.py`
- [x] 实现 `SearchEngine` 主引擎（遍历 query_trees → 执行搜索 → 组装输出）→ `engine.py`
- [x] 定义 `search_results.json` 输出格式 → `engine.py`
- [x] 实现 CLI 入口（单篇 / 批量 / provider 选择）→ `cli.py` + `__main__.py`
- [x] 编写单元测试（≥ 20 tests，全部使用 Mock 模式）→ `tests/test_engine.py`
- [x] 编写 README 文档 → `module04_search_skills/README.md`

---

## Module 05 — 动态判定与守门智能体 The Judge Agent

- [ ] 设计数据质量评估逻辑
- [x] 实现"核心死磕，边缘平替"判定策略
- [x] 定义 `judged_results.json` 输出格式
- [x] 构建测试集，验证分类准确率
- [x] 编写 README 文档

---

## Module 06 — 严谨溯源合成智能体 Grounded Synthesizer Agent

- [x] 设计 Module 06 的详细方案（输入输出、CoT 范式、Prompt、数据结构）→ `plans/module06_design.md`
- [ ] 实现 `SynthesizerConfig` 配置类 → `config.py`
- [ ] 实现 `ContextBuilder`（按 subtask 构建搜索轮次，分配 cite_key）→ `builder.py`
- [ ] 实现英文 Prompt 模板（System Prompt + User Prompt 模板）→ `prompts.py`
- [ ] 实现 `CitationValidator`（验证 `[ref_XX]` / `[extra_N]` 引用有效性）→ `validator.py`
- [ ] 实现 `OutputFormatter`（格式化 JSONL 输出 + synthesis_report）→ `formatter.py`
- [ ] 实现 `SynthesizerEngine` 主引擎（串联 ContextBuilder → LLM → Validator → Formatter）→ `engine.py`
- [ ] 实现 CLI 入口（单篇 / 批量 / Mock 模式）→ `cli.py` + `__main__.py`
- [ ] 编写单元测试（≥ 20 tests，使用 MockLLM）→ `tests/test_engine.py`
- [ ] 编写 README 文档 → `module06_synthesizer_agent/README.md`

---

## 全局中枢 — 树状状态机 Tree Orchestrator

- [ ] 整合所有模块到全局中枢
- [ ] 实现模块间消息路由
- [ ] 系统级调试和集成测试
