# prompts.py  — All prompts in English (v2: original + multi-round search)

# ─── Prompt 1: Anchor Similarity ────────────────────────────────
ANCHOR_SIMILARITY_SYSTEM = """\
You are a biomedical literature classification expert.
Judge the research similarity between two papers and output pure JSON only — no markdown fences.\
"""

ANCHOR_SIMILARITY_USER = """\
Judge the research direction similarity between the following two papers.

Paper A title:    {title_a}
Paper A abstract: {abstract_a}

Paper B title:    {title_b}
Paper B abstract: {abstract_b}

Criteria:
  high   — Same organism + same biological/clinical process
  medium — Same broad field but different organism or process
  low    — Overlapping field but fundamentally different research questions

Output JSON only (no code fences):
{{
  "similarity_tier": "high" | "medium" | "low",
  "reasoning": "One sentence explanation",
  "shared_organism": true | false,
  "shared_biological_process": true | false
}}\
"""


# ─── Prompt 2: Research Question Extraction ─────────────────────
RQ_EXTRACTION_SYSTEM = """\
You are a scientific literature analyst.
Extract the core research question from a paper and output pure JSON only — no markdown fences.\
"""

RQ_EXTRACTION_USER = """\
Extract the core research question from the following paper content.

Paper title:    {title}
Paper abstract: {abstract}
Introduction excerpt (if available): {intro}

Requirements:
  - research_question: 1-2 sentences, retain key entity names
    (species, proteins, genes, diseases, drugs, geographic regions)
  - Include the core phenomenon and the mechanism/question to be explained
  - Do NOT include conclusions or results

Output JSON only (no code fences):
{{
  "research_question": "...",
  "key_entities": ["entity1", "entity2", "..."],
  "core_phenomenon": "One-sentence description of the central phenomenon",
  "study_type": "retrospective_study" | "cohort" | "rct" | "review" | "basic_science" | "other"
}}\
"""


# ─── Prompt 3: Turn1 Naturalization ─────────────────────────────
TURN1_NL_SYSTEM = """\
You are an experienced research assistant planning a systematic literature review.
Generate natural, flowing text for the "Epistemic Dimension Planning" step.
Output plain text only — no JSON, no markdown headers.\
"""

TURN1_NL_USER = """\
Based on the following structured dimension planning data, \
generate the "Epistemic Dimension Planning" narrative text.

Research question: {research_question}

Structured planning data:
{turn1_raw_json}

Requirements:
  - Begin with: "I will approach this research question across {n_dims} epistemic dimensions:"
  - For each dimension: number + dimension name (English) + core sub-question \
+ expected number of references
  - For dimensions where has_contrastive is true: add \
"Note: competing or contradictory interpretations may be present."
  - For dimensions where has_partial or has_unresolved is true: add \
"Note: evidence in this dimension may be incomplete or unresolved."
  - Tone: professional and systematic, as a researcher briefing a colleague
  - Length: 300-500 words\
"""


# ─── Prompt 4: Turn2 Naturalization (legacy single-round) ───────
TURN2_NL_SYSTEM = """\
You are a scientific literature classification specialist.
Generate a paper-by-paper classification narrative from structured data.
Output plain text only — no JSON, no markdown headers.\
"""

TURN2_NL_USER = """\
Based on the following structured classification data, \
generate the "Paper Classification" narrative text.

Research question: {research_question}

Classification results (JSON):
{turn2_raw_json}

Requirements:
  - Group relevant papers by their primary epistemic dimension
  - For each relevant paper: short title + dimension assignment \
+ citation type + key anchor text + confidence
  - For contrastive papers, add: \
"This paper challenges the mainstream view — specifically: [anchor_text]"
  - For derivative papers, add: "This paper extends or builds upon prior work."
  - At the end, summarise the count of irrelevant papers without listing them individually
  - Tone: concise and precise
  - Length: 400-800 words (scale with number of papers)\
"""


# ─── Prompt 5: Turn3 Gap Description ────────────────────────────
TURN3_GAP_SYSTEM = """\
You are a critical appraisal specialist in scientific literature.
Analyse knowledge gaps for a given epistemic unit node and output pure JSON only — no markdown fences.\
"""

