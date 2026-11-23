#!/usr/bin/env python3
"""Convert single-paper question generation results into paired rubric inputs."""


from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Mapping, OrderedDict as OrderedDictT
from collections import OrderedDict


JsonDict = Dict[str, Any]


def _paper_key(record: Mapping[str, Any]) -> str:
    """Group key: the source paper filename without the embedded question id.

    'source_question' looks like '@10.1101_575449.json (q_80863637)'.
    """
    raw = str(record.get("source_question") or record.get("source_original") or record.get("paper_id") or "unknown")
    return raw.split(" (")[0].strip()


def _safe_name(paper_key: str, max_len: int = 60) -> str:
    """Turn a paper key into a filesystem- and prefix-friendly slug."""
    name = paper_key.lstrip("@")
    name = re.sub(r"\.json$", "", name)
    name = re.sub(r"[^0-9A-Za-z]+", "_", name).strip("_")
    return name[:max_len] or "paper"


def _normalize_seed_rubric(gpt_reason: Any) -> str:
    """Normalise the GPT_reason seed rubric so the loader splits it on ';'.

    The loader's `_normalize_expert_rubrics` splits a string on the ASCII ';'.
    GPT_reason uses the full-width '；', so we convert it to keep each clause a
    separate expert rubric (R1, R2, ...).
    """
    text = str(gpt_reason or "").strip()
    return text.replace("；", ";")


def _anchor_title(paper_key: str) -> str:
    return _safe_name(paper_key).replace("_", " ")


def _reference_item(ref_key: str, value: Mapping[str, Any]) -> JsonDict:
    """Shape one cited paper into the loader's reference-list item format.

    ref_key is e.g. 'ref_6'; value is {ref_num, title, citation_type, citation_context}.
    paper.paper_id drives the visible ref id used by the evaluation gate.
    """
    ref_num = value.get("ref_num")
    return {
        "ref_num": ref_num,
        "raw_text": value.get("raw_text", ""),
        "citation_type": value.get("citation_type", ""),
        "citation_context": value.get("citation_context", ""),
        "visible_to_agent": True,
        "paper": {
            "paper_id": ref_key,
            "doi": value.get("doi"),
            "title": value.get("title", ""),
            "year": value.get("year"),
            "venue": value.get("venue"),
            "url": value.get("url"),
            "authors": value.get("authors", []),
            "abstract": value.get("abstract"),
        },
    }


def _merge_cited_papers(records: List[Mapping[str, Any]]) -> "OrderedDictT[str, JsonDict]":
    """Union cited_papers across a paper's records; prefer richer metadata."""
    merged: "OrderedDictT[str, JsonDict]" = OrderedDict()
    for rec in records:
        cited = (rec.get("source_subgraph") or {}).get("cited_papers") or {}
        if not isinstance(cited, Mapping):
            continue
        for ref_key, value in cited.items():
            if not isinstance(value, Mapping):
                continue
            existing = merged.get(ref_key)

            richer = len(str(value.get("citation_context", ""))) + len(str(value.get("title", "")))
            if existing is None or richer > existing.get("_richness", -1):
                stored = dict(value)
                stored["_richness"] = richer
                merged[ref_key] = stored
    for value in merged.values():
        value.pop("_richness", None)
    return merged


def build_bundles(batch: Any) -> List[JsonDict]:
    """Accept QaAgent results or question records and group them by paper."""
    paper_id = None
    if isinstance(batch, Mapping):
        paper_id = batch.get("paper_id")
        batch = batch["final_questions"] if "final_questions" in batch else [batch]
    if not isinstance(batch, list) or not batch:
        raise ValueError("Input must contain at least one final question")
    groups: "OrderedDictT[str, List[Mapping[str, Any]]]" = OrderedDict()
    for entry in batch:
        if not isinstance(entry, Mapping):
            raise ValueError("Each question record must be a JSON object")
        question = entry.get("question") if isinstance(entry.get("question"), Mapping) else entry
        merged = dict(question)
        merged.setdefault("source_question", entry.get("source_question"))
        merged.setdefault("source_original", entry.get("source_original"))
        merged.setdefault("paper_id", entry.get("paper_id") or paper_id)
        text = merged.get("rewrite_text_cn") or merged.get("text") or merged.get("query")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Each question requires nonempty text or query")
        merged["text"] = text.strip()
        groups.setdefault(_paper_key(merged), []).append(merged)

    bundles: List[JsonDict] = []
    for index, (paper_key, questions) in enumerate(groups.items()):
        slug = _safe_name(paper_key)
        prefix = f"{index:03d}"
        file_stem = f"{prefix}_{slug}"

        records = []
        for q in questions:
            anti = q.get("anti_retrieval") or {}
            records.append(
                {
                    "question_id": q.get("question_id"),
                    "query": str(q.get("rewrite_text_cn") or q.get("text") or "").strip(),
                    "rubrics": _normalize_seed_rubric(anti.get("GPT_reason")),
                    "source_subgraph": q.get("source_subgraph") or {},
                }
            )

        query_rubrics = {
            "prefix": prefix,
            "paper_id": paper_key,
            "source_query_file": None,
            "record_count": len(records),
            "records": records,
        }

        cited = _merge_cited_papers(questions)
        citation = {
            "anchor": {
                "paper_id": "anchor",
                "doi": None,
                "title": _anchor_title(paper_key),
                "year": None,
                "venue": None,
                "url": None,
                "authors": [],
                "abstract": None,
            },
            "references": [_reference_item(k, v) for k, v in cited.items()],
            "meta": {
                "generated_by": "convert_questions.py",
                "paper": paper_key,
                "reference_count": len(cited),
            },
        }

        bundles.append(
            {
                "file_stem": file_stem,
                "paper_key": paper_key,
                "query_rubrics": query_rubrics,
                "citation": citation,
            }
        )
    return bundles


def write_bundles(bundles: List[JsonDict], out_dir: Path, source_file: str) -> None:
    qr_dir = out_dir / "query_rubrics"
    cit_dir = out_dir / "citation"
    qr_dir.mkdir(parents=True, exist_ok=True)
    cit_dir.mkdir(parents=True, exist_ok=True)

    for bundle in bundles:
        stem = bundle["file_stem"]
        bundle["query_rubrics"]["source_query_file"] = source_file
        (qr_dir / f"{stem}.json").write_text(
            json.dumps(bundle["query_rubrics"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (cit_dir / f"{stem}.json").write_text(
            json.dumps(bundle["citation"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to a QaAgent result or question-record JSON.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Output taskbundle directory (query_rubrics/ + citation/ created inside).",
    )
    args = parser.parse_args()

    try:
        batch = json.loads(args.input.read_text(encoding="utf-8"))
        bundles = build_bundles(batch)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Conversion failed: {error}\n")
    write_bundles(bundles, args.out_dir, source_file=str(args.input))

    total_records = sum(b["query_rubrics"]["record_count"] for b in bundles)
    total_refs = sum(b["citation"]["meta"]["reference_count"] for b in bundles)
    print(f"[convert] input        : {args.input}")
    print(f"[convert] output dir   : {args.out_dir}")
    print(f"[convert] papers       : {len(bundles)}")
    print(f"[convert] records      : {total_records}")
    print(f"[convert] references   : {total_refs} (union across records)")
    print()
    for b in bundles:
        qr = b["query_rubrics"]
        print(f"  {b['file_stem']:<48} records={qr['record_count']}  refs={b['citation']['meta']['reference_count']}")


if __name__ == "__main__":
    main()
