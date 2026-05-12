# QaAgent — 当前逻辑总结

> 基于现有代码整理（旧文档 `qa_agent.md` 为设计原稿，部分已过时）
> 最后更新：2026-05-12，新增 Anti-Retrieval Judge 门控 + Rewriter 大幅强化

---

## 1. 整体架构

QaAgent 现有两条并行管线：

```
┌────────────────────────────────────────────────────────────────┐
│           管线 A：认知图谱 → 问题生成（主管线）                  │
│                                                                │
│   KnowledgeGraph                                               │
│        │                                                       │
│   PhaseDistributionPlanner  ← 科研阶段权重                      │
│        │                                                       │
│   DimensionProfiler  ← 客观维度分布（注入 LLM prompt）           │
│        │                                                       │
│   PaperProfiler  ← 论文 archetype 分类（8种）                   │
│        │                                                       │
│   Planner → Plan（策略 + 配额 + 阶段分布）                       │
│        │                                                       │
│   SkillRegistry → 领域 Skill 激活（4级披露）                     │
│        │                                                       │
│   [子图采样] → [问题生成] → [规则过滤] → [Anti-Retrieval门控] → [Rubric评估] → [改写]   │
│                                                                │
└────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────┐
│           管线 B：问题 → 深度研究轨迹（deepresearch 子模块）      │
│                                                                │
│   passed_questions.json（管线A输出）                            │
│        │                                                       │
│   ScienceRetriever（SerpAPI / Semantic Scholar）               │
│        │                                                       │
│   DeepResearcher（多轮搜索-综合内循环）                          │
│        │                                                       │
│   EUExtractor → EU-DAG                                         │
│        │                                                       │
│   RubricScorer（deepresearch版）→ EvolutionEngine 决策          │
│        │                                                       │
│   TrajectoryStore → .final.json → ReportGenerator             │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

---

## 2. 管线 A：问题生成主管线

### 2.1 文件清单（实际存在）

```
QaAgent/
├── agent.py               # 核心 Agent 循环
├── schemas.py             # 数据模型（含 DatasetRef、QuestionSpecificRubricResult 新增）
├── config.py              # LLM / Rubric / Agent 配置
├── cli.py                 # 命令行接口
├── planner.py             # 执行规划器（含 phase_planner 注入）
├── phase_distribution.py  # 科研阶段分布规划器（新）
├── paper_profiler.py      # 论文 archetype 分类器（新）
├── skill_loader.py        # 技能加载与注册（新）
├── memory.py              # 跨会话记忆
├── context.py             # 上下文窗口管理
├── hooks.py               # 事件钩子系统
├── prompt.py              # LLM 提示组装
├── error_logger.py        # 错误日志管理（新）
├── generation_report.py   # 管线B入口脚本（新）
├── e2e_test.py            # 端到端测试
├── tools/
│   ├── graph_reader.py
│   ├── subgraph_sampler.py
│   ├── question_generator.py
│   ├── rule_filter.py
│   ├── rewriter.py
│   ├── dimension_profiler.py    # 维度分布感知（新）
│   ├── quantitative_data_tools.py  # 定量数据工具（新）
│   └── fs_tools.py              # 文件系统工具（新）
├── rubrics/
│   ├── base.py / scorer.py / structure.py / evidence.py
│   ├── mechanism.py / boundary.py / counterfactual.py / citation.py
│   └── specific.py              # 问题专属 Rubric 生成（新）
└── deepresearch/                # 管线B子模块（全新）
    ├── main.py
    ├── deep_researcher.py
    ├── retriever.py
    ├── synthesizer.py
    ├── eu_extractor.py
    ├── rubric_scorer.py
    ├── question_rewriter.py
    ├── trajectory_store.py
    ├── resume_checkpoint.py
    └── models.py
