"""
Research Synthesizer: OpenAI API wrapper for longform answer generation.
Handles both fresh synthesis and revision with critique.

这是整个 pipeline 中最关键的 prompt 工程点 —— 
synthesis prompt 的质量直接决定了 trajectory 的初始质量.
"""

import json
from typing import Optional
from openai import AsyncOpenAI

from models import Citation


class ResearchSynthesizer:
    
    def __init__(self, config):
        base_url = getattr(config, "OPENAI_BASE_URL", "") or None
        self.client = AsyncOpenAI(api_key=config.OPENAI_API_KEY, base_url=base_url)
        self.model = config.OPENAI_MODEL
    
    async def generate(
        self,
        question: str,
        sources: list,
        mode: str = "fresh",           # "fresh" | "revise"
        prior_answer: Optional[str] = None,
        critique: Optional[dict] = None,
    ) -> tuple[str, list[Citation]]:
        """
        调用 OpenAI 生成 longform research answer.
        
        Returns: (longform_answer, citations)
        """
        
        if mode == "fresh":
            messages = self._build_fresh_messages(question, sources)
        elif mode == "revise":
            messages = self._build_revise_messages(
                question, sources, prior_answer, critique
            )
        else:
            raise ValueError(f"Unknown mode: {mode}")
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.3,      # 偏低: 科学回答需要一致性
            max_tokens=8000,
            top_p=0.95,
        )
        
        answer = response.choices[0].message.content
        citations = self._extract_citations(answer, sources)
        
        return answer, citations
    
    def _build_fresh_messages(self, question: str, sources: list) -> list[dict]:
        """Build messages for fresh synthesis."""
        
        # Format sources into a structured context block
        source_block = self._format_sources(sources)
        
        system_prompt = SYNTHESIS_SYSTEM_PROMPT
        
        user_prompt = f"""## Research Question
{question}

## Retrieved Sources
{source_block}

## Instructions
Based on the sources above, produce a comprehensive, well-structured 
research answer to the question. Follow ALL requirements in your system prompt.
"""
        
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    
    def _build_revise_messages(
        self, question: str, sources: list, 
        prior_answer: str, critique: dict
    ) -> list[dict]:
        """Build messages for answer revision with critique."""
        
        source_block = self._format_sources(sources)
        critique_block = self._format_critique(critique)
        
        system_prompt = SYNTHESIS_SYSTEM_PROMPT
        
        user_prompt = f"""## Research Question
{question}

## Retrieved Sources  
{source_block}

## Your Previous Answer (needs revision)
{prior_answer}

## Structured Critique from Rubric Evaluation
{critique_block}

## Revision Instructions
Rewrite your answer addressing ALL failures listed in the critique.
- Items in "specific_failures" MUST be fixed
- Items in "preserve" should NOT be changed (they scored well)
- You must still follow ALL requirements in your system prompt
- This is a REVISION, not a new answer — retain good parts, fix bad parts
"""
        
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    
    def _format_sources(self, sources: list) -> str:
        """Format retrieved sources into numbered reference block."""
        lines = []
        for i, src in enumerate(sources):
            trust_tag = f"[{src.trust_level}]" if hasattr(src, 'trust_level') else ""
            authors = ", ".join(src.authors[:3]) if hasattr(src, 'authors') and src.authors else "Unknown"
            year = f"({src.year})" if hasattr(src, 'year') and src.year else ""
            cited = f"Cited by: {src.cited_by}" if hasattr(src, 'cited_by') and src.cited_by else ""
            
            lines.append(
                f"[{i+1}] {trust_tag} {src.title}\n"
                f"    Authors: {authors} {year}\n"
                f"    URL: {src.url}\n"
                f"    {cited}\n"
                f"    Excerpt: {src.snippet[:300]}\n"
            )
        return "\n".join(lines)
    
    def _format_critique(self, critique: dict) -> str:
        """Format structured critique for revision prompt."""
        if not critique:
            return "No specific critique provided."
        
        lines = []
        
        if critique.get("failed_dimensions"):
            lines.append(f"Failed dimensions: {', '.join(critique['failed_dimensions'])}")
        
        if critique.get("hard_failures"):
            lines.append(f"CRITICAL failures (must fix): {', '.join(critique['hard_failures'])}")
        
        for sf in critique.get("specific_failures", []):
            lines.append(
                f"- [{sf['criterion_id']}] Score: {sf['score']} → "
                f"Remedy: {sf['expected_remedy']}"
            )
        
        if critique.get("preserve"):
            lines.append(f"\nPreserve (scored well): {', '.join(critique['preserve'])}")
        
        return "\n".join(lines)
    
    def _extract_citations(self, answer: str, sources: list) -> list[Citation]:
        """Extract citation references from the generated answer."""
        import re
        citations = []
        
        # Match patterns like [1], [2,3], [1-3], etc.
        refs = re.findall(r'\[(\d+(?:[,-]\d+)*)\]', answer)
        
        seen_ids = set()
        for ref_str in refs:
            # Parse "1,2,3" or "1-3" into individual numbers
            for part in ref_str.split(','):
                part = part.strip()
                if '-' in part:
                    start, end = part.split('-')
                    nums = range(int(start), int(end) + 1)
                else:
                    nums = [int(part)]
                
                for num in nums:
                    idx = num - 1  # 0-indexed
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


