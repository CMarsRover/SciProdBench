#!/usr/bin/env python3
"""citation_graph_builder_v2.py"""


import json, re, time, argparse, sys, os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
import requests
import concurrent.futures
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from llm_client import call_anthropic_messages  # noqa: E402


CLAUDE_ENDPOINT = os.environ.get("CITATION_MESSAGES_URL", "https://api.anthropic.com/v1/messages")
CLAUDE_MODEL = os.environ.get("CITATION_MODEL") or os.environ.get("GRAPH_MODEL", "claude-opus-4-6")

def _default_credentials() -> tuple[str, str]:
    """Read citation-service credentials from the environment."""
    claude_key = (os.environ.get("CITATION_API_KEY") or os.environ.get("GRAPH_API_KEY", "")).strip()
    s2_key = os.environ.get("S2_API_KEY", "").strip()
    return claude_key, s2_key


@dataclass
class Paper:
    paper_id:                   str
    doi:                        Optional[str]
    title:                      str
    year:                       Optional[int]
    venue:                      Optional[str]
    url:                        Optional[str]
    authors:                    list
    abstract:                   Optional[str]
    tldr:                       Optional[str]
    fields_of_study:            list
    embedding:                  Optional[list]
    citation_count:             int
    influential_citation_count: int
    open_access_pdf_url:        Optional[str]
    references:                 list = field(default_factory=list)
    citations:                  list = field(default_factory=list)
    citation_type:              Optional[str]  = None
    citation_type_confidence:   Optional[float]= None
    citation_type_reasoning:    Optional[str]  = None
    citation_context:           Optional[str]  = None
    abstract_source:            Optional[str]  = None


def _txt(nodes):
    return " ".join(
        n.get("content", "") for n in nodes if n.get("type") == "text"
    ).strip()

def _parse_range(s):
    nums = []
    for p in re.split(r",", s):
        p = p.strip()
        m = re.match(r"(\d+)\s*[–\-]\s*(\d+)", p)
        if m:
            nums += list(range(int(m.group(1)), int(m.group(2)) + 1))
        elif p.isdigit():
            nums.append(int(p))
    return nums

def _mineru_pages(data):
    """Normalize MinerU v1 flat blocks to the v2 page/block shape."""
    if not isinstance(data, list):
        raise ValueError("MinerU content list must be a JSON list")
    if not data or isinstance(data[0], list):
        return data
    blocks = []
    for item in data:
        if not isinstance(item, dict):
            continue
        if "content" in item:
            blocks.append(item)
        elif item.get("type") == "text":
            nodes = [{"type": "text", "content": item.get("text", "")}]
            if item.get("text_level"):
                blocks.append({"type": "title", "content": {
                    "title_content": nodes, "level": item["text_level"]}})
            else:
                blocks.append({"type": "paragraph", "content": {"paragraph_content": nodes}})
        elif item.get("type") == "list" and item.get("sub_type") == "ref_text":
            blocks.append({"type": "list", "content": {
                "list_type": "reference_list", "list_items": [
                    {"item_content": [{"type": "text", "content": ref}]}
                    for ref in item.get("list_items", []) if isinstance(ref, str)
                ]}})
    return [blocks]


