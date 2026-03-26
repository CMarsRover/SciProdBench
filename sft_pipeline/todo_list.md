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

- [ ] 设计检索工具链接口
- [ ] 实现精确匹配（DOI / 标题）
- [ ] 实现语义搜索
- [ ] 实现 Web 搜索 / API 调用
- [ ] 定义 `search_results.json` 输出格式
- [ ] 验证返回结果格式和召回率
- [ ] 编写 README 文档

---

## Module 05 — 动态判定与守门智能体 The Judge Agent

- [ ] 设计数据质量评估逻辑
- [ ] 实现"核心死磕，边缘平替"判定策略
- [ ] 定义 `judged_results.json` 输出格式
- [ ] 构建测试集，验证分类准确率
- [ ] 编写 README 文档

---

## Module 06 — 严谨溯源合成智能体 Grounded Synthesizer Agent

- [ ] 设计 SFT 数据生成逻辑（思考轨迹 + 回答 + 溯源）
- [ ] 实现溯源格式化和引用验证
- [ ] 编写正则检验脚本，验证输出格式
- [ ] 编写 README 文档

---

## 全局中枢 — 树状状态机 Tree Orchestrator

- [ ] 整合所有模块到全局中枢
- [ ] 实现模块间消息路由
- [ ] 系统级调试和集成测试
