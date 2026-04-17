"""
library/store.py — Paper file CRUD for the local library.

Manages .research/library/papers/{paper_id}.md files.
Each file uses a YAML front-matter header followed by level sections:

    ---
    paper_id: arxiv_2401_12345
    title: Some Paper Title
    source_type: web
    last_accessed: 2026-04-14T10:00:00Z
    ---

    ## L0
    title + abstract content here

    ## L1
    structured sections here (added on demand)

    ## L2
    EU graph content here (seed papers only)

Moved from memory/memory_store.py; path changed from
  .research/memory/papers/  →  .research/library/papers/
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from config import FILE_ENCODING, library_dir
from library.types import PaperLevel


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _papers_dir() -> Path:
    return library_dir() / "papers"


def _paper_path(paper_id: str) -> Path:
    return _papers_dir() / f"{paper_id}.md"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_section(text: str, level_tag: str) -> Optional[str]:
    """Return the body of ``## {level_tag}`` section, stripped, or None."""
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


def _remove_section(text: str, level_tag: str) -> str:
    """Remove a ``## {level_tag}`` section (heading + body) from *text*."""
    pattern = rf"^## {re.escape(level_tag)}\s*$"
    lines = text.splitlines(keepends=True)
    result: list[str] = []
    skip = False
    for line in lines:
        if re.match(pattern, line):
            skip = True
            continue
        if skip and re.match(r"^## ", line):
            skip = False
        if not skip:
            result.append(line)
    return "".join(result)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def save_paper(
    paper_id: str,
    title: str,
    content: str,
    source_type: str,
    level: PaperLevel = PaperLevel.L0,
    metadata: Optional[dict] = None,
) -> bool:
    """
    Persist *content* as section ``## {level}`` for *paper_id*.

    - Creates the file with YAML front-matter if it does not exist.
    - Appends the section if the file exists but the level is absent.
    - Skips (no-op) if the level section already exists.

    Returns True if a new section was written, False if it was skipped.
    """
    path = _paper_path(paper_id)
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.exists():
        existing = path.read_text(encoding=FILE_ENCODING)
        if _extract_section(existing, level.value) is not None:
            return False  # already present — no-op
        with path.open("a", encoding=FILE_ENCODING) as fh:
            fh.write(f"\n## {level.value}\n{content}\n")
        return True

    # New file
    now = _now_iso()
    extra_meta = ""
    if metadata:
        for k, v in metadata.items():
            extra_meta += f"{k}: {v}\n"
    header = (
        f"---\n"
        f"paper_id: {paper_id}\n"
        f"title: {title}\n"
        f"source_type: {source_type}\n"
        f"last_accessed: {now}\n"
        f"{extra_meta}"
        f"---\n\n"
    )
    body = f"## {level.value}\n{content}\n"
    path.write_text(header + body, encoding=FILE_ENCODING)
    return True


def load_paper_section(paper_id: str, level: PaperLevel) -> Optional[str]:
    """Return the body of section ``## {level}`` or None if absent."""
    path = _paper_path(paper_id)
    if not path.exists():
        return None
    return _extract_section(path.read_text(encoding=FILE_ENCODING), level.value)


def has_paper_level(paper_id: str, level: PaperLevel) -> bool:
    """Return True if the paper cache file contains section ``## {level}``."""
    return load_paper_section(paper_id, level) is not None


def load_paper_metadata(paper_id: str) -> Optional[dict]:
    """Return front-matter fields as a dict, or None if file not found."""
    path = _paper_path(paper_id)
    if not path.exists():
        return None
    text = path.read_text(encoding=FILE_ENCODING)
    result: dict = {}
    for field in ("paper_id", "title", "source_type", "last_accessed"):
        m = re.search(rf"^{field}:\s*(.+)$", text, flags=re.MULTILINE)
        if m:
            result[field] = m.group(1).strip()
    return result


def list_paper_ids() -> List[str]:
    """Return all paper_ids currently in the library."""
    d = _papers_dir()
    if not d.exists():
        return []
    return [f.stem for f in sorted(d.glob("*.md"))]


def touch_last_accessed(paper_id: str) -> None:
    """Update the ``last_accessed`` timestamp in a paper's front-matter."""
    path = _paper_path(paper_id)
    if not path.exists():
        return
    text = path.read_text(encoding=FILE_ENCODING)
    now = _now_iso()
    updated = re.sub(
        r"(^last_accessed:\s*).*$",
        rf"\g<1>{now}",
        text,
        count=1,
        flags=re.MULTILINE,
    )
    path.write_text(updated, encoding=FILE_ENCODING)
