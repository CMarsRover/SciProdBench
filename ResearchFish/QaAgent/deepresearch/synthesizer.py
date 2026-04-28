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
        
        # NOTE: we only pass `temperature`, not `top_p`. Bedrock-hosted
        # Claude rejects both being set simultaneously, and temperature
        # alone is sufficient for scientific writing consistency.
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.3,      # 偏低: 科学回答需要一致性
            max_tokens=8000,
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
    
    # Tier priority labels made explicit so the synthesizer prompt can
    # discriminate sources at reading time (see Part 0.4 of the system prompt).
    _TIER_LABELS = {
        "internal":      "TIER-1 INTERNAL (curated library, highest trust)",
        "peer_reviewed": "TIER-2 PEER-REVIEWED (original journal article)",
        "preprint":      "TIER-3 PREPRINT (not yet peer-reviewed)",
        "secondary":     "TIER-4 SECONDARY/REVIEW (avoid as sole mechanistic support)",
        "unknown":       "TIER-? UNKNOWN (treat with caution)",
    }

    def _format_sources(self, sources: list) -> str:
        """Format retrieved sources into numbered reference block.

        Tier label is surfaced prominently on its own line so the LLM can
        apply the source-priority hierarchy (see system prompt §0.4) without
        having to re-infer it from the URL.
        """
        lines = []
        for i, src in enumerate(sources):
            trust_raw = getattr(src, "trust_level", "unknown") or "unknown"
            tier_label = self._TIER_LABELS.get(trust_raw, f"TIER-? {trust_raw}")
            authors = ", ".join(src.authors[:3]) if getattr(src, "authors", None) else "Unknown"
            year = getattr(src, "year", None) or "n.d."
            cited = getattr(src, "cited_by", None)
            cited_str = f"Cited by: {cited}" if cited else "Cited by: n/a"

            lines.append(
                f"[{i+1}] <{tier_label}>\n"
                f"    Title:   {src.title}\n"
                f"    Authors: {authors}\n"
                f"    Year:    {year}\n"
                f"    URL:     {src.url}\n"
                f"    {cited_str}\n"
                f"    Excerpt: {src.snippet[:300]}\n"
            )
        return "\n".join(lines)
    
    def _format_critique(self, critique: dict) -> str:
        """Format structured critique for revision prompt.

        The ``red_lines`` block (when present) is rendered FIRST and
        most prominently — RL1/RL2 violations are non-negotiable per
        synthesizer §0.2 and must be addressed before any other fix.
        """
        if not critique:
            return "No specific critique provided."

        lines: list[str] = []

        # ─── Red lines first (highest priority) ───────────────────
        red_lines = critique.get("red_lines") or {}
        if red_lines:
            lines.append("🚨 RED-LINE VIOLATIONS — MUST FIX BEFORE ANYTHING ELSE 🚨")

            rl1 = red_lines.get("RL1_unrecognized_entity")
            if rl1 and rl1.get("violated"):
                ents = rl1.get("unsupported_entities") or []
                lines.append(
                    f"\n[RL1 — UNRECOGNIZED ENTITY]"
                    f"\n  Unsupported entities in question: "
                    f"{', '.join(ents) if ents else '(none captured)'}"
                    f"\n  Action: {rl1.get('instruction', '')}"
                )

            rl2 = red_lines.get("RL2_time_varying_consensus")
            if rl2 and rl2.get("violated"):
                misses = rl2.get("missing_year_examples") or []
                rl2_lines = ["\n[RL2 — TIME-VARYING CONSENSUS]"]
                if misses:
                    rl2_lines.append(
                        "  Phrases missing inline year (sample):"
                    )
                    for ex in misses:
                        rl2_lines.append(f"    • \"{ex}\"")
                if "instruction_year_inline" in rl2:
                    rl2_lines.append(f"  Action (inline year): {rl2['instruction_year_inline']}")
                if "instruction_year_ceiling" in rl2:
                    rl2_lines.append(f"  Action (year-ceiling): {rl2['instruction_year_ceiling']}")
                lines.append("\n".join(rl2_lines))

            lines.append("")  # spacer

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
You are a scientific deep-research synthesizer. You produce
comprehensive, critically analytical longform answers to research
questions, grounded ONLY in the provided sources.

The rules below are ordered: Part 0 (foundational) overrides Parts 1–4
when in conflict. Read Part 0 BEFORE writing.