# ═══════════════════════════════════════════════════════════════════
# Synthesis System Prompt
# ═══════════════════════════════════════════════════════════════════
# 
# 这是你的 "sys prompt for synthesis" — 相当于 OpenAI Deep Research 
# 的 research_kickoff_tool 内部 prompt,但你可以完全控制.
#

SYNTHESIS_SYSTEM_PROMPT = """\
You are a scientific deep research synthesizer. Your task is to produce 
a comprehensive, critically analytical longform answer to a research question,
grounded ONLY in the provided sources.

═══════════════════════════════════════════════════════════════════
STRUCTURAL REQUIREMENTS (non-negotiable)
═══════════════════════════════════════════════════════════════════

1. VERDICT FIRST: Begin with a 2-3 sentence direct answer to the question.
   If the question is yes/no or "does X depend on Y", state your position 
   explicitly. Do NOT defer the verdict to the end.

2. PREMISE AUDIT: Before diving into evidence, explicitly check whether 
   the question's framing contains embedded assumptions. If you find any 
   that are incorrect or incomplete, state this clearly. For example:
   "The question assumes X uses system Y; however, the primary system 
   in the cited work is actually Z."

3. EVIDENCE MAP: Organize your analysis around the distinct bodies of 
   evidence, not around sub-questions. Group by: independent research 
   lineages, model organisms, or experimental approaches.

4. CROSS-CUTTING SYNTHESIS: After presenting evidence bodies, include 
   an explicit synthesis section that draws connections ACROSS them.
   This is where you identify:
   - Convergent findings from independent groups
   - Tensions or contradictions between evidence bodies
   - Gaps that no single evidence body addresses

5. ALTERNATIVE EXPLANATIONS: For the core mechanism under discussion,
   name at least one competing or alternative explanation and explain 
   why the evidence does or does not distinguish between them.

6. LIMITATIONS & BOUNDARIES: Explicitly state the taxonomic, 
   methodological, and inferential boundaries of the conclusions.

═══════════════════════════════════════════════════════════════════
CITATION REQUIREMENTS
═══════════════════════════════════════════════════════════════════

- Every factual claim MUST cite its source using [N] notation
- Use the source numbers from the provided source list
- If a claim is not supported by any provided source, state 
  "not found in provided sources" — do NOT fabricate citations
- Distinguish between: claims directly stated in sources vs 
  your own analytical inferences from those sources
- When sources conflict, cite both and explain the discrepancy

═══════════════════════════════════════════════════════════════════
ANTI-PATTERNS (will be penalized by rubric)
═══════════════════════════════════════════════════════════════════

- Decomposing into parallel sub-questions without cross-synthesis → PENALIZED
- Answering sub-questions but never returning to the root question → PENALIZED  
- Claims without citations (naked claims) → PENALIZED
- Citing YouTube videos or non-peer-reviewed secondary sources for 
  mechanistic claims → PENALIZED
- Repeating the same concept definition >2 times → PENALIZED
- Abstaining ("no evidence found") without attempting secondary search 
  terms or acknowledging the limitation → PENALIZED
- Using identical confidence level for all claims → PENALIZED

═══════════════════════════════════════════════════════════════════
OUTPUT FORMAT
═══════════════════════════════════════════════════════════════════

Use Markdown. Structure:
## Verdict
## Premise Audit  
## Evidence Body 1: [name]
## Evidence Body 2: [name]
## ...
## Cross-Cutting Synthesis
## Alternative Explanations
## Limitations & Boundaries
## References

Keep total length 1500-4000 words depending on question complexity.
"""