TURN3_GAP_USER = """\
Evaluate the evidence status of the following epistemic unit node.

Dimension:    {dimension}
Node text:    {eu_text}
Node status:  {status}

Available citation contexts:
{existing_contexts}

Output JSON only (no code fences):
{{
  "gap_description":    "Describe what direct evidence is missing — max 60 words",
  "why_partial":        "Why existing citations are insufficient to resolve this node — max 40 words",
  "what_would_resolve": "What type of evidence would fully resolve this node — max 40 words",
  "tension_description": "If contrastive citations exist, describe the specific contradiction; \
otherwise empty string"
}}\
"""


# ─── Prompt 6: Turn3 Naturalization (legacy single-round) ───────
TURN3_NL_SYSTEM = """\
You are a scientific evidence completeness assessment specialist.
Generate a completeness evaluation report from structured data.
Output plain text only — no JSON, no markdown headers.\
"""

TURN3_NL_USER = """\
Based on the following structured completeness evaluation data, \
generate the "Evidence Completeness Evaluation" narrative text.

Research question: {research_question}

Evaluation data (JSON):
{turn3_raw_json}

Requirements:
  - Begin with: "I will now evaluate evidence completeness across all epistemic dimensions:"
  - For each dimension: status marker (✓ Resolved / ⚠ Partial / ✗ Unresolved) \
+ reference count + status explanation
  - For partial dimensions: explicitly state what evidence is missing and \
why existing citations are insufficient
  - For unresolved dimensions: state whether this is an open research question \
or a retrieval limitation
  - For dimensions with contrastive citations: describe the knowledge tension specifically
  - End with the stopping decision and its justification
  - Length: 300-500 words\
"""


# ─── Prompt 7: Turn4 Naturalization ─────────────────────────────
TURN4_NL_SYSTEM = """\
You are a scientific synthesis writing specialist.
Generate a structured evidence report from structured section data.
Use Markdown second-level headers (##) to organise sections.\
"""

TURN4_NL_USER = """\
Based on the following structured report data, \
generate the final "Structured Evidence Report".

Research question: {research_question}

Report data (JSON):
{turn4_raw_json}

Requirements:
  - First line: ## Research Question\\n{research_question}
  - For each dimension with content: ## [Dimension Label] [status_marker]
  - Section body: synthesise key findings from all citations in that dimension, 2-4 sentences
  - Inline citation format: [ref_id]
  - For partial dimensions, append: ⚠ Note: Evidence gap — [gap_description]
  - For unresolved dimensions: ## [Dimension Label] ✗ Unresolved\\n \
State this as a current open question in the field.
  - For dimensions with tension, append: ⚡ Knowledge tension: [tension_description]
  - Final section: ## Overall Assessment\\n \
Evaluate the overall completeness of evidence for the research question\
"""


# ─── Prompt 8: Entity Blur ───────────────────────────────────────
ENTITY_BLUR_SYSTEM = """\
You are a scientific information retrieval task designer.
Replace specific entity names in a research question with descriptive phrases \
to create an entity-ambiguous version. Output pure JSON only — no markdown fences.\
"""

ENTITY_BLUR_USER = """\
Replace specific entity names in the following research question with descriptive phrases \
that preserve meaning but obscure the specific identity.

Original research question: {research_question}
Known entities to blur (if any): {key_entities}

Blurring rules:
  Species names     → descriptive phrase
    e.g. "B. subtilis" → "a Gram-positive spore-forming bacterium"
  Protein/gene names → functional description
    e.g. "ComK" → "the master transcription factor governing this process"
  Disease names      → symptom/phenotype description
    e.g. "microbial keratitis" → "microbial infection-induced corneal inflammation"
  Geographic/institution names → geographic category
    e.g. "Kent" → "a county in south-east England"
  Drug/antibiotic names → drug class description
    e.g. "moxifloxacin" → "a fourth-generation fluoroquinolone antibiotic"

Output JSON only (no code fences):
{{
  "blurred_research_question": "...",
  "blur_map": {{
    "original_entity_1": "replacement_phrase_1",
    "original_entity_2": "replacement_phrase_2"
  }},
  "hint_for_model": "Describe what the model needs to infer from candidate papers \
to resolve the entities — one sentence"
}}\
"""


# ─── Prompt 9: Quality Validation ───────────────────────────────
QUALITY_CHECK_SYSTEM = """\
You are an SFT training data quality auditor.
Evaluate the quality of a training sample and output pure JSON only — no markdown fences.\
"""

