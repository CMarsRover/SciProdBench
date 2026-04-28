"""
prompt.py – 提示构建
=====================
把系统说明、工具信息、约束和上下文组装好。
确保发送给 LLM 的 prompt 结构化、完整、不遗漏关键信息。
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

| 科研阶段 | 典型问题特征 | 对应图采样偏好 |数据分析任务形式 |
|---------|-------------|--------------|--------------|
| 文献调研期 | "这个方法是什么" "和XX的区别" | claim/formulation 节点，contrast 边 | |
| 课题设计期 | "假设成立的条件" "能否迁移到我的场景" | assumption/boundary 节点 | |
| 实验设计期 | "对照组怎么设" "用什么指标验证" | experiment 节点，evidence→mechanism 链 | 给原始数据，选指标并计算 |
| 实验分析期 | "这个现象怎么解释" "和预期不符的原因" | mechanism/evidence 节点，open 节点 | 给结果数据，复现图表或拟合 |
| 论文写作期 | "可能的reviewer质疑" "边界条件怎么陈述" | boundary/contrast/assumption 节点 | |

生成问题时请遵循提供的阶段分布权重，将更多问题分配给权重较高的阶段。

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

{tools_section}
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
    ) -> str:
        """构建系统 prompt。"""
        tools_section = ""
        if tools_info:
            tools_section = f"\n## 可用工具\n\n{tools_info}"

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
            phase_section=phase_section,
            context_section=context_section,
        )

        if additional_constraints:
            prompt += f"\n## 额外约束\n\n{additional_constraints}"

        return prompt

    def build_generation_prompt(
        self,
        subgraph: SubgraphSlice,
        max_questions: int = 5,
        phase_hints: list[dict] | None = None,
        full_graph: KnowledgeGraph | None = None,
    ) -> str:
        """构建问题生成的 user prompt。

        Args:
            subgraph: 采样的子图
            max_questions: 最大问题数
            phase_hints: 阶段偏好提示
            full_graph: 完整知识图谱（用于提取定量数据上下文）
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
{phase_guidance}## 要求
1. 每个问题必须基于子图中至少一条边关系
2. 问题应覆盖不同的维度组合
3. 问题应考察深层理解（因果关系、反事实推理等）
4. 问题风格应匹配阶段偏好中指定的"典型问题特征"
5. **语气**: 像研究生在组会上提问，用"我想知道..."/"为什么..."/"如果...会不会..."开头
6. **禁止**: 不要把结论或答案线索塞进问题；主语名词短语不超过 15 字；一个问题只问一件事
7. **禁止使用图谱内部 ID**: 不要在问题中写 ref_9、claim_1、evidence_2 这类标识符。提到文献时用论文标题或关键描述（如"关于 RT 参与 vcDNA 的研究"），提到实验/证据时直接描述其内容
8. **定量问题**: 如果节点包含 dataset_ref，应设计至少 1 个需要计算/代码验证的定量问题（如分辨率比较、RMSD 计算、统计检验等），并在问题中明确提及数据来源
9. 输出格式: JSON 数组，每个元素含 "question", "target_dimensions", "research_phase" 字段；定量问题额外包含 "requires_computation": true 和 "data_source" 字段
"""
        return prompt

    def build_rewrite_prompt(
        self,
        question: GeneratedQuestion,
        rubric_result: RubricResult | None = None,
    ) -> str:
        """构建改写 prompt。"""
        prompt = f"## 原始问题\n\n{question.text}\n"

        if rubric_result:
            feedback = []
            for dim, score in rubric_result.scores.items():
                if not score.passed:
                    feedback.append(f"- {dim.value}: {score.details}")
            if feedback:
                prompt += f"\n## Rubric 反馈\n\n" + "\n".join(feedback) + "\n"

        prompt += """
## 改写要求
1. 保持科学精确性
2. 提升可读性和自然度——像研究生在组会上说的话，不是阅读理解题
3. 针对反馈中指出的问题进行修改
4. 用"我想知道..."/"为什么..."/"如果...会不会..."等口语化开头
5. 主语名词短语不超过 15 个字；不要把结论塞进问题
6. 直接输出改写后的问题文本
"""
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
        return """
- `read_graph(path)`: 加载知识图谱
- `sample_subgraph(strategy, params)`: 按策略采样子图
  - 策略: bfs, dimension_cover, path, entropy_driven
- `generate_questions(subgraph, max_questions)`: 反向生成问题
- `filter_questions(questions)`: 规则过滤
- `evaluate_rubric(question, subgraph)`: 六维评估
- `rewrite_question(question, feedback)`: 改写问题
""".strip()
