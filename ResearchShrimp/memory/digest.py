"""
memory/digest.py — Periodic digest / compaction for the memory store.

Call ``run_digest()`` after every N queries to:
  1. Merge near-duplicate KSQ answers (Jaccard >= 0.7).
  2. Remove search pattern entries with hit_count == 0.
  3. LRU-evict L1/L2 sections from paper cache (keep most-recent 100).
  4. Rebuild the MEMORY.md index.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config import FILE_ENCODING, memory_dir
from memory.memory_store import (
    _extract_section,
    _ksq_answers_dir,
    _papers_dir,
    _parse_ksq_file,
    _remove_section,
    _search_patterns_path,
    load_search_patterns,
    update_memory_index,
)
from memory.router import PaperLevel

_LRU_PAPER_LIMIT = 100  # Keep L1/L2 for the most-recently accessed N papers.


# ---------------------------------------------------------------------------
# Step 1: Merge near-duplicate KSQ answers
# ---------------------------------------------------------------------------


def _jaccard(a: str, b: str) -> float:
    tokens_a = set(a.lower().split())
    tokens_b = set(b.lower().split())
    if not tokens_a and not tokens_b:
        return 1.0
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _merge_ksq_duplicates() -> None:
    """
    Merge KSQ answer files whose questions are Jaccard-similar >= 0.7.

    For each cluster of duplicates, keep the file with the highest hit_count
    and delete the others (after transferring their hit counts to the winner).
    """
    base = _ksq_answers_dir()
    if not base.exists():
        return

    files = list(base.rglob("*.md"))
    if len(files) < 2:
        return

    parsed_list = []
    for f in files:
        try:
            parsed = _parse_ksq_file(f)
            parsed_list.append(parsed)
        except Exception:
            continue

    merged: set[int] = set()  # indices already merged away

    for i in range(len(parsed_list)):
        if i in merged:
            continue
        cluster_indices = [i]
        for j in range(i + 1, len(parsed_list)):
            if j in merged:
                continue
            q_i = parsed_list[i].get("question", "")
            q_j = parsed_list[j].get("question", "")
            if _jaccard(q_i, q_j) >= 0.7:
                cluster_indices.append(j)

        if len(cluster_indices) < 2:
            continue

        # Pick the winner: highest hit_count; break ties by confidence.
        winner_idx = max(
            cluster_indices,
            key=lambda idx: (
                parsed_list[idx].get("hit_count", 0),
                parsed_list[idx].get("confidence", 0.0),
            ),
        )
        total_hits = sum(parsed_list[idx].get("hit_count", 0) for idx in cluster_indices)

        # Update winner's hit_count.
        winner_path: Path = parsed_list[winner_idx]["path"]
        winner_text = winner_path.read_text(encoding=FILE_ENCODING)
        winner_text = re.sub(
            r"^hit_count:\s*\d+",
            f"hit_count: {total_hits}",
            winner_text,
            count=1,
            flags=re.MULTILINE,
        )
        winner_path.write_text(winner_text, encoding=FILE_ENCODING)

        # Delete the losers.
        for idx in cluster_indices:
            if idx == winner_idx:
                continue
            loser_path: Path = parsed_list[idx]["path"]
            try:
                loser_path.unlink()
                # Remove empty parent bucket dirs.
                try:
                    loser_path.parent.rmdir()
                except OSError:
                    pass
            except FileNotFoundError:
                pass
            merged.add(idx)


# ---------------------------------------------------------------------------
# Step 2: Clean search patterns with hit_count == 0
# ---------------------------------------------------------------------------


def _clean_search_patterns() -> None:
    """Remove entries with hit_count == 0 from search_patterns.md."""
    path = _search_patterns_path()
    if not path.exists():
        return

    text = path.read_text(encoding=FILE_ENCODING)
    lines = text.splitlines(keepends=True)
    cleaned: list[str] = []

    for line in lines:
        # Check if this is a pattern entry line.
        if re.match(r"^\s*- pattern:", line):
            m = re.search(r"hit_count:\s*(\d+)", line)
            if m and int(m.group(1)) == 0:
                continue  # Drop zero-hit entries.
        cleaned.append(line)

    path.write_text("".join(cleaned), encoding=FILE_ENCODING)


# ---------------------------------------------------------------------------
# Step 3: LRU eviction of L1/L2 from paper cache
# ---------------------------------------------------------------------------


def _parse_last_accessed(text: str) -> Optional[datetime]:
    """Extract last_accessed datetime from YAML front-matter."""
    m = re.search(r"^last_accessed:\s*(.+)$", text, flags=re.MULTILINE)
    if not m:
        return None
    try:
        raw = m.group(1).strip()
        # Accept ISO 8601 with trailing Z.
        raw = raw.replace("Z", "+00:00")
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


def _evict_old_paper_levels() -> None:
    """
    Keep L1/L2 only for the _LRU_PAPER_LIMIT most-recently-accessed papers.

    Papers beyond the limit have their ``## L1`` and ``## L2`` sections
    stripped (the file is kept; L0 is permanent).
    """
    papers_dir_path = _papers_dir()
    if not papers_dir_path.exists():
        return

    md_files = list(papers_dir_path.glob("*.md"))
    if len(md_files) <= _LRU_PAPER_LIMIT:
        return  # Nothing to evict.

    # Sort by last_accessed descending (most recent first).
    def _sort_key(f: Path):
        try:
            text = f.read_text(encoding=FILE_ENCODING)
            dt = _parse_last_accessed(text)
            if dt:
                return dt
        except Exception:
            pass
        return datetime.min.replace(tzinfo=timezone.utc)

    sorted_files = sorted(md_files, key=_sort_key, reverse=True)
    to_evict = sorted_files[_LRU_PAPER_LIMIT:]

    for paper_file in to_evict:
        text = paper_file.read_text(encoding=FILE_ENCODING)
        # Remove L2 first, then L1.
        for level_tag in ("L2", "L1"):
            if _extract_section(text, level_tag) is not None:
                text = _remove_section(text, level_tag)
        paper_file.write_text(text, encoding=FILE_ENCODING)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def run_digest() -> None:
    """
    Full digest cycle:

    1. Merge KSQ answer files with Jaccard >= 0.7 (keep higher hit_count).
    2. Remove search pattern entries with hit_count == 0.
    3. LRU-evict L1/L2 from paper cache; keep most-recent 100 papers.
    4. Rebuild MEMORY.md index.
    """
    _merge_ksq_duplicates()
    _clean_search_patterns()
    _evict_old_paper_levels()
    update_memory_index()