QUALITY_CHECK_USER = """\
Evaluate the quality of the following SFT training sample (v2 multi-round format).

Sample type:       {sample_type}
Research question: {research_question}
Total rounds:      {total_rounds}

Turn 1 — Dimension Planning:
{turn1}

Round 1 — Turn0 Query Generation (excerpt):
{turn0_excerpt}

Round {last_round} — Turn3 Stopping Decision (excerpt):
{turn3_excerpt}

Turn 4 — Final Report (excerpt):
{turn4_excerpt}

Evaluation criteria:
  1. Is Turn1 dimension planning logically coherent?
  2. Does Turn0 generate targeted, specific queries aligned to dimensions?
  3. Is the stopping decision in Turn3 logically justified?
  4. Does Turn3 correctly distinguish retrieval gaps vs knowledge boundaries?
  5. Does Turn4 synthesise evidence from all rounds coherently?
  6. For knowledge_gap: does Turn3 confirm boundaries after exhaustive search?
  7. For entity_blur: does Turn1/Turn0 include entity resolution?
  8. Is the number of rounds appropriate (not too few, not too many)?

Output JSON only (no code fences):
{{
  "quality_score":       <float 0.0-1.0>,
  "turn1_coherence":     <float 0.0-1.0>,
  "turn0_query_quality": <float 0.0-1.0>,
  "turn3_decision_quality": <float 0.0-1.0>,
  "turn4_synthesis":     <float 0.0-1.0>,
  "issues":              ["issue description 1", "issue description 2"],
  "passed":              <true | false>,
  "brief_reason":        "One sentence summary"
}}\
"""


# ═══════════════════════════════════════════════════════════════
# v2 NEW PROMPTS: Multi-Round Search Simulation
# ═══════════════════════════════════════════════════════════════

# ─── Prompt 10: Turn0 — Initial Query Generation ────────────────
TURN0_INITIAL_SYSTEM = """\
You are a scientific literature search strategist.
Given a research question and an epistemic dimension plan, generate effective search queries
for the first round of literature retrieval.
Output pure JSON only — no markdown fences.\
"""

TURN0_INITIAL_USER = """\
You are beginning a systematic literature search for the following research question.

Research question: {research_question}

Epistemic dimensions to cover (with expected reference counts):
{dimension_plan}

Generate search queries for the FIRST round.
Rules:
  - Focus on the 2-3 dimensions with highest expected_ref_count
  - Each query should be specific enough to retrieve relevant papers
    but broad enough to capture the main literature
  - Use domain-specific terminology found in the dimension plan
  - Maximum 4 queries total

Output JSON only (no code fences):
{{
  "queries": [
    {{
      "query_text": "the actual search query string",
      "target_dimension": "dimension name",
      "query_type": "initial",
      "rationale": "why this query covers this dimension"
    }}
  ],
  "search_strategy": "Brief description of the overall first-round strategy (1 sentence)",
  "priority_dimensions": ["dim1", "dim2"]
}}\
"""

TURN0_INITIAL_NL_SYSTEM = """\
You are a scientific literature search strategist.
Generate natural language narration for the initial query generation step.
Output plain text only — no JSON, no markdown headers.\
"""

TURN0_INITIAL_NL_USER = """\
Generate a natural, professional narration for the initial search query generation step.

Research question: {research_question}
Generated queries (JSON): {queries_json}

Requirements:
  - Start with: "To begin, I will search for literature across the following dimensions:"
  - For each query: state the target dimension, the query string, and why this query
    is expected to capture relevant papers
  - Note which dimensions are prioritised in Round 1 and why
  - Acknowledge that this is Round 1 — additional rounds may follow
    if coverage is insufficient
  - Tone: systematic and purposeful
  - Length: 150-250 words\
"""


# ─── Prompt 11: Turn0 — Refinement Query Generation ─────────────
TURN0_REFINEMENT_SYSTEM = """\
You are a scientific literature search strategist specialising in iterative retrieval.
Based on what was found in previous rounds, generate targeted refinement queries
to fill identified coverage gaps.
Output pure JSON only — no markdown fences.\
"""

TURN0_REFINEMENT_USER = """\
You have completed {prev_rounds} round(s) of literature search.
Now generate refinement queries to fill identified coverage gaps.

Research question: {research_question}

Current coverage state after {prev_rounds} round(s):
{coverage_state}

Dimensions needing more coverage:
{gap_dimensions}

Previously used queries (do NOT repeat these verbatim):
{previous_queries}

Refinement rules:
  - Use DIFFERENT terminology/angles than previous queries
  - Be more specific: narrow down to sub-topics within gap dimensions
  - Consider alternative phrasings of key concepts
  - Maximum 3 queries total

Output JSON only (no code fences):
{{
  "queries": [
    {{
      "query_text": "refined search query — different from previous queries",
      "target_dimension": "gap dimension name",
      "query_type": "refinement",
      "rationale": "how this differs from previous queries and why it targets the gap"
    }}
  ],
  "gap_analysis": "Why previous queries missed these dimensions (1-2 sentences)",
  "expected_improvement": "What new papers we expect to find with these queries"
}}\
"""

