"""
question_generator.py – 反向问题生成
=======================================
根据子图结构 + 文法规则反向生成科学问题。
用子图中的节点和边关系，生成能被子图回答的问题。

支持两种模式:
  - 模板模式: 基于预定义模板 + 占位符填充 (默认, 无需 API)
  - LLM 模式: 调用大语言模型根据子图结构生成高质量问题
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from openai import OpenAI

from ..config import LLMConfig
from ..schemas import (
    Dimension,
    GeneratedQuestion,
    KnowledgeGraph,
    SubgraphSlice,
)


# ── 问题模板文法 ──────────────────────────────────────────────

QUESTION_TEMPLATES: dict[str, list[str]] = {
    "evidence_claim": [
        "What experimental evidence supports the claim that {claim}?",
        "Which observations demonstrate that {claim}?",
        "How is the assertion '{claim}' substantiated by data?",
    ],
    "mechanism_claim": [
        "What mechanism explains why {claim}?",
        "Through what causal process does {mechanism} lead to {outcome}?",
        "How does {mechanism} account for the observation that {claim}?",
    ],
    "boundary_scope": [
        "Under what conditions does the finding that {claim} not hold?",
        "What are the limitations of {experiment} that may affect {claim}?",
        "In what scenarios would {boundary} invalidate the conclusion?",
    ],
    "counterfactual": [
        "If {removed_element} were absent, would {claim} still be supported?",
        "What would change about {claim} if {assumption} were violated?",
        "How robust is {claim} to the removal of {evidence}?",
    ],
    "citation_support": [
        "Which cited studies directly support the claim that {claim}?",
        "How does the evidence from {cited_paper} contribute to {node}?",
        "Is the citation of {cited_paper} essential for supporting {claim}, or merely background?",
    ],
    "cross_dimension": [
        "How do {dim_a} and {dim_b} interact in the context of this paper's argument?",
        "What is the relationship between {node_a} and {node_b}?",
        "How does the {relation} between {source} and {target} strengthen the paper's thesis?",
    ],
}


LLM_GENERATION_SYSTEM_PROMPT = """\
你是一个基于知识图谱的科学问题生成专家。

## 任务
根据论文认知图谱（Epistemic Graph）的子图结构，反向生成高质量的科学问题。
问题必须能够通过子图中的节点和边关系来回答。

## 九维度定义
- experiment: 本文执行的具体操作/流程
- evidence: 支撑或反驳 claim 的观测性事实
- claim: 本文提出的可证伪命题
- mechanism: 因果链条：实体→活动→状态变化
- assumption: 本文内未验证的前提条件
- boundary: 方法/结论的局限性、失效条件
- contrast: 与外部文献/既有理论的差异
- open: 当前知识体系中尚未解决的问题

## 生成原则
1. 每个问题必须基于子图中至少一条边关系
2. 问题应覆盖不同的维度组合（evidence-claim, mechanism-claim, boundary等）
3. 问题应考察深层理解（因果关系、证据推理、反事实推理等）而非简单记忆
4. 问题不应包含答案
5. 问题必须是流畅自然的英文，不能有模板痕迹
6. 每个问题应独立且不重复

## 输出格式
严格输出 JSON 数组，每个元素包含:
- "question": 问题文本 (string)
- "target_dimensions": 涉及的维度列表 (string[])
- "source_nodes": 问题所基于的节点ID列表 (string[])
"""

LLM_GENERATION_SYSTEM_PROMPT_CITATION = """\
你是一个基于知识图谱的科学问题生成专家，本次子图包含引用文献信息。

## 任务
根据论文认知图谱子图结构 **以及被引文献的标题/摘要**，反向生成高质量的科学问题。
问题必须能够通过子图节点、边关系或引用关系来回答。

## 九维度定义
- experiment: 本文执行的具体操作/流程
- evidence: 支撑或反驳 claim 的观测性事实
- claim: 本文提出的可证伪命题
- mechanism: 因果链条：实体→活动→状态变化
- assumption: 本文内未验证的前提条件
- boundary: 方法/结论的局限性、失效条件
- contrast: 与外部文献/既有理论的差异
- open: 当前知识体系中尚未解决的问题

