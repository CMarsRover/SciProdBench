#!/usr/bin/env python3
"""Collect paper metadata from PubMed and journal APIs.

This module intentionally uses public metadata APIs instead of scraping article
pages directly. It is more stable, friendlier to publishers, and enough for
building a topic-based paper candidate list for later PDF/download pipelines.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence


PUBMED_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
CROSSREF_WORKS_URL = "https://api.crossref.org/works"

DEFAULT_JOURNALS = [
    "Nature",
    "Nature Chemistry",
    "Nature Materials",
    "Nature Nanotechnology",
    "Nature Communications",
    "Science",
    "Science Advances",
    "Journal of the American Chemical Society",
    "Angewandte Chemie International Edition",
    "Chemical Reviews",
    "Chemical Science",
    "Chem",
    "ACS Macro Letters",
    "Macromolecules",
    "Polymer Chemistry",
    "Advanced Materials",
]

KEYWORD_ALIASES = {
    "高分子": ["polymer", "macromolecule", "polymeric"],
    "高分子类": ["polymer", "macromolecule", "polymeric"],
    "聚合物": ["polymer", "macromolecule", "polymeric"],
    "化学": ["chemistry", "chemical"],
}


@dataclass
class PaperRecord:
    title: str
    authors: list[str]
    journal: str
    year: str
    doi: str
    pmid: str
    url: str
    abstract: str
    source: str
    query: str


def expand_keyword(keyword: str) -> str:
    """Expand common Chinese scientific keywords into English API queries."""
    terms = [keyword]
    for needle, aliases in KEYWORD_ALIASES.items():
        if needle in keyword:
            terms.extend(aliases)
    deduped = list(dict.fromkeys(term.strip() for term in terms if term.strip()))
    if len(deduped) == 1:
        return deduped[0]
    return " OR ".join(deduped)


def request_json(url: str, params: dict[str, str | int], user_agent: str) -> dict:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def request_text(url: str, params: dict[str, str | int], user_agent: str) -> str:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": user_agent},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8")


def collect_pubmed(
    query: str,
    *,
    max_results: int,
    from_year: int | None,
    to_year: int | None,
    user_agent: str,
) -> list[PaperRecord]:
    pubmed_query = query
    if from_year or to_year:
        start = from_year or 1800
        end = to_year or 3000
        pubmed_query = f"({query}) AND ({start}:{end}[dp])"

    search_data = request_json(
        PUBMED_ESEARCH_URL,
        {
            "db": "pubmed",
            "term": pubmed_query,
            "retmode": "json",
            "retmax": max_results,
            "sort": "relevance",
        },
        user_agent,
    )
    pmids = search_data.get("esearchresult", {}).get("idlist", [])
    if not pmids:
        return []

    xml_text = request_text(
        PUBMED_EFETCH_URL,
        {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
        },
        user_agent,
    )
    root = ET.fromstring(xml_text)
    return [_parse_pubmed_article(article, query) for article in root.findall(".//PubmedArticle")]


def _parse_pubmed_article(article: ET.Element, query: str) -> PaperRecord:
    citation = article.find(".//MedlineCitation")
    pmid = text_or_empty(citation, "./PMID") if citation is not None else ""
    title = flatten_text(article.find(".//ArticleTitle"))
    abstract_parts = [flatten_text(node) for node in article.findall(".//Abstract/AbstractText")]
    journal = text_or_empty(article, ".//Journal/Title")
    year = (
        text_or_empty(article, ".//JournalIssue/PubDate/Year")
        or text_or_empty(article, ".//ArticleDate/Year")
        or text_or_empty(article, ".//DateCompleted/Year")
    )
    doi = ""
    for article_id in article.findall(".//ArticleIdList/ArticleId"):
        if article_id.attrib.get("IdType") == "doi" and article_id.text:
            doi = article_id.text.strip()
            break
    authors = []
    for author in article.findall(".//AuthorList/Author"):
        last = text_or_empty(author, "./LastName")
        initials = text_or_empty(author, "./Initials")
        collective = text_or_empty(author, "./CollectiveName")
        name = collective or " ".join(part for part in [last, initials] if part)
        if name:
            authors.append(name)

    return PaperRecord(
        title=title,
        authors=authors,
        journal=journal,
        year=year,
        doi=doi,
        pmid=pmid,
        url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
        abstract=" ".join(part for part in abstract_parts if part),
        source="pubmed",
        query=query,
    )


def collect_crossref_journals(
    query: str,
    *,
    journals: Sequence[str],
    per_journal: int,
    from_year: int | None,
    to_year: int | None,
    user_agent: str,
    sleep_seconds: float,
) -> list[PaperRecord]:
    records: list[PaperRecord] = []
    for journal in journals:
        params: dict[str, str | int] = {
            "query": query,
            "query.container-title": journal,
            "rows": per_journal,
            "sort": "relevance",
            "select": "title,author,container-title,published-print,published-online,issued,DOI,URL,abstract",
            "filter": _crossref_filter(from_year, to_year),
        }
        try:
            data = request_json(CROSSREF_WORKS_URL, params, user_agent)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"[warn] Crossref query failed for {journal}: {exc}")
            continue

        for item in data.get("message", {}).get("items", []):
            if not _journal_matches(item, journal):
                continue
            records.append(_parse_crossref_item(item, query))
        time.sleep(sleep_seconds)
    return records


def _crossref_filter(from_year: int | None, to_year: int | None) -> str:
    filters = ["type:journal-article"]
    if from_year:
        filters.append(f"from-pub-date:{from_year}-01-01")
    if to_year:
        filters.append(f"until-pub-date:{to_year}-12-31")
    return ",".join(filters)


def _journal_matches(item: dict, journal: str) -> bool:
    containers = [value.lower() for value in item.get("container-title", [])]
    journal_lower = journal.lower()
    return any(journal_lower == value or journal_lower in value for value in containers)


def _parse_crossref_item(item: dict, query: str) -> PaperRecord:
    doi = item.get("DOI", "")
    return PaperRecord(
        title=first(item.get("title", [])),
        authors=[format_crossref_author(author) for author in item.get("author", [])],
        journal=first(item.get("container-title", [])),
        year=str(extract_crossref_year(item) or ""),
        doi=doi,
        pmid="",
        url=item.get("URL", f"https://doi.org/{doi}" if doi else ""),
        abstract=strip_tags(item.get("abstract", "")),
        source="crossref",
        query=query,
    )


def dedupe_records(records: Iterable[PaperRecord]) -> list[PaperRecord]:
    seen: set[str] = set()
    deduped: list[PaperRecord] = []
    for record in records:
        key = (record.doi or record.pmid or record.title).lower()
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(record)
    return deduped


def write_json(records: Sequence[PaperRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([asdict(record) for record in records], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_csv(records: Sequence[PaperRecord], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "title",
                "authors",
                "journal",
                "year",
                "doi",
                "pmid",
                "url",
                "abstract",
                "source",
                "query",
            ],
        )
        writer.writeheader()
        for record in records:
            row = asdict(record)
            row["authors"] = "; ".join(record.authors)
            writer.writerow(row)


def text_or_empty(node: ET.Element | None, path: str) -> str:
    if node is None:
        return ""
    found = node.find(path)
    if found is None or found.text is None:
        return ""
    return found.text.strip()


def flatten_text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return "".join(node.itertext()).strip()


def first(values: Sequence[str]) -> str:
    return values[0] if values else ""


def extract_crossref_year(item: dict) -> int | None:
    for field in ["published-print", "published-online", "issued"]:
        date_parts = item.get(field, {}).get("date-parts", [])
        if date_parts and date_parts[0]:
            return date_parts[0][0]
    return None


def format_crossref_author(author: dict) -> str:
    parts = [author.get("family", ""), author.get("given", "")]
    return " ".join(part for part in parts if part).strip()


def strip_tags(value: str) -> str:
    text = value.replace("<jats:p>", "").replace("</jats:p>", " ")
    return " ".join(text.split())


def build_user_agent() -> str:
    email = os.getenv("NCBI_EMAIL") or os.getenv("CROSSREF_MAILTO")
    suffix = f" mailto:{email}" if email else ""
    return f"DRA-paper-collection/0.1{suffix}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Search PubMed and selected Nature/Science/chemistry journals by topic."
    )
    parser.add_argument("keyword", help="Topic or keyword, e.g. 高分子类 or polymer electrolyte")
    parser.add_argument("--max-pubmed", type=int, default=20, help="Max PubMed records")
    parser.add_argument("--per-journal", type=int, default=10, help="Max Crossref records per journal")
    parser.add_argument("--from-year", type=int, default=None, help="Earliest publication year")
    parser.add_argument("--to-year", type=int, default=None, help="Latest publication year")
    parser.add_argument(
        "--journals",
        nargs="*",
        default=DEFAULT_JOURNALS,
        help="Journal names queried through Crossref",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=["pubmed", "crossref"],
        default=["pubmed", "crossref"],
        help="Metadata sources to query",
    )
    parser.add_argument("--output", default="outputs/papers.json", help="JSON output path")
    parser.add_argument("--csv", default="", help="Optional CSV output path")
    parser.add_argument("--sleep", type=float, default=1.0, help="Delay between Crossref journal queries")
    parser.add_argument(
        "--no-expand",
        action="store_true",
        help="Do not expand built-in Chinese keyword aliases",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    query = args.keyword if args.no_expand else expand_keyword(args.keyword)
    user_agent = build_user_agent()

    records: list[PaperRecord] = []
    if "pubmed" in args.sources:
        records.extend(
            collect_pubmed(
                query,
                max_results=args.max_pubmed,
                from_year=args.from_year,
                to_year=args.to_year,
                user_agent=user_agent,
            )
        )
    if "crossref" in args.sources:
        records.extend(
            collect_crossref_journals(
                query,
                journals=args.journals,
                per_journal=args.per_journal,
                from_year=args.from_year,
                to_year=args.to_year,
                user_agent=user_agent,
                sleep_seconds=args.sleep,
            )
        )

    deduped = dedupe_records(records)
    output_path = Path(args.output)
    write_json(deduped, output_path)
    if args.csv:
        write_csv(deduped, Path(args.csv))

    print(f"query: {query}")
    print(f"records: {len(deduped)}")
    print(f"json: {output_path}")
    if args.csv:
        print(f"csv: {args.csv}")


if __name__ == "__main__":
    main()
