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
from .schemas import (
    GeneratedQuestion,
    KnowledgeGraph,
    RubricResult,
    SubgraphSlice,
)


class PromptBuilder:
    """构建发送给 LLM 的完整 prompt。"""

    SYSTEM_TEMPLATE = """\
你是一个基于知识图谱的科学问题生成专家。

## 角色
你根据论文的认知图谱（Epistemic Graph）采样子图，并反向生成高质量的科学问题。
问题必须能够通过子图中的节点和边关系来回答。

## 九维度定义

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

## 六维评估体系

生成的问题将按以下六个维度评估：
1. **结构对齐**: 问题涉及的图路径是否合法
2. **证据对齐**: evidence 是否真实支撑 claim
3. **机制对齐**: mechanism 是否解释而非复述
4. **边界对齐**: boundary 是否降低结论强度
5. **反事实/鲁棒**: 去除关键节点后结论是否变化
6. **引用对齐**: citation 是否真支撑而非背景噪声

## 约束
- 生成的问题必须以子图中的节点和边为基础
- 问题不应包含答案
- 问题应考察深层理解而非简单记忆
- 问题应能被论文的认知结构所回答

{tools_section}
{context_section}
"""

    def __init__(self, context_manager: ContextManager | None = None):
        self.context = context_manager or ContextManager()

    def build_system_prompt(
        self,
        tools_info: str = "",
        additional_constraints: str = "",
    ) -> str:
        """构建系统 prompt。"""
        tools_section = ""
        if tools_info:
            tools_section = f"\n## 可用工具\n\n{tools_info}"

        context_text = self.context.get_context_text()
        context_section = ""
        if context_text:
            context_section = f"\n## 历史上下文\n\n{context_text}"

        prompt = self.SYSTEM_TEMPLATE.format(
            tools_section=tools_section,
            context_section=context_section,
        )

        if additional_constraints:
            prompt += f"\n## 额外约束\n\n{additional_constraints}"

        return prompt

    def build_generation_prompt(
        self,
        subgraph: SubgraphSlice,
        max_questions: int = 5,
    ) -> str:
        """构建问题生成的 user prompt。"""
        sub = subgraph.graph
        nodes_info = []
        for nid, node in sub.nodes.items():
            nodes_info.append({
                "local_id": nid,
                "dimension": node.dimension.value,
                "text": node.text[:200],
                "confidence": node.confidence,
            })

        edges_info = []
        for edge in sub.edges:
            edges_info.append({
                "source": edge.source,
                "target": edge.target,
                "relation_type": edge.relation_type,
                "confidence": edge.confidence,
            })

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

## 要求
1. 每个问题必须基于子图中至少一条边关系
2. 问题应覆盖不同的维度组合
3. 问题应考察深层理解（因果关系、反事实推理等）
4. 输出格式: JSON 数组，每个元素含 "question" 和 "target_dimensions" 字段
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
2. 提升可读性和自然度
3. 针对反馈中指出的问题进行修改
4. 直接输出改写后的问题文本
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
