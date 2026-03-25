# step02_gt_trajectory_gen.py  (v2 — Multi-Round Search Trajectory)
"""
Generate multi-round search trajectories from structured anchor data.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from collections import defaultdict

from llm_client import call_llm, call_llm_json
from step06_search_simulator import (
    SearchSimulator, SearchablePaper,
    format_results_for_prompt, format_coverage_for_prompt,
    compute_global_entropy,
)
from prompts import (
    RQ_EXTRACTION_SYSTEM, RQ_EXTRACTION_USER,
    TURN1_NL_SYSTEM, TURN1_NL_USER,
    TURN0_INITIAL_SYSTEM, TURN0_INITIAL_USER,
    TURN0_INITIAL_NL_SYSTEM, TURN0_INITIAL_NL_USER,
    TURN0_REFINEMENT_SYSTEM, TURN0_REFINEMENT_USER,
    TURN0_REFINEMENT_NL_SYSTEM, TURN0_REFINEMENT_NL_USER,
    TURN2_ROUND_SYSTEM, TURN2_ROUND_USER,
    TURN2_ROUND_NL_SYSTEM, TURN2_ROUND_NL_USER,
    TURN3_ROUND_SYSTEM, TURN3_ROUND_USER,
    TURN3_ROUND_NL_SYSTEM, TURN3_ROUND_NL_USER,
    TURN4_NL_SYSTEM, TURN4_NL_USER,
    TURN3_GAP_SYSTEM, TURN3_GAP_USER,
)

logger = logging.getLogger(__name__)

MAX_ROUNDS = 3
DIMENSION_LABELS = {
    "claim":       "Core Claim",
    "mechanism":   "Mechanism",
    "evidence":    "Evidence",
    "assumption":  "Assumption",
    "boundary":    "Boundary / Limitation",
    "contrast":    "Contrast / Debate",
    "open":        "Open Question",
    "formulation": "Formulation",
}
# ─────────────────────────────────────────
# Step 1: Research Question（不变）
# ─────────────────────────────────────────

def extract_research_question(anchor: dict) -> dict:
    abstract = anchor.get("anchor_abstract", "") or ""
    title    = anchor.get("anchor_title", "")
    intro    = anchor.get("anchor_intro", "") or ""

    title_is_useful = (
        len(title) > 20 and
        title.lower() not in ("article", "paper", "manuscript")
    )

    if not abstract.strip():
        finding_eus = [
            eu for eu in anchor["eu_nodes"].values()
            if eu.get("source_section", "").upper()
               in ("DISCUSSION", "RESULTS", "CONCLUSION")
        ]
        bg_eus = [
            eu for eu in anchor["eu_nodes"].values()
            if eu.get("source_section", "").upper()
               in ("INTRODUCTION", "INTRO")
        ]
        eu_summary_parts = []
        if bg_eus:
            eu_summary_parts.append("Background: " + bg_eus[0]["text"][:150])
        for eu in finding_eus[:2]:
            eu_summary_parts.append(
                f"{eu['dimension'].capitalize()}: {eu['text'][:150]}"
            )
        abstract = " | ".join(eu_summary_parts) if eu_summary_parts else ""

    title_hint = (
        "Note: The paper title is informative and should be used as "
        "the primary basis for the research question."
        if title_is_useful else
        f"Note: The title '{title}' is a placeholder. "
        "Derive the research question from abstract/intro content."
    )

    result = call_llm_json(
        system_prompt=RQ_EXTRACTION_SYSTEM,
        user_prompt=RQ_EXTRACTION_USER.format(
            title=title,
            abstract=abstract[:600],
            intro=(intro or "")[:400],
        ) + f"\n\n{title_hint}",
        default={
            "research_question": title if title_is_useful else "Research question not available",
            "key_entities": [],
            "core_phenomenon": "",
            "study_type": "other",
        },
    )
    return result


# ─────────────────────────────────────────
# Step 2: Turn1 — Dimension Planning（基本不变）
# ─────────────────────────────────────────

def build_turn1_raw(anchor: dict) -> dict:
    dim_groups: Dict[str, list] = defaultdict(list)
    for eu in anchor["eu_nodes"].values():
        dim_groups[eu["dimension"]].append(eu)

    dim_ref_count:       Dict[str, int]  = {}
    dim_has_contrastive: Dict[str, bool] = {}
    dim_has_partial:     Dict[str, bool] = {}
    dim_has_unresolved:  Dict[str, bool] = {}

    for dim, eu_list in dim_groups.items():
        ref_ids = set(anchor.get("dimension_index", {}).get(dim, []))
        dim_ref_count[dim] = len(ref_ids)
        has_ct = any(
            anchor["gt_refs"].get(rid, {}).get("citation_type") == "contrastive"
            for rid in ref_ids
        )
        dim_has_contrastive[dim] = has_ct
        statuses = [eu["status"] for eu in eu_list]
        dim_has_partial[dim]    = "partial" in statuses
        dim_has_unresolved[dim] = "unresolved" in statuses or "missing" in statuses

    dimensions = []
    for dim, eu_list in dim_groups.items():
        preview_queries = []
        for eu in eu_list[:2]:
            q = eu.get("search_queries", {}).get("local_db", "")
            if q:
                preview_queries.append(q)
        dimensions.append({
            "name":               dim,
            "label":              DIMENSION_LABELS.get(dim, dim),
            "eu_node_ids":        [eu["local_id"] for eu in eu_list],
            "eu_node_texts":      [eu["text"][:100] for eu in eu_list],
            "expected_ref_count": dim_ref_count.get(dim, 0),
            "has_contrastive":    dim_has_contrastive.get(dim, False),
            "has_partial":        dim_has_partial.get(dim, False),
            "has_unresolved":     dim_has_unresolved.get(dim, False),
            "preview_queries":    preview_queries,
        })

    dimensions.sort(key=lambda x: -x["expected_ref_count"])

    return {
        "total_dimensions": len(dimensions),
        "total_eu_nodes":   len(anchor["eu_nodes"]),
        "total_gt_refs":    len(anchor["gt_refs"]),
        "dimensions":       dimensions,
    }

def naturalize_turn1(research_question: str, turn1_raw: dict) -> str:
    return call_llm(
        system_prompt=TURN1_NL_SYSTEM,
        user_prompt=TURN1_NL_USER.format(
            research_question=research_question,
            turn1_raw_json=json.dumps(turn1_raw, ensure_ascii=False, indent=2)[:3000],
            n_dims=turn1_raw["total_dimensions"],
        ),
        temperature=0.4,
        max_tokens=1024,
    )

# ─────────────────────────────────────────
# Step 3: Turn0 — Query Generation
# ─────────────────────────────────────────

def generate_initial_queries(
    research_question: str,
    turn1_raw: dict,
) -> Tuple[List[Dict], str]:
    """
    Generate Turn0 queries for Round 1.
    Returns (queries_list, nl_text).
    """
    # Build dimension plan summary for prompt
    dim_lines = []
    for d in turn1_raw["dimensions"]:
        hints = d.get("preview_queries", [])
        hint_str = f' (example query: "{hints[0]}")' if hints else ""
        dim_lines.append(
            f"  - {d['name']}: expected {d['expected_ref_count']} refs"
            f"{' [has contrastive]' if d['has_contrastive'] else ''}"
            f"{hint_str}"
        )
    dimension_plan_str = "\n".join(dim_lines)

    result = call_llm_json(
        system_prompt=TURN0_INITIAL_SYSTEM,
        user_prompt=TURN0_INITIAL_USER.format(
            research_question=research_question,
            dimension_plan=dimension_plan_str,
        ),
        default={
            "queries": [
                {
                    "query_text":       research_question[:100],
                    "target_dimension": turn1_raw["dimensions"][0]["name"]
                                        if turn1_raw["dimensions"] else "claim",
                    "query_type":       "initial",
                    "rationale":        "Broad initial search",
                }
            ],
            "search_strategy":     "Broad initial retrieval",
            "priority_dimensions": [],
        },
    )

    queries = result.get("queries", [])[:4]  # cap at 4 queries per round

    # Naturalize
    nl_text = call_llm(
        system_prompt=TURN0_INITIAL_NL_SYSTEM,
        user_prompt=TURN0_INITIAL_NL_USER.format(
            research_question=research_question,
            queries_json=json.dumps(queries, ensure_ascii=False)[:1500],
        ),
        temperature=0.4,
        max_tokens=512,
    )

    return queries, nl_text


def generate_refinement_queries(
    research_question: str,
    prev_rounds: int,
    coverage_state: Dict,
    gap_dimensions: List[str],
    previous_queries: List[str],
    turn1_raw: dict,
) -> Tuple[List[Dict], str]:
    """
    Generate Turn0 queries for Round 2+ (gap-targeted refinements).
    Returns (queries_list, nl_text).
    """
    # Build coverage state summary
    coverage_lines = []
    for dim, cov in coverage_state.items():
        status = cov.get("status", "uncovered")
        found  = cov.get("refs_found", 0)
        total  = cov.get("estimated_total", 0)
        coverage_lines.append(
            f"  {dim}: {status} ({found}/{total} refs found)"
            + (f" — gap: {cov.get('gap_description','')[:80]}" if status != "covered" else "")
        )

    # Build gap dimensions detail
    gap_dim_lines = []
    for dim in gap_dimensions:
        dim_item = next(
            (d for d in turn1_raw["dimensions"] if d["name"] == dim), {}
        )
        hints = dim_item.get("preview_queries", [])
        gap_dim_lines.append(
            f"  - {dim}: expected {dim_item.get('expected_ref_count', 0)} refs"
            + (f", example queries: {hints}" if hints else "")
        )

    result = call_llm_json(
        system_prompt=TURN0_REFINEMENT_SYSTEM,
        user_prompt=TURN0_REFINEMENT_USER.format(
            prev_rounds=prev_rounds,
            research_question=research_question,
            coverage_state="\n".join(coverage_lines),
            gap_dimensions="\n".join(gap_dim_lines),
            previous_queries=json.dumps(previous_queries[:8], ensure_ascii=False),
        ),
        default={
            "queries": [
                {
                    "query_text":       f"{research_question} {gap_dimensions[0] if gap_dimensions else ''}",
                    "target_dimension": gap_dimensions[0] if gap_dimensions else "evidence",
                    "query_type":       "refinement",
                    "rationale":        "Targeted gap filling",
                }
            ],
            "gap_analysis": "Previous queries insufficient",
            "expected_improvement": "New papers on gap dimensions",
        },
    )

    queries = result.get("queries", [])[:3]  # cap at 3 for refinement rounds

    # Build prev findings summary for NL
    prev_found_total = sum(v.get("refs_found", 0) for v in coverage_state.values())
    prev_findings_summary = (
        f"{prev_found_total} papers found across "
        f"{sum(1 for v in coverage_state.values() if v.get('status')=='covered')} covered dimensions"
    )

    nl_text = call_llm(
        system_prompt=TURN0_REFINEMENT_NL_SYSTEM,
        user_prompt=TURN0_REFINEMENT_NL_USER.format(
            round_id=prev_rounds + 1,
            prev_findings_summary=prev_findings_summary,
            gap_dims=gap_dimensions,
            queries_json=json.dumps(queries, ensure_ascii=False)[:1000],
            prev_round_id=prev_rounds,
        ),
        temperature=0.4,
        max_tokens=512,
    )

    return queries, nl_text


# ─────────────────────────────────────────
# Step 4: Turn2 — Per-Round Classification
# ─────────────────────────────────────────

def classify_round_results(
    research_question: str,
    round_id: int,
    queries: List[Dict],
    results: List[SearchablePaper],
    cumulative_coverage: Dict,
) -> Tuple[Dict, str]:
    """
    Classify search results from one round.
    Returns (turn2_raw_dict, turn2_nl_text).
    """
    results_text = format_results_for_prompt(results)
    queries_str  = "\n".join(
        f"  [{q['target_dimension']}] {q['query_text']}"
        for q in queries
    )

    # Build cumulative coverage summary for context
    cov_lines = []
    for dim, cov in cumulative_coverage.items():
        cov_lines.append(
            f"  {dim}: {cov.get('refs_found', 0)} refs, "
            f"status={cov.get('status','uncovered')}"
        )

    raw = call_llm_json(
        system_prompt=TURN2_ROUND_SYSTEM,
        user_prompt=TURN2_ROUND_USER.format(
            round_id=round_id,
            research_question=research_question,
            queries=queries_str,
            result_count=len(results),
            results_text=results_text[:5000],
            cumulative_coverage="\n".join(cov_lines) or "  (no previous rounds)",
        ),
        default={
            "classifications":  [],
            "coverage_delta":   {},
            "noise_excluded":   0,
            "round_quality":    "low",
            "key_finding":      "No key finding",
        },
    )

    # Supplement: for papers that LLM classified,
    # align with actual GT data where available
    classifications = raw.get("classifications", [])
    coverage_delta  = raw.get("coverage_delta", {})
    noise_excluded  = raw.get("noise_excluded", 0)
    relevant_count  = sum(1 for c in classifications if c.get("is_relevant"))

    # Build NL
    queries_summary = "; ".join(q["query_text"][:50] for q in queries)
    nl_text = call_llm(
        system_prompt=TURN2_ROUND_NL_SYSTEM,
        user_prompt=TURN2_ROUND_NL_USER.format(
            round_id=round_id,
            queries_summary=queries_summary,
            classifications_json=json.dumps(classifications[:20], ensure_ascii=False)[:3000],
            coverage_delta=json.dumps(coverage_delta, ensure_ascii=False),
            total_results=len(results),
            relevant_count=relevant_count,
            noise_count=noise_excluded,
        ),
        temperature=0.4,
        max_tokens=1024,
    )

    return raw, nl_text

# ─────────────────────────────────────────
# Step 5: Turn3 — Stopping Decision
# ─────────────────────────────────────────

def make_stopping_decision(
    research_question: str,
    round_id: int,
    coverage_state: Dict,
    turn1_raw: dict,
    rounds_completed: int,
    last_round_new_papers: int,
) -> Tuple[Dict, str]:
    """
    Decide whether to stop or continue searching.
    Returns (turn3_raw_dict, turn3_nl_text).
    """
    # Build dimension details
    dim_details_lines = []
    for d in turn1_raw["dimensions"]:
        dim = d["name"]
        cov = coverage_state.get(dim, {})
        dim_details_lines.append(
            f"  {dim}: expected={d['expected_ref_count']}, "
            f"found={cov.get('refs_found', 0)}, "
            f"status={cov.get('status','uncovered')}"
        )

    raw = call_llm_json(
        system_prompt=TURN3_ROUND_SYSTEM,
        user_prompt=TURN3_ROUND_USER.format(
            round_id=round_id,
            research_question=research_question,
            coverage_state_json=json.dumps(coverage_state, ensure_ascii=False, indent=2)[:3000],
            dimension_details="\n".join(dim_details_lines),
        ),
        default={
            "coverage_state":     coverage_state,
            "global_entropy":     0.5,
            "covered_dims":       [],
            "partial_dims":       list(coverage_state.keys()),
            "uncovered_dims":     [],
            "decision":           "stop" if rounds_completed >= 2 else "continue",
            "next_round_targets": [],
            "rationale":          "Default stopping decision",
        },
    )

    # Override: force stop if too many rounds or diminishing returns
    if rounds_completed >= MAX_ROUNDS:
        raw["decision"] = "stop"
        raw["rationale"] = (
            raw.get("rationale", "") +
            f" [Forced stop: max rounds ({MAX_ROUNDS}) reached]"
        )
    if last_round_new_papers < 2 and rounds_completed >= 1:
        raw["decision"] = "stop"
        raw["rationale"] = (
            raw.get("rationale", "") +
            f" [Forced stop: only {last_round_new_papers} new papers in last round]"
        )

    decision  = raw.get("decision", "stop")
    gap_dims  = raw.get("partial_dims", []) + raw.get("uncovered_dims", [])

    nl_text = call_llm(
        system_prompt=TURN3_ROUND_NL_SYSTEM,
        user_prompt=TURN3_ROUND_NL_USER.format(
            round_id=round_id,
            coverage_json=json.dumps(
                {k: {"status": v.get("status"), "refs_found": v.get("refs_found")}
                 for k, v in coverage_state.items()},
                ensure_ascii=False
            )[:2000],
            decision=decision.upper(),
            rationale=raw.get("rationale", "")[:300],
            gap_dims=gap_dims,
        ),
        temperature=0.4,
        max_tokens=768,
    )

    return raw, nl_text


# ─────────────────────────────────────────
# Step 6: Update Coverage State
# ─────────────────────────────────────────

def update_coverage_state(
    current_coverage: Dict,
    turn2_raw: Dict,
    turn1_raw: dict,
) -> Dict:
    """
    Update cumulative coverage state after a round.
    Merges Turn2 classifications into existing coverage.
    """
    # Start from current state
    new_coverage = {k: dict(v) for k, v in current_coverage.items()}

    # Initialize missing dimensions
    for d in turn1_raw["dimensions"]:
        dim = d["name"]
        if dim not in new_coverage:
            new_coverage[dim] = {
                "status":           "uncovered",
                "refs_found":       0,
                "estimated_total":  d["expected_ref_count"],
                "coverage_ratio":   0.0,
                "gap_description":  "",
                "gap_type":         "retrieval_gap",
            }

    # Apply coverage delta from Turn2
    delta = turn2_raw.get("coverage_delta", {})
    for dim, count in delta.items():
        if dim not in new_coverage:
            new_coverage[dim] = {
                "status":          "uncovered",
                "refs_found":      0,
                "estimated_total": 5,  # fallback
                "coverage_ratio":  0.0,
                "gap_description": "",
                "gap_type":        "retrieval_gap",
            }
        new_coverage[dim]["refs_found"] = (
            new_coverage[dim].get("refs_found", 0) + count
        )

    # Recalculate status for each dimension
    for dim, cov in new_coverage.items():
        estimated = max(1, cov.get("estimated_total", 1))
        found      = cov.get("refs_found", 0)
        ratio      = found / estimated
        cov["coverage_ratio"] = round(ratio, 3)

        if ratio >= 0.7:
            cov["status"] = "covered"
        elif ratio >= 0.25:
            cov["status"] = "partial"
        else:
            cov["status"] = "uncovered"

    return new_coverage


# ─────────────────────────────────────────
# Step 7: Turn4 — Final Report
# ─────────────────────────────────────────

def build_turn4_raw(
    anchor: dict,
    final_coverage: Dict,
    all_classified_refs: Dict[str, Dict],
) -> dict:
    """Build final report from all rounds' accumulated classifications."""
    sections = []
    STATUS_MARKER = {"resolved": "✓", "covered": "✓",
                     "partial": "⚠", "unresolved": "✗", "uncovered": "✗"}

    dim_ref_map: Dict[str, List[str]] = defaultdict(list)
    for rid, cls_item in all_classified_refs.items():
        dim = cls_item.get("assigned_dimension", "")
        if dim:
            dim_ref_map[dim].append(rid)

    for dim, cov in final_coverage.items():
        ref_ids     = list(set(dim_ref_map.get(dim, [])))
        status_key  = cov.get("status", "uncovered")
        # Map coverage status to report status
        status_map  = {"covered": "resolved", "partial": "partial", "uncovered": "unresolved"}
        report_status = status_map.get(status_key, "unresolved")

        content_parts = []
        for rid in ref_ids[:5]:
            ref = anchor["gt_refs"].get(rid, {})
            ctx = ref.get("citation_context", "")
            if ctx:
                content_parts.append(ctx[:150])

        sections.append({
            "dimension":       dim,
            "label":           DIMENSION_LABELS.get(dim, dim),
            "status":          report_status,
            "status_marker":   STATUS_MARKER.get(report_status, "?"),
            "cited_refs":      ref_ids,
            "content":         " ".join(content_parts) or f"Evidence for {dim} dimension.",
            "gap_description": cov.get("gap_description", ""),
            "tension_note":    "",
            "ref_count":       len(ref_ids),
        })

    order = {"resolved": 0, "partial": 1, "unresolved": 2}
    sections.sort(key=lambda x: order.get(x["status"], 9))

    entropy = compute_global_entropy(final_coverage)
    return {
        "sections":           sections,
        "total_cited_refs":   len(all_classified_refs),
        "global_entropy":     entropy,
        "overall_assessment": (
            "Evidence is comprehensive across all dimensions."
            if entropy < 0.2 else
            "Evidence is partially complete with notable gaps in some dimensions."
            if entropy < 0.6 else
            "Evidence is sparse; major knowledge gaps remain in multiple dimensions."
        ),
    }


