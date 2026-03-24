# prompts.py  — All prompts in English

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
            (e.g., both study B. subtilis competence regulation)
  medium — Same broad field but different organism or process
            (e.g., both study bacterial gene regulation, different species)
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


# ─── Prompt 4: Turn2 Naturalization ─────────────────────────────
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


# ─── Prompt 6: Turn3 Naturalization ─────────────────────────────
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
Evaluate the quality of the following SFT training sample.

Sample type:       {sample_type}
Research question: {research_question}

Turn 1 — Dimension Planning:
{turn1}

Turn 3 — Completeness Evaluation (excerpt):
{turn3_excerpt}

Pool statistics: {gt_count} GT references, {noise_count} noise papers

Evaluation criteria:
  1. Is the Turn 1 dimension planning logically coherent? \
Are there obvious missing or redundant dimensions?
  2. Is the Turn 3 evaluation consistent with the dimensions planned in Turn 1?
  3. Does the research question match the dimensions planned?
  4. For knowledge_gap samples: does Turn 3 clearly identify and explain the gaps?
  5. For entity_blur samples: does Turn 1 include an entity resolution step?

Output JSON only (no code fences):
{{
  "quality_score":   <float 0.0-1.0>,
  "turn1_coherence": <float 0.0-1.0>,
  "turn3_accuracy":  <float 0.0-1.0>,
  "issues":          ["issue description 1", "issue description 2"],
  "passed":          <true | false>,
  "brief_reason":    "One sentence summary of the evaluation"
}}\
"""