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
import time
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


_FALLBACK_SYSTEM_PROMPT = """\
你是一个正在读这篇论文的研究生，根据认知图谱子图结构反向生成问题。
像在组会上脱口而出的那种——用"我想知道..."/"为什么..."/"如果...会不会..."开头。
不要把结论塞进问题里；主语不超过 15 个字；一个问题只问一件事。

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
        max_questions: int = 2,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
    ) -> list[GeneratedQuestion]:
        """使用 LLM 根据子图结构生成高质量科学问题。

        Args:
            system_prompt: 由 PromptBuilder.build_system_prompt() 构建。
                           未传入时使用最小回退版本。
            user_prompt:   由 PromptBuilder.build_generation_prompt() 构建。
                           未传入时自行拼装子图信息。

        citation_aware=True（存于 subgraph.metadata）时：
          自动在 user_prompt 末尾追加被引文献上下文。
        """
        sub = subgraph.graph
        citation_aware: bool = bool(subgraph.metadata.get("citation_aware", False))

        # ── system prompt: 优先用外部传入的 ──
        if system_prompt is None:
            system_prompt = _FALLBACK_SYSTEM_PROMPT

        # ── user prompt: 优先用外部传入的 ──
        if user_prompt is None:
            user_prompt = self._build_default_user_prompt(subgraph, max_questions)

        # ── citation_aware: 无论 prompt 来源都追加引用上下文 ──
        if citation_aware:
            citation_context = self._build_citation_context(sub, full_graph)
            if citation_context:
                user_prompt += f"\n\n## 被引文献信息 (Citation Context)\n{citation_context}"
            user_prompt += f"\n\n请生成 {max_questions} 个问题（其中至少 1 个聚焦于引用关系），输出纯 JSON 数组。"

        response = self._request_completion(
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

    def _request_completion(self, **kwargs: Any) -> Any:
        """Call the LLM with a small retry budget for transient gateway errors."""
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                return self.client.chat.completions.create(**kwargs)
            except Exception as exc:
                if attempt >= max_attempts - 1 or not self._is_retryable_error(exc):
                    raise
                time.sleep(2 * (attempt + 1))
        raise RuntimeError("unreachable")

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int):
            return status_code in {408, 409, 429} or status_code >= 500
        name = exc.__class__.__name__.lower()
        return "timeout" in name or "connection" in name

    def _build_default_user_prompt(
        self,
        subgraph: SubgraphSlice,
        max_questions: int,
    ) -> str:
        """未传入 user_prompt 时的回退拼装（保持向后兼容）。"""
        sub = subgraph.graph
        nodes_info = [
            {"local_id": nid, "dimension": n.dimension.value,
             "text": n.text[:300], "confidence": n.confidence}
            for nid, n in sub.nodes.items()
        ]
        edges_info = [
            {"source": e.source, "target": e.target,
             "relation_type": e.relation_type, "confidence": e.confidence}
            for e in sub.edges
        ]
        return f"""## 任务
请根据以下子图结构，生成 {max_questions} 个高质量、彼此不重复的科学问题。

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
```

请生成 {max_questions} 个问题，输出纯 JSON 数组。"""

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
        """解析 LLM 返回的 JSON，容错处理。

        从 LLM 输出中提取: question, target_dimensions, research_phase,
        requires_computation, data_source 等字段，全部写入 metadata。
        """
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
                research_phase: str = ""
                requires_computation: bool = False
                data_source: str = ""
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
                research_phase = (item.get("research_phase")
                                  or item.get("phase")
                                  or "")
                requires_computation = bool(item.get("requires_computation", False))
                data_source = item.get("data_source", "")
            else:
                continue

            if not text or len(text) < 10:
                continue

            metadata: dict[str, Any] = {"template_type": "llm_generated"}
            if research_phase:
                metadata["research_phase"] = research_phase
            if requires_computation:
                metadata["requires_computation"] = True
            if data_source:
                metadata["data_source"] = data_source

            results.append(GeneratedQuestion(
                question_id=f"q_{uuid.uuid4().hex[:8]}",
                text=text,
                source_subgraph=subgraph,
                target_dimensions=dims,
                expected_answer_elements=source_nodes,
                metadata=metadata,
            ))
        return results

    def generate(
        self,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
        max_questions: int = 2,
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
