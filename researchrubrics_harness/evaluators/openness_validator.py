"""Heuristic checks that preserve deep research openness."""

from __future__ import annotations

import re
from typing import Any, List

from ..harnessruntime.contracts import EvalIssue
from .base import as_rubric_list, field_list, issue, text_blob


GRAPH_BOUNDARY_PATTERNS = [
    r"\bmust\s+(?:mention|include|cite|use|hit)\s+(?:the\s+)?(?:graph|node|evidence_node)",
    r"\bonly\s+(?:if|when)\s+.*(?:graph|node|subgraph)",
    r"必须(?:命中|提到|引用|使用).*(?:图节点|节点|子图)",
    r"没有(?:命中|提到|引用).*(?:图节点|节点|子图).*(?:扣分|不得分)",
]

HYPOTHESIS_AS_CONCLUSION_PATTERNS = [
    r"(?:hypothesis|candidate|possible|may|might).{0,40}\b(?:proves|proven|concludes|demonstrates)\b",
    r"(?:假设|候选|可能|推测).{0,40}(?:已证明|结论|必然|确定)",
]

EXTERNAL_PENALTY_PATTERNS = [
    r"(?<!do not )(?<!don't )(?<!not )(?:penalize|deduct|fail).{0,60}(?:external|outside|graph-external|not in graph)",
    # Only flag when external knowledge USE itself is penalized. Suppress three
    # legitimate phrasings within the same clause:
    #   - reward intent:        "图外合理知识应加分而非扣分"  (加分/奖励)
    #   - misrepresentation:    "将图外推断伪装为事实则扣分"  (伪装/混同/谎称/误述/当作)
    #   - misrepresent-as-fact: "将图外推理表述为已知事实，应扣分" (表述为)
    r"(?:图外|外部知识|未在图中)"
    r"(?![^。；;]*(?:(?:不|无需|不应|不该|不宜)扣分|加分|奖励|伪装|混同|谎称|误述|当作|表述为))"
    r"[^。；;]{0,60}(?:扣分|不得分|失败|错误(?![地的]))",
]

NICE_AS_MUST_PATTERNS = [
    r"\bmust\b",
    r"\brequired\b",
    r"\bfail(?:s|ed)?\s+if\b",
    r"必须",
    r"不得分",
    r"扣分",
]


def _matches(patterns: List[str], text: str) -> List[str]:
    return [pattern for pattern in patterns if re.search(pattern, text, flags=re.IGNORECASE)]


def validate_openness(rubrics: Any) -> List[EvalIssue]:
    items = as_rubric_list(rubrics)
    issues: List[EvalIssue] = []

    for index, rubric in enumerate(items):
        blob = text_blob(rubric)

        boundary_hits = _matches(GRAPH_BOUNDARY_PATTERNS, blob)
        if boundary_hits:
            issues.append(
                issue(
                    "openness_validator",
                    "error",
                    "Rubric appears to use graph nodes as an answer boundary",
                    rubric,
                    index,
                    patterns=boundary_hits,
                )
            )

        hypothesis_hits = _matches(HYPOTHESIS_AS_CONCLUSION_PATTERNS, blob)
        if hypothesis_hits:
            issues.append(
                issue(
                    "openness_validator",
                    "error",
                    "Rubric appears to turn a hypothesis into a conclusion",
                    rubric,
                    index,
                    patterns=hypothesis_hits,
                )
            )

        external_hits = _matches(EXTERNAL_PENALTY_PATTERNS, blob)
        if external_hits:
            issues.append(
                issue(
                    "openness_validator",
                    "error",
                    "Rubric appears to penalize reasonable graph-external knowledge",
                    rubric,
                    index,
                    patterns=external_hits,
                )
            )

        if rubric.get("level") == "nice":
            nice_text = " ".join([str(rubric.get("criterion", "")), str(rubric.get("scoring_note", ""))])
            nice_hits = _matches(NICE_AS_MUST_PATTERNS, nice_text)
            if nice_hits:
                issues.append(
                    issue(
                        "openness_validator",
                        "warning",
                        "Nice-to-have rubric may behave like a hidden must",
                        rubric,
                        index,
                        patterns=nice_hits,
                    )
                )

        if rubric.get("openness_level") == "open" and rubric.get("external_knowledge_allowed") is False:
            issues.append(
                issue(
                    "openness_validator",
                    "error",
                    "Open rubric disallows external knowledge",
                    rubric,
                    index,
                    "external_knowledge_allowed",
                )
            )

        if rubric.get("openness_level") in {"semi_open", "open"} and not field_list(rubric.get("scoring_note")):
            issues.append(
                issue(
                    "openness_validator",
                    "warning",
                    "Open or semi-open rubric should state how graph-external valid methods receive credit",
                    rubric,
                    index,
                    "scoring_note",
                )
            )

    return issues
