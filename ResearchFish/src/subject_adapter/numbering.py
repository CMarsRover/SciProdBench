"""Recover a paper's *printed* reference numbering, then join it to our metadata."""


from __future__ import annotations

import difflib
import re
from typing import Any, NamedTuple

from .textnorm import norm_title, split_body_tail, squash, title_words

DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,;)\]]+", re.I)


BIB_SPLIT_RES = (
    re.compile(r"\[(\d{1,3})\]\s*"),
    re.compile(r"(?:^|\s)\((\d{1,3})\)\s+"),
    re.compile(r"(?m)^\s*(\d{1,3})[.)]\s+"),
)


class NumberEntry(NamedTuple):
    """编号表里的一条：论文原印的第 `num` 条文献。"""
    doi: str | None
    title: str
    raw_text: str
    year: int | None


NumberTable = dict[int, NumberEntry]


class JoinResult(NamedTuple):
    mapping: dict[int, int]
    by_doi: int
    by_title: int


def from_crossref(refs: list[dict]) -> NumberTable:
    """Crossref reference 数组 -> 编号表。数组下标 +1 即原印编号。"""
    table: NumberTable = {}
    for i, r in enumerate(refs, start=1):
        year = r.get("year")
        try:
            year = int(year) if year else None
        except (TypeError, ValueError):
            year = None
        table[i] = NumberEntry(
            doi=(r.get("DOI") or "").lower().rstrip(".") or None,
            title=r.get("article-title") or r.get("volume-title") or "",
            raw_text=r.get("unstructured") or "",
            year=year,
        )
    return table


def from_bibliography(raw: str) -> NumberTable:
    """解析 fulltext 尾部的文献列表。Crossref 无数据时的兜底。

    三种切分风格各试一遍取条目最多者，并要求编号大体递增——化学论文里
    `(1)`/`[1]` 也可能是化合物编号，递增性检查把那类噪声挡在外面。
    """
    _, tail = split_body_tail(raw)
    best: dict[int, str] = {}

    for pattern in BIB_SPLIT_RES:
        marks = [(m.start(), m.end(), int(m.group(1))) for m in pattern.finditer(tail)]
        if len(marks) < 5:
            continue
        nums = [n for _, _, n in marks]
        increasing = sum(1 for a, b in zip(nums, nums[1:]) if b == a + 1)
        if increasing < len(nums) * 0.5:
            continue

        entries: dict[int, str] = {}
        for i, (_, end, num) in enumerate(marks):
            stop = marks[i + 1][0] if i + 1 < len(marks) else min(len(tail), end + 500)
            entries.setdefault(num, re.sub(r"\s+", " ", tail[end:stop])[:600])
        if len(entries) > len(best):
            best = entries

    table: NumberTable = {}
    for num, text in best.items():
        m = DOI_RE.search(text)
        table[num] = NumberEntry(
            doi=m.group(0).lower().rstrip(".") if m else None,
            title="",
            raw_text=text,
            year=None,
        )
    return table


def our_reference_doi(ref: dict) -> str | None:
    """我方 references[] 条目的 DOI；`id` 形如 `paper:10.1021/xxx`。

    另有 openalex URL / semantic_scholar 裸 ID 两种 id_type，它们没有 DOI 可用。
    """
    ident = ref.get("id", "")
    if ident.startswith("paper:"):
        ident = ident[len("paper:"):]
    return ident.lower().rstrip(".") if re.match(r"^10\.\d{4,9}/", ident, re.I) else None


def join_to_references(table: NumberTable, our_refs: list[dict]) -> JoinResult:
    """把编号表连回我方 references[]，优先 DOI 精确、其次标题模糊。"""
    by_doi_index: dict[str, int] = {}
    for i, ref in enumerate(our_refs):
        doi = our_reference_doi(ref)
        if doi:
            by_doi_index[squash(doi)] = i

    normalized = [(i, norm_title(r.get("title"))) for i, r in enumerate(our_refs)]

    mapping: dict[int, int] = {}
    hit_doi = hit_title = 0
    for num, entry in table.items():
        if entry.doi:
            idx = by_doi_index.get(squash(entry.doi))
            if idx is not None:
                mapping[num] = idx
                hit_doi += 1
                continue


        probe = norm_title(entry.title or entry.raw_text)
        if len(probe) < 20:
            continue
        for i, candidate in normalized:
            if len(candidate) < 20:
                continue
            key = candidate[:60]
            if key in probe:
                mapping[num] = i
                hit_title += 1
                break
            match = difflib.SequenceMatcher(None, key, probe[:200]).find_longest_match(
                0, len(key), 0, min(len(probe), 200))
            if match.size >= len(key) * 0.8:
                mapping[num] = i
                hit_title += 1
                break

    return JoinResult(mapping, hit_doi, hit_title)


def looks_shifted(table: NumberTable, our_refs: list[dict],
                  mapping: dict[int, int]) -> bool:
    """粗查整体错位：连上的条目若普遍不在自己位置附近，说明编号表不可信。

    正常情况下 mapping 的值是散乱的（我方顺序本就与原印无关），所以这里检查的
    不是单调性，而是「连上率过低但又不为零」这种半连上的可疑形态。
    """
    if not table:
        return False
    ratio = len(mapping) / len(table)
    return 0 < ratio < 0.25


def entry_matches_text(entry_title: str, printed_text: str, threshold: float = 0.6) -> bool:
    """词集合重合度判断两条文献是否同一篇（抗 OCR 的 LaTeX 噪声）。"""
    words = title_words(entry_title)
    if not words:
        return False
    return len(words & title_words(printed_text)) / len(words) >= threshold


def resolve(
    raw_fulltext: str,
    crossref_refs: list[dict] | None,
) -> tuple[NumberTable, str]:
    """决定用哪个来源。返回 (编号表, 来源标签)。"""
    if crossref_refs:
        table = from_crossref(crossref_refs)
        if table:
            return table, "crossref"
    table = from_bibliography(raw_fulltext)
    if table:
        return table, "fulltext_bibliography"
    return {}, "none"