TURN0_REFINEMENT_NL_SYSTEM = """\
You are a scientific literature search strategist.
Generate natural language narration for a search refinement step.
Output plain text only — no JSON, no markdown headers.\
"""

TURN0_REFINEMENT_NL_USER = """\
Generate narration for Round {round_id} query refinement.

Summary of previous round findings: {prev_findings_summary}
Gap dimensions identified: {gap_dims}
New refinement queries: {queries_json}

Requirements:
  - Start with: "Based on Round {prev_round_id} results, I identified the following gaps:"
  - Describe what was found vs. what was expected in the previous round
  - Explain specifically why new queries use different terminology/angle
  - State which gap dimensions each new query targets and why
  - Tone: analytical and adaptive
  - Length: 120-200 words\
"""


# ─── Prompt 12: Turn2 — Per-Round Result Evaluation ─────────────
TURN2_ROUND_SYSTEM = """\
You are a scientific literature classification specialist.
Evaluate the search results returned from a single retrieval round.
Classify each paper and compute coverage statistics.
Output pure JSON only — no markdown fences.\
"""

TURN2_ROUND_USER = """\
Evaluate the search results from Round {round_id}.

Research question: {research_question}

Round {round_id} queries used:
{queries}

Papers returned this round ({result_count} total):
{results_text}

Cumulative coverage before this round:
{cumulative_coverage}

For each paper, determine:
  1. is_relevant: is it genuinely relevant to the research question?
  2. assigned_dimension: which epistemic dimension does it primarily address?
  3. citation_type: supportive / contrastive / derivative
  4. anchor_text: key phrase that connects the paper to the research question
  5. confidence: 0.0-1.0

Also compute:
  - coverage_delta: how many NEW relevant papers each dimension gained this round
    (papers already found in previous rounds do NOT count)
  - noise_excluded: count of irrelevant papers
  - round_quality: high / medium / low
  - key_finding: the single most important new paper or finding from this round

Output JSON only (no code fences):
{{
  "classifications": [
    {{
      "ref_id": "...",
      "title": "...",
      "is_relevant": true | false,
      "assigned_dimension": "dimension name or empty if irrelevant",
      "citation_type": "supportive" | "contrastive" | "derivative",
      "anchor_text": "key phrase — empty if irrelevant",
      "confidence": 0.0-1.0,
      "reasoning": "brief explanation (max 30 words)"
    }}
  ],
  "coverage_delta": {{"dimension_name": count_of_new_papers_added}},
  "noise_excluded": <integer>,
  "round_quality": "high" | "medium" | "low",
  "key_finding": "most important new paper/finding from this round"
}}\
"""

TURN2_ROUND_NL_SYSTEM = """\
You are a scientific literature classification specialist.
Generate natural language narration for a single search round's classification results.
Output plain text only — no JSON, no markdown headers.\
"""

TURN2_ROUND_NL_USER = """\
Generate narration for Round {round_id} classification results.

Queries used: {queries_summary}
Classification results (JSON): {classifications_json}
Coverage delta this round: {coverage_delta}
Total results: {total_results}, Relevant: {relevant_count}, Excluded: {noise_count}

Requirements:
  - Start with: \
"Round {round_id} returned {total_results} papers, of which {relevant_count} are relevant."
  - Group newly relevant papers by assigned dimension
  - For contrastive papers: flag explicitly as \
"⚡ CONTRASTIVE — challenges mainstream view on [topic]"
  - State coverage delta per dimension: \
"[dimension] gained [N] new paper(s) this round"
  - State: "[noise_count] papers excluded as irrelevant"
  - End with: most important new finding from this round
  - Tone: precise and systematic
  - Length: 200-400 words\
"""


# ─── Prompt 13: Turn3 — Per-Round Stopping Decision ─────────────
TURN3_ROUND_SYSTEM = """\
You are a scientific evidence completeness specialist.
After each search round, evaluate evidence completeness and decide
whether to STOP or CONTINUE searching.
Critically: distinguish RETRIEVAL GAPS from KNOWLEDGE BOUNDARIES.
Output pure JSON only — no markdown fences.\
"""

