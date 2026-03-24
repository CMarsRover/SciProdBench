#!/usr/bin/env python3
"""
citation_graph_builder.py
--------------------------
Input:  MinerU-extracted paper JSON (content_list format)
Output: structured JSON with anchor Paper + all cited Paper objects

Usage:
  python citation_graph_builder.py paper.json [--out output.json] [--s2-key YOUR_KEY]
"""

import json
import re
import time
import argparse
import sys
import hashlib
from html import unescape
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional, Callable
import requests
import xml.etree.ElementTree as ET
import concurrent.futures
import threading

# ─────────────────────────────────────────────
# Data model
# ─────────────────────────────────────────────

@dataclass
class Paper:
    paper_id:                 str
    doi:                      Optional[str]
    title:                    str
    year:                     Optional[int]
    venue:                    Optional[str]
    url:                      Optional[str]
    authors:                  list   # [{name, author_id, affiliations}]
    abstract:                 Optional[str]
    tldr:                     Optional[str]
    fields_of_study:          list
    embedding:                Optional[list]   # specter_v2
    citation_count:           int
    influential_citation_count: int
    open_access_pdf_url:      Optional[str]
    references:               list = field(default_factory=list)
    citations:                list = field(default_factory=list)
    # extra: citation type assigned from anchor context
    citation_type:            Optional[str] = None   # supportive | contrastive | derivative
    citation_context:         Optional[str] = None   # sentence(s) where cited in anchor
    doi_backfill_source:      Optional[str] = None   # raw|crossref|openalex|llm
    doi_backfill_confidence:  Optional[float] = None
    abstract_backfill_source: Optional[str] = None   # openalex|crossref|llm
    abstract_backfill_confidence: Optional[float] = None


# ─────────────────────────────────────────────
# Step 1: parse MinerU JSON
# ─────────────────────────────────────────────

def extract_text_from_content(content_list: list) -> str:
    """Flatten a MinerU paragraph_content / title_content list to plain text."""
    parts = []
    for c in content_list:
        if c.get("type") == "text":
            parts.append(c.get("content", ""))
    return " ".join(parts).strip()


