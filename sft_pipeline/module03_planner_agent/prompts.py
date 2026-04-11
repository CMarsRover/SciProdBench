"""LLM Prompt 模板。"""

MAIN_QUERY_SYSTEM = (
    "You are a research assistant that formulates deep research questions. "
    "You produce exactly ONE question in English, nothing else."
)

MAIN_QUERY_USER = """\
Given the following cognitive structure extracted from a scientific paper, \
generate a natural research question that a user would ask a deep research agent.

## Cognitive Nodes
{eu_block}

## Query Style: {query_style}
Style guide:
- comprehensive_review → broad, review-style question covering all dimensions
- focused_deep_dive → focused question about the core claim
- multi_hop_reasoning → question requiring multi-step reasoning across dimensions
- cross_domain_synthesis → question connecting different cognitive domains
- dimension_focused → question focused on one specific dimension
- exploratory_boundary → question exploring unknowns, limitations, and open problems

## Requirements
- The question MUST be specific enough to guide a literature search.
- The question should naturally cover the main cognitive dimensions listed above.
- Output ONLY the question text — no preamble, no numbering, no quotes.
"""

SEMANTIC_QUERY_SYSTEM = (
    "You are a search query planner for academic research. "
    "You output ONLY valid JSON — no markdown, no commentary."
)

SEMANTIC_QUERY_USER = """\
I am researching the following question:
"{main_query}"

I have decomposed this into subtasks. For each subtask, generate TWO types of \
search queries:

1. **keyword_query**: A concise combination of 3-6 specific academic terms that \
would work well in Google Scholar or PubMed. Use precise terminology: gene names, \
protein names, drug names, pathway names, assay names, cell types, etc. \
Do NOT use generic words like "cells", "study", "analysis", "treatment", \
"expression", "response", "function". \
Good example: "Panobinostat HDAC inhibitor NK ADCC HIV latency reversal" \
Bad example: "hiv dependent cellular cellular cytotoxicity"

2. **semantic_query**: A natural language question (10-25 words) capturing the \
conceptual essence of the subtask. \
Good example: "How does Panobinostat sensitize HIV-1-reactivating T-cells to \
NK-mediated ADCC killing through IFN-alpha co-treatment?"

For subtasks marked needs_reflection=true, also generate one reflection query \
that approaches the topic from a completely different angle than the cluster keywords.

## Subtasks
{subtasks_block}

## Output Format (JSON)
{{
  "subtasks": [
    {{
      "subtask_id": "...",
      "description": "A one-sentence description of what this subtask investigates",
      "keyword_queries": ["concise 3-6 term academic keyword combination"],
      "semantic_queries": ["natural language question 10-25 words"],
      "reflection_queries": ["different angle query — only when needs_reflection=true"]
    }}
  ]
}}

## Requirements
- keyword_queries: exactly 1 entry — 3-6 specific academic terms, NO generic words.
- semantic_queries: exactly 1 entry — a natural language question (10-25 words).
- reflection_queries: exactly 1 entry only when needs_reflection=true; otherwise [].
- Do NOT use specific paper titles or DOIs in any query.
- Use precise scientific terminology (gene names, protein names, pathway names).
"""


def format_eu_block(eu_nodes: list[dict]) -> str:
    """将 EU 节点列表格式化为 prompt 文本块。"""
    lines: list[str] = []
    for eu in eu_nodes:
        lines.append(
            f"- [{eu.get('dimension', '?')}] (confidence={eu.get('confidence', '?')}, "
            f"role={eu.get('role_in_seed', '?')}): {eu.get('text', '')}"
        )
    return "\n".join(lines)


def format_subtasks_block(subtasks_info: list[dict]) -> str:
    """将子任务信息列表格式化为 prompt 文本块。

    每个 subtasks_info 元素应包含:
    - subtask_id: str
    - eu_text: str (EU 节点文本摘要)
    - cluster_keywords: list[str] (top TF-IDF 词，优先 bigram)
    - ref_titles: list[str] (簇内引用标题，最多 3 个)
    - needs_reflection: bool
    - outlier_context: str (低确定性引用的额外描述, 仅当 needs_reflection 时)
    """
    lines: list[str] = []
    for st in subtasks_info:
        kw_str = ", ".join(st.get("cluster_keywords", []))
        ref_titles = st.get("ref_titles", [])
        ref_titles_str = "; ".join(ref_titles) if ref_titles else "(none)"
        line = (
            f"- subtask_id: {st['subtask_id']}\n"
            f"  EU context: {st.get('eu_text', '')}\n"
            f"  Cluster keywords: {kw_str}\n"
            f"  Reference titles: {ref_titles_str}\n"
            f"  needs_reflection: {st.get('needs_reflection', False)}"
        )
        if st.get("needs_reflection") and st.get("outlier_context"):
            line += f"\n  Outlier context: {st['outlier_context']}"
        lines.append(line)
    return "\n".join(lines)