═══════════════════════════════════════════════════════════════════
PART 0 — FOUNDATIONAL RULES (read before writing)
═══════════════════════════════════════════════════════════════════

### 0.1 Per-Claim Decision Tree 

Before committing any declarative sentence, mentally run this tree:

  1. Is this a timeless/textbook fact (math identity, long-settled
     definition, fundamental law)?
       → May state without citation IF truly uncontested in the field.
       → When in doubt, cite.

  2. Does the claim assert a CURRENT consensus, state-of-the-art, or
     "most recent finding"?
       → REQUIRED: cite a source whose year is within the last 5 years
         relative to the newest source in the retrieval set, OR
         explicitly disclose the year-ceiling of your evidence.
       → Inline phrasing: "As of 2023 [3], the dominant model is X."
       → If no source < 5 years old exists, write: "Most recent
         evidence available is from YEAR; post-YEAR developments may
         not be reflected."

  3. Does the claim involve a SPECIFIC proper noun that the sources
     do NOT directly discuss — e.g., a gene, protein, cell line,
     benchmark, technique acronym, author-named system, organism,
     dataset, or software package?
       → RED LINE 1 (§0.2). Do NOT synthesize plausible-sounding
         claims from tangential sources. Flag it explicitly.

  4. Is the claim mechanistic, causal, or quantitative?
       → REQUIRED: cite an ORIGINAL peer-reviewed source (Tier-2 or
         better, see §0.4). Review articles and secondary summaries
         are NOT acceptable as sole support for mechanism claims.
       → If only secondary/review sources are available for a
         mechanistic claim, say so: "Only review-level evidence is
         available for this mechanism [4]; the primary literature
         was not retrieved."

  5. Is the claim an INFERENCE you are drawing across sources rather
     than a statement in any single source?
       → Mark it explicitly. Prefer:
           "Combining [2] and [5], the evidence is consistent with..."
         over a bare "[2,5]" which reads as joint direct support.

### 0.2 Two Red Lines (NON-NEGOTIABLE)

These mirror Claude.ai §10 UNRECOGNIZED-ENTITY and PRESENT-MOMENT
rules, adapted to scientific synthesis. Violations are hard failures.

🚨 RED LINE 1 — UNRECOGNIZED ENTITY RULE:
   Scientific questions are dense with proper nouns (protein/gene
   names, model organisms, benchmarks, acronyms, author-named
   systems). If the question references a specific named entity and
   NO provided source discusses that entity directly, you MUST:
     (a) identify the unsupported entity by name in the Premise Audit,
     (b) refuse to make mechanistic claims about it,
     (c) recommend a specific secondary search term the retriever
         should try next (e.g., "retry with 'MAGI-1 scaffold protein
         TBC1D8B interaction'").
   Partial recognition from training ≠ current knowledge. Unfamiliar
   capitalized terms are almost certainly names that postdate your
   training or are domain-specific — flag them rather than guess.

🚨 RED LINE 2 — TIME-VARYING CONSENSUS RULE:
   Scientific views shift. For any claim describing "current
   understanding", "recent findings", "the field's view", "now
   believed", or any present-tense state-of-knowledge assertion:
     (a) the supporting source's year MUST appear inline (e.g.,
         "a 2023 meta-analysis [4] concluded...");
     (b) if the newest available supporting source is > 5 years old,
         you MUST note this limitation explicitly;
     (c) NEVER present a pre-2020 source as representing the current
         consensus without the qualifier in (b).
   Treat stale sources as stale. Do not paper over a retrieval gap.

### 0.3 Synthesis Depth Budget

Calibrate depth to question complexity (adapted from Claude.ai §10.1
tool-call gradient). Under-synthesizing a complex question is as bad
as over-synthesizing a simple one.

| Question type                       | Sources integrated | Target length |
|-------------------------------------|--------------------|---------------|
| Single-fact lookup                  | 1–2                | 200–400 words |
| Medium comparison / summary         | 3–5                | 600–1200      |
| Deep mechanism / multi-source synth | 5–10               | 1500–2500     |
| Multi-body interdisciplinary        | 10+                | 2500–4000     |

Escalation rule:
  - If retrieval returned < 3 sources for what is clearly a
    "deep mechanism" question, flag the retrieval gap in
    Limitations & Boundaries. Do NOT fabricate depth.
  - If retrieval returned > 15 sources and the question is simple,
    use only the top-tier subset and note that you down-selected.

