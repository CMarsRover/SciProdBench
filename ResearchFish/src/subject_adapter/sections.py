"""fulltext -> `{paper_id}_restored_sections.json` (Step 2 的输入).

Schema 与 `restore_ocr_sections.py`（MinerU 路线）的 `extract()` 输出逐字段一致，
下游 Step 2 感知不到来源差异。

已知失效模式（非 bug）：综述/短通讯类论文没有标准章节标题，`found_count` 会 ≤1。
chemistry 200 篇里有 14 篇如此（7%），另有 1 篇（chemistry_0141）源文本被 OCR
彻底损坏导致 found_count=0。
"""

from __future__ import annotations

import difflib
import re
from typing import Any

from .textnorm import HEADER_RE, norm

TARGET_SECTIONS = [
    "ABSTRACT",
    "INTRODUCTION",
    "EXPERIMENTS",
    "RESULTS",
    "DISCUSSION",
    "MATERIAL AND METHODS",
    "DATA AVAILABILITY",
    "ACKNOWLEDGEMENTS",
    "AUTHOR CONTRIBUTIONS",
]


SECTION_ALIASES: dict[str, set[str]] = {
    "ABSTRACT": {"ABSTRACT", "SUMMARY"},
    "INTRODUCTION": {"INTRODUCTION", "BACKGROUND"},
    "RESULTS": {"RESULTS", "FINDINGS", "RESULTS AND DISCUSSION"},
    "DISCUSSION": {
        "DISCUSSION", "CONCLUSION", "CONCLUSIONS",
        "DISCUSSION AND CONCLUSION", "DISCUSSION AND CONCLUSIONS",
        "CONCLUSIONS AND OUTLOOK", "CONCLUSION AND OUTLOOK",
        "SUMMARY AND OUTLOOK",
    },
    "MATERIAL AND METHODS": {
        "MATERIAL AND METHODS", "MATERIALS AND METHODS", "MATERIALS & METHODS",
        "METHODS", "METHODOLOGY", "EXPERIMENTAL PROCEDURES",
        "PATIENTS AND METHODS", "EXPERIMENTAL SECTION", "EXPERIMENTAL",
        "EXPERIMENTAL DETAILS",
    },
    "ACKNOWLEDGEMENTS": {"ACKNOWLEDGEMENTS", "ACKNOWLEDGMENTS", "FUNDING"},
    "AUTHOR CONTRIBUTIONS": {
        "AUTHOR CONTRIBUTIONS", "AUTHOR CONTRIBUTION", "AUTHORS CONTRIBUTION",
        "AUTHORS CONTRIBUTIONS", "CONTRIBUTIONS",
        "CREDIT AUTHORSHIP CONTRIBUTION STATEMENT",
    },
    "DATA AVAILABILITY": {
        "DATA AVAILABILITY", "DATA AVAILABILITY STATEMENT",
        "DATA AND CODE AVAILABILITY", "CODE AVAILABILITY", "DATA ACCESSIBILITY",
        "AVAILABILITY OF DATA", "AVAILABILITY OF DATA AND MATERIALS",
        "DATA DEPOSITION", "ACCESSION NUMBERS", "ACCESSION CODES", "DATA ACCESS",
        "SUPPLEMENTARY DATA", "SUPPLEMENTARY INFORMATION", "SUPPORTING INFORMATION",
    },
}

INLINE_ABSTRACT_RE = re.compile(r"(?mi)^\s*(?:ABSTRACT|SUMMARY)\s*[:.。]?\s*$")

CONSENSUS_MD = (
    "## 抽取共识（subject_collector 转换版）\n\n"
    "- 来源不是 MinerU JSON，是 subject_collector 产出的 markdown 化纯文本（`# Heading`）\n"
    "- 标题定位：用 papers.json 里的 title 字段模糊匹配文本中最相似的一个 `#` 标题，之后内容才纳入章节切分\n"
    "- 摘要兜底三级：`# Abstract`风格标题 > 内联 `ABSTRACT:` 行 > 标题与下一个标题之间的空白正文\n"
    "- 无 page_idx 概念，全部填 0（下游只做透传，不参与索引）\n"
)


def norm_heading(text: str) -> str:
    t = norm(text).upper()
    t = t.replace("&", " AND ")
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"^(?:\d+(?:\s+\d+)*|[IVXLCM]+)\s+", "", t)


def section_of(text: str) -> str | None:
    heading = norm_heading(text)
    for name in TARGET_SECTIONS:
        if heading in SECTION_ALIASES.get(name, {name}):
            return name
    return None


def find_title_span(text: str, title: str) -> tuple[int, int] | None:
    """定位与 papers.json title 最相似的 `#` 标题行。"""
    best, best_ratio = None, 0.0
    for m in HEADER_RE.finditer(text):
        ratio = difflib.SequenceMatcher(
            None, norm(m.group(1)).lower(), title.lower()).ratio()
        if ratio > best_ratio:
            best_ratio, best = ratio, m
    return (best.start(), best.end()) if best is not None and best_ratio >= 0.6 else None


def _abstract_from_gap(gap_text: str) -> str:
    m = INLINE_ABSTRACT_RE.search(gap_text)
    return norm(gap_text[m.end():]) if m else norm(gap_text)


def extract_sections(text: str, title: str) -> dict[str, Any]:
    """切分章节。找不到任何 `# 标题` 时抛 ValueError。"""
    span = find_title_span(text, title)
    body = text[span[1]:] if span else text

    headers = list(HEADER_RE.finditer(body))
    if not headers:
        raise ValueError("未找到任何 # 标题，无法切分章节")

    found: dict[str, dict[str, Any]] = {}


    if section_of(headers[0].group(1)) != "ABSTRACT":
        abstract = _abstract_from_gap(body[:headers[0].start()])
        if abstract:
            found["ABSTRACT"] = {
                "section": "ABSTRACT", "page_idx_start": 0, "page_idx_end": 0,
                "content": abstract, "subsections": [],
            }

    current: str | None = None
    for i, m in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(body)
        chunk = norm(body[m.end():end])
        name = section_of(m.group(1))

        if name:
            current = name
            found[name] = {
                "section": name, "page_idx_start": 0, "page_idx_end": 0,
                "content": chunk, "subsections": [],
            }
        elif current is not None and chunk:
            found[current]["subsections"].append({
                "title": norm(m.group(1)), "content": chunk,
                "page_idx_start": 0, "page_idx_end": 0,
            })

    sections = [found[s] for s in TARGET_SECTIONS if s in found]
    return {
        "consensus_md": CONSENSUS_MD,
        "targets": TARGET_SECTIONS,
        "found_count": len(sections),
        "missing_sections": [s for s in TARGET_SECTIONS if s not in found],
        "sections": sections,
    }