def naturalize_turn4(research_question: str, turn4_raw: dict) -> str:
    turn4_slim = {
        "overall_assessment": turn4_raw["overall_assessment"],
        "total_cited_refs":   turn4_raw["total_cited_refs"],
        "sections": [
            {
                "dimension":       s["dimension"],
                "label":           s["label"],
                "status_marker":   s["status_marker"],
                "cited_refs":      s["cited_refs"][:8],
                "content":         s["content"][:300],
                "gap_description": s.get("gap_description", ""),
                "tension_note":    s.get("tension_note", ""),
            }
            for s in turn4_raw["sections"]
        ],
    }
    return call_llm(
        system_prompt=TURN4_NL_SYSTEM,
        user_prompt=TURN4_NL_USER.format(
            research_question=research_question,
            turn4_raw_json=json.dumps(turn4_slim, ensure_ascii=False, indent=2)[:4000],
        ),
        temperature=0.4,
        max_tokens=2048,
    )

# ─────────────────────────────────────────
# Build Searchable Paper Pool
# ─────────────────────────────────────────

def build_paper_pool(anchor: dict, noise_pool: dict) -> List[SearchablePaper]:
    """
    Combine GT refs + noise into a SearchablePaper pool.
    This is the complete pool the search simulator draws from.
    """
    papers = []

    # GT papers
    for rid, ref in anchor["gt_refs"].items():
        true_dim = next(
            (d for d, nodes in ref["cognitive_nodes"].items() if nodes), ""
        )
        papers.append(SearchablePaper(
            ref_id        = rid,
            title         = ref["title"],
            abstract      = ref["abstract"],
            is_gt         = True,
            true_dimension = true_dim,
            noise_tier    = "",
            citation_type = ref.get("citation_type", "supportive"),
        ))

    # Noise papers (tier1 all tiers, tier2, tier3)
    for difficulty in ("high", "medium", "low"):
        for entry in noise_pool.get("tier1", {}).get(difficulty, [])[:20]:
            if entry.get("title", "").strip():
                papers.append(SearchablePaper(
                    ref_id         = entry["ref_id"],
                    title          = entry.get("title", ""),
                    abstract       = entry.get("abstract", ""),
                    is_gt          = False,
                    true_dimension = "",
                    noise_tier     = f"tier1_{difficulty}",
                    citation_type  = entry.get("source_citation_type", ""),
                ))

    for entry in noise_pool.get("tier2", [])[:20]:
        if entry.get("title", "").strip():
            papers.append(SearchablePaper(
                ref_id         = entry["ref_id"],
                title          = entry.get("title", ""),
                abstract       = entry.get("abstract", ""),
                is_gt          = False,
                true_dimension = entry.get("true_dimension", ""),
                noise_tier     = "tier2",
                citation_type  = entry.get("source_citation_type", ""),
            ))

    for entry in noise_pool.get("tier3", [])[:10]:
        if entry.get("title", "").strip():
            papers.append(SearchablePaper(
                ref_id         = entry["ref_id"],
                title          = entry.get("title", ""),
                abstract       = entry.get("abstract", ""),
                is_gt          = False,
                true_dimension = "",
                noise_tier     = "tier3",
                citation_type  = entry.get("original_ct", ""),
            ))

    logger.debug(
        f"Paper pool: {sum(1 for p in papers if p.is_gt)} GT + "
        f"{sum(1 for p in papers if not p.is_gt)} noise = {len(papers)} total"
    )
    return papers


