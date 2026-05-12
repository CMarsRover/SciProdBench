"""Lightweight rule-based auto checks for generated questions.

These checks are surface-level and language-agnostic — they evaluate form, not
semantics. Designed to support manual review by flagging structural issues
(internal-ID leaks, context-dependent references, multi-question stitching,
bilingual artifacts) without requiring domain knowledge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

_INTERNAL_REF_RE: Final[re.Pattern[str]] = re.compile(
    r"\b(?:ref|claim|evidence|experiment|mechanism|assumption|"
    r"boundary|formulation|contrast|open)_\d+\b",
    re.IGNORECASE,
)

_CONTEXT_REF_PHRASES: Final[tuple[str, ...]] = (
    "该研究", "本文", "本研究", "该方法", "这种方法", "该实验", "本实验",
    "上述", "前述", "上面提到", "前面提到", "如前所述",
    "this paper", "this study", "this work", "the present study",
    "the above", "aforementioned", "the present work",
)
_CONTEXT_RE: Final[re.Pattern[str]] = re.compile(
    "|".join(re.escape(p) for p in _CONTEXT_REF_PHRASES),
    re.IGNORECASE,
)

_CJK_RE: Final[re.Pattern[str]] = re.compile(r"[一-鿿]")
_ASCII_WORD_RE: Final[re.Pattern[str]] = re.compile(r"[A-Za-z]+")

_CONDITIONAL_CONNECTORS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"如果.{0,40}?(?:会不会|是否|能否|是不是)"),
    re.compile(r"\b(?:if|whether)\b.{0,80}?\b(?:would|could|might|will|does|do)\b", re.IGNORECASE),
)

_BILINGUAL_SPLIT_RE: Final[re.Pattern[str]] = re.compile(
    r"\s*/\s*(?=[A-Z])"
)


@dataclass(frozen=True)
class AutoCheckResult:
    has_internal_ref: bool
    internal_refs_found: tuple[str, ...]
    has_context_reference: bool
    context_refs_found: tuple[str, ...]
    question_mark_count: int
    conditional_clause_count: int
    bilingual_format: bool
    char_length: int
    token_estimate: int
    cjk_char_count: int
    ascii_word_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "has_internal_ref": self.has_internal_ref,
            "internal_refs_found": list(self.internal_refs_found),
            "has_context_reference": self.has_context_reference,
            "context_refs_found": list(self.context_refs_found),
            "question_mark_count": self.question_mark_count,
            "conditional_clause_count": self.conditional_clause_count,
            "bilingual_format": self.bilingual_format,
            "char_length": self.char_length,
            "token_estimate": self.token_estimate,
            "cjk_char_count": self.cjk_char_count,
            "ascii_word_count": self.ascii_word_count,
        }


def run_checks(text: str) -> AutoCheckResult:
    """Run all auto checks on a question string and return structured results."""
    if not text:
        return AutoCheckResult(
            has_internal_ref=False,
            internal_refs_found=(),
            has_context_reference=False,
            context_refs_found=(),
            question_mark_count=0,
            conditional_clause_count=0,
            bilingual_format=False,
            char_length=0,
            token_estimate=0,
            cjk_char_count=0,
            ascii_word_count=0,
        )

    internal_hits = _INTERNAL_REF_RE.findall(text)
    context_hits = _CONTEXT_RE.findall(text)

    q_marks = text.count("?") + text.count("？")
    cond_clauses = sum(1 for pat in _CONDITIONAL_CONNECTORS for _ in pat.finditer(text))

    cjk_chars = _CJK_RE.findall(text)
    ascii_words = _ASCII_WORD_RE.findall(text)
    has_cjk = len(cjk_chars) >= 5
    has_ascii_sentence = len(ascii_words) >= 5
    has_split_marker = bool(_BILINGUAL_SPLIT_RE.search(text))
    bilingual = has_cjk and has_ascii_sentence and has_split_marker

    cjk_token = len(cjk_chars) / 1.5
    ascii_token = sum(len(w) for w in ascii_words) / 4
    token_est = round(cjk_token + ascii_token)

    return AutoCheckResult(
        has_internal_ref=bool(internal_hits),
        internal_refs_found=tuple(dict.fromkeys(internal_hits))[:8],
        has_context_reference=bool(context_hits),
        context_refs_found=tuple(dict.fromkeys(context_hits))[:8],
        question_mark_count=q_marks,
        conditional_clause_count=cond_clauses,
        bilingual_format=bilingual,
        char_length=len(text),
        token_estimate=token_est,
        cjk_char_count=len(cjk_chars),
        ascii_word_count=len(ascii_words),
    )


def derived_question_count(result: AutoCheckResult) -> int:
    """Heuristic for how many distinct questions the text contains.

    Strategy: at least 1, plus one for each conditional clause beyond the first
    that introduces a new question mark.  Bilingual duplicates count once.
    """
    base = max(1, result.question_mark_count)
    if result.bilingual_format:
        base = max(1, (base + 1) // 2)
    if result.conditional_clause_count >= 2:
        base = max(base, 2)
    return base
