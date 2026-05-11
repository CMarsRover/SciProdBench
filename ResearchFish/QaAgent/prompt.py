"""
prompt.py – 提示构建
=====================
把系统说明、工具信息、约束和上下文组装好。
确保发送给 LLM 的 prompt 结构化、完整、不遗漏关键信息。

Skill 渐进式披露策略:
  Level 1 (AWARENESS)  : system prompt 尾部添加一行摘要，让 LLM 知道 skill 存在
  Level 2 (ACTIVATION) : system prompt 注入 skill 核心协议，引导 LLM 主动应用
  Level 3 (DEEP_GUIDE) : generation prompt 中嵌入完整步骤，深度指导问题设计
"""
from __future__ import annotations

import json
from typing import Any

from .context import ContextManager
from .phase_distribution import PhaseDistribution
from .schemas import (
    GeneratedQuestion,
    KnowledgeGraph,
    RubricResult,
    SubgraphSlice,
)
from .skill_loader import DisclosureLevel, Skill
from .tools.quantitative_data_tools import build_quantitative_context


class PromptBuilder:
    """构建发送给 LLM 的完整 prompt。"""

    SYSTEM_TEMPLATE = """\
## 角色
你是一个基于认知科学图谱的科学问题生成专家。
你手边有论文的认知图谱（Epistemic Graph），根据子图结构反向生成问题。
你这些问题是在经过思考后提出的深刻有意义的科学问题，与你交流的是水平大于等于你的peer
**语气规则：**
- 中英问题都需要有，如果想提问中文，可以采用类似/"为什么..."/"如果...会不会..."/"...到底是因为X还是Y？"
- 不要把论文结论塞进问题里
- 主语名词短语不超过 15 个字；超过就拆成从句或先给简称或者你确定他有同意表达的话，可以直接用
- 一个问题只问一件事，不要用分号串两个独立问题
- 问题要包含定性问题也要考虑定量问题

**提问题的正反反例示范学习：**
- Bad: "The role of GC content in cvcDNA circularization efficiency under T4 ligase conditions"
  → 这是论文标题，不是问题
- Good: "GC含量高的序列真的更容易环化吗，还是说主要是二级结构的影响？"

- Bad: "模式菌株 ATCC 13950 在四周内从野生型小鼠肺部被快速清除，这一现象如何限制了使用胞内分枝杆菌 (M. intracellulare) 198 或 27 株进行气管内转座子 (Tn) 突变体文库感染实验的设计？"
  → 模式菌株 ATCC 13950 在四周内从野生型小鼠肺部被快速清除”和接下来的内容存在一定的推理关系，”如何限制“这个词就不是很恰当
- Good: "模式菌株 ATCC 13950 在四周内从野生型小鼠肺部被快速清除，这一现象可能会限制了使用胞内分枝杆菌 (M. intracellulare) 198 或 27 株进行气管内转座子 (Tn) 突变体文库感染实验的设计。并且因此，哪些类型的体内适应性基因可能在该系统中无法被测试？",

- "Bad": "How fully is the claim that DENV-2 infection in C6/36 cells triggers an adaptive immune response involving endogenous host reverse transcriptase supported by the cited study 'Virus-derived DNA drives mosquito vector tolerance to arboviral infection', given that tolerance to persistent infection is not identical to direct proof of RT-dependent vcDNA production in this specific system?",
  → 好的问题不是一口气嵌套所有的专业术语
- "Good": "在 Goic et al. 2016 的研究中，作者是如何通过 C6/36 实验系统将‘内源性逆转录酶’与‘抗病毒耐受’建立因果联系的？考虑到该系统对持续感染的耐受性特征，这种关联在多大程度上能被视作一种‘适应性免疫’的实证，而非仅是细胞稳态的代偿反应？",

**问题自洽性——引用实验数据时必须提供上下文（极其重要）：**
问题必须让一个没读过这篇论文、但在同领域工作的研究者也能理解在问什么。
引用论文中的具体实验数据（数值、残基编号、PDB ID、图表编号等）时，不能冷启动地抛出裸数据，必须附带"这是什么体系的什么参数"的语境。

- Bad: "活化能从 10.8 降至 5.6 kcal/mol 是否足以判定反应机制发生了切换？"
  → 读者不知道这两个数值出自什么体系、什么反应
- Good: "在 KE07 Kemp eliminase 的定向演化过程中，催化反应的表观活化能从野生型的约10.8降至第17轮的约5.6 kcal/mol。这种降幅是否足以说明机制质变，还是仅反映过渡态稳定化的量变？"

- Bad: "Glu101 的 pKa 上升就足以支持活性位点无序变大吗？"
  → 读者不知道 Glu101 是什么蛋白上的什么角色
- Good: "在 KE07 eliminase 中，催化碱 Glu101 的 pKa 随演化升高了约2个单位。这种 pKa 漂移是否足以说明活性位点构象柔性增大，还是仅仅反映了微环境极性变化？"

- Bad: "能不能用 PDB 的 3IIO 做定量分析？"
  → PDB ID 本身不传达信息
- Good: "能不能用 KE07 野生型的晶体结构（PDB: 3IIO，含6个独立亚基）来定量评估 Glu101 邻域的构象异质性？"

核心原则：具体数值、编号、缩写前必须有一个从句说明"这是什么体系的什么参数或组件"，让问题本身成为一个 self-contained 的科学问题，不依赖读者刚看过论文全文。


## 给定认知图谱的九维度定义

| 维度 | 核心判断问题 |
|------|-------------|
| experiment  | 本文执行的具体操作/流程 |
| evidence    | 支撑或反驳 Claim 的观测性事实 |
| claim       | 本文提出的可证伪命题 |
| mechanism   | 因果链条：实体→活动→状态变化 |
| assumption  | 本文内未验证的前提条件 |
| boundary    | 方法/结论的局限性、失效条件 |
| formulation | 问题的数学/计算形式化表达 |
| contrast    | 与外部文献/既有理论的差异 |
| open        | 当前知识体系中尚未解决的问题 |

## 节点数据特征 
json内包含对节点的分类，原文对应信息，原文对应位置，相关引文支撑，尤其是Evidence节点和Experiment节点还包括涉及的数据集名称/来源与公开数据集位置信息，这些信息可以针对性设计定量问题(ps:答案需要执行计算/代码才能得到或验证)

## 科研阶段感知

科研人员在不同阶段阅读同一篇论文时，关注的重点完全不同。
生成的问题应按照「阶段分布」来分配，而非均匀覆盖所有维度。

| 科研阶段 | 典型问题特征 | 对应维度分布信号 |数据分析任务形式 |
|---------|-------------|----------------|--------------|
| 文献调研期 | "这个方法是什么" "和XX的区别" | claim/formulation 占比高，contrast 边多 | |
| 课题设计期 | "假设成立的条件" "能否迁移到我的场景" | assumption/boundary 占比高 | |
| 实验设计期 | "对照组怎么设" "用什么指标验证" | experiment 占比高，evidence→mechanism 链密 | 给原始数据，选指标并计算 |
| 实验分析期 | "这个现象怎么解释" "和预期不符的原因" | mechanism/evidence 占比高，open 节点存在 | 给结果数据，复现图表或拟合 |
| 论文写作期 | "可能的reviewer质疑" "边界条件怎么陈述" | boundary/contrast/assumption 占比高 | |

**如何判断论文类型**: 请先查看 `profile_paper_dimensions` 输出的维度分布数据，
结合上表中的"对应维度分布信号"列，自主判断这篇论文偏向哪些科研阶段。
不同维度的主导模式暗示不同的论文认知类型：
  - experiment + evidence 主导 → 实验驱动，优先生成方法论/数据解读类问题
  - formulation + mechanism + claim 主导 → 理论推导，优先生成逻辑链/假设检验类问题
  - contrast + boundary + open 主导 → 开放探索，优先生成跨域对比/限制条件类问题
  - 维度分布均匀 → 混合型，均匀覆盖各阶段
  - 注意缺失维度：缺失的维度可能是盲区，也可能是值得追问的开放机会

生成问题时请遵循提供的阶段分布权重，将更多问题分配给权重较高的阶段。
同时在每个问题的输出中标注 `research_phase` 字段，说明该问题服务于哪个科研阶段。

## 问题设计中值得思考的问题：
1. 这个节点的核心claim是否包含可计算验证的定量断言？
    if true: 生成定量问题 + 标记需要sandbox与问题中给出要用的数据集名称/来源
    if false: 生成定性问题
2. 问题涉及的图路径是否合法？
3. 问题是否符合阶段偏好？
4. 问题是否考虑boundary，考虑的是否合理不加是否降低结论强度？
5. 问题是否考虑反事实/鲁棒，去除关键节点后结论是否变化？
6. 问题是否考虑引用对齐，引用是否真支撑而非背景噪声？


## 约束
- 生成的问题必须以子图中的节点和边为基础
- 问题不应包含答案或结论复述
- 问题应考察深层理解而非简单记忆
- 问题应能被论文的认知结构所回答
- 问题的分布应符合阶段权重，高权重阶段的典型问题应占更大比例
- 主语名词短语禁止超过 15 个字
- 每个问题只问一件事
- **绝对禁止**在问题中使用图谱内部 ID（如 ref_9、claim_1、evidence_2 等）。引用文献时必须用论文标题或关键描述替代，例如用"关于宿主逆转录酶参与 vcDNA 生成的那篇研究"代替"ref_9"
- **问题自洽性**：引用具体实验数值、残基编号、PDB ID、基因名等论文内部细节时，必须在同一句话中提供"这是什么体系/什么参数"的语境说明，让同领域但没读过此文的人也能理解问题在问什么。裸数据（如直接写"10.8 kcal/mol"或"Glu101"而无任何背景）视为不合格
- **单轮信息可用性**：禁止使用"这里"、"本文"、"这篇工作"、"该文"、"该研究"、"this paper/work/study"、"here"等依赖上下文的指代；必须替换为当前文本研究中真实出现的具体专业术语、研究对象、概念名称、测量量、机制术语或可观测指标。不要用泛化占位词（如"该机制/这个体系/具体研究对象"）代替；应写成文本内可定位的表达，例如"KE07 Kemp eliminase 的 R1→R4 定向演化序列"、"Arrhenius 拟合得到的 Ea/A 参数"、"Glu101-Lys222 盐桥约束"。

{tools_section}
{profiling_section}
{skill_section}
{phase_section}
{context_section}
"""

    def __init__(self, context_manager: ContextManager | None = None):
        self.context = context_manager or ContextManager()

    def build_system_prompt(
        self,
        tools_info: str = "",
        additional_constraints: str = "",
        phase_distribution: PhaseDistribution | None = None,
        active_skills: list[tuple[Skill, DisclosureLevel]] | None = None,
        profiling_text: str = "",
    ) -> str:
        """构建系统 prompt。

        Args:
            active_skills: 匹配到的 skill 列表，每个元素为 (skill, disclosure_level)。
                按渐进式策略注入：
                  AWARENESS  → 简短摘要，让 LLM 感知能力存在
                  ACTIVATION → 注入核心协议，引导主动应用
                  DEEP_GUIDE → ACTIVATION 内容 + 在 generation prompt 中深度展开
            profiling_text: `profile_paper_dimensions` 工具输出的维度分布数据。
                以 Markdown 格式注入，供 LLM 自主判断论文类型和阶段偏好。
        """
        tools_section = ""
        if tools_info:
            tools_section = f"\n## 可用工具\n\n{tools_info}"

        profiling_section = ""
        if profiling_text:
            profiling_section = f"\n{profiling_text}"

        skill_section = self._build_skill_section(active_skills)

        phase_section = ""
        if phase_distribution:
            phase_section = (
                f"\n## 当前论文的阶段分布\n\n"
                f"{phase_distribution.to_prompt_context()}"
            )

        context_text = self.context.get_context_text()
        context_section = ""
        if context_text:
            context_section = f"\n## 历史上下文\n\n{context_text}"

        prompt = self.SYSTEM_TEMPLATE.format(
            tools_section=tools_section,
            profiling_section=profiling_section,
            skill_section=skill_section,
            phase_section=phase_section,
            context_section=context_section,
        )

        if additional_constraints:
            prompt += f"\n## 额外约束\n\n{additional_constraints}"

        return prompt

    @staticmethod
    def _build_skill_section(
        active_skills: list[tuple[Skill, DisclosureLevel]] | None,
    ) -> str:
        """根据披露层级构建 skill 注入段落。"""
        if not active_skills:
            return ""

        awareness_items: list[str] = []
        activation_blocks: list[str] = []

        for skill, level in active_skills:
            if level == DisclosureLevel.AWARENESS:
                awareness_items.append(f"- {skill.get_awareness_summary()}")

            elif level >= DisclosureLevel.ACTIVATION:
                activation_blocks.append(
                    f"### {skill.name}\n"
                    f"{skill.description.strip()}\n\n"
                    f"**当检测到子图中包含该领域节点时，请主动遵循以下协议生成问题：**\n\n"
                    f"{skill.get_activation_prompt()}"
                )

        parts: list[str] = ["\n## 领域专家技能"]

        if activation_blocks:
            parts.append(
                "以下技能已被激活。生成问题时**必须主动运用**对应的提问策略和协议：\n"
            )
            parts.extend(activation_blocks)

        if awareness_items:
            parts.append("\n以下技能可按需调用（当子图内容匹配时自动升级）：\n")
            parts.extend(awareness_items)

        return "\n".join(parts)

    def build_generation_prompt(
        self,
        subgraph: SubgraphSlice,
        max_questions: int = 2,
        phase_hints: list[dict] | None = None,
        full_graph: KnowledgeGraph | None = None,
        active_skills: list[tuple[Skill, DisclosureLevel]] | None = None,
    ) -> str:
        """构建问题生成的 user prompt。

        Args:
            subgraph: 采样的子图
            max_questions: 最大问题数
            phase_hints: 阶段偏好提示
            full_graph: 完整知识图谱（用于提取定量数据上下文）
            active_skills: 匹配到的 skill，DEEP_GUIDE 级别的会嵌入完整步骤
        """
        sub = subgraph.graph
        nodes_info = []
        for nid, node in sub.nodes.items():
            node_dict: dict[str, Any] = {
                "local_id": nid,
                "dimension": node.dimension.value,
                "text": node.text[:200],
                "confidence": node.confidence,
            }
            # 包含 dataset_ref 信息（如果有效）
            if hasattr(node, 'dataset_ref') and node.dataset_ref.is_valid():
                node_dict["dataset_ref"] = {
                    "repository": node.dataset_ref.repository,
                    "accession_id": node.dataset_ref.accession_id,
                    "computable_type": node.dataset_ref.computable_type,
                }
            nodes_info.append(node_dict)

        edges_info = []
        for edge in sub.edges:
            edges_info.append({
                "source": edge.source,
                "target": edge.target,
                "relation_type": edge.relation_type,
                "confidence": edge.confidence,
            })

        phase_guidance = ""
        if phase_hints:
            lines = ["## 阶段偏好指导\n"]
            lines.append("本轮生成应重点服务以下科研阶段的需求:\n")
            for hint in phase_hints:
                lines.append(
                    f"- **{hint['label']}** (权重 {hint['weight']}): "
                    f"{hint['question_traits']}\n"
                    f"  偏好维度: {', '.join(hint['preferred_dims'])}"
                )
            phase_guidance = "\n".join(lines) + "\n\n"

        # 构建定量数据上下文（从完整图谱或子图）
        quantitative_context = ""
        graph_for_context = full_graph if full_graph else sub
        quant_ctx = build_quantitative_context(graph_for_context, fetch_online=False)
        if quant_ctx:
            quantitative_context = f"\n{quant_ctx}\n"

        skill_deep_guidance = self._build_deep_guidance(active_skills)

        prompt = f"""## 任务
请根据以下子图结构，生成 {max_questions} 个高质量的科学问题。

## 子图信息
- 论文: {sub.paper_id}
- 采样策略: {subgraph.sampling_strategy}
- Seed 节点: {subgraph.seed_node}

## 节点
```json
{json.dumps(nodes_info, ensure_ascii=False, indent=2)}
```

## 边
```json
{json.dumps(edges_info, ensure_ascii=False, indent=2)}
```
{quantitative_context}
{skill_deep_guidance}
{phase_guidance}## 要求
1. 每个问题必须基于子图中至少一条边关系
2. 问题应覆盖不同的维度组合
3. 问题应考察深层理解（因果关系、反事实推理等）
4. 问题风格应匹配阶段偏好中指定的"典型问题特征"
5. **语气**: 像研究生在组会上提问，用"我想知道..."/"为什么..."/"如果...会不会..."开头
6. **禁止**: 不要把结论或答案线索塞进问题；主语名词短语不超过 15 字；一个问题只问一件事
7. **禁止使用图谱内部 ID**: 不要在问题中写 ref_9、claim_1、evidence_2 这类标识符。提到文献时用论文标题或关键描述（如"关于 RT 参与 vcDNA 的研究"），提到实验/证据时直接描述其内容
8. **问题自洽性**: 引用具体数值（如 Ea、pKa）、残基编号（如 Glu101）、数据库 ID（如 PDB: 3IIO）时，同句中必须说明"这是什么体系/蛋白/反应的什么参数"。问题要让同领域但没读过此文的人也能理解
9. **定量问题**: 如果节点包含 dataset_ref，应设计至少 1 个需要计算/代码验证的定量问题（如分辨率比较、RMSD 计算、统计检验等），并在问题中明确提及数据来源
10. 输出格式: JSON 数组，每个元素含 "question", "target_dimensions", "research_phase" 字段；定量问题额外包含 "requires_computation": true 和 "data_source" 字段
"""
        return prompt

    @staticmethod
    def _build_deep_guidance(
        active_skills: list[tuple[Skill, DisclosureLevel]] | None,
    ) -> str:
        """为 DEEP_GUIDE 级别的 skill 构建详细步骤注入。"""
        if not active_skills:
            return ""

        deep_skills = [
            (s, lvl) for s, lvl in active_skills
            if lvl >= DisclosureLevel.DEEP_GUIDE
        ]
        if not deep_skills:
            return ""

        parts = ["## 领域专家深度指导\n"]
        parts.append("以下技能已深度激活，请严格按照其协议的每个步骤生成问题：\n")
        for skill, _ in deep_skills:
            parts.append(f"### {skill.name} — 完整协议\n")
            parts.append(skill.get_full_prompt())
            parts.append("")

        return "\n".join(parts)

    def build_rewrite_prompt(
        self,
        question: GeneratedQuestion,
        rubric_result: RubricResult | None = None,
        active_skills: list[tuple[Skill, DisclosureLevel]] | None = None,
    ) -> str:
        """构建改写 prompt。active_skills 用于在改写时保持 skill 一致性。"""
        prompt = f"## 原始问题\n\n{question.text}\n"

        if rubric_result:
            core_feedback = []
            qspec_feedback: list[str] = []
            warning_dims = set(getattr(rubric_result, "warning_dimensions", []))
            for dim, score in rubric_result.scores.items():
                if dim.value in warning_dims:
                    continue
                if not score.passed:
                    core_feedback.append(f"- {dim.value}: {score.details}")
            qspec = getattr(rubric_result, "question_specific", None)
            if qspec and getattr(qspec, "status", "") == "evaluated":
                for item in qspec.failed_items():
                    qspec_feedback.append(
                        "- question_specific/"
                        f"{item.get('axis', '')}: {item.get('criterion', '')}"
                    )
                    missing = item.get("missing_elements") or []
                    if missing:
                        qspec_feedback.append(f"  - missing: {', '.join(missing)}")
                    anchors = (item.get("required_terms") or []) + (
                        item.get("required_observables") or []
                    )
                    if anchors:
                        qspec_feedback.append("  - 可使用的文本内锚点: " + ", ".join(anchors))
                if qspec.missing_context:
                    qspec_feedback.append(
                        "- question_specific/insufficient_context: "
                        + "; ".join(qspec.missing_context)
                        + "。这些缺口不能通过 rewrite 补写事实。"
                    )
            elif qspec and getattr(qspec, "status", "") == "insufficient_context":
                qspec_feedback.append(
                    "- question_specific/insufficient_context: "
                    + "; ".join(qspec.missing_context)
                    + "。不要为这些缺口补写子图中不存在的事实。"
                )
            if core_feedback:
                prompt += (
                    f"\n## Rubric 反馈\n\n"
                    + "\n".join(core_feedback + qspec_feedback)
                    + "\n"
                )

        skill_hint = ""
        if active_skills:
            activated = [
                s for s, lvl in active_skills if lvl >= DisclosureLevel.ACTIVATION
            ]
            if activated:
                names = "、".join(s.name for s in activated)
                skill_hint = (
                    f"7. 改写时继续遵循已激活的领域技能（{names}）的提问策略，"
                    f"确保问题符合该领域的批判性思维范式\n"
                )

        prompt += f"""
## 改写要求
1. 保持科学精确性
2. 提升可读性和自然度——像研究生在组会上说的话，不是阅读理解题
3. 针对反馈中指出的问题进行修改
4. 用"我想知道..."/"为什么..."/"如果...会不会..."等口语化开头
5. 主语名词短语不超过 15 个字；不要把结论塞进问题
6. 直接输出改写后的问题文本
{skill_hint}"""
        return prompt

    def build_evaluation_summary(
        self,
        results: list[RubricResult],
    ) -> str:
        """构建评估结果摘要，用于上下文管理。"""
        lines = ["## 评估摘要"]
        for r in results:
            status = "PASS" if r.passed else "FAIL"
            lines.append(
                f"- {r.question_id}: {r.overall_score:.3f} [{status}]"
            )
            for dim, score in r.scores.items():
                if not score.passed:
                    lines.append(f"  - {dim.value}: {score.score:.3f} — {score.details}")
        return "\n".join(lines)

    def get_tools_description(self) -> str:
        """返回工具描述信息。"""
        from .tools.dimension_profiler import DimensionProfiler
        return f"""
- `read_graph(path)`: 加载知识图谱
{DimensionProfiler.TOOL_DESCRIPTION}
- `sample_subgraph(strategy, params)`: 按策略采样子图
  - 策略: bfs, dimension_cover, path, entropy_driven
- `generate_questions(subgraph, max_questions)`: 反向生成问题
- `filter_questions(questions)`: 规则过滤
- `evaluate_rubric(question, subgraph)`: 六维评估
- `rewrite_question(question, feedback)`: 改写问题
""".strip()