## 生成原则
1. 每个问题必须基于子图中至少一条边关系或引用关系
2. **部分问题应深入引用维度**：例如"某引用文献是否充分支撑该 claim？""如果被引证据被撤稿，结论是否仍成立？"
3. 问题应覆盖不同维度组合（evidence-claim, citation-claim, mechanism-boundary 等）
4. 问题应考察深层理解（因果、反事实、外部证据可靠性等）而非简单记忆
5. 问题不应包含答案
6. 问题必须是流畅自然的英文，不能有模板痕迹
7. 每个问题应独立且不重复

## 输出格式
严格输出 JSON 数组，每个元素包含:
- "question": 问题文本 (string)
- "target_dimensions": 涉及的维度列表 (string[])
- "source_nodes": 问题所基于的节点ID列表 (string[])
"""


class QuestionGenerator:
    """基于子图 + 文法规则反向生成科学问题。支持模板模式和 LLM 模式。"""

    def __init__(self, llm_config: LLMConfig | None = None):
        self._llm_config = llm_config
        self._client: OpenAI | None = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            if self._llm_config is None:
                raise RuntimeError("LLM mode requires LLMConfig")
            kwargs: dict[str, Any] = {"api_key": self._llm_config.api_key}
            if self._llm_config.api_base_url:
                kwargs["base_url"] = self._llm_config.api_base_url
            self._client = OpenAI(**kwargs)
        return self._client

    def generate_with_llm(
        self,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
        max_questions: int = 5,
    ) -> list[GeneratedQuestion]:
        """使用 LLM 根据子图结构生成高质量科学问题。

        citation_aware=True（存于 subgraph.metadata）时：
          - 使用专门的 citation system prompt
          - 将子图节点的被引文献标题+摘要+关系类型注入 user prompt
        """
        sub = subgraph.graph
        citation_aware: bool = bool(subgraph.metadata.get("citation_aware", False))

        nodes_info = []
        for nid, node in sub.nodes.items():
            nodes_info.append({
                "local_id": nid,
                "dimension": node.dimension.value,
                "text": node.text[:300],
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

        user_prompt = f"""请根据以下子图结构，生成 {max_questions} 个高质量、彼此不重复的科学问题。

## 子图信息
- 论文 ID: {sub.paper_id}
- 采样策略: {subgraph.sampling_strategy}
- 维度覆盖: {sorted(sub.dimensions_present)}

## 节点 ({len(nodes_info)} 个)
```json
{json.dumps(nodes_info, ensure_ascii=False, indent=2)}
```

