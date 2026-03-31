"""
Prompt 模板（英文）：用于指导 LLM 生成结构化 CoT + 溯源回答。
"""

from __future__ import annotations

from .builder import SearchRound, ArticleEntry


# ---------------------------------------------------------------------------
# System Prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a rigorous scientific researcher conducting a deep literature review. \
You have access to a set of research articles retrieved through multiple search rounds.
Your task is to synthesize these findings into a comprehensive, well-cited answer.

CRITICAL RULES:
1. Every factual claim MUST be followed by one or more citation keys in square brackets.
   - Use [ref_XX] for articles from the knowledge base (e.g., [ref_27], [ref_56])
   - Use [extra_N] for additional search results (e.g., [extra_1], [extra_3])
2. Only cite articles that are explicitly listed in the search results below.
   Do NOT fabricate or hallucinate citation keys.
3. In your thinking process, simulate the research workflow:
   - For each search round, briefly note what you were looking for
   - Summarize key findings from the retrieved articles
   - Identify what additional information you still need
4. Your response MUST follow this exact format:
   <think>
   [Your structured reasoning process, organized by search rounds]
   </think>

   [Your final answer with inline citations]
"""


# ---------------------------------------------------------------------------
# User Prompt 构建函数
# ---------------------------------------------------------------------------

def build_user_prompt(
    main_query: str,
    search_rounds: list[SearchRound],
) -> str:
    """构建用户 Prompt。

    Args:
        main_query:    seed 的主查询问题
        search_rounds: ContextBuilder 输出的搜索轮次列表

    Returns:
        格式化的英文 User Prompt 字符串
    """
    n = len(search_rounds)
    lines: list[str] = []

    lines.append(f"Research Question: {main_query}")
    lines.append("")
    lines.append(
        f"I have conducted {n} search round{'s' if n != 1 else ''} "
        "to gather relevant literature."
    )
    lines.append("Here are the results:")

    for sr in search_rounds:
        lines.append("")
        lines.append("---")
        lines.append("")

        # 搜索轮次标题
        dim_hint = " / ".join(sr.eu_dimensions) if sr.eu_dimensions else "general"
        lines.append(f"## Search Round {sr.round_index} [{dim_hint}]")
        lines.append(f"Query focus: {sr.description}")
        lines.append("")
        lines.append("Retrieved articles:")

        for article in sr.articles:
            lines.append(_format_article(article))

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        "Based on the above search results, please provide a comprehensive answer "
        "to the research question. Remember to cite every factual claim."
    )

    return "\n".join(lines)


def _format_article(article: ArticleEntry) -> str:
    """格式化单篇文章条目。"""
    parts: list[str] = []

    # 标题行
    if article.citation_type and article.citation_type != "unknown":
        parts.append(
            f'[{article.cite_key}] "{article.title}" ({article.citation_type})'
        )
    else:
        parts.append(f'[{article.cite_key}] "{article.title}"')

    # 引用上下文（仅 ref_judgment 有）
    if article.citation_context:
        parts.append(f'  Original context: "{article.citation_context}"')

    # Abstract
    if article.abstract:
        parts.append(f"  Abstract: {article.abstract}")

    return "\n".join(parts)