```

### 2.2 Agent 初始化顺序

```python
QaAgent.__init__:
  HookManager
  Memory(memory_dir)
  ErrorLogManager(error_log_dir)
  ContextManager
  PromptBuilder
  PhaseDistributionPlanner
  Planner(memory, phase_planner=...)
  DimensionProfiler
  SkillRegistry → _load_skills()
  RubricRegistry → MultiDimensionScorer
  AntiRetrievalJudge(llm_config)           # 新增
  QuestionGenerator / RuleFilter / Rewriter
```

### 2.3 run() 完整循环流程

```
1. planner.create_plan(graph, ...)
        ↓
2. _detect_skills(graph) → SkillRegistry 匹配
        ↓
3. dim_profiler.profile(graph) → DimensionProfile → 注入 context
        ↓
4. plan.phase_distribution → 注入 context（阶段配额分布）
        ↓
5. memory.save_paper_profile(...)
        ↓
6. [主迭代循环] 每次迭代:
     a. 子图采样（按 plan 策略）
     b. 问题生成（LLM / 模板），元数据补充 dim_profile + phase_hints
     c. 规则过滤（RuleFilter）
     d. ★ Anti-Retrieval Gate（步骤3.5，新增）
          ├── 判定 retrieval_exploitable
          ├── 可利用 + 有LLM → rewrite_for_anti_retrieval → 再判定
          ├── 仍可利用 / 无LLM → 丢弃并重新生成
          └── 不可利用 → 保留继续
     e. Rubric 六维评估（LLM+规则混合）+ SubgraphDynamicRubric
     f. 问题专属 Rubric 评估（specific.py）
     g. anti_retrieval 结果写入 RubricResult，score × multiplier
     h. passed 判定：overall_score ≥ threshold
                    AND 所有 hard 维度通过
                    AND question_specific 通过
                    AND NOT retrieval_exploitable
     i. Rubric 失败 → error_logger.write_failure()，不再触发 rubric 改写循环
     j. Memory 写入（策略分数、失败模式）