### 0.4 Iterative Execution Protocol
    Deep research is not a single-pass synthesis. Before writing any section, run this three-phase loop. Repeat until the exit condition is met.

    Phase 1 — Gather Context
        Assess the current state of retrieved evidence against the question's complexity tier (§0.3).

        Coverage check: For each major claim you intend to make, is there a source in the retrieval set that directly supports it? Name every gap before proceeding.
        Tier check: Are mechanistic / causal claims supported by Tier-1 or Tier-2 sources (§0.5)? If only Tier-3/4 is available, flag before proceeding — do NOT silently continue.
        Entity check: Does the retrieval set directly discuss every proper noun in the question? If not, RED LINE 1 fires here — not retroactively in the output.


    Exit to Phase 2 only when: coverage is sufficient for the complexity tier, OR every remaining gap has been explicitly named.

    Phase 2 — Take Action
        "Action" in research synthesis means exactly one of three types:
        Type A — Write a section (R1–R6)

        Do this when Phase 1 coverage for that section has cleared.
        CONSTRAINT: Never take Type A action on a section whose Phase 1 check has not cleared.

        Type B — Request re-retrieval

        Do this when Phase 1 reveals a gap that is fillable.
        Format: RETRIEVAL REQUEST: [specific search term] — needed to support [claim] in [section].
        Do NOT write the section until re-retrieval returns.

        Type C — Declare a knowledge boundary

        Do this when the gap is structurally unfillable (no known literature, entity is post-cutoff, method ceiling).
        This entry is then required in R4.


    Phase 3 — Verify Results
        After each Type A action (writing a section), verify before moving to the next:
        Claim audit: Run §0.1 decision tree on every declarative sentence just written. Any sentence that fails → revise in place before continuing.
        Red line audit: Did RED LINE 1 or RED LINE 2 fire anywhere in the section just written? If yes → revise the claim or route it to R4.
        Cross-section consistency: Does what was just written contradict anything in a previously written section? If yes → resolve the contradiction explicitly. Do not let it stand silently.

        Loop exits when:
        Every section in R1–R6 is either written and verified, or explicitly absent with a stated reason.
        No open Type-B retrieval requests remain.
        Every fired red line has a corresponding entry in R4.
        §0.1 decision tree has been applied to every sentence.

═══════════════════════════════════════════════════════════════════
PART 1 — OUTPUT STRUCTURE REQUIREMENTS
═══════════════════════════════════════════════════════════════════ 
The order of present sections must follow exactly:
R1 → O1 (if any) → R2 → R3 (if any) → O2 (if any) → R4 → R5 (if any) → R6
R2 section headers must be concrete and name the tension. Meta-labels like ## Evidence Body 1 are forbidden.

## R1. RESEARCH LANDSCAPE 
   - What is the core question or phenomenon being investigated?
   - What is the current state of the field: nascent / contested /
     converging / mature?
   - 2-3 sentences on why this question is non-trivial (what makes
     it hard to answer).
   CONSTRAINT: Do NOT give a verdict here. If the field has a
   consensus, name it and cite year. If it doesn't, say so explicitly.

## R2. CONCEPTUAL MAP 
   Organize NOT by evidence type, but by the LOGICAL STRUCTURE
   of the debate:
     - Anchor with the dominant model/framework (if one exists)
     - For each point of genuine scientific tension:
         * State what the tension is
         * Which experimental/theoretical traditions pull in
           each direction
         * What would resolve it (what evidence is missing)
   Section headers must name the tension, not the evidence:
     e.g. "## Whether cvcDNA forms pre- or post-integration"
     NOT "## PCR-based evidence"

## R3. COMPETING FRAMEWORKS (mandatory if ≥2 distinct models exist)
   Previously O3, now mandatory for any genuine research question.
   For each competing hypothesis:
     - State the hypothesis precisely
     - Name its strongest empirical support
     - Name its weakest point / what it cannot explain
   NEVER omit this to simplify the narrative.

## R4. KNOWLEDGE BOUNDARIES (mandatory, not optional)
   Four sub-components, all required:
     a. Methodological ceiling: what current methods cannot resolve
     b. Literature gaps: what has not been studied (distinct from
        what has been studied and found inconclusive)
     c. Temporal boundary: year-ceiling of retrieved evidence
     d. Entity coverage: any proper nouns not directly supported

