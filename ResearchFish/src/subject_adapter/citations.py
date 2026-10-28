"""fulltext + references + Crossref -> `{paper_id}_citation_graph.json` (Step 6 的输入).

输出 schema 与 `citation_graph_builder_v2.py` 的 `_v2_graph_Final.json` 兼容，
可直接喂 `build_paper_graph.load_citation_graph()`。

与 MinerU 路线的差异（诚实记录在产物的 `meta` 里）：
* `citation_type` 是线索启发式判定，不是 LLM 分类——只在强线索上偏离默认值
  `supportive`（老 MinerU 数据里 supportive 占 82%，所以默认值本身命中率不低）。
* `abstract` / `authors` / `venue` 留空：我方 references 只有 title/DOI，
  Crossref 的引用条目也基本只给 DOI。
* 超出编号表长度的正文标记一律丢弃——它们要么是化合物编号/温度区间等假阳性，
  要么是没有元数据的引用，两种都不能安到别的文献头上。
"""

from __future__ import annotations

import re
from typing import Any

from .dataset import Paper
from .numbering import NumberTable, join_to_references, resolve
from .textnorm import clean_body, expand_marker, sentence_around

MARKER_PATTERNS = (
    re.compile(r"\[(\d{1,3}(?:\s*[-,–]\s*\d{1,3})*)\]"),
    re.compile(r"\^\{(\d{1,3}(?:\s*[-,–]\s*\d{1,3})*)\}"),
    re.compile(r"<sup>([\d,\s\-–]+)</sup>"),
)


MAX_CONTEXTS_PER_REF = 3
MIN_CONTEXT_CHARS = 25


CONTRAST_CUES = re.compile(
    r"\b(in contrast|by contrast|however|whereas|unlike|contrary to|"
    r"disagree\w*|inconsistent with|differs? from|challenged?|refut\w+)\b", re.I)
DERIVATIVE_CUES = re.compile(
    r"\b(as (?:described|reported|detailed) (?:in|by)|adapted from|following the|"
    r"according to the (?:procedure|protocol|method)|"
    r"based on the (?:method|protocol|procedure)|prepared as in|"
    r"synthesi[sz]ed (?:as|according))\b", re.I)


def harvest_contexts(raw_fulltext: str, max_num: int) -> dict[int, list[str]]:
    """抽取正文引用标记的句子上下文，返回 {原印编号: [句子]}。

    三种标记风格各扫一遍，取「落在有效编号区间内最多」的那一种。这一步同时挡掉了
    化学论文里 `(N)` 化合物编号那类噪声——它们不会成为主导风格。
    """
    text = clean_body(raw_fulltext)
    if max_num <= 0:
        return {}

    best: list[tuple[int, int]] = []
    for pattern in MARKER_PATTERNS:
        hits: list[tuple[int, int]] = []
        for m in pattern.finditer(text):
            for num in expand_marker(m.group(1)):
                if 1 <= num <= max_num:
                    hits.append((m.start(), num))
        if len(hits) > len(best):
            best = hits

    contexts: dict[int, list[str]] = {}
    for pos, num in best:
        sentence = sentence_around(text, pos)
        if len(sentence) < MIN_CONTEXT_CHARS:
            continue
        bucket = contexts.setdefault(num, [])
        if sentence not in bucket and len(bucket) < MAX_CONTEXTS_PER_REF:
            bucket.append(sentence)
    return contexts


def classify(contexts: list[str]) -> tuple[str, float | None, str]:
    """按强线索判 citation_type；无线索回落 supportive 且不编造 confidence。"""
    joined = " ".join(contexts)
    if CONTRAST_CUES.search(joined):
        return "contrastive", 0.5, "cue_heuristic: contrast marker in context"
    if DERIVATIVE_CUES.search(joined):
        return "derivative", 0.5, "cue_heuristic: method-reuse marker in context"
    return "supportive", None, "default (no strong cue)"


def build_anchor(paper: Paper) -> dict[str, Any]:
    return {
        "paper_id": paper.paper_id,
        "doi": paper.doi,
        "title": paper.title,
        "abstract": paper.abstract,
        "year": paper.year,
        "venue": paper.venue,
        "authors": paper.authors,
    }


def build_references(
    table: NumberTable,
    mapping: dict[int, int],
    our_refs: list[dict],
    contexts: dict[int, list[str]],
) -> tuple[list[dict[str, Any]], int]:
    references: list[dict[str, Any]] = []
    with_context = 0

    for num in sorted(table):
        entry = table[num]
        idx = mapping.get(num)
        ours = our_refs[idx] if idx is not None else None
        ctxs = contexts.get(num, [])
        ctype, confidence, reasoning = classify(ctxs)
        if ctxs:
            with_context += 1

        references.append({
            "ref_num": num,
            "ref_id": f"ref_{num}",
            "raw_text": entry.raw_text,
            "paper": {
                "paper_id": f"ref_{num}",
                "doi": entry.doi,
                "title": (ours or {}).get("title") or entry.title or "",
                "year": entry.year,
                "venue": None,
                "authors": [],
                "abstract": "",
                "citation_type": ctype,
                "citation_type_confidence": confidence,
                "citation_type_reasoning": reasoning,
                "citation_context": " ".join(ctxs),
                "resolved_from": "our_references" if ours else "numbering_only",
            },
        })
    return references, with_context


def build_citation_graph(
    paper: Paper,
    crossref_refs: list[dict] | None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """产出 (citation_graph, 质量报告)。不发网络请求——Crossref 数据由调用方传入。"""
    raw = paper.fulltext()
    our_refs = paper.references()

    table, source = resolve(raw, crossref_refs)
    join = join_to_references(table, our_refs)
    contexts = harvest_contexts(raw, max(table) if table else 0)
    references, with_context = build_references(
        table, join.mapping, our_refs, contexts)

    graph = {
        "anchor": build_anchor(paper),
        "references": references,
        "meta": {
            "built_by": "subject_adapter.citations",
            "numbering_source": source,
            "numbering_entries": len(table),
            "joined_to_our_references": len(join.mapping),
            "join_by_doi": join.by_doi,
            "join_by_title": join.by_title,
            "refs_with_context": with_context,
            "our_references_count": len(our_refs),
            "citation_type": "cue heuristic; not LLM-classified",
        },
    }
    report = {
        "paper_id": paper.paper_id,
        "source": source,
        "entries": len(table),
        "joined": len(join.mapping),
        "with_context": with_context,
        "our_refs": len(our_refs),
    }
    return graph, report
