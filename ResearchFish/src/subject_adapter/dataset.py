"""Access layer for a `subject_outputs/{subject}` directory.

Layout produced by subject_collector:

    subject_outputs/{subject}/
    └── data/
        ├── papers.json                 论文记录列表
        ├── fulltext/{n}_{title}.txt    markdown 化正文
        └── references/{n}_references.json
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


@dataclass(frozen=True)
class Paper:
    """一篇论文的记录 + 就地读取正文/引用的能力。"""

    record: dict[str, Any]
    data_dir: Path

    @property
    def paper_id(self) -> str:
        return self.record["paper_id"]

    @property
    def title(self) -> str:
        return self.record.get("title", "")

    @property
    def doi(self) -> str | None:
        return self.record.get("doi")

    @property
    def year(self) -> int | None:
        raw = self.record.get("year")
        try:
            return int(raw) if raw else None
        except (TypeError, ValueError):
            return None

    @property
    def metadata(self) -> dict[str, Any]:
        return self.record.get("metadata") or {}

    @property
    def abstract(self) -> str:
        return self.metadata.get("abstract") or ""

    @property
    def venue(self) -> str | None:
        return self.metadata.get("publication_venue_name_unified")

    @property
    def authors(self) -> list[str]:
        return [a["name"] for a in (self.metadata.get("author") or []) if a.get("name")]

    def fulltext(self) -> str:


        return (self.data_dir / self.record["content_file"]).read_text(
            encoding="utf-8", errors="replace")

    def references(self) -> list[dict[str, Any]]:
        path = self.record.get("references_file")
        if not path:
            return []
        payload = json.loads((self.data_dir / path).read_text(encoding="utf-8"))
        return payload.get("references", [])


@dataclass(frozen=True)
class SubjectDataset:
    subject_dir: Path

    @property
    def data_dir(self) -> Path:
        return self.subject_dir / "data"

    def papers(self, limit: int = 0) -> list[Paper]:
        records = json.loads(
            (self.data_dir / "papers.json").read_text(encoding="utf-8"))
        if limit > 0:
            records = records[:limit]
        return [Paper(r, self.data_dir) for r in records]

    def __iter__(self) -> Iterator[Paper]:
        return iter(self.papers())


def vlm_dir(out_root: Path, paper_id: str) -> Path:
    """产物目录 `{out_root}/{paper_id}/vlm/`，与 run_pipeline.discover_papers 的约定一致。"""
    path = out_root / paper_id / "vlm"
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