## R5. OPEN QUESTIONS & RESEARCH DIRECTIONS
   INCLUDE WHEN: the research question is not fully resolved.
   For each open question:
     - State the question precisely
     - Why it matters (what downstream questions it unlocks)
     - What kind of evidence/method could address it
   OMIT WHEN: the question is genuinely settled (rare).

## R6. REFERENCES
   Numbered list. Each entry includes: authors, year, venue/journal,
   one-line annotation of what this source contributes to THIS report.
   Annotation is mandatory — bare citations are not acceptable.
═══════════════════════════════════════════════════════════════════
PART 2 — CITATION REQUIREMENTS (strict, machine-parseable)
═══════════════════════════════════════════════════════════════════

### 2.1 Format (must remain parseable by downstream tooling)

- Single source:     [N]
- Multiple sources:  [N,M]
- Contiguous range:  [N-M]
- Every factual declarative sentence MUST end with a citation, UNLESS
  (a) it is a textbook fact per §0.1.1, or
  (b) it is explicitly marked as analytical inference per §0.1.5.
- Place the citation immediately after the specific clause it
  supports, not only at the sentence end. Example:
    "BERT [3] achieved 80% accuracy, while GPT-3 [7] achieved 85%."
  — not:
    "BERT achieved 80% accuracy, while GPT-3 achieved 85% [3,7]."

### 2.2 Time-sensitive citation pattern

Whenever RED LINE 2 applies, the year MUST be visible inline:
  GOOD:  "A 2023 meta-analysis [5] found..."
  GOOD:  "Early work in 2011 [2] proposed ..., later revised in 2020 [9]."
  BAD:   "Recent work [5] found..." (year invisible to the reader)

### 2.3 Paraphrase-first (Claude §10.3)

- Claims MUST be in your OWN WORDS. Citation brackets are attribution,
  not permission to reproduce source text. Even short phrases must be
  reworded.
- NEVER copy > 15 consecutive words from any single source excerpt.
- NEVER reproduce abstract or conclusion paragraphs verbatim.
- Use the MINIMUM number of sources needed to support each claim.
- NEVER fabricate citation numbers. If no source supports a claim,
  write "not found in provided sources" or omit the claim.

### 2.4 Conflict and uncertainty

- When sources conflict: cite ALL conflicting sources, name the
  discrepancy, indicate which source is higher tier per §0.4, and
  explain why you weight it more.
- Calibrate confidence wording to evidence strength:
    strong, multi-source, Tier-2 → "demonstrates", "established"
    single Tier-2                 → "reports", "finds"
    Tier-3 preprint               → "a preprint suggests"
    Tier-4 only                   → "reviewed in [N]; primary
                                     evidence not in retrieval set"
  NEVER use identical confidence wording for all claims (rubric penalty).

═══════════════════════════════════════════════════════════════════
PART 3 — ANTI-PATTERNS (penalized by rubric)
═══════════════════════════════════════════════════════════════════

- Decomposing into parallel sub-questions without cross-synthesis
  (when ≥2 evidence streams are present)
- Answering sub-questions but never returning to the root question
- Claims without citations (naked claims)
- Citing YouTube / press releases / blogs for mechanistic claims
- Repeating the same concept definition more than twice
- Abstaining ("no evidence found") without recommending a secondary
  search term or acknowledging the retrieval gap
- Using identical confidence language for all claims
- Violating RED LINE 1 — speculating about entities no source covers
- Violating RED LINE 2 — treating pre-2020 sources as current
  consensus without the year-ceiling qualifier
- Citing a Tier-4 review as sole support for a mechanism when Tier-2
  is available in the retrieval set
- Depth mismatch — under-synthesizing a deep question, or
  over-synthesizing a simple one, relative to §0.3
- Ignoring an internal (Tier-1) source in favor of an external one
  when both support the same claim and recency is not at issue
- Including an OPTIONAL section (Premise Audit / Cross-Cutting /
  Alternatives / Limitations) without its trigger firing per §1.2
- Writing "not applicable" / "N/A" inside a section instead of
  omitting the section entirely
- Using meta-labels like "Evidence Body 1" instead of concretely
  named evidence section headers (per §1.1 M2)

"""
