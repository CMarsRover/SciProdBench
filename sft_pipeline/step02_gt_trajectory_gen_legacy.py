# step02_gt_trajectory_gen.py
"""
Generate GT trajectories (Turn1-4) from structured anchor data.

For each anchor:
  1. Extract research_question via LLM
  2. Build Turn1-4 raw structured data (rule-based)
  3. Naturalize Turn1-4 via LLM
  4. Save GTTrajectory JSON
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from collections import defaultdict

from llm_client import call_llm, call_llm_json
from prompts import (
    RQ_EXTRACTION_SYSTEM, RQ_EXTRACTION_USER,
    TURN1_NL_SYSTEM, TURN1_NL_USER,
    TURN2_NL_SYSTEM, TURN2_NL_USER,
    TURN3_GAP_SYSTEM, TURN3_GAP_USER,
    TURN3_NL_SYSTEM, TURN3_NL_USER,
    TURN4_NL_SYSTEM, TURN4_NL_USER,
)

logger = logging.getLogger(__name__)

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

STATUS_MARKER = {
    "resolved":   "✓",
    "partial":    "⚠",
    "unresolved": "✗",
    "missing":    "✗",
}


# ─────────────────────────────────────────
# Step 1: Research Question Extraction
# ─────────────────────────────────────────

def extract_research_question(anchor: dict) -> dict:
    """
    Extract research question from anchor abstract/intro via LLM.
    Returns dict with research_question, key_entities, etc.
    """
    abstract = anchor.get("anchor_abstract", "") or ""
    title    = anchor.get("anchor_title", "")
    intro    = anchor.get("anchor_intro", "") or ""

    # 判断title质量
    title_is_useful = (
        len(title) > 20 and 
        title.lower() not in ("article", "paper", "manuscript")
    )

    # 如果title本身就够好（来自paper_id），abstract可以从EU节点补充
    if not abstract.strip():
        # 优先用DISCUSSION/RESULTS的EU节点（包含实际发现）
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
        
        # 构建更有结构的"abstract替代"
        eu_summary_parts = []
        
        # 背景（来自intro节点）
        if bg_eus:
            eu_summary_parts.append(
                "Background: " + bg_eus[0]["text"][:150]
            )
        
        # 主要发现（来自discussion/results节点）
        for eu in finding_eus[:2]:
            eu_summary_parts.append(
                f"{eu['dimension'].capitalize()}: {eu['text'][:150]}"
            )
        
        abstract = " | ".join(eu_summary_parts) if eu_summary_parts else ""

    # 构建LLM prompt
    # 如果title够好，重点提示LLM使用title
    title_hint = (
        f"Note: The paper title is informative and should be used as "
        f"the primary basis for the research question."
        if title_is_useful else
        f"Note: The title '{title}' is a placeholder. "
        f"Derive the research question from abstract/intro content."
    )

    result = call_llm_json(
        system_prompt=RQ_EXTRACTION_SYSTEM,
        user_prompt=RQ_EXTRACTION_USER.format(
            title=title,
            abstract=abstract[:600],
            intro=(intro or "")[:400],
        ) + f"\n\n{title_hint}",
        default={
            "research_question": (
                title if title_is_useful 
                else "Research question not available"
            ),
            "key_entities": [],
            "core_phenomenon": "",
            "study_type": "other",
        },
    )
    return result


# ─────────────────────────────────────────
# Step 2: Turn1 — Dimension Planning (Rule-based)
# ─────────────────────────────────────────

def build_turn1_raw(anchor: dict) -> dict:
    """
    Build structured dimension planning from EU nodes.
    Pure rule-based, no LLM needed.
    """
    # Group EU nodes by dimension
    dim_groups: Dict[str, list] = defaultdict(list)
    for eu in anchor["eu_nodes"].values():
        dim_groups[eu["dimension"]].append(eu)

    # For each dimension, count aligned refs
    dim_ref_count: Dict[str, int] = {}
    dim_has_contrastive: Dict[str, bool] = {}
    dim_has_partial: Dict[str, bool] = {}
    dim_has_unresolved: Dict[str, bool] = {}

    for dim, eu_list in dim_groups.items():
        ref_ids = set(anchor.get("dimension_index", {}).get(dim, []))
        dim_ref_count[dim] = len(ref_ids)

        # Check citation types in this dimension
        has_ct = False
        for rid in ref_ids:
            ref = anchor["gt_refs"].get(rid, {})
            if ref.get("citation_type") == "contrastive":
                has_ct = True
                break
        dim_has_contrastive[dim] = has_ct

        statuses = [eu["status"] for eu in eu_list]
        dim_has_partial[dim]     = "partial" in statuses
        dim_has_unresolved[dim]  = "unresolved" in statuses or "missing" in statuses

    # Build dimension plan items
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

    # Sort: more refs first, then by dimension name
    dimensions.sort(key=lambda x: -x["expected_ref_count"])

    return {
        "total_dimensions":    len(dimensions),
        "total_eu_nodes":      len(anchor["eu_nodes"]),
        "total_gt_refs":       len(anchor["gt_refs"]),
        "dimensions":          dimensions,
    }


# ─────────────────────────────────────────
# Step 3: Turn2 — Paper Classification (Rule-based)
# ─────────────────────────────────────────

def build_turn2_raw(anchor: dict) -> dict:
    """
    Build structured paper classification from alignment data.
    Each GT ref → classified to primary dimension + EU nodes hit.
    """
    classifications = []

    for rid, ref in anchor["gt_refs"].items():
        # Find primary dimension (dimension with most hits)
        dim_hit_count = {}
        all_nodes_hit = []
        for dim, nodes in ref["cognitive_nodes"].items():
            if nodes:
                dim_hit_count[dim] = len(nodes)
                for n in nodes:
                    all_nodes_hit.append(n.get("local_id", ""))

        if not dim_hit_count:
            # Ref exists but not aligned to any EU node
            classifications.append({
                "ref_id":           rid,
                "title":            ref["title"],
                "is_relevant":      False,
                "primary_dimension": "",
                "eu_nodes_hit":     [],
                "citation_type":    ref["citation_type"],
                "anchor_text":      "",
                "confidence":       0.0,
                "reasoning":        "Not aligned to any epistemic unit node.",
            })
            continue

        primary_dim = max(dim_hit_count, key=dim_hit_count.get)
        primary_nodes = ref["cognitive_nodes"].get(primary_dim, [])
        best_node = max(primary_nodes, key=lambda n: n.get("confidence", 0.0)) \
                    if primary_nodes else {}

        classifications.append({
            "ref_id":            rid,
            "title":             ref["title"],
            "is_relevant":       True,
            "primary_dimension": primary_dim,
            "eu_nodes_hit":      list(set(all_nodes_hit)),
            "citation_type":     ref["citation_type"],
            "anchor_text":       best_node.get("anchor_text", ""),
            "confidence":        float(best_node.get("confidence", 0.7)),
            "reasoning":         (
                ref.get("citation_type_reasoning", "")[:200]
                or f"Aligned to {primary_dim} via anchor text evidence."
            ),
        })

    # Sort: relevant first, then by confidence desc
    classifications.sort(key=lambda x: (-int(x["is_relevant"]), -x["confidence"]))

    relevant_count   = sum(1 for c in classifications if c["is_relevant"])
    irrelevant_count = len(classifications) - relevant_count

    return {
        "total_processed":   len(classifications),
        "relevant_count":    relevant_count,
        "irrelevant_count":  irrelevant_count,
        "classifications":   classifications,
    }


# ─────────────────────────────────────────
# Step 4: Turn3 — Completeness Evaluation
# ─────────────────────────────────────────

def _compute_dimension_status(
    dim: str,
    eu_list: list,
    anchor: dict,
) -> dict:
    """
    Compute evidence status for one dimension.
    Uses EU node statuses and ref citation_types.
    """
    ref_ids = set(anchor.get("dimension_index", {}).get(dim, []))

    supportive_count  = 0
    contrastive_count = 0
    for rid in ref_ids:
        ref = anchor["gt_refs"].get(rid, {})
        ct  = ref.get("citation_type", "supportive")
        if ct == "contrastive":
            contrastive_count += 1
        elif ct == "supportive":
            supportive_count += 1

    # Derive overall status from EU node statuses
    statuses = [eu["status"] for eu in eu_list]
    if all(s == "resolved" for s in statuses):
        overall_status = "resolved"
    elif any(s in ("unresolved", "missing") for s in statuses):
        overall_status = "unresolved"
    else:
        overall_status = "partial"

    # Collect citation contexts for gap analysis
    contexts = []
    for rid in ref_ids:
        ref = anchor["gt_refs"].get(rid, {})
        ctx = ref.get("citation_context", "")
        if ctx:
            contexts.append(ctx[:200])

    return {
        "status":             overall_status,
        "ref_count":          len(ref_ids),
        "supportive_count":   supportive_count,
        "contrastive_count":  contrastive_count,
        "eu_node_statuses":   statuses,
        "existing_contexts":  contexts[:3],   # cap at 3 for LLM prompt
        "gap_description":    "",             # filled by LLM below
        "tension_description": "",            # filled by LLM below
    }


def build_turn3_raw(anchor: dict) -> dict:
    """
    Build structured completeness evaluation.
    Calls LLM for gap_description on partial/unresolved nodes.
    """
    # Group EU nodes by dimension
    dim_groups: Dict[str, list] = defaultdict(list)
    for eu in anchor["eu_nodes"].values():
        dim_groups[eu["dimension"]].append(eu)

    dimension_status = {}
    needs_llm_gap = []   # (dim, status_dict) pairs needing LLM gap description

    for dim, eu_list in dim_groups.items():
        status_dict = _compute_dimension_status(dim, eu_list, anchor)

        # Collect EU texts for LLM
        eu_texts = [eu["text"][:150] for eu in eu_list]
        status_dict["eu_texts"] = eu_texts

        if status_dict["status"] in ("partial", "unresolved"):
            needs_llm_gap.append((dim, eu_list, status_dict))

        dimension_status[dim] = status_dict

    # LLM gap descriptions for partial/unresolved dimensions
    for dim, eu_list, status_dict in needs_llm_gap:
        logger.debug(f"Generating gap description for dimension: {dim}")
        eu_text_combined = "\n".join(
            f"- [{eu['local_id']}] {eu['text'][:150]}" for eu in eu_list
        )
        contexts_combined = "\n".join(
            f"- {ctx}" for ctx in status_dict.get("existing_contexts", [])
        ) or "No citation context available."

        gap_result = call_llm_json(
            system_prompt=TURN3_GAP_SYSTEM,
            user_prompt=TURN3_GAP_USER.format(
                dimension=dim,
                eu_text=eu_text_combined,
                status=status_dict["status"],
                existing_contexts=contexts_combined,
            ),
            default={
                "gap_description":    f"Evidence for {dim} dimension is incomplete.",
                "why_partial":        "Insufficient direct citations found.",
                "what_would_resolve": "Direct experimental evidence needed.",
                "tension_description": "",
            },
        )
        status_dict["gap_description"]     = gap_result.get("gap_description", "")
        status_dict["why_partial"]         = gap_result.get("why_partial", "")
        status_dict["what_would_resolve"]  = gap_result.get("what_would_resolve", "")
        status_dict["tension_description"] = gap_result.get("tension_description", "")

    # Stopping decision
    resolved_dims = sum(
        1 for s in dimension_status.values()
        if s["status"] == "resolved"
    )
    total_dims    = len(dimension_status)
    global_entropy = round(
        sum(
            0.0 if s["status"] == "resolved" else
            0.5 if s["status"] == "partial" else
            1.0
            for s in dimension_status.values()
        ) / total_dims if total_dims > 0 else 0.0,
        3,
    )
    should_stop   = global_entropy < 0.25

    return {
        "dimension_status":   dimension_status,
        "global_entropy":     global_entropy,
        "resolved_count":     resolved_dims,
        "total_count":        total_dims,
        "should_stop":        should_stop,
        "stopping_reason": (
            f"Global entropy {global_entropy:.3f} {'<' if should_stop else '>='} 0.25. "
            f"{resolved_dims}/{total_dims} dimensions resolved."
        ),
    }


# ─────────────────────────────────────────
# Step 5: Turn4 — Report Generation (Rule-based skeleton)
# ─────────────────────────────────────────

def build_turn4_raw(anchor: dict, turn3_raw: dict) -> dict:
    """
    Build structured report skeleton from Turn3 results.
    """
    sections = []
    dim_status = turn3_raw["dimension_status"]

    # Group refs by dimension
    dim_ref_map: Dict[str, List[str]] = defaultdict(list)
    for rid, ref in anchor["gt_refs"].items():
        for dim, nodes in ref["cognitive_nodes"].items():
            if nodes:
                dim_ref_map[dim].append(rid)

    for dim, status_dict in dim_status.items():
        ref_ids = list(set(dim_ref_map.get(dim, [])))

        # Build content summary from citation contexts
        content_parts = []
        for rid in ref_ids[:5]:   # cap at 5 refs per dimension
            ref = anchor["gt_refs"].get(rid, {})
            ctx = ref.get("citation_context", "")
            if ctx:
                content_parts.append(ctx[:150])

        content = " ".join(content_parts) if content_parts else f"Evidence for {dim} dimension."

        sections.append({
            "dimension":       dim,
            "label":           DIMENSION_LABELS.get(dim, dim),
            "status":          status_dict["status"],
            "status_marker":   STATUS_MARKER.get(status_dict["status"], "?"),
            "cited_refs":      ref_ids,
            "content":         content,
            "gap_description": status_dict.get("gap_description", ""),
            "tension_note":    status_dict.get("tension_description", ""),
            "ref_count":       len(ref_ids),
        })

    # Sort: resolved first
    order = {"resolved": 0, "partial": 1, "unresolved": 2, "missing": 3}
    sections.sort(key=lambda x: order.get(x["status"], 9))

    return {
        "sections":           sections,
        "total_cited_refs":   len(anchor["gt_refs"]),
        "global_entropy":     turn3_raw["global_entropy"],
        "overall_assessment": (
            "Evidence is comprehensive." if turn3_raw["global_entropy"] < 0.2 else
            "Evidence is partially complete with notable gaps." if turn3_raw["global_entropy"] < 0.6 else
            "Evidence is sparse; major knowledge gaps remain."
        ),
    }


# ─────────────────────────────────────────
# Step 6: LLM Naturalization (Turn1-4)
# ─────────────────────────────────────────

def naturalize_turn1(research_question: str, turn1_raw: dict) -> str:
    n_dims = turn1_raw["total_dimensions"]
    return call_llm(
        system_prompt=TURN1_NL_SYSTEM,
        user_prompt=TURN1_NL_USER.format(
            research_question=research_question,
            turn1_raw_json=json.dumps(turn1_raw, ensure_ascii=False, indent=2)[:3000],
            n_dims=n_dims,
        ),
        temperature=0.4,
        max_tokens=1024,
    )


def naturalize_turn2(research_question: str, turn2_raw: dict) -> str:
    # Only pass classifications to LLM to avoid token overload
    turn2_summary = {
        "total_processed":  turn2_raw["total_processed"],
        "relevant_count":   turn2_raw["relevant_count"],
        "irrelevant_count": turn2_raw["irrelevant_count"],
        "classifications":  turn2_raw["classifications"][:40],  # cap at 40
    }
    return call_llm(
        system_prompt=TURN2_NL_SYSTEM,
        user_prompt=TURN2_NL_USER.format(
            research_question=research_question,
            turn2_raw_json=json.dumps(turn2_summary, ensure_ascii=False, indent=2)[:4000],
        ),
        temperature=0.4,
        max_tokens=2048,
    )


def naturalize_turn3(research_question: str, turn3_raw: dict) -> str:
    # Remove heavy fields before passing to LLM
    turn3_slim = {
        "global_entropy":   turn3_raw["global_entropy"],
        "resolved_count":   turn3_raw["resolved_count"],
        "total_count":      turn3_raw["total_count"],
        "should_stop":      turn3_raw["should_stop"],
        "stopping_reason":  turn3_raw["stopping_reason"],
        "dimension_status": {
            dim: {
                "status":             s["status"],
                "ref_count":          s["ref_count"],
                "contrastive_count":  s["contrastive_count"],
                "gap_description":    s.get("gap_description", ""),
                "tension_description": s.get("tension_description", ""),
            }
            for dim, s in turn3_raw["dimension_status"].items()
        },
    }
    return call_llm(
        system_prompt=TURN3_NL_SYSTEM,
        user_prompt=TURN3_NL_USER.format(
            research_question=research_question,
            turn3_raw_json=json.dumps(turn3_slim, ensure_ascii=False, indent=2)[:3000],
        ),
        temperature=0.4,
        max_tokens=1024,
    )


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
# Main: Generate One GTTrajectory
# ─────────────────────────────────────────

def generate_gt_trajectory(anchor: dict, output_dir: Path) -> dict:
    """
    Full pipeline to generate GTTrajectory for one anchor.
    Saves result to output_dir/{anchor_id}_gt_trajectory.json
    Returns the trajectory dict.
    """
    anchor_id = anchor["anchor_id"]
    logger.info(f"Generating GT trajectory for: {anchor_id[:60]}...")

    safe_id = anchor_id.replace("/", "_").replace("\\", "_")[:120]
    out_path = output_dir / f"{safe_id}_gt_trajectory.json"

    # Check if already generated (resume support)
    if out_path.exists():
        logger.info(f"  Found cached trajectory, skipping LLM calls")
        return json.loads(out_path.read_text(encoding="utf-8"))

    # Step 1: Research question
    logger.info("  Step 1/6: Extracting research question...")
    rq_data = extract_research_question(anchor)
    research_question = rq_data.get("research_question", anchor["anchor_title"])
    key_entities      = rq_data.get("key_entities", [])

    # Step 2: Turn1 raw
    logger.info("  Step 2/6: Building Turn1 raw (dimension planning)...")
    turn1_raw = build_turn1_raw(anchor)

    # Step 3: Turn2 raw
    logger.info("  Step 3/6: Building Turn2 raw (paper classification)...")
    turn2_raw = build_turn2_raw(anchor)

    # Step 4: Turn3 raw (with LLM gap descriptions)
    logger.info("  Step 4/6: Building Turn3 raw (completeness eval, may call LLM)...")
    turn3_raw = build_turn3_raw(anchor)

    # Step 5: Turn4 raw
    logger.info("  Step 5/6: Building Turn4 raw (report skeleton)...")
    turn4_raw = build_turn4_raw(anchor, turn3_raw)

    # Step 6: Naturalize all turns
    logger.info("  Step 6/6: Naturalizing Turn1-4 via LLM...")
    turn1_nl = naturalize_turn1(research_question, turn1_raw)
    turn2_nl = naturalize_turn2(research_question, turn2_raw)
    turn3_nl = naturalize_turn3(research_question, turn3_raw)
    turn4_nl = naturalize_turn4(research_question, turn4_raw)

    trajectory = {
        "anchor_id":         anchor_id,
        "research_question": research_question,
        "key_entities":      key_entities,
        "turn1_raw":         turn1_raw,
        "turn1_nl":          turn1_nl,
        "turn2_raw":         turn2_raw,
        "turn2_nl":          turn2_nl,
        "turn3_raw":         turn3_raw,
        "turn3_nl":          turn3_nl,
        "turn4_raw":         turn4_raw,
        "turn4_nl":          turn4_nl,
        "generation_meta": {
            "gt_ref_count":  len(anchor["gt_refs"]),
            "eu_node_count": len(anchor["eu_nodes"]),
            "global_entropy": turn3_raw["global_entropy"],
        },
    }

    out_path.write_text(
        json.dumps(trajectory, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    logger.info(f"  Saved to {out_path}")
    return trajectory