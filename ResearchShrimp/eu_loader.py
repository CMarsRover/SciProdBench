"""
eu_loader.py — Load and convert EU graph files from output_new/ into
memory-store content and Planning Agent context.

Three public functions:

    load_eu_graph(paper_id)          -> Optional[dict]
        Parse _hierarchy.json + _paper_graph.json for the given paper_id.

    store_eu_graph(paper_id)         -> Optional[str]
        Load EU graph, store seed paper as L2 + cited papers as L0 in memory.
        Returns a compact planning-context string (≤800 tokens), or None on failure.

    eu_to_planning_context(eu_data)  -> str
        Convert parsed EU data to a compact text for the Planning Agent INIT prompt.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# output_new/ is next to this file
_OUTPUT_DIR = Path(__file__).parent / "output_new"


# ---------------------------------------------------------------------------
# Find & load raw JSON files
# ---------------------------------------------------------------------------

def find_paper_dir(paper_id: str) -> Optional[Path]:
    """Return the output_new sub-directory for *paper_id*, or None."""
    if not _OUTPUT_DIR.exists():
        return None
    # Exact directory name match
    candidate = _OUTPUT_DIR / paper_id
    if candidate.is_dir():
        return candidate
    # Fallback: directory whose hierarchy.json has matching paper_id field
    for d in _OUTPUT_DIR.iterdir():
        if not d.is_dir():
            continue
        for hf in d.glob("*hierarchy*.json"):
            try:
                data = json.loads(hf.read_text("utf-8"))
                if data.get("paper_id") == paper_id:
                    return d
            except Exception:
                continue
    return None


def load_eu_graph(paper_id: str) -> Optional[dict]:
    """
    Parse *_hierarchy.json and *_paper_graph.json for *paper_id*.

    Returns a unified dict:
    {
        "paper_id": str,
        "units": List[dict],           # from hierarchy.json
        "edges": List[dict],           # from hierarchy.json  hierarchy.edges
        "layers": dict,                # from paper_graph.json layers
        "cited_papers": List[dict],    # CitedPaper nodes from paper_graph
        "stats": dict,
    }
    """
    paper_dir = find_paper_dir(paper_id)
    if paper_dir is None:
        logger.warning("eu_loader: no output_new dir found for paper_id=%s", paper_id)
        return None

    # --- hierarchy.json ---
    hier_files = list(paper_dir.glob("*hierarchy*.json"))
    if not hier_files:
        logger.warning("eu_loader: no hierarchy file in %s", paper_dir)
        return None
    try:
        hier = json.loads(hier_files[0].read_text("utf-8"))
    except Exception as exc:
        logger.error("eu_loader: failed to read hierarchy file: %s", exc)
        return None

    units: List[dict] = hier.get("units", [])
    edges: List[dict] = hier.get("hierarchy", {}).get("edges", [])
    hier_stats: dict = hier.get("statistics", {})

    # --- paper_graph.json (optional) ---
    pg_files = list(paper_dir.glob("*paper_graph*.json"))
    layers: dict = {}
    cited_papers: List[dict] = []
    if pg_files:
        try:
            pg = json.loads(pg_files[0].read_text("utf-8"))
            layers = pg.get("layers", {})
            cited_papers = [
                n["properties"]
                for n in pg.get("nodes", [])
                if "CitedPaper" in n.get("labels", [])
            ]
        except Exception as exc:
            logger.warning("eu_loader: failed to read paper_graph: %s", exc)

    return {
        "paper_id": paper_id,
        "units": units,
        "edges": edges,
        "layers": layers,
        "cited_papers": cited_papers,
        "stats": hier_stats,
    }


# ---------------------------------------------------------------------------
# Convert EU graph → L2 markdown for memory store
# ---------------------------------------------------------------------------

def eu_to_l2_markdown(eu_data: dict) -> str:
    """
    Full L2 markdown for the seed paper — stored in memory so Search/Read agents
    can retrieve EU content during research.
    """
    paper_id = eu_data["paper_id"]
    units = eu_data["units"]
    edges = eu_data["edges"]
    cited = eu_data["cited_papers"]
    stats = eu_data["stats"]

    lines: List[str] = [
        f"# Epistemic Unit Graph: {paper_id}",
        "",
        "## Statistics",
        f"- Total EUs: {stats.get('total_units', len(units))}",
        f"- Total edges: {stats.get('total_edges', len(edges))}",
    ]
    for dim, cnt in stats.get("units_by_dimension", {}).items():
        lines.append(f"  - {dim}: {cnt}")
    lines.append("")

    # Group units by dimension
    by_dim: Dict[str, List[dict]] = {}
    for u in units:
        d = u.get("dimension", "other")
        by_dim.setdefault(d, []).append(u)

    _DIM_ORDER = ["claim", "mechanism", "experiment", "evidence",
                  "assumption", "boundary", "contrast", "open", "other"]
    _DIM_LABEL = {
        "claim": "Claims (Layer 3 — Assertions)",
        "mechanism": "Mechanisms",
        "experiment": "Experiments (Layer 1 — Operations)",
        "evidence": "Evidence (Layer 2 — Observations)",
        "assumption": "Assumptions (Layer 0 — Foundation)",
        "boundary": "Boundaries / Limitations (Layer 0)",
        "contrast": "Contrasts / Contradictions (Layer 5)",
        "open": "Open Questions",
        "other": "Other",
    }

    for dim in _DIM_ORDER:
        us = by_dim.get(dim, [])
        if not us:
            continue
        lines.append(f"## {_DIM_LABEL.get(dim, dim)}")
        for u in us:
            lid = u.get("local_id", "?")
            text = u.get("text", "")
            section = u.get("source_section", "")
            citations = u.get("citations", [])
            lines.append(f"### [{lid}]")
            lines.append(text)
            if section:
                lines.append(f"*Source section: {section}*")
            if citations:
                lines.append(f"*Citations: {', '.join(str(c) for c in citations)}*")
            lines.append("")

    # Evidence chains
    if edges:
        lines.append("## Evidence Chains (Hierarchy Edges)")
        for e in edges:
            src = e.get("source", "?")
            tgt = e.get("target", "?")
            rel = e.get("relation_type", "?")
            ev_text = e.get("evidence_text", "")
            conf = e.get("confidence", "")
            conf_str = f" (conf={conf})" if conf else ""
            lines.append(f"- **{src}** →[{rel}]→ **{tgt}**{conf_str}")
            if ev_text:
                lines.append(f"  > {ev_text[:200]}")
        lines.append("")

    # Cited papers
    if cited:
        lines.append(f"## Cited Papers ({len(cited)} total — loaded as L0)")
        for cp in cited[:20]:  # first 20 for readability
            ref_num = cp.get("ref_num", "?")
            title = cp.get("title", "")
            year = cp.get("year", "")
            venue = cp.get("venue", "")
            lines.append(f"- [ref_{ref_num}] ({year}) {title}. *{venue}*")
        if len(cited) > 20:
            lines.append(f"- … and {len(cited) - 20} more.")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Convert EU graph → compact planning context (≤800 tokens)
# ---------------------------------------------------------------------------

_IMPORTANT_DIMS = ["claim", "mechanism", "open", "boundary", "contrast"]


def eu_to_planning_context(eu_data: dict) -> str:
    """
    Compact EU summary injected into the Planning Agent INIT prompt.
    Focused on the dimensions most useful for KSQ decomposition.
    Target: ≤800 tokens (~600 words).
    """
    paper_id = eu_data["paper_id"]
    units = eu_data["units"]
    edges = eu_data["edges"]
    cited = eu_data["cited_papers"]
    stats = eu_data["stats"]

    by_dim: Dict[str, List[dict]] = {}
    for u in units:
        d = u.get("dimension", "other")
        by_dim.setdefault(d, []).append(u)

    lines: List[str] = [
        f"=== EU GRAPH: {paper_id} ===",
        f"EUs: {stats.get('total_units', len(units))}  "
        f"| edges: {stats.get('total_edges', len(edges))}  "
        f"| cited papers: {len(cited)}",
        "",
    ]

    _SECTION_LABEL = {
        "claim":     "CLAIMS (verified assertions — answer candidates)",
        "mechanism": "MECHANISMS (causal/process descriptions)",
        "open":      "OPEN QUESTIONS ← direct KSQ candidates",
        "boundary":  "BOUNDARIES (scope limitations — include in KSQs)",
        "contrast":  "CONTRASTS (contradictions — verify in KSQs)",
        "experiment":"EXPERIMENTS (methods — context for evidence evaluation)",
        "evidence":  "KEY EVIDENCE",
    }

    for dim in _IMPORTANT_DIMS + ["experiment", "evidence"]:
        us = by_dim.get(dim, [])
        if not us:
            continue
        lines.append(_SECTION_LABEL.get(dim, dim.upper()) + ":")
        for u in us:
            lid = u.get("local_id", "?")
            text = u.get("text", "")
            # Truncate to keep token budget
            truncated = text[:180] + ("…" if len(text) > 180 else "")
            lines.append(f"  [{lid}] {truncated}")
        lines.append("")

    # Key evidence chains (top 5)
    if edges:
        lines.append("KEY EVIDENCE CHAINS (top 5):")
        for e in edges[:5]:
            src = e.get("source", "?")
            tgt = e.get("target", "?")
            rel = e.get("relation_type", "?")
            lines.append(f"  {src} →[{rel}]→ {tgt}")
        lines.append("")

    lines.append(
        f"NOTE: {len(cited)} cited papers are pre-loaded in memory as L0 "
        "(title + abstract). Use them as evidence sources when answering KSQs."
    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Store EU graph into memory (seed paper L2 + cited papers L0)
# ---------------------------------------------------------------------------

def store_eu_graph(paper_id: str) -> Optional[str]:
    """
    Load EU graph for *paper_id*, persist to memory store, and return the
    compact planning context string.

    Returns None if the paper cannot be found in output_new/.
    """
    eu_data = load_eu_graph(paper_id)
    if eu_data is None:
        return None

    from library import PaperLevel, save_paper

    # 1. Seed paper → L2 (full EU content)
    l2_content = eu_to_l2_markdown(eu_data)
    save_paper(
        paper_id=paper_id,
        title=paper_id,
        content=l2_content,
        source_type="seed",
        level=PaperLevel.L2,
    )
    logger.info("eu_loader: stored seed paper '%s' as L2 (%d chars)", paper_id, len(l2_content))

    # 2. Cited papers → L0 (title + abstract)
    for cp in eu_data["cited_papers"]:
        cp_id = f"ref_{cp.get('ref_num', cp.get('paper_id', '?'))}"
        title = cp.get("title", "")
        abstract = cp.get("abstract", "") or ""
        raw_citation = cp.get("raw_citation", "")
        year = cp.get("year", "")
        venue = cp.get("venue", "")
        content = (
            f"Title: {title}\n"
            f"Year: {year} | Venue: {venue}\n"
            f"Abstract: {abstract}\n"
            f"Citation: {raw_citation}"
        ).strip()
        save_paper(
            paper_id=cp_id,
            title=title or cp_id,
            content=content,
            source_type="citation",
            level=PaperLevel.L0,
        )

    logger.info(
        "eu_loader: stored %d cited papers as L0 for '%s'",
        len(eu_data["cited_papers"]),
        paper_id,
    )

    # 3. Return compact planning context
    return eu_to_planning_context(eu_data)
