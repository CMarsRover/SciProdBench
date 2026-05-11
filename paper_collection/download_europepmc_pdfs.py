#!/usr/bin/env python3
"""Download open-access PDFs from Europe PMC by topic query."""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


EUROPEPMC_SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
USER_AGENT = "DRA-paper-collection/0.1"


def request_json(url: str, params: dict[str, str | int]) -> dict[str, Any]:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def pick_pdf_url(record: dict[str, Any]) -> str:
    urls = record.get("fullTextUrlList", {}).get("fullTextUrl", []) or []
    for item in urls:
        if item.get("documentStyle") == "pdf" and item.get("site") == "Europe_PMC":
            return str(item.get("url") or "")
    for item in urls:
        if item.get("documentStyle") == "pdf":
            return str(item.get("url") or "")
    return ""


def download_pdf(url: str, path: Path) -> int:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"},
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "").lower()
        chunks = []
        while True:
            chunk = response.read(1024 * 256)
            if not chunk:
                break
            chunks.append(chunk)
    content = b"".join(chunks)
    if not (content.startswith(b"%PDF") or "application/pdf" in content_type):
        raise RuntimeError(f"not a PDF response: {content_type or 'unknown content-type'}")
    path.write_bytes(content)
    return len(content)


def search_records(query: str, page_size: int) -> list[dict[str, Any]]:
    data = request_json(
        EUROPEPMC_SEARCH_URL,
        {
            "query": query,
            "format": "json",
            "pageSize": page_size,
            "resultType": "core",
        },
    )
    return data.get("resultList", {}).get("result", []) or []


def write_outputs(records: list[dict[str, Any]], json_path: Path, csv_path: Path) -> None:
    json_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    fieldnames = [
        "title",
        "authors",
        "journal",
        "year",
        "doi",
        "pmid",
        "pmcid",
        "pdf_url",
        "file_path",
        "bytes",
        "source",
        "query",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download open-access PDFs from Europe PMC.")
    parser.add_argument("--query", required=True, help="Europe PMC query string")
    parser.add_argument("--out-dir", required=True, help="Directory for downloaded PDFs")
    parser.add_argument("--json", required=True, help="Metadata JSON output path")
    parser.add_argument("--csv", required=True, help="Metadata CSV output path")
    parser.add_argument("--target", type=int, default=20, help="Number of PDFs to download")
    parser.add_argument("--page-size", type=int, default=80, help="Europe PMC candidate page size")
    parser.add_argument("--sleep", type=float, default=0.2, help="Delay after each successful download")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    query = args.query
    if "HAS_PDF:Y" not in query:
        query = f"({query}) HAS_PDF:Y"
    if "OPEN_ACCESS:Y" not in query:
        query = f"({query}) OPEN_ACCESS:Y"

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    candidates = search_records(query, args.page_size)
    print(f"[search] {len(candidates)} candidates")

    records: list[dict[str, Any]] = []
    for item in candidates:
        if len(records) >= args.target:
            break
        pdf_url = pick_pdf_url(item)
        if not pdf_url:
            continue

        pmcid = str(item.get("pmcid") or "")
        doi = str(item.get("doi") or "")
        title = str(item.get("title") or "paper")
        path = out_dir / f"{len(records) + 1:04d}.pdf"

        try:
            size = download_pdf(pdf_url, path)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip] {title[:80]}: {exc}")
            continue

        records.append(
            {
                "title": title,
                "authors": item.get("authorString", ""),
                "journal": item.get("journalTitle", ""),
                "year": item.get("pubYear", ""),
                "doi": doi,
                "pmid": item.get("pmid") or "",
                "pmcid": pmcid,
                "pdf_url": pdf_url,
                "file_path": str(path),
                "bytes": size,
                "source": "europepmc",
                "query": query,
            }
        )
        print(f"[ok] {len(records)}/{args.target} {path} ({size} bytes)")
        time.sleep(args.sleep)

    write_outputs(records, Path(args.json), Path(args.csv))
    print(f"downloaded: {len(records)}/{args.target}")
    print(f"json: {args.json}")
    print(f"csv: {args.csv}")
    print(f"dir: {args.out_dir}")


if __name__ == "__main__":
    main()