## 边 ({len(edges_info)} 条)
```json
{json.dumps(edges_info, ensure_ascii=False, indent=2)}
```"""

        # ── citation_aware：追加被引文献上下文 ──────────────────
        if citation_aware:
            citation_context = self._build_citation_context(sub, full_graph)
            if citation_context:
                user_prompt += f"\n\n## 被引文献信息 (Citation Context)\n{citation_context}"
            user_prompt += f"\n\n请生成 {max_questions} 个问题（其中至少 1 个聚焦于引用关系），输出纯 JSON 数组。"
        else:
            user_prompt += f"\n\n请生成 {max_questions} 个问题，输出纯 JSON 数组。"

        system_prompt = (
            LLM_GENERATION_SYSTEM_PROMPT_CITATION
            if citation_aware
            else LLM_GENERATION_SYSTEM_PROMPT
        )

        response = self.client.chat.completions.create(
            model=self._llm_config.model_name,
            temperature=self._llm_config.temperature + 0.1,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw = (response.choices[0].message.content or "").strip()
        return self._parse_llm_output(raw, subgraph, max_questions)

    def _build_citation_context(
        self,
        sub: KnowledgeGraph,
        full_graph: KnowledgeGraph,
    ) -> str:
        """构建被引文献上下文字符串，注入 LLM prompt。

        格式：每个有引用边的节点列出其被引文献的 title + 摘要片段 + 关系类型。
        最多列出 5 条引用，避免 prompt 过长。
        """
        lines: list[str] = []
        seen_refs: set[str] = set()
        limit = 5

        for nid in sub.nodes:
            for ce in full_graph.get_citation_edges(nid):
                if ce.target_paper in seen_refs:
                    continue
                cp = full_graph.cited_papers.get(ce.target_paper)
                if not cp:
                    continue
                seen_refs.add(ce.target_paper)
                title = cp.title[:100] if cp.title else ce.target_paper
                abstract = (cp.abstract or "")[:150]
                relation = ce.relation_type.replace("CITED_", "").lower()
                line = (
                    f"- [{ce.source_node}] --{relation}--> [{ce.target_paper}]\n"
                    f"  Title: {title}\n"
                )
                if abstract:
                    line += f"  Abstract: {abstract}...\n"
                lines.append(line)
                if len(lines) >= limit:
                    break
            if len(lines) >= limit:
                break

        return "\n".join(lines)

    def _parse_llm_output(
        self,
        raw: str,
        subgraph: SubgraphSlice,
        max_questions: int,
    ) -> list[GeneratedQuestion]:
        """解析 LLM 返回的 JSON，容错处理。"""
        json_match = re.search(r"\[.*\]", raw, re.DOTALL)
        if not json_match:
            return []
        try:
            items = json.loads(json_match.group())
        except json.JSONDecodeError:
            return []

        results: list[GeneratedQuestion] = []
        for item in items[:max_questions]:
            if isinstance(item, str):
                text = item.strip()
                dims: list[str] = []
                source_nodes: list[str] = []
            elif isinstance(item, dict) and "question" in item:
                text = item["question"].strip()
                dims = (item.get("target_dimensions")
                        or item.get("dimension_focus")
                        or item.get("dimensions")
                        or [])
                source_nodes = (item.get("source_nodes")
                                or item.get("reasoning_basis")
                                or item.get("grounding")
                                or item.get("nodes")
                                or [])
            else:
                continue

            if not text or len(text) < 10:
                continue

            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=subgraph,
                target_dimensions=dims,
                expected_answer_elements=source_nodes,
                metadata={"template_type": "llm_generated"},
            ))
        return results

    def generate(
        self,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
        max_questions: int = 5,
    ) -> list[GeneratedQuestion]:
        """根据子图结构生成问题候选列表。"""
        questions: list[GeneratedQuestion] = []
        sub = subgraph.graph

        questions.extend(self._gen_evidence_claim(sub, subgraph))
        questions.extend(self._gen_mechanism_claim(sub, subgraph))
        questions.extend(self._gen_boundary_scope(sub, subgraph))
        questions.extend(self._gen_counterfactual(sub, subgraph))
        questions.extend(self._gen_citation_support(sub, subgraph, full_graph))
        questions.extend(self._gen_cross_dimension(sub, subgraph))

        return questions[:max_questions]

    def _gen_evidence_claim(
        self, sub: KnowledgeGraph, slice_: SubgraphSlice,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        support_edges = [e for e in sub.edges if e.relation_type == "supports"]
        for edge in support_edges:
            claim_node = sub.nodes.get(edge.target)
            if not claim_node or claim_node.dimension != Dimension.CLAIM:
                continue
            tmpl = QUESTION_TEMPLATES["evidence_claim"][0]
            text = tmpl.format(claim=claim_node.text[:120])
            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=slice_,
                target_dimensions=["evidence", "claim"],
                expected_answer_elements=[edge.source, edge.target],
                metadata={"template_type": "evidence_claim", "edge": edge.source + "->" + edge.target},
            ))
        return results

    def _gen_mechanism_claim(
        self, sub: KnowledgeGraph, slice_: SubgraphSlice,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        explains_edges = [e for e in sub.edges if e.relation_type == "explains"]
        for edge in explains_edges:
            mech_node = sub.nodes.get(edge.source)
            claim_node = sub.nodes.get(edge.target)
            if not mech_node or not claim_node:
                continue
            tmpl = QUESTION_TEMPLATES["mechanism_claim"][0]
            text = tmpl.format(claim=claim_node.text[:120])
            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=slice_,
                target_dimensions=["mechanism", "claim"],
                expected_answer_elements=[edge.source, edge.target],
                metadata={"template_type": "mechanism_claim"},
            ))
        return results

    def _gen_boundary_scope(
        self, sub: KnowledgeGraph, slice_: SubgraphSlice,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        boundary_edges = [
            e for e in sub.edges if e.relation_type in ("constrains", "limits")
        ]
        for edge in boundary_edges:
            boundary_node = sub.nodes.get(edge.source)
            target_node = sub.nodes.get(edge.target)
            if not boundary_node or not target_node:
                continue

            claims = [
                n for n in sub.nodes.values()
                if n.dimension == Dimension.CLAIM
            ]
            claim_text = claims[0].text[:120] if claims else target_node.text[:120]
            tmpl = QUESTION_TEMPLATES["boundary_scope"][0]
            text = tmpl.format(claim=claim_text)
            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=slice_,
                target_dimensions=["boundary", target_node.dimension.value],
                expected_answer_elements=[edge.source, edge.target],
                metadata={"template_type": "boundary_scope"},
            ))
        return results

    def _gen_counterfactual(
        self, sub: KnowledgeGraph, slice_: SubgraphSlice,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        claims = [n for n in sub.nodes.values() if n.dimension == Dimension.CLAIM]
        evidence = [n for n in sub.nodes.values() if n.dimension == Dimension.EVIDENCE]

        if claims and evidence:
            c = claims[0]
            e = evidence[0]
            tmpl = QUESTION_TEMPLATES["counterfactual"][2]
            text = tmpl.format(claim=c.text[:100], evidence=e.text[:80])
            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=slice_,
                target_dimensions=["evidence", "claim"],
                expected_answer_elements=[e.local_id, c.local_id],
                metadata={"template_type": "counterfactual"},
            ))
        return results

    def _gen_citation_support(
        self,
        sub: KnowledgeGraph,
        slice_: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        claims = [n for n in sub.nodes.values() if n.dimension == Dimension.CLAIM]
        for claim in claims[:1]:
            if not claim.citations:
                continue
            ref_key = claim.citations[0]
            if not str(ref_key).startswith("ref_"):
                ref_key = f"ref_{ref_key}"
            cited = full_graph.cited_papers.get(ref_key)
            cited_name = cited.title[:60] if cited else str(claim.citations[0])
            tmpl = QUESTION_TEMPLATES["citation_support"][2]
            text = tmpl.format(cited_paper=cited_name, claim=claim.text[:100])
            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=slice_,
                target_dimensions=["citation", "claim"],
                expected_answer_elements=[claim.local_id],
                metadata={"template_type": "citation_support"},
            ))
        return results

    def _gen_cross_dimension(
        self, sub: KnowledgeGraph, slice_: SubgraphSlice,
    ) -> list[GeneratedQuestion]:
        results: list[GeneratedQuestion] = []
        if len(sub.edges) < 1:
            return results
        edge = sub.edges[0]
        src = sub.nodes.get(edge.source)
        tgt = sub.nodes.get(edge.target)
        if not src or not tgt:
            return results
        if src.dimension == tgt.dimension:
            return results

        tmpl = QUESTION_TEMPLATES["cross_dimension"][1]
        text = tmpl.format(
            node_a=src.text[:60], node_b=tgt.text[:60]
        )
        results.append(GeneratedQuestion(
            question_id=f"q_{uuid.uuid4().hex[:8]}",
            text=text,
            source_subgraph=slice_,
            target_dimensions=[src.dimension.value, tgt.dimension.value],
            expected_answer_elements=[edge.source, edge.target],
            metadata={"template_type": "cross_dimension"},
        ))
        return results