```

> **注意**：旧版 rubric 失败会触发持续改写循环；当前版本已移除该逻辑，失败只写日志，不再迭代改写。Anti-retrieval 失败才触发一次定向改写。

---

## 3. 新增核心模块

### 3.1 PhaseDistributionPlanner（`phase_distribution.py`）

将知识图谱的节点分布映射到五个科研阶段的问题配额。

**五个科研阶段：**

| 阶段 | 主导维度 | 典型问题类型 |
|------|---------|------------|
| 文献调研期 | claim, formulation | 研究对比、前沿综述 |
| 课题设计期 | assumption, boundary | 假设检验、限制评估 |
| 实验设计期 | experiment | 方法论、可重复性 |
| 实验分析期 | evidence, mechanism | 数据解读、因果推断 |
| 论文写作期 | claim, contrast | 结论陈述、对比讨论 |

**算法：**
1. 统计图中维度/边分布
2. 按「阶段 ↔ 节点类型偏好」矩阵计算节点密度
3. `阶段权重 = 节点密度 × 先验频率`，归一化
4. 按权重分配问题配额和采样偏好
5. 输出 `to_prompt_context()` 注入 LLM

### 3.2 DimensionProfiler（`tools/dimension_profiler.py`）

**设计原则**：只输出客观事实，不做主观判断。

输出 `DimensionProfile`，包含：
- 各维度节点数量 + 占比
- 边类型分布（counts + ratios）
- 维度端点对统计 `(src_dim, tgt_dim) → count`
- 连通性（edges/nodes）、平均置信度、缺失维度

生成 Markdown 表格直接注入 LLM prompt，由模型自行推理采样策略。

### 3.3 PaperProfiler（`paper_profiler.py`）

识别论文的认知类型（Archetype），为采样提供先验偏好。

**8种 Archetype：**

| Archetype | 主导维度 | 典型问题风格 |
|-----------|---------|------------|
| experimental | Experiment + Evidence ≥ 50% | 方法论/可重复性 |
| theoretical | Formulation + Mechanism + Claim | 推导/假设检验 |
| exploratory | Contrast + Boundary + Open | 开放问题/限制条件 |
| mechanism_driven | Mechanism + Evidence | 因果推理/反事实 |
| review_comparative | Contrast + Claim | 方法对比/争议 |
| assumption_heavy | Assumption + Boundary | 前提质疑/鲁棒性 |
| data_driven | Evidence + Experiment（无 Mech） | 统计/定量 |
| balanced | 无明显主导 | 均匀采样 |

每种 Archetype 携带 `sampling_bias`（维度权重偏好）和 `phase_affinity`（关联科研阶段）。

### 3.4 SkillRegistry（`skill_loader.py`）

从 `skills/` 目录加载 Markdown 格式的领域技能（YAML frontmatter + 正文）。

**技能匹配流程：**
1. 解析 `domain_keywords` 和 `trigger_dimensions`
2. 对照图谱内容做模糊匹配
3. 返回匹配的 `(Skill, DisclosureLevel)` 列表

**4级披露层级：**

| 级别 | 名称 | 行为 |
|------|------|------|
| 0 | DORMANT | Skill 存在但不暴露给 LLM |
| 1 | AWARENESS | system prompt 中简短提及 |
| 2 | ACTIVATION | 注入 skill 核心协议 |
| 3 | DEEP_GUIDE | 详细步骤融入生成/改写 prompt |

### 3.5 QuestionSpecificRubric（`rubrics/specific.py`）

从「当前问题 + 来源子图」中派生**问题专属 Rubric**（而非通用六维）。

**设计约束：**
- 只使用问题文本和子图中已出现的术语，不生成新科学事实
- 若上下文不足，返回 `insufficient_context`，避免改写幻觉

**检测项：**
- 领域专有术语识别（pKa、kcat、RMSD、NMR 等）
- 机制对比词对检测（静态互补 vs 动力学耦合、焓垒 vs 振动等）
- 混淆变量信号（confound、对照实验、质子化状态等）
- 模糊占位词检测（"本研究"、"该机制"、"this work"）

### 3.6 ErrorLogManager（`error_logger.py`）

结构化错误日志，区分错误来源（LLM 调用、Rubric 评估、采样等），支持按 paper_id 和错误类型查询。

`find_similar_logs()` 供 `Rewriter.rewrite_with_feedback()` 调用，注入历史相似失败案例作为 few-shot 参考。

### 3.7 AntiRetrievalJudge（`rubrics/base.py`）★ 新增

**核心问题**：LLM 在生成/评估问题时，容易奖励表面看起来"专业"（术语密度高、因果链长）的问题——但这些问题实际上可以通过堆砌检索结果得高分，不需要真正推断。

**Anti-Retrieval Judge** 是一个独立的 LLM 轻量判定器，用于检测这类问题并强制改写或丢弃。

**判定 Prompt 核心逻辑：**
```
如果一个只执行文献检索、不做任何推断的 agent 能通过堆砌结果得高分
  → retrieval_exploitable = true（质量低，需改写）

重点看问题是否迫使回答者进行：
  - 因果识别
  - 对照设计
  - 反事实比较
  - 证据充分性判断
  - 替代解释排除
```

**返回结构：**
```python
{
    "retrieval_exploitable": bool,
    "reason": str,           # 一句话理由
    "score_multiplier": float,  # 0.5（可利用）或 1.0（不可利用）
    "applicable": bool,      # 是否成功调用 LLM
}
```

**在评分中的效果：**
- `retrieval_exploitable=True` → `overall_score × 0.5`（自动降分）
- `retrieval_exploitable=True` → `passed=False`（强制不通过）

**Gate 完整流程（`_apply_anti_retrieval_gate`）：**

```
对每条规则过滤后的问题：
  ├── 调用 anti_retrieval_judge.evaluate(q)
  ├── retrieval_exploitable = False → 保留
  ├── retrieval_exploitable = True + 有 LLM rewrite：
  │     → rewrite_for_anti_retrieval()
  │     → 再次 evaluate()
  │     ├── 仍 exploitable → 丢弃（discard_after_rewrite）
  │     └── 不再 exploitable → 保留（rewritten_keep）
  └── retrieval_exploitable = True + 无 LLM → 丢弃（discard_no_rewrite_available）

