# LLM Rubric Generator (`specific_llm.py`)

LLM 驱动的 question-specific rubric 生成器。给定「科学问题 + 来源子图（+ 论文原文）」，
生成 [researchrubrics](https://github.com/scaleapi/researchrubrics) 格式的答案评分点
`{criterion, weight, axis}`，用于下游对 deep-research 报告打分。

是 `specific.py`（正则模板引擎）的 LLM 替代版本，两者接口兼容、可切换。

---

## 1. 设计动机

原 `specific.py` 是正则模板引擎：匹配关键词命中固定模板。两个根本局限：

- **领域不适配**：词表是生物化学（pKa/kcat/盐桥…），物理论文几乎全部 miss → 返回
  `insufficient_context`（空 rubric）。
- **评错对象**：模板评判「问题质量」（问题是否点名实验量），而非「答案质量」
  （回答应到达哪些推理节点）。

本模块用 LLM 读题后**生成**答案 rubric，跨领域通用，产出可直接喂评测器。

---

## 2. 核心机制：CoT 信息对称解耦

**张力**：生成器需要读原文以保证 criterion 事实正确（如反直觉题的推理方向），
但产出的 criterion **不能泄露原文专属信息**——因为被测模型在评测时只有「问题文本 +
自主检索」，没有原文。

**解法**：强制 LLM 分两段输出（CoT 解耦翻译层）：

```
<reasoning>   ← 吸收原文事实、标记原文专属内容、规划抽象化（不进入最终 rubric）
  ...
</reasoning>
<rubric>      ← 去原文化的抽象 criterion（仅此段被解析）
  [{"criterion": ..., "weight": ..., "axis": ...}, ...]
</rubric>
```

解析时只取 `<rubric>` 段，`<reasoning>` 丢弃。原文事实影响 criterion 的**正确性判断**，
但不成为 criterion 的**内容**。

---

## 3. 接口

```python
from QaAgent.config import LLMConfig
from QaAgent.rubrics.specific_llm import LLMRubricGenerator

cfg = LLMConfig.from_yaml(Path("config/Claude.yaml"))
cfg.model_name = "claude-opus-4-7"   # 推荐模型

# 可选：提供原文查找回调（按 paper_id 取原文 md）
def paper_lookup(paper_id: str) -> str | None:
    p = PAPER_ROOT / paper_id / "vlm" / f"{paper_id}.md"
    return p.read_text(encoding="utf-8") if p.exists() else None

gen = LLMRubricGenerator(llm_config=cfg, paper_text_lookup=paper_lookup)
```

### 两个调用入口

**(a) `generate(question, subgraph, paper_text=None) -> list[dict]`**
直接拿 rubric items 列表。`paper_text` 显式传入原文片段（截断到 `MAX_PAPER_CHARS=12000`）。

```python
items = gen.generate(gq, subgraph, paper_text=ptxt)
# → [{"criterion": "...", "weight": 5.0, "axis": "机制推理"}, ...]
```

**(b) `evaluate(question, subgraph) -> QuestionSpecificRubricResult`**
兼容旧 `QuestionSpecificRubricGenerator` 接口，供 `scorer.py` 无缝替换。
内部用 `paper_text_lookup(subgraph.graph.paper_id)` 自动取原文。
返回 `status="evaluated"`、`items` 携带 rubric。

### 接入 scorer（切换新旧引擎）
`MultiDimensionScorer` 当前用 `QuestionSpecificRubricGenerator()`。替换为：
```python
self.question_specific_generator = LLMRubricGenerator(
    llm_config=gemini_or_claude_cfg, paper_text_lookup=paper_lookup)
```
`.evaluate(question, subgraph)` 签名一致，下游消费 `result.question_specific.items` 不变。

---

## 4. Rubric 设计规则（编码在 SYSTEM_PROMPT）

### 总纲：必经节点
每条 criterion 必须测「一个没读过原文、但推理完全正确的被测模型必然会触及的抽象判断节点」。
同时蕴含：
- **抽象**：测「是否到达某判断/识别某关系」，而非「是否用了某具体手段/数值/步骤」
- **不可检索**：不依赖原文专属内容——具体数值、figure/table、或本文的**方法学/实现选择**
  （如"用了全电子基组"也算专属，被测模型不可知）
- **自查**：没读原文但推理对的模型能满足吗？不能 → 删或抽象化

> 必经节点是因，信息对称是果：守住"只考必经节点"，多数泄露自动被堵。

### 其余规则
多跳推理 / 一条一测 / 不送分（题目已给前提不计分）/ 可验证（judge 可二元判定）/
公式锚定（用**问题已给**的数值推理）/ 动机对齐 / 事实分级（区分"原文已证"vs"领域外推"，
外推弱化为"通常/倾向"）。

### 判别类问题
"判断是 A 还是 B" → 测「是否给出有效区分依据」，不为每个对象各列判据
（排斥性证伪、第一性原理解耦都算有效）。

---

## 5. 权重与 axis 体系

| 权重 | 含义 |
|------|------|
| +5 (`WEIGHT_CORE`) | 核心多跳推理点 |
| +3 (`WEIGHT_SUPPORT`) | 支撑点 |
| +2 (`WEIGHT_BONUS`) | 加分点 |
| -4 (`WEIGHT_PENALTY`) | 失败模式（隐式考点） |

合规分（researchrubrics 公式）：`compliance = Σ(score·weight) / Σ(正权重)`，
score ∈ {0,1} 由 LLM judge 二元判定。

**axis 固定 7 类**（禁止自创近义词，便于跨题聚合）：
`机制推理 | 统计方法 | 实验观测 | 概念辨析 | 定量估计 | 结论判断 | 失败模式`

**失败模式 = 独立隐式考点**：只在"做到所有正面项仍可能犯"时才写（捕捉幻觉数值、
数学错误、概念混淆等正面项覆盖不到的陷阱）；做到某正面项就必然不犯的 = 镜像，禁止；
数量按需可为 0。用肯定句式描述坏行为。

---

## 6. 配置

- 模型/endpoint：`ResearchFish/config/Claude.yaml`（推荐 `claude-opus-4-7`）。
  也可用 gemini（`gemini.yaml`），但 flash 在反直觉题上推理深度不足，见报告。
- opus 经 Bedrock 不接受 `temperature` 参数，`_request` 已自动剔除并重试。
- 工程鲁棒性：空返回重试 3 次；JSON 解析失败时 `_regex_fallback` 逐对象兜底
  （处理 LLM 偶发在 criterion 内嵌半角引号破坏 JSON）。

---

## 7. 已知限制

使用前需知道的三类系统性问题（完整评估见 `docs/` 下的开发总结报告）：

1. **G 枚举拆分**：对开放型问题（"如何区分 A/B"），生成器可能把"给一个有效判据"
   摊成多条可替代判据各设一条，锁死路径。注意区分"可替代备选"（应合为一条）与
   "必要部件分解"（可拆，如一个实验方案的中子源/能标/运动学约束）。
2. **方法学泄露**：偶发把原文的实现选择（如"用了某基组"）写入 criterion，违反信息
   对称。CoT 自查对多数题生效，个别漏网。
3. **失败模式镜像/方向性**：失败模式偶尔是正面项的取反（冗余），或裁决有争议的深层
   判断（可能误罚正确回答）。失败模式应限于无争议的明确错误（幻觉数值/数学错/概念混淆）。

**使用建议**：产出的 rubric 建议**人工过一遍失败模式**（删镜像、查方向性错误），
正面项可直接采用。

---

## 8. 相关文件
- 旧正则引擎：`specific.py`
- 评分体系上下文：`../README.md`（QaAgent 第 4.4 节 Rubrics）
- 开发总结报告 / 三方对比 / 逐题审查：见项目 docs（开发期记录）