def parse_mineru_json(path: str) -> dict:
    """
    Parse MinerU content_list JSON.
    Returns:
      {
        "title": str,
        "abstract": str,
        "body_text": str,           # full body paragraphs concatenated
        "raw_references": [str],    # reference list entries as plain text
        "inline_citations": [       # (context_sentence, ref_numbers)
            {"context": str, "ref_nums": [int]}
        ]
      }
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    title = ""
    abstract_parts = []
    body_parts = []
    raw_references = []
    inline_citations = []

    abstract_section = False

    for page in data:
        for item in page:
            itype = item.get("type", "")
            content = item.get("content", {})

            # ── title ──
            if itype == "title":
                txt = extract_text_from_content(content.get("title_content", []))
                level = content.get("level", 2)
                if level == 1 and not title:
                    title = txt
                # detect abstract section
                if re.search(r"\babstract\b", txt, re.I):
                    abstract_section = True
                elif level <= 2:
                    abstract_section = False

            # ── paragraph ──
            elif itype == "paragraph":
                para_content = content.get("paragraph_content", [])
                plain = extract_text_from_content(para_content)

                if abstract_section and not abstract_parts:
                    abstract_parts.append(plain)
                else:
                    body_parts.append(plain)

                # extract inline citation contexts
                # look for patterns like [1], [1,2], [1-3], (1), (1,2)
                cite_matches = re.findall(
                    r"[\[\(](\d[\d,\-\s]*)[\]\)]", plain
                )
                if cite_matches:
                    for m in cite_matches:
                        nums = _parse_ref_range(m)
                        if nums:
                            # grab surrounding context (~200 chars around citation)
                            pos = plain.find(f"[{m}]") if f"[{m}]" in plain else plain.find(f"({m})")
                            start = max(0, pos - 150)
                            end = min(len(plain), pos + 100)
                            ctx = plain[start:end].strip()
                            inline_citations.append({
                                "context": ctx,
                                "ref_nums": nums
                            })

            # ── reference list ──
            elif itype == "list" and content.get("list_type") == "reference_list":
                for li in content.get("list_items", []):
                    txt = extract_text_from_content(li.get("item_content", []))
                    txt = txt.strip()
                    # Accept if it starts with a number OR is long enough to be a real reference (filters out tiny misclassified fragments)
                    if txt and (re.match(r"^\[?\s*\d+\s*\]?[\.\)]?\s*", txt) or len(txt) > 20):
                        raw_references.append(txt)

    return {
        "title": title,
        "abstract": " ".join(abstract_parts).strip() or None,
        "body_text": " ".join(body_parts).strip(),
        "raw_references": raw_references,
        "inline_citations": inline_citations,
    }


def _parse_ref_range(s: str) -> list:
    """'1,2,3' or '1-3' → [1,2,3]"""
    nums = []
    s = s.strip()
    for part in s.split(","):
        part = part.strip()
        if "-" in part:
            try:
                a, b = part.split("-", 1)
                nums.extend(range(int(a.strip()), int(b.strip()) + 1))
            except ValueError:
                pass
        else:
            try:
                nums.append(int(part))
            except ValueError:
                pass
    return nums


# ─────────────────────────────────────────────
# Step 2: parse raw reference strings → titles
# ─────────────────────────────────────────────

def parse_reference_title(raw: str, default_ref_num: int = 0) -> tuple[int, str]:
    """
    Extract (ref_number, title) from a raw reference string.
    Handles common citation styles including standard numbered and APA.
    Returns (ref_number, "") if parsing fails.
    """
    raw = raw.strip()

    # get ref number
    m = re.match(r"^\[?\s*(\d+)\s*\]?[\.\)]?\s*", raw)
    if not m:
        ref_num = default_ref_num
        rest = raw
    else:
        ref_num = int(m.group(1))
        rest = raw[m.end():]

    # try to extract title
    # Strategy 1: title is often between author list and journal/year
    # Look for a segment in quotes or italics markers
    # Strategy 2: heuristic — after "et al." or after author names, before journal
    # We use a simple heuristic: find the first period after >20 chars that's followed by
    # a capitalized word (likely title start) and extract up to the next period

    # Remove author block: everything up to first period that ends an author list
    # Authors usually end with "et al." or a name followed by ". " before title
    
    # Try: find title as text between first ". " after author initials and next ". "
    # Common: "Smith J, Jones A. Title of paper. Journal. Year"
    #      or "1. Smith J, Jones A, et al. Title. J Immunol. 2020"
    
    # Split on ". " and find the title-like segment
    segments = re.split(r"\.\s+", rest)
    
    # Author segment is usually first, title is usually second
    # Title heuristic: starts with capital, length > 15, no "Vol" "doi" patterns
    for i, seg in enumerate(segments):
        seg = seg.strip()
        if (len(seg) > 15 and
            seg[0].isupper() and
            not re.match(r"(Vol|doi|http|www|\d{4})", seg) and
            i > 0):  # skip authors (index 0)
            return ref_num, seg

    # fallback: return second segment if exists
    if len(segments) > 1:
        return ref_num, segments[1].strip()

    return ref_num, ""


def normalize_doi(doi: str) -> str:
    """Normalize DOI text from URL / prefixed forms."""
    s = (doi or "").strip()
    if not s:
        return s
    s = re.sub(r"^https?://(dx\.)?doi\.org/", "", s, flags=re.I)
    s = re.sub(r"^doi:\s*", "", s, flags=re.I)
    s = s.strip().rstrip(".,;")
    return s


def clean_abstract_text(text: str) -> str:
    """Clean abstract text from HTML/JATS tags and normalize spacing."""
    if not text:
        return ""
    s = unescape(text)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def extract_doi_from_text(text: str) -> Optional[str]:
    """
    Extract DOI from arbitrary text using common DOI regex.
    Pattern adapted from Crossref guidance.
    """
    if not text:
        return None
    m = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", text, flags=re.I)
    if not m:
        return None
    return normalize_doi(m.group(0))


def extract_year_from_text(text: str) -> Optional[int]:
    """
    Extract a plausible publication year from reference text.
    Prefer the last year-like token because citation strings usually place year near the end.
    """
    if not text:
        return None
    years = re.findall(r"\b(19\d{2}|20\d{2})\b", text)
    if not years:
        return None
    y = int(years[-1])
    # Keep a conservative sanity range to avoid obvious parser noise.
    if 1900 <= y <= 2100:
        return y
    return None


# ─────────────────────────────────────────────
# Step 3: Semantic Scholar API
# ─────────────────────────────────────────────

S2_BASE = "https://api.semanticscholar.org/graph/v1"

PAPER_FIELDS = ",".join([
    "paperId", "externalIds", "title", "year",
    "venue", "publicationVenue",
    "authors.authorId", "authors.name", "authors.affiliations",
    "abstract", "tldr",
    "fieldsOfStudy", "s2FieldsOfStudy",
    "citationCount", "influentialCitationCount",
    "isOpenAccess", "openAccessPdf",
    "embedding.specter_v2",
])


class S2Cache:
    """
    Disk-backed JSON cache for S2 API responses.
    Keyed by DOI or normalized title to avoid redundant network calls.
    """
    def __init__(self, cache_dir: str = ".s2_cache"):
        self._dir = Path(cache_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._index_path = self._dir / "_index.json"
        self._index: dict[str, str] = {}
        if self._index_path.exists():
            try:
                self._index = json.loads(self._index_path.read_text("utf-8"))
            except Exception:
                self._index = {}

    @staticmethod
    def _key(text: str) -> str:
        return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()[:24]

    def get(self, lookup: str) -> Optional[dict]:
        k = self._key(lookup)
        if k not in self._index:
            return None
        fp = self._dir / self._index[k]
        if not fp.exists():
            return None
        try:
            return json.loads(fp.read_text("utf-8"))
        except Exception:
            return None

    def put(self, lookup: str, data: dict):
        k = self._key(lookup)
        fname = f"{k}.json"
        (self._dir / fname).write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        self._index[k] = fname
        self._save_index()

    def put_negative(self, lookup: str):
        """Cache a 'not found' to avoid re-querying."""
        k = self._key(lookup)
        fname = f"{k}.json"
        (self._dir / fname).write_text(json.dumps({"__not_found__": True}), "utf-8")
        self._index[k] = fname
        self._save_index()

    def _save_index(self):
        self._index_path.write_text(json.dumps(self._index, ensure_ascii=False), "utf-8")

    @property
    def size(self) -> int:
        return len(self._index)


_s2_cache = S2Cache()


def set_s2_cache_dir(cache_dir: str):
    global _s2_cache
    _s2_cache = S2Cache(cache_dir)


class S2RateLimiter:
    """Adaptive rate limiter that slows down on 429 and speeds up on success."""
    def __init__(self, base_delay: float = 1.2):
        self._base_delay = base_delay
        self._delay = base_delay
        self._max_delay = 60.0
        self._last_call = 0.0

    def wait(self):
        elapsed = time.time() - self._last_call
        if elapsed < self._delay:
            time.sleep(self._delay - elapsed)
        self._last_call = time.time()

    def on_success(self):
        self._delay = max(self._base_delay, self._delay * 0.8)

    def on_rate_limit(self):
        self._delay = min(self._max_delay, self._delay * 2.5)

    @property
    def current_delay(self):
        return self._delay


_s2_limiter = S2RateLimiter()


def s2_headers(api_key: str) -> dict:
    h = {"User-Agent": "citation-graph-builder/1.0"}
    if api_key:
        h["x-api-key"] = api_key
    return h


def _s2_request_with_retry(url: str, params: dict, api_key: str = "",
                           retries: int = 6, timeout: int = 20) -> tuple[Optional[requests.Response], str]:
    """
    Make a GET request to S2 with adaptive rate limiting and exponential backoff.
    Returns (response, status) where status is 'ok' | 'rate_limited' | 'not_found' | 'error'.
    """
    # Bypass local proxy for S2 API to avoid SSL interception issues
    no_proxy = {"http": None, "https": None}

    for attempt in range(retries):
        _s2_limiter.wait()
        try:
            resp = requests.get(
                url,
                params=params,
                headers=s2_headers(api_key),
                timeout=timeout,
                proxies=no_proxy,
            )
            if resp.status_code == 200:
                _s2_limiter.on_success()
                return resp, "ok"
            if resp.status_code == 429:
                _s2_limiter.on_rate_limit()
                backoff = min(120, 5 * (2 ** attempt))
                print(f"    [rate limit] 429 → backoff {backoff}s "
                      f"(adaptive delay now {_s2_limiter.current_delay:.1f}s)...",
                      file=sys.stderr)
                time.sleep(backoff)
                continue
            if resp.status_code == 404:
                return None, "not_found"
            print(f"    [s2 http {resp.status_code}]", file=sys.stderr)
            return None, "error"
        except requests.exceptions.Timeout:
            print(f"    [s2 timeout] attempt {attempt+1}/{retries}", file=sys.stderr)
            time.sleep(3 * (attempt + 1))
        except Exception as e:
            print(f"    [s2 error] {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    return None, "rate_limited"


def s2_get_by_doi(doi: str, api_key: str = "") -> Optional[dict]:
    """Fetch paper by DOI via S2 — uses the faster /paper/DOI:xxx endpoint."""
    if not doi:
        return None
    clean = normalize_doi(doi)
    if not clean:
        return None
    resp, status = _s2_request_with_retry(
        f"{S2_BASE}/paper/DOI:{clean}",
        params={"fields": PAPER_FIELDS},
        api_key=api_key,
    )
    if resp and status == "ok":
        return resp.json()
    return None


def s2_search(title: str, api_key: str = "", retries: int = 6) -> tuple[Optional[dict], str]:
    """
    Search S2 by title. Returns (best_match_dict, status).
    status is 'ok' | 'rate_limited' | 'not_found' | 'error'.
    """
    resp, status = _s2_request_with_retry(
        f"{S2_BASE}/paper/search",
        params={"query": title, "limit": 3, "fields": PAPER_FIELDS},
        api_key=api_key,
        retries=retries,
    )
    if not resp or status != "ok":
        return None, status
    results = resp.json().get("data", [])
    if not results:
        return None, "not_found"
    best = max(results, key=lambda r: _title_sim(title, r.get("title", "")))
    return best, "ok"


def s2_get_paper(paper_id: str, api_key: str = "") -> Optional[dict]:
    """Fetch paper by S2 paperId."""
    resp, status = _s2_request_with_retry(
        f"{S2_BASE}/paper/{paper_id}",
        params={"fields": PAPER_FIELDS},
        api_key=api_key,
    )
    if resp and status == "ok":
        return resp.json()
    return None


def s2_batch_by_ids(
    ids: list[str],
    api_key: str = "",
    batch_size: int = 200,
    log_fn: Callable = lambda m: None,
) -> dict[str, dict]:
    """
    Batch-fetch papers from S2 using POST /paper/batch.
    `ids` can be DOI:xxx, PMID:xxx, S2 paper IDs, etc.
    Returns {id_string: raw_paper_dict}.
    """
    no_proxy = {"http": None, "https": None}
    results: dict[str, dict] = {}

    for start in range(0, len(ids), batch_size):
        chunk = ids[start : start + batch_size]
        _s2_limiter.wait()
        try:
            resp = requests.post(
                f"{S2_BASE}/paper/batch",
                params={"fields": PAPER_FIELDS},
                json={"ids": chunk},
                headers=s2_headers(api_key),
                timeout=30,
                proxies=no_proxy,
            )
            if resp.status_code == 200:
                _s2_limiter.on_success()
                data = resp.json()
                for paper_id, paper_data in zip(chunk, data):
                    if paper_data is not None:
                        results[paper_id] = paper_data
                log_fn(f"      [batch] fetched {len([d for d in data if d])} / {len(chunk)} papers")
            elif resp.status_code == 429:
                _s2_limiter.on_rate_limit()
                log_fn(f"      [batch] rate limited, waiting...")
                time.sleep(30)
                # retry this chunk once
                _s2_limiter.wait()
                resp2 = requests.post(
                    f"{S2_BASE}/paper/batch",
                    params={"fields": PAPER_FIELDS},
                    json={"ids": chunk},
                    headers=s2_headers(api_key),
                    timeout=30,
                    proxies=no_proxy,
                )
                if resp2.status_code == 200:
                    _s2_limiter.on_success()
                    data = resp2.json()
                    for paper_id, paper_data in zip(chunk, data):
                        if paper_data is not None:
                            results[paper_id] = paper_data
                    log_fn(f"      [batch retry] fetched {len([d for d in data if d])} / {len(chunk)} papers")
                else:
                    log_fn(f"      [batch retry] failed with {resp2.status_code}")
            else:
                log_fn(f"      [batch] HTTP {resp.status_code}")
        except Exception as e:
            log_fn(f"      [batch error] {e}")

    return results


def _title_sim(a: str, b: str) -> float:
    """Simple word-overlap similarity."""
    wa = set(re.findall(r"\w+", a.lower()))
    wb = set(re.findall(r"\w+", b.lower()))
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def parse_s2_paper(raw: dict) -> Paper:
    """Convert S2 raw API response to Paper dataclass."""
    ext = raw.get("externalIds") or {}
    pub_venue = raw.get("publicationVenue") or {}
    oa = raw.get("openAccessPdf") or {}
    emb = raw.get("embedding") or {}
    tldr_obj = raw.get("tldr") or {}

    return Paper(
        paper_id=raw.get("paperId", ""),
        doi=normalize_doi(ext.get("DOI") or "") or None,
        title=raw.get("title") or "",
        year=raw.get("year"),
        venue=raw.get("venue") or pub_venue.get("name"),
        url=f"https://www.semanticscholar.org/paper/{raw.get('paperId', '')}",
        authors=raw.get("authors") or [],
        abstract=raw.get("abstract"),
        tldr=tldr_obj.get("text"),
        fields_of_study=[
            f.get("category", "")
            for f in (raw.get("s2FieldsOfStudy") or [])
        ],
        embedding=emb.get("vector"),
        citation_count=raw.get("citationCount") or 0,
        influential_citation_count=raw.get("influentialCitationCount") or 0,
        open_access_pdf_url=oa.get("url"),
    )


# ─────────────────────────────────────────────
# Step 3b: DOI backfill callbacks
# ─────────────────────────────────────────────

def doi_from_crossref(raw_ref: str, ref_title: str, mailto: str = "") -> tuple[Optional[str], float]:
    """
    Backfill DOI using Crossref /works endpoint.
    Returns (doi, confidence).
    """
    try:
        params = {
            "rows": 5,
            "query.bibliographic": raw_ref or ref_title,
            "select": "DOI,title,score",
        }
        if mailto:
            params["mailto"] = mailto
        resp = requests.get(
            "https://api.crossref.org/works",
            params=params,
            headers={"User-Agent": "citation-graph-builder/1.1"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None, 0.0
        items = (resp.json().get("message") or {}).get("items") or []
        if not items:
            return None, 0.0

        # combine Crossref score + title overlap to reduce false matches
        best_doi = None
        best_score = -1.0
        for it in items:
            doi = normalize_doi(it.get("DOI") or "")
            titles = it.get("title") or []
            cand_title = titles[0] if titles else ""
            cf_score = float(it.get("score") or 0.0)
            sim = _title_sim(ref_title or raw_ref, cand_title)
            score = (sim * 0.7) + (min(cf_score, 100.0) / 100.0 * 0.3)
            if doi and score > best_score:
                best_doi = doi
                best_score = score

        if not best_doi:
            return None, 0.0
        return best_doi, round(max(0.0, min(1.0, best_score)), 3)
    except Exception:
        return None, 0.0


def doi_from_openalex(raw_ref: str, ref_title: str, mailto: str = "") -> tuple[Optional[str], float]:
    """
    Backfill DOI using OpenAlex /works search.
    Returns (doi, confidence).
    """
    try:
        params = {
            "search": ref_title or raw_ref,
            "per-page": 5,
        }
        if mailto:
            params["mailto"] = mailto
        resp = requests.get(
            "https://api.openalex.org/works",
            params=params,
            headers={"User-Agent": "citation-graph-builder/1.1"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None, 0.0
        results = resp.json().get("results") or []
        if not results:
            return None, 0.0

        best_doi = None
        best_score = -1.0
        for it in results:
            doi_url = it.get("doi") or ""
            doi = normalize_doi(doi_url)
            cand_title = it.get("display_name") or ""
            sim = _title_sim(ref_title or raw_ref, cand_title)
            if doi and sim > best_score:
                best_doi = doi
                best_score = sim

        if not best_doi:
            return None, 0.0
        return best_doi, round(max(0.0, min(1.0, best_score)), 3)
    except Exception:
        return None, 0.0


def doi_from_llm_search(
    raw_ref: str,
    ref_title: str,
    llm_api_key: str = "",
    llm_base_url: str = "http://35.220.164.252:3888/v1/messages",
) -> tuple[Optional[str], float]:
    """
    Backfill DOI via LLM search/citation parsing.
    Returns (doi, confidence).
    """
    if not llm_api_key:
        return None, 0.0
    system = (
        "You are a scientific reference resolver. "
        "Infer the most likely DOI from a noisy reference string. "
        "Return JSON only: {\"doi\": string|null, \"confidence\": number}."
    )
    user = (
        f"Reference title: {ref_title}\n"
        f"Reference raw string: {raw_ref}\n"
        "If uncertain, set doi to null."
    )
    try:
        r = requests.post(
            llm_base_url,
            headers={
                "x-api-key": llm_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-opus-4-6",
                "max_tokens": 180,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
            timeout=30,
        )
        if r.status_code != 200:
            return None, 0.0
        txt = r.json()["content"][0]["text"]
        txt = txt.strip().replace("```json", "").replace("```", "")
        obj = json.loads(txt)
        doi = normalize_doi(obj.get("doi") or "")
        conf = float(obj.get("confidence") or 0.0)
        if doi:
            # keep a safety regex gate in case model returns malformed content
            extracted = extract_doi_from_text(doi)
            if extracted:
                return extracted, round(max(0.0, min(1.0, conf)), 3)
        return None, 0.0
    except Exception:
        return None, 0.0


def run_doi_backfill_callbacks(
    raw_ref: str,
    ref_title: str,
    methods: list[str],
    crossref_mailto: str = "",
    openalex_mailto: str = "",
    llm_api_key: str = "",
    llm_base_url: str = "http://35.220.164.252:3888/v1/messages",
) -> tuple[Optional[str], Optional[str], float]:
    """
    Run DOI backfill methods in order and stop at first hit.
    Returns (doi, source, confidence).
    """
    callbacks: dict[str, Callable[[], tuple[Optional[str], float]]] = {
        "crossref": lambda: doi_from_crossref(raw_ref, ref_title, crossref_mailto),
        "openalex": lambda: doi_from_openalex(raw_ref, ref_title, openalex_mailto),
        "llm": lambda: doi_from_llm_search(raw_ref, ref_title, llm_api_key, llm_base_url),
    }
    for method in methods:
        fn = callbacks.get(method)
        if not fn:
            continue
        doi, conf = fn()
        if doi:
            return normalize_doi(doi), method, conf
    return None, None, 0.0


def openalex_abstract_from_inverted_index(inv_idx: dict) -> str:
    """Rebuild abstract string from OpenAlex abstract_inverted_index."""
    if not inv_idx:
        return ""
    pos_words = []
    for word, positions in inv_idx.items():
        for p in positions:
            pos_words.append((int(p), word))
    if not pos_words:
        return ""
    pos_words.sort(key=lambda x: x[0])
    tokens = [w for _, w in pos_words]
    return " ".join(tokens).strip()


def abstract_from_openalex(
    doi: str,
    ref_title: str,
    raw_ref: str,
    mailto: str = "",
) -> tuple[Optional[str], float]:
    """
    Backfill abstract via OpenAlex.
    Prefer DOI query, then title search fallback.
    """
    try:
        params = {}
        if mailto:
            params["mailto"] = mailto

        if doi:
            did = normalize_doi(doi).lower()
            resp = requests.get(
                f"https://api.openalex.org/works/https://doi.org/{did}",
                params=params,
                headers={"User-Agent": "citation-graph-builder/1.2"},
                timeout=15,
            )
            if resp.status_code == 200:
                work = resp.json() or {}
                abs_txt = clean_abstract_text(
                    openalex_abstract_from_inverted_index(work.get("abstract_inverted_index") or {})
                )
                if abs_txt:
                    return abs_txt, 0.98

        params2 = {"search": ref_title or raw_ref, "per-page": 5}
        if mailto:
            params2["mailto"] = mailto
        resp = requests.get(
            "https://api.openalex.org/works",
            params=params2,
            headers={"User-Agent": "citation-graph-builder/1.2"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None, 0.0
        results = resp.json().get("results") or []
        best_abs = None
        best_score = -1.0
        for it in results:
            cand_title = it.get("display_name") or ""
            sim = _title_sim(ref_title or raw_ref, cand_title)
            abs_txt = clean_abstract_text(
                openalex_abstract_from_inverted_index(it.get("abstract_inverted_index") or {})
            )
            if abs_txt and sim > best_score:
                best_abs = abs_txt
                best_score = sim
        if best_abs:
            return best_abs, round(max(0.0, min(1.0, best_score)), 3)
        return None, 0.0
    except Exception:
        return None, 0.0


def abstract_from_pubmed(
    doi: str,
    ref_title: str,
    raw_ref: str,
    api_key: str = "",
) -> tuple[Optional[str], float]:
    """
    Backfill abstract via PubMed E-utilities.
    Prefer DOI query, then title query fallback.
    """
    try:
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        common_params = {"db": "pubmed", "retmode": "json"}
        if api_key:
            common_params["api_key"] = api_key

        terms = []
        if doi:
            terms.append(f"{normalize_doi(doi)}[AID]")
        if ref_title:
            terms.append(f"{ref_title}[Title]")
        elif raw_ref:
            terms.append(raw_ref)

        for idx, term in enumerate(terms):
            s_params = dict(common_params)
            s_params.update({"term": term, "retmax": 1, "sort": "relevance"})
            s_resp = requests.get(f"{base}/esearch.fcgi", params=s_params, timeout=15)
            if s_resp.status_code != 200:
                continue
            id_list = ((s_resp.json() or {}).get("esearchresult") or {}).get("idlist") or []
            if not id_list:
                continue

            f_params = {"db": "pubmed", "id": id_list[0], "retmode": "xml"}
            if api_key:
                f_params["api_key"] = api_key
            f_resp = requests.get(f"{base}/efetch.fcgi", params=f_params, timeout=15)
            if f_resp.status_code != 200:
                continue

            root = ET.fromstring(f_resp.text)
            abs_nodes = root.findall(".//Abstract/AbstractText")
            parts = []
            for node in abs_nodes:
                label = (node.attrib.get("Label") or "").strip()
                txt = "".join(node.itertext()).strip()
                if not txt:
                    continue
                parts.append(f"{label}: {txt}" if label else txt)
            abs_txt = clean_abstract_text(" ".join(parts))
            if abs_txt:
                # DOI query confidence > title query confidence
                conf = 0.97 if idx == 0 and doi else 0.9
                return abs_txt, conf

        return None, 0.0
    except Exception:
        return None, 0.0


# ─────────────────────────────────────────────
# PubMed similar articles (ELink)
# ─────────────────────────────────────────────

def _pubmed_search_pmid(
    doi: str, title: str, api_key: str = ""
) -> Optional[str]:
    """Resolve a DOI or title to a PMID via ESearch."""
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    params: dict = {"db": "pubmed", "retmode": "json", "retmax": 1, "sort": "relevance"}
    if api_key:
        params["api_key"] = api_key

    terms = []
    if doi:
        terms.append(f"{normalize_doi(doi)}[AID]")
    if title:
        terms.append(f"{title}[Title]")

    for term in terms:
        try:
            resp = requests.get(
                f"{base}/esearch.fcgi",
                params={**params, "term": term},
                timeout=15,
            )
            if resp.status_code != 200:
                continue
            ids = ((resp.json() or {}).get("esearchresult") or {}).get("idlist") or []
            if ids:
                return ids[0]
        except Exception:
            continue
    return None


def pubmed_similar_articles(
    doi: str = "",
    title: str = "",
    pmid: str = "",
    api_key: str = "",
    max_results: int = 10,
) -> list[dict]:
    """
    Use PubMed ELink (neighbor_score) to find similar articles.
    Provide at least one of doi/title/pmid.
    Returns list of dicts: [{pmid, title, year, doi, abstract}, ...]
    """
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    if not pmid:
        pmid = _pubmed_search_pmid(doi, title, api_key) or ""
    if not pmid:
        return []

    try:
        link_params: dict = {
            "dbfrom": "pubmed",
            "db": "pubmed",
            "id": pmid,
            "cmd": "neighbor_score",
            "retmode": "json",
        }
        if api_key:
            link_params["api_key"] = api_key

        resp = requests.get(f"{base}/elink.fcgi", params=link_params, timeout=20)
        if resp.status_code != 200:
            return []

        data = resp.json()
        linksets = (data.get("linksets") or [{}])[0].get("linksetdbs") or []

        scored_ids = []
        for ls in linksets:
            if ls.get("linkname") == "pubmed_pubmed":
                for link in (ls.get("links") or []):
                    scored_ids.append((link.get("id", ""), int(link.get("score", 0))))
                break

        scored_ids.sort(key=lambda x: x[1], reverse=True)
        top_ids = [sid for sid, _ in scored_ids[:max_results] if sid != pmid]

        if not top_ids:
            return []

        # batch fetch metadata via efetch
        fetch_params: dict = {
            "db": "pubmed",
            "id": ",".join(top_ids),
            "retmode": "xml",
        }
        if api_key:
            fetch_params["api_key"] = api_key

        f_resp = requests.get(f"{base}/efetch.fcgi", params=fetch_params, timeout=20)
        if f_resp.status_code != 200:
            return []

        root = ET.fromstring(f_resp.text)
        results = []
        for article in root.findall(".//PubmedArticle"):
            med = article.find(".//MedlineCitation")
            art = med.find(".//Article") if med is not None else None
            if art is None:
                continue

            a_pmid = ""
            pmid_el = med.find("PMID") if med is not None else None
            if pmid_el is not None:
                a_pmid = (pmid_el.text or "").strip()

            a_title = ""
            t_el = art.find("ArticleTitle")
            if t_el is not None:
                a_title = "".join(t_el.itertext()).strip()

            a_year = None
            date_el = art.find(".//PubDate/Year")
            if date_el is not None and date_el.text:
                try:
                    a_year = int(date_el.text)
                except ValueError:
                    pass

            a_doi = None
            for eid in (art.findall(".//ELocationID") or []):
                if eid.attrib.get("EIdType") == "doi":
                    a_doi = normalize_doi(eid.text or "")
                    break
            if not a_doi:
                aid_list = article.find(".//PubmedData/ArticleIdList")
                if aid_list is not None:
                    for aid in aid_list.findall("ArticleId"):
                        if aid.attrib.get("IdType") == "doi":
                            a_doi = normalize_doi(aid.text or "")
                            break

            abs_nodes = art.findall(".//Abstract/AbstractText")
            abs_parts = []
            for node in abs_nodes:
                label = (node.attrib.get("Label") or "").strip()
                txt = "".join(node.itertext()).strip()
                if txt:
                    abs_parts.append(f"{label}: {txt}" if label else txt)
            a_abstract = clean_abstract_text(" ".join(abs_parts)) if abs_parts else None

            results.append({
                "pmid": a_pmid,
                "title": a_title,
                "year": a_year,
                "doi": a_doi,
                "abstract": a_abstract,
            })

        return results
    except Exception:
        return []


def abstract_from_crossref(
    doi: str,
    ref_title: str,
    raw_ref: str,
    mailto: str = "",
) -> tuple[Optional[str], float]:
    """
    Backfill abstract via Crossref.
    Prefer DOI query, then title search fallback.
    """
    try:
        params = {}
        if mailto:
            params["mailto"] = mailto

        if doi:
            did = normalize_doi(doi)
            resp = requests.get(
                f"https://api.crossref.org/works/{did}",
                params=params,
                headers={"User-Agent": "citation-graph-builder/1.2"},
                timeout=15,
            )
            if resp.status_code == 200:
                msg = (resp.json().get("message") or {})
                abs_txt = clean_abstract_text(msg.get("abstract") or "")
                if abs_txt:
                    return abs_txt, 0.95

        params2 = {
            "rows": 5,
            "query.bibliographic": raw_ref or ref_title,
            "select": "title,score,abstract",
        }
        if mailto:
            params2["mailto"] = mailto
        resp = requests.get(
            "https://api.crossref.org/works",
            params=params2,
            headers={"User-Agent": "citation-graph-builder/1.2"},
            timeout=15,
        )
        if resp.status_code != 200:
            return None, 0.0
        items = (resp.json().get("message") or {}).get("items") or []
        best_abs = None
        best_score = -1.0
        for it in items:
            titles = it.get("title") or []
            cand_title = titles[0] if titles else ""
            cf_score = float(it.get("score") or 0.0)
            sim = _title_sim(ref_title or raw_ref, cand_title)
            abs_txt = clean_abstract_text(it.get("abstract") or "")
            score = (sim * 0.7) + (min(cf_score, 100.0) / 100.0 * 0.3)
            if abs_txt and score > best_score:
                best_abs = abs_txt
                best_score = score
        if best_abs:
            return best_abs, round(max(0.0, min(1.0, best_score)), 3)
        return None, 0.0
    except Exception:
        return None, 0.0


def abstract_from_llm_search(
    doi: str,
    ref_title: str,
    raw_ref: str,
    llm_api_key: str = "",
    llm_base_url: str = "http://35.220.164.252:3888/v1/messages",
) -> tuple[Optional[str], float]:
    """
    Backfill abstract via LLM fallback.
    Returns null when uncertain to reduce hallucinations.
    """
    if not llm_api_key:
        return None, 0.0
    system = (
        "You extract paper abstracts. Return JSON only: "
        "{\"abstract\": string|null, \"confidence\": number}. "
        "If uncertain or no reliable abstract, return abstract=null."
    )
    user = (
        f"DOI: {doi or '(none)'}\n"
        f"Title: {ref_title}\n"
        f"Raw reference: {raw_ref}\n"
        "Return a concise abstract text if you are confident."
    )
    try:
        r = requests.post(
            llm_base_url,
            headers={
                "x-api-key": llm_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-opus-4-6",
                "max_tokens": 260,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            },
            timeout=30,
        )
        if r.status_code != 200:
            return None, 0.0
        txt = r.json()["content"][0]["text"]
        txt = txt.strip().replace("```json", "").replace("```", "")
        obj = json.loads(txt)
        abs_txt = clean_abstract_text(obj.get("abstract") or "")
        conf = float(obj.get("confidence") or 0.0)
        if len(abs_txt) >= 40 and conf >= 0.6:
            return abs_txt, round(max(0.0, min(1.0, conf)), 3)
        return None, 0.0
    except Exception:
        return None, 0.0


def run_abstract_backfill_callbacks(
    doi: str,
    raw_ref: str,
    ref_title: str,
    methods: list[str],
    pubmed_api_key: str = "",
    crossref_mailto: str = "",
    openalex_mailto: str = "",
    llm_api_key: str = "",
    llm_base_url: str = "http://35.220.164.252:3888/v1/messages",
) -> tuple[Optional[str], Optional[str], float]:
    """Run abstract backfill callbacks in order and stop at first hit."""
    callbacks: dict[str, Callable[[], tuple[Optional[str], float]]] = {
        "pubmed": lambda: abstract_from_pubmed(doi, ref_title, raw_ref, pubmed_api_key),
        "openalex": lambda: abstract_from_openalex(doi, ref_title, raw_ref, openalex_mailto),
        "crossref": lambda: abstract_from_crossref(doi, ref_title, raw_ref, crossref_mailto),
        "llm": lambda: abstract_from_llm_search(doi, ref_title, raw_ref, llm_api_key, llm_base_url),
    }
    for method in methods:
        fn = callbacks.get(method)
        if not fn:
            continue
        abstract, conf = fn()
        if abstract:
            return abstract, method, conf
    return None, None, 0.0


# ─────────────────────────────────────────────
# Step 4: build citation context map
# ─────────────────────────────────────────────

def build_context_map(inline_citations: list) -> dict:
    """
    inline_citations: [{"context": str, "ref_nums": [int]}]
    Returns: {ref_num: [context_str, ...]}
    """
    ctx_map = {}
    for ic in inline_citations:
        for n in ic["ref_nums"]:
            ctx_map.setdefault(n, []).append(ic["context"])
    return ctx_map


# ─────────────────────────────────────────────
# Step 5: main pipeline
# ─────────────────────────────────────────────

def build_citation_graph(
    input_json: str,
    api_key: str = "",
    max_refs: int = 100,
    min_year: Optional[int] = 2017,
    skip_embedding: bool = False,
    skip_s2: bool = False,
    enable_doi_backfill: bool = True,
    doi_backfill_methods: tuple[str, ...] = ("crossref", "openalex", "llm"),
    enable_abstract_backfill: bool = True,
    abstract_backfill_methods: tuple[str, ...] = ("pubmed", "openalex", "crossref", "llm"),
    pubmed_api_key: str = "",
    crossref_mailto: str = "",
    openalex_mailto: str = "",
    llm_api_key: str = "",
    llm_base_url: str = "http://35.220.164.252:3888/v1/messages",
    enable_pubmed_similar: bool = False,
    pubmed_similar_max: int = 15,
    verbose: bool = True,
    workers: int = 10,
) -> dict:
    """
    Full pipeline: MinerU JSON → structured citation graph.
    Returns dict ready for JSON serialization.
    """

    def log(msg):
        if verbose:
            print(msg, file=sys.stderr)

    # ── 1. parse document ──
    log(f"[1/4] Parsing MinerU JSON: {input_json}")
    parsed = parse_mineru_json(input_json)
    log(f"      title: {parsed['title'][:80]}")
    log(f"      raw refs found: {len(parsed['raw_references'])}")
    log(f"      inline citations found: {len(parsed['inline_citations'])}")

    # ── 2. resolve anchor paper via S2 ──
    log(f"[2/4] Resolving anchor paper on Semantic Scholar...")
    anchor_raw = None
    anchor_status = "skipped"
    if not skip_s2:
        anchor_raw, anchor_status = s2_search(parsed["title"], api_key)
    if not anchor_raw:
        if skip_s2:
            log("      S2 skipped by flag, building minimal anchor")
        elif anchor_status == "rate_limited":
            log("      WARNING: anchor lookup failed due to S2 rate limiting, building minimal anchor")
        else:
            log("      WARNING: anchor not found on S2, building minimal anchor")
        anchor_paper = Paper(
            paper_id="local_anchor",
            doi=None,
            title=parsed["title"],
            year=None,
            venue=None,
            url=None,
            authors=[],
            abstract=parsed["abstract"],
            tldr=None,
            fields_of_study=[],
            embedding=None,
            citation_count=0,
            influential_citation_count=0,
            open_access_pdf_url=None,
        )
    else:
        anchor_paper = parse_s2_paper(anchor_raw)
        if parsed["abstract"] and not anchor_paper.abstract:
            anchor_paper.abstract = parsed["abstract"]
        log(f"      found: {anchor_paper.paper_id} ({anchor_paper.year})")

    # ── 3. parse reference list and build context map ──
    log(f"[3/4] Parsing reference list and resolving on S2...")
    ctx_map = build_context_map(parsed["inline_citations"])

    ref_papers = []
    refs_to_process = parsed["raw_references"][:max_refs]
    doi_backfilled = 0
    doi_backfill_dist = {"raw": 0, "crossref": 0, "openalex": 0, "llm": 0}
    abstract_backfilled = 0
    abstract_backfill_dist = {"pubmed": 0, "openalex": 0, "crossref": 0, "llm": 0}
    refs_skipped_by_min_year = 0
    refs_skipped_unknown_year = 0
    refs_rate_limited = 0

    lock = threading.Lock()
    # ── 3a. pre-extract DOIs and batch-fetch via S2 Batch API ──
    batch_results: dict[str, dict] = {}
    if not skip_s2:
        doi_ids = []
        for raw_ref in refs_to_process:
            d = extract_doi_from_text(raw_ref)
            if d:
                doi_ids.append(f"DOI:{d}")
        if doi_ids:
            log(f"      [batch pre-fetch] {len(doi_ids)} DOIs extracted, batch-fetching...")
            batch_results = s2_batch_by_ids(doi_ids, api_key, log_fn=log)
            for bid, bdata in batch_results.items():
                _s2_cache.put(bid, bdata)
            log(f"      [batch pre-fetch] got {len(batch_results)} / {len(doi_ids)} papers")

    cache_hits = 0

    def process_ref(i, raw_ref):
        nonlocal doi_backfilled, refs_rate_limited, cache_hits
        nonlocal abstract_backfilled, refs_skipped_by_min_year, refs_skipped_unknown_year
        
        ref_num, ref_title = parse_reference_title(raw_ref, default_ref_num=i+1)
        if not ref_title:
            with lock:
                log(f"      [{i+1}/{len(refs_to_process)}] skip (no title parsed): {raw_ref[:60]}")
            return None

        with lock:
            log(f"      [{i+1}/{len(refs_to_process)}] searching: {ref_title[:60]}")

        raw = None
        s2_status = "skipped"

        if not skip_s2:
            inline_doi = extract_doi_from_text(raw_ref)

            # 1) check cache (DOI or title)
            cache_key = f"DOI:{inline_doi}" if inline_doi else ref_title
            cached = _s2_cache.get(cache_key)
            if cached is not None:
                if cached.get("__not_found__"):
                    s2_status = "not_found"
                    log(f"        → cache hit (not_found)")
                else:
                    raw = cached
                    s2_status = "ok"
                    cache_hits += 1
                    log(f"        → cache hit")

            # 2) check batch pre-fetch results
            if not raw and s2_status != "not_found" and inline_doi:
                bid = f"DOI:{inline_doi}"
                if bid in batch_results:
                    raw = batch_results[bid]
                    s2_status = "ok"
                    log(f"        → batch pre-fetch hit: DOI:{inline_doi}")

            # 3) individual DOI lookup
            if not raw and s2_status != "not_found" and inline_doi:
                raw = s2_get_by_doi(inline_doi, api_key)
                if raw:
                    with lock:
                        log(f"        → [{i+1}] S2 via DOI:{inline_doi}")
                    s2_status = "ok"
                    _s2_cache.put(f"DOI:{inline_doi}", raw)

            # 4) title search as last resort
            if not raw and s2_status not in ("ok", "not_found"):
                cached_title = _s2_cache.get(ref_title)
                if cached_title is not None:
                    if not cached_title.get("__not_found__"):
                        raw = cached_title
                        s2_status = "ok"
                        cache_hits += 1
                        log(f"        → cache hit (by title)")
                else:
                    raw, s2_status = s2_search(ref_title, api_key)
                    if raw:
                        _s2_cache.put(ref_title, raw)
                    elif s2_status == "not_found":
                        _s2_cache.put_negative(ref_title)

        with lock:
            if not raw:
                if skip_s2:
                    log(f"        → [{i+1}] S2 skipped")
                elif s2_status == "rate_limited":
                    refs_rate_limited += 1
                    log(f"        → [{i+1}] S2 rate limited (not a real 'not found')")
                else:
                    log(f"        → [{i+1}] not found on S2")
                p = Paper(
                    paper_id=f"local_ref_{ref_num}",
                    doi=None,
                    title=ref_title,
                    year=None,
                    venue=None,
                    url=None,
                    authors=[],
                    abstract=None,
                    tldr=None,
                    fields_of_study=[],
                    embedding=None,
                    citation_count=0,
                    influential_citation_count=0,
                    open_access_pdf_url=None,
                )
            else:
                p = parse_s2_paper(raw)
                log(f"        → [{i+1}] {p.paper_id} | {p.title[:50]}")

        # fast path: if DOI appears in raw string, prefer this deterministic extraction
        if not p.doi:
            raw_doi = extract_doi_from_text(raw_ref)
            if raw_doi:
                p.doi = raw_doi
                p.doi_backfill_source = "raw"
                p.doi_backfill_confidence = 1.0
                with lock:
                    doi_backfilled += 1
                    doi_backfill_dist["raw"] += 1
                    log(f"        → [{i+1}] DOI backfilled by raw regex: {p.doi}")

        # callback chain: Crossref -> OpenAlex -> LLM
        if enable_doi_backfill and not p.doi:
            doi, source, conf = run_doi_backfill_callbacks(
                raw_ref=raw_ref,
                ref_title=ref_title,
                methods=list(doi_backfill_methods),
                crossref_mailto=crossref_mailto,
                openalex_mailto=openalex_mailto,
                llm_api_key=llm_api_key,
                llm_base_url=llm_base_url,
            )
            if doi:
                p.doi = doi
                p.doi_backfill_source = source
                p.doi_backfill_confidence = conf
                with lock:
                    doi_backfilled += 1
                    if source in doi_backfill_dist:
                        doi_backfill_dist[source] += 1
                    log(f"        → [{i+1}] DOI backfilled by {source}: {doi}")

        # abstract callback chain: OpenAlex -> Crossref -> LLM
        if enable_abstract_backfill and not p.abstract:
            abstract, source, conf = run_abstract_backfill_callbacks(
                doi=p.doi or "",
                raw_ref=raw_ref,
                ref_title=ref_title,
                methods=list(abstract_backfill_methods),
                pubmed_api_key=pubmed_api_key,
                crossref_mailto=crossref_mailto,
                openalex_mailto=openalex_mailto,
                llm_api_key=llm_api_key,
                llm_base_url=llm_base_url,
            )
            if abstract:
                p.abstract = abstract
                p.abstract_backfill_source = source
                p.abstract_backfill_confidence = conf
                with lock:
                    abstract_backfilled += 1
                    if source in abstract_backfill_dist:
                        abstract_backfill_dist[source] += 1
                    log(f"        → [{i+1}] Abstract backfilled by {source}")

        # fallback year extraction from raw reference text
        if p.year is None:
            inferred_year = extract_year_from_text(raw_ref)
            if inferred_year is not None:
                p.year = inferred_year
                with lock:
                    log(f"        → [{i+1}] Year inferred from raw ref: {p.year}")

        # year filter: keep only papers >= min_year
        if min_year is not None:
            if p.year is None:
                with lock:
                    refs_skipped_unknown_year += 1
                    log(f"        → [{i+1}] skipped by year filter (unknown year, min_year={min_year})")
                return None
            if p.year < min_year:
                with lock:
                    refs_skipped_by_min_year += 1
                    log(f"        → [{i+1}] skipped by year filter ({p.year} < {min_year})")
                return None

        # attach citation context from anchor body
        contexts = ctx_map.get(ref_num, [])
        p.citation_context = " ... ".join(contexts[:2]) if contexts else None

        if skip_embedding:
            p.embedding = None

        return {
            "ref_num": ref_num,
            "raw_text": raw_ref[:300],
            "paper": asdict(p),
        }

    # ── 3.2 process references in parallel ──
    log(f"[3.2/4] Processing {len(refs_to_process)} references in parallel with {workers} workers...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(process_ref, i, raw_ref): i for i, raw_ref in enumerate(refs_to_process)}
        results = []
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res:
                results.append(res)
    
    results.sort(key=lambda x: x["ref_num"])
    ref_papers.extend(results)

    # ── 4. PubMed similar articles discovery ──
    similar_papers: list[dict] = []
    if enable_pubmed_similar:
        log(f"[4/5] Discovering similar articles via PubMed ELink...")
        anchor_doi = anchor_paper.doi or ""
        anchor_title = anchor_paper.title or ""
        sim_results = pubmed_similar_articles(
            doi=anchor_doi,
            title=anchor_title,
            api_key=pubmed_api_key,
            max_results=pubmed_similar_max,
        )

        existing_dois = {r["paper"].get("doi") for r in ref_papers if r["paper"].get("doi")}
        existing_titles = {r["paper"].get("title", "").lower().strip() for r in ref_papers}
        if anchor_doi:
            existing_dois.add(normalize_doi(anchor_doi))

        for sim in sim_results:
            sim_doi = sim.get("doi") or ""
            sim_title = (sim.get("title") or "").strip()
            if sim_doi and normalize_doi(sim_doi) in existing_dois:
                log(f"      [similar] skip (already in refs): {sim_title[:60]}")
                continue
            if sim_title.lower() in existing_titles:
                log(f"      [similar] skip (title dup): {sim_title[:60]}")
                continue
            if min_year and sim.get("year") and sim["year"] < min_year:
                log(f"      [similar] skip (year {sim['year']} < {min_year}): {sim_title[:60]}")
                continue

            s2_raw = None
            if not skip_s2 and sim_doi:
                cached = _s2_cache.get(f"DOI:{sim_doi}")
                if cached and not cached.get("__not_found__"):
                    s2_raw = cached
                else:
                    s2_raw = s2_get_by_doi(sim_doi, api_key)
                    if s2_raw:
                        _s2_cache.put(f"DOI:{sim_doi}", s2_raw)

            if s2_raw:
                p = parse_s2_paper(s2_raw)
            else:
                p = Paper(
                    paper_id=f"pubmed_{sim.get('pmid', '')}",
                    doi=sim_doi or None,
                    title=sim_title,
                    year=sim.get("year"),
                    venue=None,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{sim.get('pmid', '')}/",
                    authors=[],
                    abstract=sim.get("abstract"),
                    tldr=None,
                    fields_of_study=[],
                    embedding=None,
                    citation_count=0,
                    influential_citation_count=0,
                    open_access_pdf_url=None,
                )

            if skip_embedding:
                p.embedding = None

            similar_papers.append({
                "pmid": sim.get("pmid", ""),
                "paper": asdict(p),
                "discovery_source": "pubmed_similar",
            })
            log(f"      [similar] added: {sim_title[:60]} ({sim.get('year', '?')})")

        log(f"      [similar] total new papers discovered: {len(similar_papers)}")
    else:
        log(f"[4/5] PubMed similar articles: disabled (use --enable-pubmed-similar)")

    # ── 5. assemble output ──
    log(f"[5/5] Assembling output... (cache hits: {cache_hits}, cache size: {_s2_cache.size})")

    if skip_embedding:
        anchor_paper.embedding = None

    output = {
        "anchor": asdict(anchor_paper),
        "references": ref_papers,
        "similar_papers": similar_papers,
        "meta": {
            "source_file": str(input_json),
            "total_refs_in_doc": len(parsed["raw_references"]),
            "max_refs_processed": len(refs_to_process),
            "year_filter_min": min_year,
            "refs_kept_after_year_filter": len(ref_papers),
            "refs_skipped_by_min_year": refs_skipped_by_min_year,
            "refs_skipped_unknown_year": refs_skipped_unknown_year,
            "refs_resolved": len([r for r in ref_papers if not r["paper"]["paper_id"].startswith("local_")]),
            "refs_not_found": len([r for r in ref_papers if r["paper"]["paper_id"].startswith("local_")]),
            "refs_rate_limited": refs_rate_limited,
            "doi_filled_total": len([r for r in ref_papers if r["paper"].get("doi")]),
            "doi_backfilled_count": doi_backfilled,
            "doi_backfill_distribution": doi_backfill_dist,
            "doi_backfill_methods": list(doi_backfill_methods),
            "abstract_filled_total": len([r for r in ref_papers if r["paper"].get("abstract")]),
            "abstract_backfilled_count": abstract_backfilled,
            "abstract_backfill_distribution": abstract_backfill_dist,
            "abstract_backfill_methods": list(abstract_backfill_methods),
            "s2_cache_hits": cache_hits,
            "s2_cache_size": _s2_cache.size,
            "s2_batch_prefetched": len(batch_results),
            "pubmed_similar_found": len(similar_papers),
        }
    }

    return output


# ─────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Build structured citation graph from MinerU-extracted paper JSON"
    )
    parser.add_argument("input", help="Path to MinerU content_list JSON")
    parser.add_argument("--out", default=None,
                        help="Output path (default: <input>_citation_graph.json)")
    parser.add_argument("--s2-key", default="",
                        help="Semantic Scholar API key (optional, increases rate limit)")
    parser.add_argument("--max-refs", type=int, default=100,
                        help="Max references to process (default: 100)")
    parser.add_argument("--min-year", type=int, default=2017,
                        help="Only keep references with year >= min-year; set <=0 to disable (default: 2017)")
    parser.add_argument("--skip-embedding", action="store_true",
                        help="Skip saving specter_v2 embeddings (reduces file size)")
    parser.add_argument("--skip-s2", action="store_true",
                        help="Skip Semantic Scholar lookup entirely")
    parser.add_argument("--disable-doi-backfill", action="store_true",
                        help="Disable DOI backfill callbacks")
    parser.add_argument("--doi-backfill-methods", default="crossref,openalex,llm",
                        help="Comma-separated DOI backfill callbacks in order")
    parser.add_argument("--disable-abstract-backfill", action="store_true",
                        help="Disable abstract backfill callbacks")
    parser.add_argument("--abstract-backfill-methods", default="pubmed,openalex,crossref,llm",
                        help="Comma-separated abstract backfill callbacks in order")
    parser.add_argument("--pubmed-api-key", default="",
                        help="Optional NCBI API key for PubMed E-utilities")
    parser.add_argument("--crossref-mailto", default="",
                        help="Optional mailto for Crossref polite pool")
    parser.add_argument("--openalex-mailto", default="",
                        help="Optional mailto for OpenAlex polite pool")
    parser.add_argument("--llm-key", default="",
                        help="LLM API key for llm DOI callback")
    parser.add_argument("--llm-base-url", default="http://35.220.164.252:3888/v1/messages",
                        help="LLM endpoint for llm DOI callback")
    parser.add_argument("--workers", type=int, default=10,
                        help="Number of concurrent workers for reference processing (default: 10)")
    parser.add_argument("--enable-pubmed-similar", action="store_true",
                        help="Discover similar articles via PubMed ELink (based on anchor paper)")
    parser.add_argument("--pubmed-similar-max", type=int, default=15,
                        help="Max similar articles to fetch from PubMed (default: 15)")
    parser.add_argument("--cache-dir", default=".s2_cache",
                        help="Directory for S2 API response cache (default: .s2_cache)")
    parser.add_argument("--no-cache", action="store_true",
                        help="Disable S2 disk cache")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if not args.no_cache:
        set_s2_cache_dir(args.cache_dir)

    out_path = args.out or str(Path(args.input).with_suffix("")) + "_citation_graph.json"

    result = build_citation_graph(
        input_json=args.input,
        api_key=args.s2_key,
        max_refs=args.max_refs,
        min_year=(args.min_year if args.min_year > 0 else None),
        skip_embedding=args.skip_embedding,
        skip_s2=args.skip_s2,
        enable_doi_backfill=not args.disable_doi_backfill,
        doi_backfill_methods=tuple(m.strip().lower() for m in args.doi_backfill_methods.split(",") if m.strip()),
        enable_abstract_backfill=not args.disable_abstract_backfill,
        abstract_backfill_methods=tuple(m.strip().lower() for m in args.abstract_backfill_methods.split(",") if m.strip()),
        pubmed_api_key=args.pubmed_api_key,
        crossref_mailto=args.crossref_mailto,
        openalex_mailto=args.openalex_mailto,
        llm_api_key=args.llm_key,
        llm_base_url=args.llm_base_url,
        enable_pubmed_similar=args.enable_pubmed_similar,
        pubmed_similar_max=args.pubmed_similar_max,
        verbose=not args.quiet,
        workers=args.workers,
    )

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\nDone. Output: {out_path}")
    print(f"  Anchor: {result['anchor']['title'][:70]}")
    print(f"  Year filter: >= {result['meta']['year_filter_min']}")
    print(f"  References kept: {result['meta']['refs_kept_after_year_filter']} "
          f"(skipped old: {result['meta']['refs_skipped_by_min_year']}, "
          f"unknown year: {result['meta']['refs_skipped_unknown_year']})")
    print(f"  References: {result['meta']['refs_resolved']} resolved / "
          f"{result['meta']['total_refs_in_doc']} total")
    if result['meta'].get('pubmed_similar_found', 0):
        print(f"  PubMed similar: {result['meta']['pubmed_similar_found']} new papers discovered")
    if result['meta'].get('refs_rate_limited', 0):
        print(f"  ⚠ S2 rate limited: {result['meta']['refs_rate_limited']} refs "
              f"(consider --s2-key for higher limits)")
    print(f"  S2 cache: {result['meta'].get('s2_cache_hits', 0)} hits, "
          f"{result['meta'].get('s2_cache_size', 0)} total entries, "
          f"{result['meta'].get('s2_batch_prefetched', 0)} batch-prefetched")
    print(f"  DOI: {result['meta']['doi_filled_total']} filled "
          f"({result['meta']['doi_backfilled_count']} backfilled)")
    print(f"  DOI backfill: {result['meta']['doi_backfill_distribution']}")
    print(f"  Abstract: {result['meta']['abstract_filled_total']} filled "
          f"({result['meta']['abstract_backfilled_count']} backfilled)")
    print(f"  Abstract backfill: {result['meta']['abstract_backfill_distribution']}")


if __name__ == "__main__":
    main()