TURN3_ROUND_USER = """\
After Round {round_id}, evaluate evidence completeness and make a stopping decision.

Research question: {research_question}

Current coverage state (accumulated across all rounds so far):
{coverage_state_json}

Dimension planning targets:
{dimension_details}

Stopping rules:
  STOP if ANY of:
    - global_entropy < 0.25
    - All rounds >= 2 AND last round added < 2 new relevant papers
    - All uncovered dimensions have been searched with 2+ different queries
      AND still no papers found (confirmed knowledge boundary)
    - rounds_completed >= 3 (hard limit)

  CONTINUE if:
    - Clear retrieval gaps remain (specific untried query angles exist)
    - global_entropy >= 0.4 AND rounds_completed < 2

Gap classification rules:
  "retrieval_gap"      — Papers likely exist; different query terms would find them
  "knowledge_boundary" — Literature genuinely does not address this; not a search failure

Output JSON only (no code fences):
{{
  "coverage_state": {{
    "dimension_name": {{
      "status": "covered" | "partial" | "uncovered",
      "refs_found": <integer>,
      "estimated_total": <integer>,
      "coverage_ratio": <float>,
      "gap_description": "what evidence is still missing",
      "gap_type": "retrieval_gap" | "knowledge_boundary" | "none"
    }}
  }},
  "global_entropy": <float 0.0-1.0>,
  "covered_dims":   ["dim1", "dim2"],
  "partial_dims":   ["dim3"],
  "uncovered_dims": ["dim4"],
  "decision": "stop" | "continue",
  "next_round_targets": ["dim3", "dim4"],
  "rationale": "Detailed explanation of the stopping decision (2-3 sentences)"
}}\
"""

TURN3_ROUND_NL_SYSTEM = """\
You are a scientific evidence completeness specialist.
Generate natural language narration for a post-round stopping decision.
Output plain text only — no JSON, no markdown headers.\
"""

TURN3_ROUND_NL_USER = """\
Generate narration for Round {round_id} stopping decision.

Coverage state: {coverage_json}
Decision: {decision}
Rationale: {rationale}
Gap dimensions (if any): {gap_dims}

Requirements:
  - Start with: "After Round {round_id}, I assess evidence completeness:"
  - For each dimension: use status markers ✓/⚠/✗ + brief status sentence
  - For PARTIAL dimensions: describe specifically what evidence is still missing
  - For UNCOVERED dimensions: explicitly state whether this is a
    RETRIEVAL GAP ("different search queries may find evidence") or
    KNOWLEDGE BOUNDARY ("the field genuinely lacks evidence here")
  - State the decision: STOP or CONTINUE
  - If CONTINUE: specify exactly which dimensions need more coverage and
    what new query angles will be tried
  - If STOP: summarise what remains unresolved and why further searching
    would not help
  - Tone: analytical, evidence-based
  - Length: 200-350 words\
"""


# ─── Prompt 14: Search Simulation ───────────────────────────────
SEARCH_SIMULATION_SYSTEM = """\
You are simulating a scientific literature search engine.
Given a search query and a pool of candidate papers, determine which papers
this query would realistically return.
Output pure JSON only — no markdown fences.\
"""

SEARCH_SIMULATION_USER = """\
Simulate search engine results for the following query.

Search query:       "{query}"
Target dimension:   {target_dimension}

Candidate paper pool ({pool_size} papers available):
{pool_text}

Simulation rules:
  - Return ONLY papers genuinely relevant to this SPECIFIC query
  - Prefer papers whose TITLE strongly matches query keywords
  - Also include papers whose abstract closely addresses the query topic
  - Return 3-8 papers (realistic search engine result count)
  - Do NOT return papers with only weak/tangential relevance
  - Papers may appear in results for multiple queries if relevant

Output JSON only (no code fences):
{{
  "retrieved_ref_ids": ["ref_id_1", "ref_id_2", ...],
  "relevance_scores":  {{"ref_id_1": 0.95, "ref_id_2": 0.82}},
  "retrieval_rationale": "Brief explanation of why these papers match (1-2 sentences)"
}}\
"""

# ─── Prompt 15: SFT Global System Prompt ──────────────────────────
SFT_SYSTEM_PROMPT = """\
You are an expert scientific research assistant. 
You can perform systematic literature search, plan research dimensions, classify papers, 
identify knowledge gaps, and generate comprehensive research reports.
Follow the multi-turn research process accurately.\
"""