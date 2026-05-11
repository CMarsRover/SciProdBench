#!/usr/bin/env python3
"""Download open-access PDFs for records produced by paper_crawler.py.

The downloader only follows public metadata routes:

1. PubMed PMID -> PubMed Central PMCID -> PMC PDF.
2. DOI -> Unpaywall best OA location, when an email is provided.
3. DOI -> Crossref license/link metadata PDF URLs.
4. Record URL, when it already points to a PDF.

Paywalled articles are skipped and recorded in the manifest.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable


NCBI_ELINK_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/elink.fcgi"
NCBI_IDCONV_URL = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/"
PMC_OA_URL = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"
CROSSREF_WORKS_URL = "https://api.crossref.org/works"
UNPAYWALL_URL = "https://api.unpaywall.org/v2"


@dataclass
class DownloadResult:
    title: str
    doi: str
    pmid: str
    status: str
    pdf_url: str
    file_path: str
    source: str
    reason: str


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON list: {path}")
    return [item for item in data if isinstance(item, dict)]


def request_json(url: str, params: dict[str, str], user_agent: str) -> dict[str, Any]:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def request_text(url: str, params: dict[str, str], user_agent: str) -> str:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": user_agent},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read().decode("utf-8")


def find_pdf_candidates(
    record: dict[str, Any],
    *,
    email: str,
    user_agent: str,
) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    url = str(record.get("url") or "")
    doi = normalize_doi(str(record.get("doi") or ""))
    pmid = str(record.get("pmid") or "").strip()

    if url.lower().endswith(".pdf"):
        candidates.append(("record_url", url))

    if pmid:
        pmc_url = pmid_to_pmc_pdf_url(pmid, email, user_agent)
        if pmc_url:
            candidates.append(("pmc", pmc_url))

    if doi and email:
        unpaywall_url = doi_to_unpaywall_pdf_url(doi, email, user_agent)
        if unpaywall_url:
            candidates.append(("unpaywall", unpaywall_url))

    if doi:
        candidates.extend(("crossref", pdf_url) for pdf_url in doi_to_crossref_pdf_urls(doi, user_agent))

    return dedupe_candidates(candidates)


def pmid_to_pmc_pdf_url(pmid: str, email: str, user_agent: str) -> str:
    pmcid = pmid_to_pmcid(pmid, email, user_agent)
    if not pmcid:
        return ""

    package_url = pmcid_to_oa_package_url(pmcid, user_agent)
    if package_url:
        return package_url
    return f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/pdf/"


def pmid_to_pmcid(pmid: str, email: str, user_agent: str) -> str:
    params = {
        "ids": pmid,
        "format": "json",
        "tool": "DRA-paper-pdf-downloader",
    }
    if email:
        params["email"] = email
    try:
        data = request_json(NCBI_IDCONV_URL, params, user_agent)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        data = {}

    for record in data.get("records", []):
        pmcid = str(record.get("pmcid") or "")
        if pmcid:
            return pmcid

    try:
        xml_text = request_text(
            NCBI_ELINK_URL,
            {
                "dbfrom": "pubmed",
                "db": "pmc",
                "id": pmid,
                "retmode": "xml",
            },
            user_agent,
        )
    except (urllib.error.URLError, TimeoutError):
        return ""

    root = ET.fromstring(xml_text)
    pmc_id = ""
    for node in root.findall(".//LinkSetDb/Link/Id"):
        if node.text:
            pmc_id = f"PMC{node.text.strip()}"
            break
    return pmc_id


def pmcid_to_oa_package_url(pmcid: str, user_agent: str) -> str:
    try:
        xml_text = request_text(PMC_OA_URL, {"id": pmcid}, user_agent)
    except (urllib.error.URLError, TimeoutError):
        return ""

    root = ET.fromstring(xml_text)
    for link in root.findall(".//link"):
        if link.attrib.get("format") != "tgz":
            continue
        href = link.attrib.get("href", "")
        if href.startswith("ftp://ftp.ncbi.nlm.nih.gov/"):
            return href.replace("ftp://ftp.ncbi.nlm.nih.gov/", "https://ftp.ncbi.nlm.nih.gov/", 1)
        return href
    return ""


def doi_to_unpaywall_pdf_url(doi: str, email: str, user_agent: str) -> str:
    try:
        data = request_json(
            f"{UNPAYWALL_URL}/{urllib.parse.quote(doi, safe='')}",
            {"email": email},
            user_agent,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return ""

    locations = [data.get("best_oa_location") or {}]
    locations.extend(data.get("oa_locations") or [])
    for location in locations:
        pdf_url = location.get("url_for_pdf")
        if pdf_url:
            return str(pdf_url)
    return ""


def doi_to_crossref_pdf_urls(doi: str, user_agent: str) -> list[str]:
    try:
        data = request_json(
            f"{CROSSREF_WORKS_URL}/{urllib.parse.quote(doi, safe='')}",
            {},
            user_agent,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []

    urls: list[str] = []
    for link in data.get("message", {}).get("link", []) or []:
        content_type = str(link.get("content-type") or "").lower()
        url = str(link.get("URL") or "")
        if url and ("pdf" in content_type or url.lower().endswith(".pdf")):
            urls.append(url)
    return urls


def download_first_pdf(
    candidates: Iterable[tuple[str, str]],
    destination: Path,
    user_agent: str,
) -> tuple[str, str, str]:
    for source, url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/pdf,*/*"})
            with urllib.request.urlopen(req, timeout=45) as response:
                content_type = response.headers.get("Content-Type", "").lower()
                content = response.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = str(exc)
            continue

        if url.lower().endswith((".tar.gz", ".tgz")):
            pdf_content = extract_pdf_from_tgz(content)
            if pdf_content:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(pdf_content)
                return source, url, ""
            last_error = "PMC OA package did not contain a PDF"
            continue

        if not looks_like_pdf(content, content_type):
            last_error = f"not a PDF response: {content_type or 'unknown content-type'}"
            continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return source, url, ""

    return "", "", locals().get("last_error", "no open PDF candidate")


def extract_pdf_from_tgz(content: bytes) -> bytes:
    with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
        for member in archive.getmembers():
            if not member.isfile() or not member.name.lower().endswith(".pdf"):
                continue
            extracted = archive.extractfile(member)
            if extracted is None:
                continue
            pdf_content = extracted.read()
            if looks_like_pdf(pdf_content, "application/pdf"):
                return pdf_content
    return b""


def looks_like_pdf(content: bytes, content_type: str) -> bool:
    return content.startswith(b"%PDF") or "application/pdf" in content_type


def dedupe_candidates(candidates: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    seen: set[str] = set()
    deduped: list[tuple[str, str]] = []
    for source, url in candidates:
        if not url or url in seen:
            continue
        seen.add(url)
        deduped.append((source, url))
    return deduped


def normalize_doi(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", value, flags=re.IGNORECASE)
    return value


def make_filename(record: dict[str, Any], index: int) -> str:
    return f"{index:04d}.pdf"


def write_manifest(results: list[DownloadResult], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".json":
        path.write_text(
            json.dumps([asdict(result) for result in results], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(results[0]).keys()) if results else [])
        if results:
            writer.writeheader()
            for result in results:
                writer.writerow(asdict(result))


def build_user_agent(email: str) -> str:
    suffix = f" mailto:{email}" if email else ""
    return f"DRA-paper-pdf-downloader/0.1{suffix}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download open-access PDFs from paper_crawler JSON output.")
    parser.add_argument("json_file", help="JSON file produced by paper_crawler.py")
    parser.add_argument("--out-dir", default="paper_collection/pdfs", help="Directory for downloaded PDFs")
    parser.add_argument(
        "--manifest",
        default="paper_collection/outputs/pdf_download_manifest.csv",
        help="CSV or JSON download manifest path",
    )
    parser.add_argument(
        "--email",
        default=os.getenv("UNPAYWALL_EMAIL") or os.getenv("CROSSREF_MAILTO") or os.getenv("NCBI_EMAIL") or "",
        help="Email for Unpaywall/Crossref/NCBI polite API usage",
    )
    parser.add_argument("--limit", type=int, default=0, help="Only process the first N records; 0 means all")
    parser.add_argument("--max-downloads", type=int, default=0, help="Stop after N successful downloads; 0 means no cap")
    parser.add_argument("--sleep", type=float, default=1.0, help="Delay between records")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records = load_records(Path(args.json_file))
    if args.limit > 0:
        records = records[: args.limit]

    out_dir = Path(args.out_dir)
    user_agent = build_user_agent(args.email)
    results: list[DownloadResult] = []

    if not args.email:
        print("[warn] No email provided. Unpaywall lookup will be skipped.")

    for index, record in enumerate(records, start=1):
        destination = out_dir / make_filename(record, index)
        candidates = find_pdf_candidates(record, email=args.email, user_agent=user_agent)
        source, pdf_url, reason = download_first_pdf(candidates, destination, user_agent)
        status = "downloaded" if source else "skipped"
        if status == "downloaded":
            print(f"[ok] {index}/{len(records)} {destination}")
        else:
            print(f"[skip] {index}/{len(records)} {record.get('title', '')}: {reason}")

        results.append(
            DownloadResult(
                title=str(record.get("title") or ""),
                doi=normalize_doi(str(record.get("doi") or "")),
                pmid=str(record.get("pmid") or ""),
                status=status,
                pdf_url=pdf_url,
                file_path=str(destination if source else ""),
                source=source,
                reason=reason,
            )
        )
        downloaded = sum(1 for result in results if result.status == "downloaded")
        if args.max_downloads > 0 and downloaded >= args.max_downloads:
            print(f"[done] reached --max-downloads={args.max_downloads}")
            break
        time.sleep(args.sleep)

    write_manifest(results, Path(args.manifest))
    downloaded = sum(1 for result in results if result.status == "downloaded")
    print(f"downloaded: {downloaded}/{len(results)}")
    print(f"manifest: {args.manifest}")


if __name__ == "__main__":
    main()
