"""
Deep Researcher: 多轮搜索-综合的内循环实现
==========================================

这是 Deep Research 的核心模块，实现类似 OpenAI Deep Research 的多轮迭代：

架构：
  外循环 (main.py): 1-2 次版本迭代，负责质量检查和策略调整
  内循环 (本模块): 多轮搜索-综合，负责深度研究

内循环流程：
  1. 问题分解 → 识别需要回答的子问题
  2. 并行搜索 → 针对每个子问题检索
  3. 综合子结果 → 生成初步答案
  4. 识别知识缺口 → 找出还需要哪些信息
  5. 补充搜索 → 填补缺口
  6. 重复 4-5 直到满意或达到上限
  7. 最终综合 → 生成完整答案
"""

import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional
from openai import AsyncOpenAI

from retriever import ScienceRetriever, RetrievedSource
from models import Citation


@dataclass
class SubQuestion:
    """子问题"""
    id: str
    text: str
    priority: int = 1  # 1=高, 2=中, 3=低
    search_queries: list[str] = field(default_factory=list)
    sources: list[RetrievedSource] = field(default_factory=list)
    partial_answer: Optional[str] = None
    resolved: bool = False


@dataclass
class KnowledgeGap:
    """知识缺口"""
    id: str
    description: str
    suggested_queries: list[str] = field(default_factory=list)
    filled: bool = False


@dataclass
class ResearchState:
    """研究状态"""
    question: str
    sub_questions: list[SubQuestion] = field(default_factory=list)
    all_sources: list[RetrievedSource] = field(default_factory=list)
    knowledge_gaps: list[KnowledgeGap] = field(default_factory=list)
    partial_answers: list[str] = field(default_factory=list)
    final_answer: Optional[str] = None
    iteration: int = 0
    max_iterations: int = 5