如有丢弃 → 用带 anti-retrieval constraint 的 prompt 重新生成补充问题
```

### 3.8 Rewriter 大幅强化（`tools/rewriter.py`）★ 新增

**新增三类 Prompt：**

| Prompt | 触发条件 | 核心约束 |
|--------|---------|---------|
| `REWRITE_SYSTEM_PROMPT` | 所有改写共用 | 研究生语气、自洽性、论证可拆解性 |
| `REWRITE_WITH_FEEDBACK_PROMPT` | rubric 失败维度定向修复 | 最小化修复，只改 feedback 指出的部分 |
| `REWRITE_RESCUE_PROMPT` | 改写质量检查失败后 | 结构化重新生成，不在失败版本上修补 |
| `ANTI_RETRIEVAL_REWRITE_PROMPT` | anti-retrieval 判定失败 | 加入判别任务（对照、反事实、排除替代解释） |

**新增 Rescue 机制（`_rescue_if_needed`）：**

改写完成后会经过 `_check_rewrite_quality()` 质量检查（纯规则，不调用 LLM）：

| 检查项 | Regex | 失败动作 |
|--------|-------|---------|
| 引导性命题作文措辞 | `direct evidence / the cited study / supports the claim that` | Rescue 重生成 |
| 空泛元话语 | `"如何评估该证据链的严密性"` | Rescue 重生成 |
| 强断言 + 缺乏可检验表达 | `prove / 已证明` 且无 `whether / 是否` | Rescue 重生成 |
| 分析性解构不足 | 前提/证据/跳步风险/替代机制 命中 < 1 项 | Rescue 重生成 |
| 缺少批判性检查点 | 无因果链/机制误读标记 | Rescue 重生成 |
| Rubric 标签串联 | `assumption...evidence...mechanism...claim` | Rescue 重生成 |
| 分号 > 1 或问号 > 2 | — | Rescue 重生成 |
| 过度文献具体化（非 contrast/citation 场景） | 出现 `Author et al. (2020)` | Rescue 重生成 |

Rescue 最多 2 轮，仍失败则返回最后一版（不回退到更差的原版）。

**新增 `rewrite_with_feedback` 历史失败注入：**

```python
def rewrite_with_feedback(question, rubric_result, similar_logs=None):
    # similar_logs 由 ErrorLogManager.find_similar_logs() 获取
    # 将历史相似失败案例注入 prompt 作为 few-shot 参考
```

**新增论文具体性归一化（`_normalize_paper_specificity`）：**

- 非 `contrast/citation` 场景：将 `Author et al. (2020)`、论文标题短语替换为"既有研究/在相关研究中"
- `contrast/citation` 场景：保留论文锚点（需要明确文献对比）

### 3.9 Rubric 六维评估变化

**混合 LLM + 规则评估：**

`RubricRegistry.build_default()` 现在区分两类维度：

| 类型 | 维度 | 评估方式 |
|------|------|---------|
| 纯规则 | `StructureAlignment`、`CitationAlignment` | 确定性规则，不调 LLM |
| LLM+规则混合 | `EvidenceAlignment`、`MechanismAlignment`、`BoundaryAlignment`、`CounterfactualRubric` | 接受 `llm_config`，有 key 则启用语义判断层 |

**Citation 维度变为条件性 Hard Constraint：**

旧版：Citation 始终参与通过/不通过判断。

当前版：`_citation_is_hard_constraint()` 判断：
- 题目的 `target_dimensions` 包含 `citation/citation_alignment` → hard
- 采样策略为 `citation_anchored` 且题目文本讨论了引用关系 → hard
- 其他情况 → 仅作 warning（影响报告但不影响 `passed`）

**`RubricResult.passed` 最终判定（4个条件全部成立）：**

```python
passed = (
    overall_score >= pass_threshold       # 综合分达标
    and hard_dims 全部通过               # 所有 hard 维度通过
    and question_specific 通过           # 问题专属 rubric 通过
    and not retrieval_exploitable        # 不可被纯检索利用
)
```

---

## 4. 管线 B：Deep Research 轨迹生成（`deepresearch/`）

### 4.1 定位

管线 A 输出高质量问题（`e2e_passed_questions_*.json`）。

管线 B 以这些问题为输入，生成**带引用的长文回答轨迹**，并迭代评估直到质量收敛。

### 4.2 流程

```
passed_questions.json
      │
      ▼
