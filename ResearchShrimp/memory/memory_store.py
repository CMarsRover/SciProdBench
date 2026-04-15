"""
memory/memory_store.py — Read/write cross-query accumulated knowledge.

Manages two storage areas:
  - KSQ Answers:      .research/memory/ksq_answers/{hash_prefix}/{question_hash}.md
  - Search Patterns:  .research/memory/search_patterns.md
  - MEMORY.md index:  .research/memory/MEMORY.md

Paper content (L0/L1/L2) was formerly stored here.
It has been moved to library/ which provides BM25 search + token-budget routing.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from config import FILE_ENCODING, memory_dir


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ksq_answers_dir() -> Path:
    return memory_dir() / "ksq_answers"


def _search_patterns_path() -> Path:
    return memory_dir() / "search_patterns.md"


def _memory_index_path() -> Path:
    return memory_dir() / "MEMORY.md"


def _question_hash(question: str) -> str:
    """Return the first 16 hex characters of SHA-256(question)."""
    return hashlib.sha256(question.encode(FILE_ENCODING)).hexdigest()[:16]


def _jaccard(a: str, b: str) -> float:
    """Token-level Jaccard similarity between two strings."""
    tokens_a = set(a.lower().split())
    tokens_b = set(b.lower().split())
    if not tokens_a and not tokens_b:
        return 1.0
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _extract_section(text: str, level_tag: str) -> Optional[str]:
    """Extract the body of a markdown section whose heading equals *level_tag*."""
    pattern = rf"^## {re.escape(level_tag)}\s*$"
    lines = text.splitlines()
    start: Optional[int] = None
    for i, line in enumerate(lines):
        if re.match(pattern, line):
            start = i + 1
            break
    if start is None:
        return None
    body_lines: list[str] = []
    for line in lines[start:]:
        if re.match(r"^## ", line):
            break
        body_lines.append(line)
    return "\n".join(body_lines).strip()


# ---------------------------------------------------------------------------
# KSQ Answers
# ---------------------------------------------------------------------------


def _ksq_answer_path(question_hash: str) -> Path:
    prefix = question_hash[:2]
    return _ksq_answers_dir() / prefix / f"{question_hash}.md"


def save_ksq_answer(
    question: str,
    answer: str,
    confidence: float,
    key_sources: List[dict],
) -> None:
    """
    Persist a KSQ answer for cross-query reuse.

    File location: ``.research/memory/ksq_answers/{prefix}/{hash}.md``
    If the file already exists it is left unchanged (idempotent on exact hash
    match).
    """
    qhash = _question_hash(question)
    path = _ksq_answer_path(qhash)
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.exists():
        return  # Already stored; do not overwrite.

    now = _now_iso()
    sources_md = "\n".join(
        f"- paper_id: {s.get('paper_id', '')}, title: {s.get('title', '')}"
        for s in key_sources
    )
    content = (
        f"---\n"
        f"question_hash: {qhash}\n"
        f"question: {question}\n"
        f"confidence: {confidence}\n"
        f"created_at: {now}\n"
        f"hit_count: 0\n"
        f"---\n\n"
        f"## Answer\n{answer}\n\n"
        f"## Key Sources\n{sources_md}\n"
    )
    path.write_text(content, encoding=FILE_ENCODING)


def _increment_hit_count(path: Path) -> None:
    """Increment ``hit_count`` in the YAML front-matter of a KSQ answer file."""
    text = path.read_text(encoding=FILE_ENCODING)
    match = re.search(r"^hit_count:\s*(\d+)", text, flags=re.MULTILINE)
    if match:
        new_count = int(match.group(1)) + 1
        text = text[: match.start()] + f"hit_count: {new_count}" + text[match.end() :]
        path.write_text(text, encoding=FILE_ENCODING)


def _parse_ksq_file(path: Path) -> dict:
    """Parse a KSQ answer .md file and return a dict with its fields."""
    text = path.read_text(encoding=FILE_ENCODING)
    result: dict = {"path": path, "raw": text}

    for field_name in ("question_hash", "question", "confidence", "created_at", "hit_count"):
        m = re.search(rf"^{field_name}:\s*(.+)$", text, flags=re.MULTILINE)
        if m:
            result[field_name] = m.group(1).strip()

    answer_body = _extract_section(text, "Answer")
    result["answer"] = answer_body or ""

    sources_body = _extract_section(text, "Key Sources")
    result["key_sources_raw"] = sources_body or ""

    result["confidence"] = float(result.get("confidence", 0.0))
    result["hit_count"] = int(result.get("hit_count", 0))

    return result


def find_ksq_answers(question: str, top_k: int = 3) -> List[dict]:
    """
    Search stored KSQ answers for *question*.

    Strategy:
      1. Exact SHA-256 hash match → return immediately (hit_count += 1).
      2. Fallback: iterate all .md files, score by Jaccard, return top_k.
    """
    qhash = _question_hash(question)
    exact_path = _ksq_answer_path(qhash)

    if exact_path.exists():
        _increment_hit_count(exact_path)
        parsed = _parse_ksq_file(exact_path)
        return [parsed]

    base = _ksq_answers_dir()
    if not base.exists():
        return []

    scored: list[tuple[float, dict]] = []
    for md_file in base.rglob("*.md"):
        try:
            parsed = _parse_ksq_file(md_file)
        except Exception:
            continue
        stored_q = parsed.get("question", "")
        score = _jaccard(question, stored_q)
        scored.append((score, parsed))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    results: list[dict] = []
    for _score, parsed in top:
        if _score > 0:
            _increment_hit_count(parsed["path"])
            results.append(parsed)

    return results


# ---------------------------------------------------------------------------
# Search Patterns
# ---------------------------------------------------------------------------


def save_search_pattern(pattern: str, effective: bool, context: str) -> None:
    """
    Append a search pattern entry to ``.research/memory/search_patterns.md``.
    """
    path = _search_patterns_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    section = "Effective" if effective else "Ineffective"
    entry = f'- pattern: "{pattern}", context: "{context}", hit_count: 1'

    if not path.exists():
        now = _now_iso()
        initial = (
            f"---\nupdated_at: {now}\n---\n\n"
            f"## Effective\n\n"
            f"## Ineffective\n"
        )
        path.write_text(initial, encoding=FILE_ENCODING)

    text = path.read_text(encoding=FILE_ENCODING)

    now = _now_iso()
    text = re.sub(
        r"(^updated_at:\s*).*$",
        rf"\g<1>{now}",
        text,
        count=1,
        flags=re.MULTILINE,
    )

    pattern_sec = rf"(^## {re.escape(section)}\s*$)(.*?)(?=^## |\Z)"
    m = re.search(pattern_sec, text, flags=re.MULTILINE | re.DOTALL)
    if m:
        insertion_point = m.end(2)
        existing_body = m.group(2).rstrip("\n")
        new_body = existing_body + "\n" + entry + "\n"
        text = text[: m.start(2)] + new_body + text[insertion_point:]
    else:
        text = text.rstrip("\n") + f"\n\n## {section}\n{entry}\n"

    path.write_text(text, encoding=FILE_ENCODING)


def load_search_patterns() -> dict:
    """
    Return ``{"effective": [...], "ineffective": [...]}`` parsed from
    ``.research/memory/search_patterns.md``.
    """
    path = _search_patterns_path()
    if not path.exists():
        return {"effective": [], "ineffective": []}

    text = path.read_text(encoding=FILE_ENCODING)
    result: dict = {"effective": [], "ineffective": []}

    for section_key, section_label in (("effective", "Effective"), ("ineffective", "Ineffective")):
        body = _extract_section(text, section_label)
        if not body:
            continue
        for line in body.splitlines():
            line = line.strip()
            if not line.startswith("- "):
                continue
            item: dict = {}
            for key in ("pattern", "context", "hit_count"):
                m = re.search(rf'{key}:\s*"?([^",\n]+)"?', line)
                if m:
                    val: object = m.group(1).strip().strip('"')
                    item[key] = int(val) if key == "hit_count" else val
            if item:
                result[section_key].append(item)

    return result


# ---------------------------------------------------------------------------
# MEMORY.md index
# ---------------------------------------------------------------------------


def update_memory_index() -> None:
    """
    Rebuild ``.research/memory/MEMORY.md`` index (200-line cap).

    Covers:
      ## KSQ Answers (N)
      ## Search Patterns

    Paper content is tracked in the library module — not listed here.
    """
    ksq_dir_path = _ksq_answers_dir()
    patterns = load_search_patterns()

    ksq_lines: list[str] = []
    if ksq_dir_path.exists():
        for md_file in sorted(ksq_dir_path.rglob("*.md")):
            text = md_file.read_text(encoding=FILE_ENCODING)
            hash_m = re.search(r"^question_hash:\s*(.+)$", text, flags=re.MULTILINE)
            question_m = re.search(r"^question:\s*(.+)$", text, flags=re.MULTILINE)
            confidence_m = re.search(r"^confidence:\s*(.+)$", text, flags=re.MULTILINE)
            qhash = hash_m.group(1).strip() if hash_m else md_file.stem
            question = question_m.group(1).strip() if question_m else "(unknown)"
            conf = confidence_m.group(1).strip() if confidence_m else "?"
            ksq_lines.append(f"- {qhash} — {question} (confidence: {conf})")

    lines: list[str] = [
        "# Memory Index",
        "",
        f"## KSQ Answers ({len(ksq_lines)})",
    ]
    lines.extend(ksq_lines or ["_(none)_"])
    lines += [
        "",
        "## Search Patterns",
        f"- effective: {len(patterns['effective'])}  |  ineffective: {len(patterns['ineffective'])}",
        "",
    ]

    if len(lines) > 200:
        lines = lines[:200]

    content = "\n".join(lines)
    index_path = _memory_index_path()
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(content, encoding=FILE_ENCODING)