# ─────────────────────────────────────────
# Main: Generate MultiRoundTrajectory
# ─────────────────────────────────────────

def generate_multi_round_trajectory(
    anchor: dict,
    noise_pool: dict,
    output_dir: Path,
    use_llm_search: bool = True,
) -> dict:
    """
    Full multi-round search trajectory generation pipeline.

    Flow:
      Turn1 (once) → [Round1: Turn0→search→Turn2→Turn3] →
      if continue → [Round2: Turn0→search→Turn2→Turn3] →
      ... → Turn4 (once)

    Saves result to output_dir/{anchor_id}_multi_trajectory.json
    Returns the trajectory dict.
    """
    anchor_id = anchor["anchor_id"]
    logger.info(f"Generating multi-round trajectory for: {anchor_id[:60]}...")

    safe_id  = anchor_id.replace("/", "_").replace("\\", "_")[:120]
    out_path = output_dir / f"{safe_id}_multi_trajectory.json"

    # Resume support
    if out_path.exists():
        logger.info(f"  Found cached multi-round trajectory, skipping.")
        return json.loads(out_path.read_text(encoding="utf-8"))

    # ── Step 1: Research Question ────────────────────────────────
    logger.info("  Step 1: Extracting research question...")
    rq_data           = extract_research_question(anchor)
    research_question = rq_data.get("research_question", anchor["anchor_title"])
    key_entities      = rq_data.get("key_entities", [])

    # ── Step 2: Turn1 — Dimension Planning ──────────────────────
    logger.info("  Step 2: Building dimension plan (Turn1)...")
    turn1_raw = build_turn1_raw(anchor)
    turn1_nl  = naturalize_turn1(research_question, turn1_raw)

    # ── Step 3: Build Paper Pool + Simulator ────────────────────
    logger.info("  Step 3: Building paper pool + search simulator...")
    paper_pool = build_paper_pool(anchor, noise_pool)
    simulator  = SearchSimulator(
        papers               = paper_pool,
        use_llm              = use_llm_search,
        noise_injection_rate = 0.25,
    )

    # ── Step 4: Multi-Round Search Loop ─────────────────────────
    logger.info("  Step 4: Running multi-round search simulation...")

    search_rounds:        list = []
    cumulative_coverage:  Dict = {}
    all_classified_refs:  Dict = {}  # ref_id -> classification item
    all_previous_queries: list = []
    rounds_completed      = 0

    # Initialize coverage state from Turn1
    for d in turn1_raw["dimensions"]:
        cumulative_coverage[d["name"]] = {
            "status":          "uncovered",
            "refs_found":      0,
            "estimated_total": d["expected_ref_count"],
            "coverage_ratio":  0.0,
            "gap_description": "",
            "gap_type":        "retrieval_gap",
        }

    for round_idx in range(MAX_ROUNDS):
        round_id = round_idx + 1
        logger.info(f"    Round {round_id}...")

        # ── Turn0: Query Generation ──────────────────────────────
        if round_id == 1:
            queries, turn0_nl = generate_initial_queries(
                research_question, turn1_raw
            )
        else:
            # Identify gap dimensions
            gap_dims = [
                dim for dim, cov in cumulative_coverage.items()
                if cov.get("status") in ("partial", "uncovered")
            ]
            if not gap_dims:
                logger.info(f"    No gap dimensions remaining, stopping at Round {round_id}")
                break

            prev_query_texts = [q["query_text"] for q in all_previous_queries]
            queries, turn0_nl = generate_refinement_queries(
                research_question  = research_question,
                prev_rounds        = rounds_completed,
                coverage_state     = cumulative_coverage,
                gap_dimensions     = gap_dims,
                previous_queries   = prev_query_texts,
                turn1_raw          = turn1_raw,
            )

        all_previous_queries.extend(queries)

        # ── Search Execution ─────────────────────────────────────
        round_results = simulator.search_round(queries, top_k_per_query=8)

        # Convert to SearchResult dicts (model-visible format)
        search_result_dicts = []
        for i, paper in enumerate(round_results):
            search_result_dicts.append({
                "result_id":        f"r{i+1:03d}",
                "ref_id":           paper.ref_id,
                "title":            paper.title,
                "abstract_snippet": paper.abstract[:200],
                "relevance_score":  0.8 if paper.is_gt else 0.4,
                "_is_gt":           paper.is_gt,        # hidden
                "_dimension":       paper.dimension,    # hidden
            })

        # ── Turn2: Classify Round Results ────────────────────────
        turn2_raw, turn2_nl = classify_round_results(
            research_question  = research_question,
            round_id           = round_id,
            queries            = queries,
            results            = round_results,
            cumulative_coverage = cumulative_coverage,
        )

        # Count new papers found this round
        last_round_new = sum(
            1 for c in turn2_raw.get("classifications", [])
            if c.get("is_relevant")
        )

        # Accumulate all classified refs
        for cls_item in turn2_raw.get("classifications", []):
            if cls_item.get("is_relevant"):
                all_classified_refs[cls_item["ref_id"]] = cls_item

        # ── Update Coverage State ─────────────────────────────────
        cumulative_coverage = update_coverage_state(
            cumulative_coverage, turn2_raw, turn1_raw
        )

        # ── Turn3: Stopping Decision ─────────────────────────────
        turn3_raw, turn3_nl = make_stopping_decision(
            research_question    = research_question,
            round_id             = round_id,
            coverage_state       = cumulative_coverage,
            turn1_raw            = turn1_raw,
            rounds_completed     = rounds_completed,
            last_round_new_papers = last_round_new,
        )

        # Merge Turn3's updated coverage state
        if "coverage_state" in turn3_raw:
            for dim, cov_update in turn3_raw["coverage_state"].items():
                if dim in cumulative_coverage:
                    cumulative_coverage[dim].update(cov_update)

        rounds_completed += 1

        # ── Record Round ──────────────────────────────────────────
        search_rounds.append({
            "round_id":             round_id,
            "turn0_queries":        queries,
            "turn0_nl":             turn0_nl,
            "search_results":       search_result_dicts,
            "results_count":        len(round_results),
            "turn2_classifications": turn2_raw.get("classifications", []),
            "turn2_coverage_delta": turn2_raw.get("coverage_delta", {}),
            "turn2_noise_excluded": turn2_raw.get("noise_excluded", 0),
            "turn2_nl":             turn2_nl,
            "turn3_coverage_state": cumulative_coverage,
            "turn3_stopping_decision": {
                "decision":           turn3_raw.get("decision", "stop"),
                "current_entropy":    turn3_raw.get("global_entropy", 0.5),
                "covered_dims":       turn3_raw.get("covered_dims", []),
                "partial_dims":       turn3_raw.get("partial_dims", []),
                "uncovered_dims":     turn3_raw.get("uncovered_dims", []),
                "gap_type":           {
                    dim: cov.get("gap_type", "retrieval_gap")
                    for dim, cov in cumulative_coverage.items()
                },
                "next_round_targets": turn3_raw.get("next_round_targets", []),
                "rationale":          turn3_raw.get("rationale", ""),
            },
            "turn3_nl": turn3_nl,
        })

        # ── Check Stopping Decision ───────────────────────────────
        if turn3_raw.get("decision") == "stop":
            logger.info(f"    Stopping decision: STOP at Round {round_id}")
            break
        else:
            logger.info(
                f"    Stopping decision: CONTINUE "
                f"(targets: {turn3_raw.get('next_round_targets', [])})"
            )

    # ── Step 5: Final Turn4 ──────────────────────────────────────
    logger.info("  Step 5: Building final report (Turn4)...")
    turn4_raw = build_turn4_raw(anchor, cumulative_coverage, all_classified_refs)
    turn4_nl  = naturalize_turn4(research_question, turn4_raw)

    final_entropy = compute_global_entropy(cumulative_coverage)

    # ── Assemble Trajectory ──────────────────────────────────────
    trajectory = {
        "anchor_id":        anchor_id,
        "research_question": research_question,
        "key_entities":     key_entities,
        "turn1_raw":        turn1_raw,
        "turn1_nl":         turn1_nl,
        "search_rounds":    search_rounds,
        "total_rounds":     rounds_completed,
        "turn4_raw":        turn4_raw,
        "turn4_nl":         turn4_nl,
        "final_coverage":   cumulative_coverage,
        "final_entropy":    final_entropy,
        "total_refs_found": len(all_classified_refs),
        "generation_meta": {
            "gt_ref_count":   len(anchor["gt_refs"]),
            "eu_node_count":  len(anchor["eu_nodes"]),
            "paper_pool_size": len(paper_pool),
            "total_rounds":   rounds_completed,
            "final_entropy":  final_entropy,
        },
    }

    out_path.write_text(
        json.dumps(trajectory, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    logger.info(
        f"  Saved multi-round trajectory: "
        f"{rounds_completed} rounds, entropy={final_entropy:.3f}"
    )
    return trajectory


# ─────────────────────────────────────────
# Backward-compatible wrapper
# ─────────────────────────────────────────

def generate_gt_trajectory(
    anchor: dict,
    output_dir: Path,
    noise_pool: dict = None,
) -> dict:
    """
    Backward-compatible entry point called from main.py.
    If noise_pool is provided, runs multi-round simulation.
    Otherwise falls back to legacy single-round generation.
    """
    if noise_pool is not None:
        return generate_multi_round_trajectory(anchor, noise_pool, output_dir)

    # Legacy fallback (single-round, no search simulation)
    logger.warning(
        "generate_gt_trajectory called without noise_pool — "
        "falling back to legacy single-round mode"
    )
    from step02_gt_trajectory_gen_legacy import generate_gt_trajectory as _legacy
    return _legacy(anchor, output_dir)