ScienceRetriever            → 搜索（SerpAPI / Semantic Scholar 降级）
      │
      ▼
DeepResearcher（内循环）
  1. 问题分解 → SubQuestion 列表
  2. 并行搜索各子问题
  3. 综合子结果（ResearchSynthesizer）
  4. 识别知识缺口（KnowledgeGap）
  5. 补充搜索填补缺口
  6. 重复 4-5（max_iterations=5）
  7. 最终综合 → 长文答案 A₀
      │
      ▼
EUExtractor                 → 从 A₀ 提取 EU-DAG（节点 + 边 + 引用）
      │
      ▼
RubricScorer（deepresearch 版）→ Score₀ + 失败标志
      │
      ▼
EvolutionEngine             → 决策（EMIT / REVISE_A / REFINE_Q / RESCUE）
      │
      ▼
... 外循环迭代，直到 score 收敛或达到 max_iters ...
      │
      ▼
TrajectoryStore             → 保存 .final.json
      │
      ▼
ReportGenerator             → 生成 Markdown 报告
```

### 4.3 关键数据模型（`models.py`）

| 模型 | 描述 |
|------|------|
| `Trajectory` | 完整研究轨迹（问题 + 所有迭代 + 最终答案） |
| `EvolutionAction` | 迭代决策（EMIT/REVISE_A/REFINE_Q/RESCUE） |
| `Decision` | EvolutionEngine 输出 |
| `EpistemicGraph` | deepresearch 版 EU-DAG |
| `QualityTier` | 答案质量分级 |
| `RubricScores` | deepresearch 版评分 |

### 4.4 检查点恢复（`resume_checkpoint.py`）

支持从中断点恢复，避免长时间深度研究任务因网络或API错误完全重跑。

### 4.5 入口命令

```bash
cd ResearchFish
export OPENAI_API_KEY=sk-...
export SERPAPI_KEY=...  # 可选，无则降级到 Semantic Scholar
python QaAgent/generation_report.py
```

---

## 5. 数据模型变化（`schemas.py`）

相比旧文档，`EpistemicNode` 新增字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `search_queries` | `dict[str, str \| None]` | 节点关联的搜索查询 |
| `source_sent_ids` | `list[str]` | 来源句子 ID |
| `dataset_ref` | `DatasetRef` | 公共数据集引用信息 |

新增 `DatasetRef` 数据类：

```python
DatasetRef:
  has_public_data: bool
  repository: str        # e.g., "PDB", "GEO", "UniProt"
  accession_id: str      # e.g., "6C7H, 4Z08"
  url_hint: str
  computable_type: str   # "structural", "sequence", "expression", "genomic"
```

新增 `QuestionSpecificRubricResult`（来自 `rubrics/specific.py`）。

---

## 6. 旧文档中仍然有效的内容

以下旧文档内容与当前代码一致，直接参考 `qa_agent.md` 对应章节：

- 六策略子图采样详解（§4.3）
- Rubric 六维评分体系详解（§4.4）
- Memory 机制（`paper_profile / strategy / question / rewrite_pattern / rubric_failure`）（§5）
- 引用对齐边完整链路（§6）
- 输入/输出格式（§7）
- 扩展指南（§9）

---

## 7. 运行入口汇总

| 目标 | 命令 |
|------|------|
| 管线A：问题生成（主管线） | `python -m QaAgent --input output/.../hierarchy.json --target 10` |
| 管线A：端到端测试 | `python QaAgent/e2e_test.py` |
| 管线B：深度研究轨迹生成 | `python QaAgent/generation_report.py` |
| 管线B：深度研究（直接） | `python QaAgent/deepresearch/main.py` |
