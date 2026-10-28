"""Orchestration: subject_outputs -> Step 2/Step 6 的输入产物.

两个阶段互相独立，可分别或一起跑：
  sections   -> {paper_id}_restored_sections.json   (Step 2 输入)
  citations  -> {paper_id}_citation_graph.json      (Step 6 输入)

citations 阶段会先并发把全部 DOI 的 Crossref 数据抓好（带缓存与重试），再做纯本地
的组装——网络与计算分离，中断重跑不会重复打网络。
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .citations import build_citation_graph
from .crossref import CrossrefCache, fetch_many
from .dataset import Paper, SubjectDataset, vlm_dir, write_json
from .sections import extract_sections


@dataclass
class StageResult:
    ok: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)
    reports: list[dict[str, Any]] = field(default_factory=list)


def build_sections(
    dataset: SubjectDataset,
    out_root: Path,
    *,
    limit: int = 0,
    log: Callable[[str], None] = print,
) -> StageResult:
    result = StageResult()
    papers = dataset.papers(limit)

    for paper in papers:
        try:
            payload = extract_sections(paper.fulltext(), paper.title)
        except Exception as exc:                            # noqa: BLE001
            result.failed.append((paper.paper_id, f"{type(exc).__name__}: {exc}"))
            continue

        write_json(
            vlm_dir(out_root, paper.paper_id) / f"{paper.paper_id}_restored_sections.json",
            payload)
        result.ok += 1
        result.reports.append({
            "paper_id": paper.paper_id,
            "found_count": payload["found_count"],
        })

    _log_sections(result, len(papers), log)
    return result


def build_citations(
    dataset: SubjectDataset,
    out_root: Path,
    cache_dir: Path,
    *,
    limit: int = 0,
    workers: int = 8,
    max_retries: int = 4,
    use_crossref: bool = True,
    log: Callable[[str], None] = print,
) -> StageResult:
    result = StageResult()
    papers = dataset.papers(limit)

    crossref: dict[str, list[dict] | None] = {}
    if use_crossref:
        crossref = _fetch_crossref(papers, cache_dir, workers, max_retries, log)

    for paper in papers:
        try:
            refs = crossref.get(paper.doi) if paper.doi else None
            graph, report = build_citation_graph(paper, refs)
        except Exception as exc:                            # noqa: BLE001
            result.failed.append((paper.paper_id, f"{type(exc).__name__}: {exc}"))
            continue

        write_json(
            vlm_dir(out_root, paper.paper_id) / f"{paper.paper_id}_citation_graph.json",
            graph)
        result.ok += 1
        result.reports.append(report)

    _log_citations(result, len(papers), log)
    return result


def _fetch_crossref(
    papers: list[Paper],
    cache_dir: Path,
    workers: int,
    max_retries: int,
    log: Callable[[str], None],
) -> dict[str, list[dict] | None]:
    dois = [p.doi for p in papers if p.doi]
    log(f"[crossref] 抓取 {len(set(dois))} 个 DOI（{workers} 并发，缓存 {cache_dir}）")

    done = 0
    total = len(set(dois))

    def progress(_doi: str, _refs: list[dict] | None) -> None:
        nonlocal done
        done += 1
        if done % 25 == 0 or done == total:
            print(f"\r[crossref] {done}/{total}", end="", file=sys.stderr, flush=True)

    cache = CrossrefCache(cache_dir)
    results = fetch_many(dois, cache, workers=workers,
                         max_retries=max_retries, on_done=progress)
    print("", file=sys.stderr)

    have = sum(1 for v in results.values() if v)
    empty = sum(1 for v in results.values() if v == [])
    err = sum(1 for v in results.values() if v is None)
    log(f"[crossref] 有引用数据 {have}，无引用数据 {empty}，查询失败 {err}")
    return results


def _log_sections(result: StageResult, total: int, log: Callable[[str], None]) -> None:
    log(f"[sections] total={total}  ok={result.ok}  failed={len(result.failed)}")
    counts = sorted(r["found_count"] for r in result.reports)
    if counts:
        low = sum(1 for c in counts if c <= 1)
        log(f"[sections] found_count: min={counts[0]} "
            f"median={counts[len(counts) // 2]} max={counts[-1]}；"
            f"≤1（章节识别失败）{low} 篇")
    for pid, err in result.failed[:20]:
        log(f"    [FAIL] {pid}: {err}")


def _log_citations(result: StageResult, total: int, log: Callable[[str], None]) -> None:
    log(f"[citations] total={total}  ok={result.ok}  failed={len(result.failed)}")
    if not result.reports:
        return

    source = Counter(r["source"] for r in result.reports)
    log("[citations] 编号来源: " + "  ".join(f"{k}={v}" for k, v in source.most_common()))

    entries = sum(r["entries"] for r in result.reports)
    joined = sum(r["joined"] for r in result.reports)
    with_ctx = sum(r["with_context"] for r in result.reports)
    log(f"[citations] 引用条目 {entries}；连回我方 references {joined} "
        f"({joined / max(entries, 1):.0%})；带正文上下文 {with_ctx} "
        f"({with_ctx / max(entries, 1):.0%})")

    empty = [r for r in result.reports if r["entries"] == 0]
    no_ctx = [r for r in result.reports if r["entries"] and r["with_context"] == 0]
    log(f"[citations] 无编号表（产出空引用图）{len(empty)} 篇；"
        f"有编号表但零上下文 {len(no_ctx)} 篇")
    for r in empty[:15]:
        log(f"    [无编号表] {r['paper_id']} (our_refs={r['our_refs']})")
    for pid, err in result.failed[:20]:
        log(f"    [FAIL] {pid}: {err}")
