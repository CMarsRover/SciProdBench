"""Text primitives shared by the sections and citation-graph builders.

These all operate on subject_collector's markdown-ish fulltext (`# Heading`
plus LaTeX-ish inline math and `![](...)` image placeholders).

The math-masking helpers matter more than they look: across the chemistry corpus
93.3% of `^{N}` superscripts sit inside `$...$` and are NMR coupling constants or
isotope labels, not citation markers. Masking with equal-length spaces (rather
than deleting) keeps character offsets stable so context extraction stays aligned.
"""

from __future__ import annotations

import re

MATH_RE = re.compile(r"\$[^$]{0,400}?\$")
IMG_RE = re.compile(r"!\[\]\([^)]*\)")
HEADER_RE = re.compile(r"(?m)^#\s+(.+?)\s*$")
REFHEAD_RE = re.compile(
    r"(?mi)^#+\s*(REFERENCES?|BIBLIOGRAPHY|LITERATURE CITED|NOTES AND REFERENCES"
    r"|REFERENCES AND NOTES)\s*$"
)
SENT_BOUNDARY_RE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z(])")


MAX_RANGE_SPAN = 60


def norm(text: str) -> str:
    """折叠空白。"""
    return re.sub(r"\s+", " ", text).strip()


def squash(text: str | None) -> str:
    """去掉全部空白并小写，用于 DOI 比对。

    OCR 常在 DOI 中间插空格（`10.1016/j. seppur.2015.07.009`），不做这步会让
    本来一致的 DOI 对不上——实测会把 0191 的一致率从 97.5% 误判成 62.5%。
    """
    return re.sub(r"\s+", "", text or "").lower().rstrip(".")


def norm_title(text: str | None) -> str:
    """标题归一化：剥 HTML 标签、只留字母数字与空格。"""
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def title_words(text: str | None) -> set[str]:
    """标题词集合，用于抗 OCR 噪声的模糊比对（剥掉 LaTeX 片段）。"""
    text = re.sub(r"\$[^$]*\$", " ", text or "")
    text = re.sub(r"\\[a-zA-Z]+", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    stop = {"of", "the", "a", "an", "and", "for", "in", "on", "by",
            "with", "to", "from", "its", "as"}
    return {w for w in text.split() if len(w) > 2 and w not in stop}


def _mask(match: re.Match) -> str:
    return " " * (match.end() - match.start())


def split_body_tail(raw: str) -> tuple[str, str]:
    """按最后一个 REFERENCES 类标题切成 (正文, 尾部)。

    取**最后一个**而非第一个：正文里出现 "References" 字样的小标题并不罕见。
    没有该标题时，尾部退化为最后 8000 字符（供 bibliography 解析兜底尝试）。
    """
    last = None
    for last in REFHEAD_RE.finditer(raw):
        pass
    if last:
        return raw[:last.start()], raw[last.end():]
    return raw, raw[-8000:]


def clean_body(raw: str) -> str:
    """正文并屏蔽数学环境与图片占位（等长空格替换，偏移不变）。"""
    body, _ = split_body_tail(raw)
    body = IMG_RE.sub(_mask, body)
    return MATH_RE.sub(_mask, body)


def expand_marker(token: str) -> list[int]:
    """`9,10` -> [9, 10]；`14-16` -> [14, 15, 16]；跨度过大的区间丢弃。"""
    out: list[int] = []
    for part in re.split(r"[,，]", token):
        part = part.strip()
        rng = re.match(r"^(\d+)\s*[-–]\s*(\d+)$", part)
        if rng:
            lo, hi = int(rng.group(1)), int(rng.group(2))
            if 0 < hi - lo < MAX_RANGE_SPAN:
                out.extend(range(lo, hi + 1))
        elif part.isdigit():
            out.append(int(part))
    return out


def sentence_around(text: str, pos: int, window: int = 320) -> str:
    """取 `pos` 所在的句子，向两侧扩到句界。"""
    left = max(0, pos - window)
    right = min(len(text), pos + window)
    seg = text[left:right]
    rel = pos - left

    start = 0
    for m in SENT_BOUNDARY_RE.finditer(seg[:rel]):
        start = m.end()
    end = len(seg)
    m = SENT_BOUNDARY_RE.search(seg[rel:])
    if m:
        end = rel + m.start()
    return norm(seg[start:end])