def parse_mineru(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    title = ""; abstract = []; body = []; raw_refs = []; inline = []
    in_abs = False; abs_done = False

    for page in _mineru_pages(data):
        for item in page:
            t = item.get("type", "")
            c = item.get("content", {})

            if t == "title":
                txt = _txt(c.get("title_content", []))
                lvl = c.get("level", 2)
                if lvl == 1 and not title:
                    title = txt
                if re.search(r"\babstract\b", txt, re.I):
                    in_abs = True
                elif lvl <= 2 and in_abs:
                    in_abs = False; abs_done = True

            elif t == "paragraph":
                nodes = c.get("paragraph_content", [])
                txt   = _txt(nodes)
                if in_abs and not abs_done:
                    abstract.append(txt)
                else:
                    body.append(txt)

                for m in re.finditer(r"[\[\(](\d[\d,\–\-\s]*)[\]\)]", txt):
                    nums = _parse_range(m.group(1))
                    if nums:
                        pos = m.start()

                        prev_dot = txt.rfind(".", 0, max(0, pos - 10))
                        next_dot = txt.find(".", pos + len(m.group(0)))
                        next_dot2 = txt.find(".", next_dot + 1) if next_dot != -1 else -1
                        s0 = prev_dot + 1 if prev_dot != -1 else max(0, pos - 200)
                        s1 = next_dot2 if next_dot2 != -1 else (
                             next_dot if next_dot != -1 else min(len(txt), pos + 300))
                        sentence = txt[s0:s1].strip()
                        inline.append({"nums": nums, "sentence": sentence})

            elif t == "list" and c.get("list_type") == "reference_list":
                for li in c.get("list_items", []):
                    s = _txt(li.get("item_content", []))
                    if s and (re.match(r"^\[?\s*\d+\s*\]?[\.\)]?\s*", s) or len(s) > 20):
                        raw_refs.append(s.strip())


    ctx_map = {}
    for ic in inline:
        for n in ic["nums"]:
            existing = ctx_map.get(n, [])
            if ic["sentence"] not in existing:
                existing.append(ic["sentence"])
            ctx_map[n] = existing

    return {
        "title":       title,
        "abstract":    " ".join(abstract).strip() or None,
        "body":        body,
        "raw_refs":    raw_refs,
        "context_map": ctx_map,
    }


def _claude_raw(payload: dict, api_key: str, retries: int = 6) -> dict:
    """Raw Claude API call, returns full response dict with retry logic."""
    return call_anthropic_messages(
        api_key=api_key, payload=payload, endpoint=CLAUDE_ENDPOINT, retries=retries,
    )

def _claude(system: str, user: str, api_key: str, max_tokens: int = 600) -> str:
    """Simple text-only Claude call."""
    data = _claude_raw({
        "model":      CLAUDE_MODEL,
        "max_tokens": max_tokens,
        "system":     system,
        "messages":   [{"role": "user", "content": user}],
    }, api_key)
    content = data.get("content") or []
    if not content:
        return ""
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
            return block["text"]
    if isinstance(content[0], dict):
        return content[0].get("text", "") or ""
    return ""

def _parse_json(text: str) -> dict:
    txt = text.strip().replace("```json", "").replace("```", "").strip()
    return json.loads(txt)


SYS_EXTRACT = """\
You are a scientific bibliography parser.
Given a raw reference string, extract structured fields.
Respond ONLY with JSON, no markdown fences, no extra text.

Schema:
{
  "title":   string,
  "authors": [{"name": string}],
  "year":    integer | null,
  "venue":   string | null,
  "doi":     string | null
}"""

def claude_extract_ref(raw: str, api_key: str) -> dict:
    resp = _claude(SYS_EXTRACT, f"Reference string:\n{raw}", api_key, max_tokens=700)
    try:
        return _parse_json(resp)
    except Exception:
        return {"title": raw[:120], "authors": [], "year": None, "venue": None, "doi": None}


S2_BASE   = "https://api.semanticscholar.org/graph/v1"
S2_FIELDS = (
    "paperId,externalIds,title,year,venue,publicationVenue,"
    "authors.authorId,authors.name,authors.affiliations,"
    "abstract,tldr,fieldsOfStudy,s2FieldsOfStudy,"
    "citationCount,influentialCitationCount,"
    "isOpenAccess,openAccessPdf,embedding.specter_v2"
)

def _jaccard(a, b):
    wa = set(re.findall(r"\w+", a.lower()))
    wb = set(re.findall(r"\w+", b.lower()))
    return len(wa & wb) / (len(wa | wb) or 1)

def s2_search(title: str, s2_key: str = "") -> Optional[dict]:
    h = {"User-Agent": "citation-graph-builder/2.0"}
    if s2_key: h["x-api-key"] = s2_key
    try:
        r = requests.get(
            f"{S2_BASE}/paper/search",
            params={"query": title, "limit": 3, "fields": S2_FIELDS},
            headers=h, timeout=15,
        )
        if r.status_code == 429: time.sleep(15); return None
        if r.status_code != 200: return None
        results = r.json().get("data", [])
        return max(results, key=lambda x: _jaccard(title, x.get("title", ""))) \
               if results else None
    except Exception:
        return None

def s2_enrich(p: Paper, raw: dict) -> Paper:
    ext  = raw.get("externalIds") or {}
    pub  = raw.get("publicationVenue") or {}
    oa   = raw.get("openAccessPdf") or {}
    emb  = raw.get("embedding") or {}
    tldr = raw.get("tldr") or {}
    p.paper_id               = raw.get("paperId") or p.paper_id
    p.doi                    = p.doi or ext.get("DOI")
    p.year                   = p.year or raw.get("year")
    p.venue                  = p.venue or raw.get("venue") or pub.get("name")
    p.url                    = f"https://www.semanticscholar.org/paper/{raw['paperId']}"
    p.abstract               = p.abstract or raw.get("abstract")
    p.tldr                   = tldr.get("text")
    p.fields_of_study        = [f["category"] for f in (raw.get("s2FieldsOfStudy") or [])]
    p.embedding              = emb.get("vector")
    p.citation_count         = raw.get("citationCount") or 0
    p.influential_citation_count = raw.get("influentialCitationCount") or 0
    p.open_access_pdf_url    = oa.get("url")
    p.authors                = p.authors or raw.get("authors") or []
    if p.abstract: p.abstract_source = "s2"
    return p


SYS_FETCH = """\
You are a scientific literature assistant.
Use web search to find the abstract of the given paper.
Respond ONLY with JSON, no markdown:

If found:
{"found": true, "abstract": "full abstract text here"}

If not found:
{"found": false, "abstract": null}"""

USR_FETCH = """\
Find the abstract for this paper:
Title:   {title}
Authors: {authors}
Year:    {year}
Venue:   {venue}
DOI:     {doi}"""

def claude_fetch_abstract(
    title: str, authors: str, year, venue, doi, api_key: str
) -> dict:
    """Use Claude web search tool to fetch a paper's abstract."""
    user_msg = USR_FETCH.format(
        title=title, authors=authors or "unknown",
        year=year or "unknown", venue=venue or "unknown",
        doi=doi or "unknown",
    )
    try:
        data = _claude_raw({
            "model":      CLAUDE_MODEL,
            "max_tokens": 1000,
            "system":     SYS_FETCH,
            "tools": [{"type": "web_search_20250305", "name": "web_search"}],
            "messages":   [{"role": "user", "content": user_msg}],
        }, api_key)


        text = ""
        for block in data.get("content", []):
            if block.get("type") == "text":
                text += block.get("text", "")

        if not text.strip():
            return {"found": False, "abstract": None}

        return _parse_json(text)

    except Exception as e:
        return {"found": False, "abstract": None}


SYS_CLASSIFY = """\
You are an expert in scientific citation intent analysis.

Classify the relationship between an anchor paper and a cited reference
into exactly one of three categories:

supportive  — The reference supports, validates, or provides evidence for
  the anchor's claims/methods/conclusions. Includes: papers with similar
  or compatible methods, benchmarks/datasets used by anchor, independent
  corroboration of anchor's findings, background evidence motivating anchor.

contrastive — The reference presents an alternative approach, competing
  method, or different result from the anchor. Includes: papers the anchor
  explicitly compares against, baselines anchor aims to outperform, methods
  solving the same problem differently, papers with conflicting results.

derivative  — A foundational work the anchor directly builds upon, inherits
  from, or extends. Includes: papers whose specific methods/algorithms/
  architectures the anchor adapts or applies, theoretical frameworks the
  anchor operates within, direct intellectual predecessors whose techniques
  the anchor extends.

Decision protocol (follow strictly):
1) First inspect citation context; context has highest priority.
2) Then check whether anchor explicitly adopts/extends the cited method/framework.
3) Use title/abstract only as secondary support.
4) Do NOT default to supportive unless explicit support/motivation is present.

Contrastive cues (strong):
- "in contrast", "however", "unlike", "whereas", "compared with",
  "different from", "outperform", "baseline", "alternative"

Derivative cues (strong):
- "based on", "built on", "following", "adopt", "adapt", "extend",
  "using the method/algorithm/framework of", "we implemented X from"

Supportive cues:
- background evidence, corroborating findings, prior observations that
  motivate or align with the anchor claims, without explicit method inheritance
  and without explicit disagreement.

Tie-break rule:
- If both supportive and derivative seem plausible, prefer derivative only when
  there is explicit methodological inheritance/adaptation.
- If both supportive and contrastive seem plausible, prefer contrastive only when
  there is explicit comparison/disagreement signal.

You are given:
  1. Anchor abstract
  2. Reference title + abstract (if available — USE THIS as primary signal)
  3. Citation context: sentences from anchor body where this ref is cited

Respond ONLY with JSON, no markdown:
{
  "type":       "supportive" | "contrastive" | "derivative",
  "confidence": float 0.0-1.0,
  "reasoning":  "2-3 sentences explaining the specific relationship"
}"""

USR_CLASSIFY = """\
=== Anchor abstract ===
{anchor_abstract}

=== Reference ===
Title:    {ref_title}
Abstract: {ref_abstract}

=== Citation context (sentences from anchor where this ref appears) ===
{context}"""

def claude_classify(
    anchor_abs: str,
    ref_title: str,
    ref_abs: Optional[str],
    contexts: list,
    api_key: str,
) -> dict:
    ctx_str = "\n".join(f"• {s}" for s in contexts[:3]) if contexts \
              else "(no inline context found — classify from title/abstract only)"

    resp = _claude(
        SYS_CLASSIFY,
        USR_CLASSIFY.format(
            anchor_abstract = anchor_abs or "(not available)",
            ref_title       = ref_title,
            ref_abstract    = ref_abs or "(not available — use title and context only)",
            context         = ctx_str,
        ),
        api_key, max_tokens=500,
    )
    try:
        return _parse_json(resp)
    except Exception:
        return {"type": "uncertain", "confidence": 0.0, "reasoning": "parse error"}


def postprocess_citation_type(
    raw_type: Optional[str],
    contexts: list,
    confidence: float,
    reasoning: Optional[str] = None,
) -> tuple[str, float]:
    """
    Lightweight rule layer to avoid 'supportive-only' collapse.
    Keeps model judgment by default, but upgrades obvious lexical cues.
    """
    t = (raw_type or "").strip().lower()
    ctx = " ".join(contexts).lower()
    rsn = (reasoning or "").lower()

    contrastive_cues = [
        "in contrast", "however", "unlike", "whereas", "compared with",
        "different from", "outperform", "baseline", "alternative",
    ]
    derivative_cues = [
        "based on", "built on", "following", "adopt", "adapt", "extend",
        "using the method", "using the framework", "implementation of",
    ]
    supportive_cues = [
        "support", "corroborat", "consistent", "confirm", "background",
        "motivat", "evidence", "prior work showed",
    ]

    has_contrast_cue = any(c in ctx or c in rsn for c in contrastive_cues)
    has_derivative_cue = any(c in ctx or c in rsn for c in derivative_cues)
    has_supportive_cue = any(c in ctx or c in rsn for c in supportive_cues)

    if t in ("supportive", "", "uncertain"):
        if any(c in ctx for c in contrastive_cues):
            return "contrastive", max(confidence, 0.65)
        if any(c in ctx for c in derivative_cues):
            return "derivative", max(confidence, 0.65)


    if t == "contrastive" and not has_contrast_cue and has_supportive_cue:
        return "supportive", min(confidence, 0.75)
    if t == "derivative" and not has_derivative_cue and has_supportive_cue:
        return "supportive", min(confidence, 0.75)

    if t not in ("supportive", "contrastive", "derivative"):
        return "supportive", max(confidence, 0.5)
    return t, confidence


def load_prefilled_abstracts(path: str) -> dict[int, dict]:
    """
    Load mapping from ref_num to abstract/title/doi from a prior citation output JSON.
    Expected schema:
      {
        "references": [
          {"ref_num": int, "paper": {"abstract": str|None, "title": str, "doi": str}}
        ]
      }
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    ref_map = {}
    for item in data.get("references", []):
        ref_num = item.get("ref_num")
        paper = item.get("paper") or {}
        if isinstance(ref_num, int):
            ref_map[ref_num] = {
                "abstract": paper.get("abstract"),
                "title": paper.get("title"),
                "doi": paper.get("doi"),
            }
    return ref_map


def normalize_cli_path(path: Optional[str]) -> Optional[str]:
    """
    Normalize CLI paths for cases where current cwd is already `ResearchFish`
    but user passes `ResearchFish/...`.
    """
    if not path:
        return path
    p = Path(path)
    if p.exists():
        return str(p)
    s = str(path).strip()
    if s.startswith("ResearchFish/"):
        alt = s[len("ResearchFish/"):]
        if Path(alt).exists():
            return alt
    return path


def build_graph(
    input_json:      str,
    claude_key:      str,
    s2_key:          str   = "",
    max_refs:        int   = 100,
    start_ref_num:   int   = 1,
    skip_s2:         bool  = False,
    skip_embedding:  bool  = False,
    ref_abstracts_json: Optional[str] = None,
    verbose:         bool  = True,
    workers:         int   = 5,
    skip_search:     bool  = False,
) -> dict:

    def log(msg):
        if verbose: print(msg, file=sys.stderr)

    prefilled_ref_map = {}
    if ref_abstracts_json:
        try:
            prefilled_ref_map = load_prefilled_abstracts(ref_abstracts_json)
            log(f"      prefilled abstracts loaded: {len(prefilled_ref_map)} refs")
        except Exception as e:
            log(f"      WARNING: failed to load prefilled abstracts ({e})")


    log(f"\n[1/5] Parsing MinerU JSON: {input_json}")
    doc = parse_mineru(input_json)
    log(f"      title      : {doc['title'][:80]}")
    log(f"      body paras : {len(doc['body'])}  |  raw refs: {len(doc['raw_refs'])}")
    log(f"      ctx map    : {len(doc['context_map'])} refs have inline context")


    log(f"\n[2/5] Resolving anchor...")
    anchor = Paper(
        paper_id="anchor", doi=None, title=doc["title"],
        year=None, venue=None, url=None, authors=[],
        abstract=doc["abstract"], tldr=None, fields_of_study=[],
        embedding=None, citation_count=0, influential_citation_count=0,
        open_access_pdf_url=None,
    )
    if not skip_s2:
        raw = s2_search(doc["title"], s2_key)
        if raw:
            anchor = s2_enrich(anchor, raw)
            log(f"      S2: {anchor.paper_id} ({anchor.year})")
        else:
            log("      S2: anchor not found")


    start_idx = max(0, start_ref_num - 1)
    selected_refs = doc["raw_refs"][start_idx:start_idx + max_refs]
    log(f"\n[3-5/5] Processing refs from #{start_ref_num}, up to {len(selected_refs)} items in parallel...")
    refs_out = []
    
    log_lock = threading.Lock()

    def process_ref(i, raw_ref):
        with log_lock:
            log(f"\n  [{i+1:3d}/{len(selected_refs)}] {raw_ref[:70]}")


        fields    = claude_extract_ref(raw_ref, claude_key)
        ref_title = fields.get("title") or raw_ref[:100]
        m        = re.match(r"^\[?\s*(\d+)\s*\]?[\.\)]?\s*", raw_ref)
        ref_num  = int(m.group(1)) if m else (i + 1)

        p = Paper(
            paper_id = f"ref_{i+1}",
            doi      = fields.get("doi"),
            title    = ref_title,
            year     = fields.get("year"),
            venue    = fields.get("venue"),
            url      = None,
            authors  = [{"name": a["name"]} for a in (fields.get("authors") or [])],
            abstract = None, tldr = None, fields_of_study = [], embedding = None,
            citation_count = 0, influential_citation_count = 0,
            open_access_pdf_url = None,
        )


        prefilled = prefilled_ref_map.get(ref_num)
        if prefilled and prefilled.get("abstract"):
            p.abstract = prefilled["abstract"]
            p.abstract_source = "prefilled_json"

            p.doi = p.doi or prefilled.get("doi")
            if prefilled.get("title") and len(ref_title) < 15:
                p.title = prefilled["title"]
            with log_lock:
                log(f"       [{i+1}] prefilled → abstract loaded from JSON")


        if not skip_s2:
            raw_s2 = s2_search(ref_title, s2_key)
            if raw_s2:
                p = s2_enrich(p, raw_s2)
                with log_lock:
                    log(f"       [{i+1}] S2  → {p.paper_id} | abstract: {'✓' if p.abstract else '✗'}")
            time.sleep(0.4)


        if not p.abstract and not skip_search:
            with log_lock:
                log(f"       [{i+1}] search → fetching abstract via Claude web search...")
            result = claude_fetch_abstract(
                title   = p.title,
                authors = ", ".join(a["name"] for a in p.authors[:3]),
                year    = p.year,
                venue   = p.venue,
                doi     = p.doi,
                api_key = claude_key,
            )
            if result.get("found") and result.get("abstract"):
                p.abstract        = result["abstract"]
                p.abstract_source = "claude_search"
                with log_lock:
                    log(f"       [{i+1}] search → abstract found ({len(p.abstract)} chars)")
            else:
                with log_lock:
                    log(f"       [{i+1}] search → abstract not found")
        elif not p.abstract and skip_search:
            with log_lock:
                log(f"       [{i+1}] search → skipped (--skip-search)")
        else:
            with log_lock:
                log(f"       [{i+1}] abstract: already available ({p.abstract_source or 'existing'})")


        contexts = doc["context_map"].get(ref_num, [])

        with log_lock:
            log(f"       [{i+1}] classify → contexts: {len(contexts)}, abstract: {'✓' if p.abstract else '✗'}")

        clf = claude_classify(
            anchor_abs = doc["abstract"] or "",
            ref_title  = p.title,
            ref_abs    = p.abstract,
            contexts   = contexts,
            api_key    = claude_key,
        )
        p.citation_type            = clf.get("type")
        p.citation_type_confidence = float(clf.get("confidence") or 0.0)
        p.citation_type_reasoning  = clf.get("reasoning")
        p.citation_context         = " … ".join(contexts[:2]) if contexts else None

        p.citation_type, p.citation_type_confidence = postprocess_citation_type(
            raw_type=p.citation_type,
            contexts=contexts,
            confidence=p.citation_type_confidence,
            reasoning=p.citation_type_reasoning,
        )

        with log_lock:
            log(f"       [{i+1}] → {p.citation_type} (conf={p.citation_type_confidence:.2f})")
            log(f"         [{i+1}] {(p.citation_type_reasoning or '')[:100]}")

        if skip_embedding: p.embedding = None

        time.sleep(0.3)
        return {
            "ref_num":  ref_num,
            "raw_text": raw_ref[:300],
            "paper":    asdict(p),
        }

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(process_ref, i, raw_ref): i for i, raw_ref in enumerate(selected_refs)}
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res:
                refs_out.append(res)
                
    refs_out.sort(key=lambda x: x["ref_num"])


    if skip_embedding: anchor.embedding = None

    dist = {}
    abstract_stats = {"prefilled_json": 0, "s2": 0, "claude_search": 0, "none": 0}
    for r in refs_out:
        ct  = r["paper"].get("citation_type") or "unknown"
        src = r["paper"].get("abstract_source") or "none"
        dist[ct]             = dist.get(ct, 0) + 1
        abstract_stats[src]  = abstract_stats.get(src, 0) + 1

    return {
        "anchor":     asdict(anchor),
        "references": refs_out,
        "meta": {
            "source_file":        str(input_json),
            "ref_abstracts_json": ref_abstracts_json,
            "total_refs_in_doc":  len(doc["raw_refs"]),
            "refs_processed":     len(refs_out),
            "start_ref_num":      start_ref_num,
            "s2_resolved":        sum(1 for r in refs_out if not r["paper"]["paper_id"].startswith("ref_")),
            "citation_type_distribution": dist,
            "abstract_source_stats":      abstract_stats,
        },
    }


def main():
    global CLAUDE_ENDPOINT, CLAUDE_MODEL
    ap = argparse.ArgumentParser(
        description="Build citation graph from MinerU JSON using Claude + web search"
    )
    ap.add_argument("input")
    ap.add_argument("--out", required=True, help="Output JSON path outside this repository")
    ap.add_argument("--messages-url", "--base-url", dest="messages_url", default=None,
                    help="Complete native Anthropic Messages URL; overrides CITATION_MESSAGES_URL")
    ap.add_argument("--model", default=None, help="Override CITATION_MODEL (fallback GRAPH_MODEL)")
    ap.add_argument("--claude-key",     default=None,
                    help="Defaults to CITATION_API_KEY, GRAPH_API_KEY, environment only")
    ap.add_argument("--s2-key",         default=None,
                    help="Defaults to S2_API_KEY, environment only")
    ap.add_argument("--max-refs",       type=int, default=100)
    ap.add_argument("--start-ref-num",  type=int, default=1,
                    help="1-based reference number to start processing from")
    ap.add_argument("--skip-s2",        action="store_true")
    ap.add_argument("--skip-embedding", action="store_true")
    ap.add_argument("--ref-abstracts-json", default=None,
                    help="Path to existing citation graph JSON with prefilled ref abstracts")
    ap.add_argument("--workers",        type=int, default=5,
                    help="Number of concurrent workers for reference processing (default: 5)")
    ap.add_argument("--skip-search",    action="store_true",
                    help="Skip Claude web search for missing abstracts")
    ap.add_argument("--quiet",          action="store_true")
    args = ap.parse_args()

    if args.claude_key is None or args.s2_key is None:
        default_claude_key, default_s2_key = _default_credentials()
        if args.claude_key is None:
            args.claude_key = default_claude_key
        if args.s2_key is None:
            args.s2_key = default_s2_key
    if not args.claude_key:
        ap.error("Set CITATION_API_KEY (or GRAPH_API_KEY), or pass --claude-key")

    args.input = normalize_cli_path(args.input)
    args.ref_abstracts_json = normalize_cli_path(args.ref_abstracts_json)
    args.out = normalize_cli_path(args.out)

    out_path = Path(args.out).expanduser().resolve()
    repo_dir = Path(__file__).resolve().parents[2]
    if out_path == repo_dir or repo_dir in out_path.parents:
        ap.error("--out must be outside this repository")
    out = str(out_path)
    CLAUDE_ENDPOINT = args.messages_url or os.environ.get("CITATION_MESSAGES_URL") or CLAUDE_ENDPOINT
    CLAUDE_MODEL = args.model or os.environ.get("CITATION_MODEL") or os.environ.get("GRAPH_MODEL") or CLAUDE_MODEL

    result = build_graph(
        input_json     = args.input,
        claude_key     = args.claude_key,
        s2_key         = args.s2_key,
        max_refs       = args.max_refs,
        start_ref_num  = args.start_ref_num,
        skip_s2        = args.skip_s2,
        skip_embedding = args.skip_embedding,
        ref_abstracts_json = args.ref_abstracts_json,
        verbose        = not args.quiet,
        workers        = args.workers,
        skip_search    = args.skip_search,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    m = result["meta"]
    print(f"\n✓  Output : {out}")
    print(f"   Anchor : {result['anchor']['title'][:70]}")
    print(f"   Refs   : {m['refs_processed']} processed / {m['total_refs_in_doc']} in doc")
    print(f"   S2     : {m['s2_resolved']} enriched")
    print(f"   Abstract sources : {m['abstract_source_stats']}")
    print(f"   Types  : {m['citation_type_distribution']}")

if __name__ == "__main__":
    main()