class DeepResearcher:
    """
    深度研究器：实现多轮搜索-综合的内循环
    """

    def __init__(self, config):
        base_url = getattr(config, "OPENAI_BASE_URL", "") or None
        self.client = AsyncOpenAI(api_key=config.OPENAI_API_KEY, base_url=base_url)
        self.model = config.OPENAI_MODEL
        self.retriever = ScienceRetriever(config)
        self.config = config

    async def research(
        self,
        question: str,
        seed_context: Optional[str] = None,
        max_iterations: int = 5,
    ) -> tuple[str, list[RetrievedSource], list[Citation]]:
        """
        执行深度研究的内循环。

        Args:
            question: 研究问题
            seed_context: 种子上下文（如论文摘要）
            max_iterations: 最大迭代次数

        Returns:
            (final_answer, all_sources, citations)
        """
        state = ResearchState(
            question=question,
            max_iterations=max_iterations,
        )

        # Phase 1: 问题分解
        state = await self._decompose_question(state)

        # Phase 2-6: 迭代搜索-综合循环
        while state.iteration < state.max_iterations:
            state.iteration += 1

            # 并行搜索所有未解决的子问题和知识缺口
            state = await self._parallel_search(state)

            # 综合当前所有信息
            state = await self._synthesize_partial(state)

            # 识别知识缺口
            state = await self._identify_gaps(state)

            # 检查是否可以结束
            if self._is_sufficient(state):
                break

        # Phase 7: 最终综合
        state = await self._final_synthesis(state)

        # 提取引用
        citations = self._extract_citations(state.final_answer, state.all_sources)

        return state.final_answer, state.all_sources, citations

    async def _decompose_question(self, state: ResearchState) -> ResearchState:
        """
        Phase 1: 将复杂问题分解为可搜索的子问题
        """
        prompt = f"""You are a research planning assistant. Decompose this research question into searchable sub-questions.

## Research Question
{state.question}

## Instructions
1. Identify 2-5 distinct aspects/sub-questions that need to be answered
2. For each sub-question, generate 1-2 specific search queries
3. Prioritize: 1=essential, 2=important, 3=supplementary

## Output Format (JSON)
{{
  "sub_questions": [
    {{
      "id": "sq1",
      "text": "What is the mechanism of X?",
      "priority": 1,
      "search_queries": ["mechanism of X in Y context", "X pathway molecular basis"]
    }},
    ...
  ]
}}

Output ONLY the JSON, no other text."""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=2000,
        )

        try:
            content = response.choices[0].message.content
            # 提取 JSON
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                import json
                data = json.loads(json_match.group())
                for sq_data in data.get("sub_questions", []):
                    state.sub_questions.append(SubQuestion(
                        id=sq_data.get("id", f"sq{len(state.sub_questions)+1}"),
                        text=sq_data.get("text", ""),
                        priority=sq_data.get("priority", 2),
                        search_queries=sq_data.get("search_queries", []),
                    ))
        except Exception as e:
            # 降级：直接使用原问题
            state.sub_questions.append(SubQuestion(
                id="sq1",
                text=state.question,
                priority=1,
                search_queries=[state.question],
            ))

        return state

    async def _parallel_search(self, state: ResearchState) -> ResearchState:
        """
        Phase 2: 并行执行所有待搜索的查询
        """
        search_tasks = []

        # 收集所有需要搜索的查询
        queries_to_search = []

        # 从未解决的子问题收集
        for sq in state.sub_questions:
            if not sq.resolved:
                for query in sq.search_queries:
                    queries_to_search.append((query, sq.id))

        # 从未填补的知识缺口收集
        for gap in state.knowledge_gaps:
            if not gap.filled:
                for query in gap.suggested_queries:
                    queries_to_search.append((query, gap.id))

        if not queries_to_search:
            return state

        # 并行搜索
        async def search_one(query: str) -> list[RetrievedSource]:
            try:
                return await self.retriever.search(
                    query=query,
                    engines=["serper", "semantic_scholar"],
                    max_results=5,
                    exclude_urls=[s.url for s in state.all_sources],
                )
            except Exception:
                return []

        tasks = [search_one(q) for q, _ in queries_to_search]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 合并结果（去重）
        seen_titles = {s.title.lower().strip()[:80] for s in state.all_sources}
        for result in results:
            if isinstance(result, Exception):
                continue
            for src in result:
                title_key = src.title.lower().strip()[:80]
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    state.all_sources.append(src)

        # 按引用量排序
        state.all_sources.sort(key=lambda s: s.cited_by or 0, reverse=True)

        return state

    async def _synthesize_partial(self, state: ResearchState) -> ResearchState:
        """
        Phase 3: 基于当前所有来源生成部分答案
        """
        source_block = self._format_sources(state.all_sources[:20])  # 限制上下文长度

        prompt = f"""You are a research synthesizer. Based on the sources below, provide a partial synthesis addressing the research question.

## Research Question
{state.question}

## Sub-questions being investigated
{self._format_sub_questions(state.sub_questions)}

## Retrieved Sources
{source_block}

## Instructions
1. Synthesize what the sources tell us about each sub-question
2. For each sub-question, indicate if it's adequately answered or needs more information
3. Be specific about which sources support which claims [N]
4. Identify any contradictions or gaps

## Output
Provide a structured partial synthesis (500-1500 words)."""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=4000,
        )

        partial_answer = response.choices[0].message.content
        state.partial_answers.append(partial_answer)

        # 标记已解决的子问题
        for sq in state.sub_questions:
            if sq.text.lower() in partial_answer.lower() and len(sq.sources) >= 2:
                sq.resolved = True

        return state

    async def _identify_gaps(self, state: ResearchState) -> ResearchState:
        """
        Phase 4: 识别知识缺口
        """
        if not state.partial_answers:
            return state

        latest_synthesis = state.partial_answers[-1]

        prompt = f"""You are a research gap analyzer. Based on the current synthesis, identify what information is still missing.

## Research Question
{state.question}

## Current Synthesis
{latest_synthesis}

## Instructions
Identify 0-3 knowledge gaps that need to be filled. For each gap:
1. Describe what information is missing
2. Suggest 1-2 specific search queries to find it

If the synthesis is adequate, return an empty list.

## Output Format (JSON)
{{
  "gaps": [
    {{
      "id": "gap1",
      "description": "Missing information about X",
      "suggested_queries": ["specific query about X", "another query for X"]
    }}
  ],
  "is_sufficient": false
}}

Output ONLY the JSON."""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000,
        )

        try:
            content = response.choices[0].message.content
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                import json
                data = json.loads(json_match.group())

                # 标记旧的缺口为已填补
                for gap in state.knowledge_gaps:
                    gap.filled = True

                # 添加新的缺口
                for gap_data in data.get("gaps", []):
                    state.knowledge_gaps.append(KnowledgeGap(
                        id=gap_data.get("id", f"gap{len(state.knowledge_gaps)+1}"),
                        description=gap_data.get("description", ""),
                        suggested_queries=gap_data.get("suggested_queries", []),
                    ))
        except Exception:
            pass

        return state

    def _is_sufficient(self, state: ResearchState) -> bool:
        """
        检查当前信息是否足够
        """
        # 所有子问题都已解决
        all_resolved = all(sq.resolved for sq in state.sub_questions)

        # 没有未填补的知识缺口
        no_gaps = all(gap.filled for gap in state.knowledge_gaps)

        # 有足够的来源
        enough_sources = len(state.all_sources) >= 5

        return (all_resolved or no_gaps) and enough_sources

    async def _final_synthesis(self, state: ResearchState) -> ResearchState:
        """
        Phase 7: 最终综合
        """
        source_block = self._format_sources(state.all_sources[:25])

        # 使用完整的 synthesis prompt
        from synthesizer import SYNTHESIS_SYSTEM_PROMPT

        prompt = f"""## Research Question
{state.question}

## Retrieved Sources
{source_block}

## Research Process Summary
- Decomposed into {len(state.sub_questions)} sub-questions
- Conducted {state.iteration} search iterations
- Collected {len(state.all_sources)} sources
- Identified and addressed {len(state.knowledge_gaps)} knowledge gaps

## Partial Syntheses from Earlier Iterations
{self._format_partial_answers(state.partial_answers[-2:])}

## Instructions
Produce the FINAL comprehensive research answer. Follow ALL requirements in your system prompt.
Integrate insights from all iterations. This is the definitive answer."""

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYNTHESIS_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=8000,
        )

        state.final_answer = response.choices[0].message.content
        return state

    # ─── Helpers ─────────────────────────────────────────────────

    def _format_sources(self, sources: list[RetrievedSource]) -> str:
        """格式化来源列表"""
        lines = []
        for i, src in enumerate(sources):
            trust = getattr(src, "trust_level", "unknown") or "unknown"
            authors = ", ".join(src.authors[:3]) if getattr(src, "authors", None) else "Unknown"
            year = getattr(src, "year", None) or "n.d."
            cited = getattr(src, "cited_by", None)
            cited_str = f"Cited by: {cited}" if cited else ""

            lines.append(
                f"[{i+1}] <{trust.upper()}>\n"
                f"    Title: {src.title}\n"
                f"    Authors: {authors} | Year: {year} | {cited_str}\n"
                f"    Excerpt: {src.snippet[:300]}\n"
            )
        return "\n".join(lines)

    def _format_sub_questions(self, sub_questions: list[SubQuestion]) -> str:
        """格式化子问题列表"""
        lines = []
        for sq in sub_questions:
            status = "✓" if sq.resolved else "○"
            lines.append(f"{status} [{sq.id}] (P{sq.priority}) {sq.text}")
        return "\n".join(lines)

    def _format_partial_answers(self, answers: list[str]) -> str:
        """格式化部分答案"""
        if not answers:
            return "(No prior iterations)"
        return "\n\n---\n\n".join(answers)

    def _extract_citations(
        self, answer: str, sources: list[RetrievedSource]
    ) -> list[Citation]:
        """从答案中提取引用"""
        citations = []
        refs = re.findall(r'\[(\d+(?:[,-]\d+)*)\]', answer)

        seen_ids = set()
        for ref_str in refs:
            for part in ref_str.split(','):
                part = part.strip()
                if '-' in part:
                    start, end = part.split('-')
                    nums = range(int(start), int(end) + 1)
                else:
                    nums = [int(part)]

                for num in nums:
                    idx = num - 1
                    if 0 <= idx < len(sources) and idx not in seen_ids:
                        seen_ids.add(idx)
                        src = sources[idx]
                        citations.append(Citation(
                            source_id=f"src_{idx}",
                            source_url=src.url,
                            source_title=src.title,
                            cited_text="",
                            citation_token=f"[{num}]",
                            trust_level=getattr(src, 'trust_level', 'unknown'),
                        ))

        return citations
