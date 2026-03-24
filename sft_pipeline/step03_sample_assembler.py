# step03_sample_assembler.py
"""
Assemble SFTSamples from GTTrajectory + NoiseRegistry.

Four sample types:
  full_coverage  : all dimensions, complete information
  focal_dim      : 1-2 focused dimensions, heavy Tier2 noise
  knowledge_gap  : partial/unresolved nodes emphasized, trap papers
  entity_blur    : entities replaced with descriptive phrases
"""

import json
import random
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from llm_client import call_llm_json
from prompts import ENTITY_BLUR_SYSTEM, ENTITY_BLUR_USER

logger = logging.getLogger(__name__)

# Noise sampling ratios per sample type
NOISE_RATIOS = {
    "full_coverage": {
        "tier1_high":   30,
        "tier1_medium": 50,
        "tier1_low":    30,
        "tier2":        20,
        "tier3":        10,
    },
    "focal_dim": {
        "tier1_high":   10,
        "tier1_medium": 20,
        "tier1_low":    10,
        "tier2":        50,   # heavy dimension-displaced noise
        "tier3":        10,
    },
    "knowledge_gap": {
        "tier1_high":   20,
        "tier1_medium": 40,
        "tier1_low":    20,
        "tier2":        20,
        "tier3":        20,
    },
    "entity_blur": {
        "tier1_high":   30,
        "tier1_medium": 50,
        "tier1_low":    30,
        "tier2":        20,
        "tier3":        10,
    },
}

LOSS_WEIGHTS = {
    "full_coverage":  {"turn1": 1.0, "turn2": 1.0, "turn3": 1.0, "turn4": 1.0},
    "focal_dim":      {"turn1": 0.5, "turn2": 2.0, "turn3": 0.5, "turn4": 0.5},
    "knowledge_gap":  {"turn1": 0.5, "turn2": 1.0, "turn3": 3.0, "turn4": 1.0},
    "entity_blur":    {"turn1": 2.0, "turn2": 1.0, "turn3": 1.0, "turn4": 1.0},
}


# ─────────────────────────────────────────
# Noise Sampling Helpers
# ─────────────────────────────────────────

def _sample_noise(
    noise_pool: dict,
    ratios: dict,
    rng: random.Random,
    exclude_ref_ids: set,
    focal_dimension: str = "",
) -> List[dict]:
    """
    Sample noise entries according to ratios.
    Returns list of pool item dicts (title + abstract populated).
    """
    sampled = []

    # Tier1
    for difficulty in ("high", "medium", "low"):
        count = ratios.get(f"tier1_{difficulty}", 0)
        candidates = [
            e for e in noise_pool["tier1"].get(difficulty, [])
            if e["original_ref_id"] not in exclude_ref_ids
            and e.get("title", "").strip()
        ]
        chosen = rng.sample(candidates, min(count, len(candidates)))
        for e in chosen:
            sampled.append({
                "ref_id":          e["ref_id"],
                "title":           e.get("title", ""),
                "abstract":        e.get("abstract", ""),
                "_is_gt":          False,
                "_true_dimension": "",
                "_noise_tier":     f"tier1_{difficulty}",
            })

    # Tier2
    count = ratios.get("tier2", 0)
    tier2_candidates = noise_pool.get("tier2", [])
    if focal_dimension:
        # For focal_dim: prefer tier2 entries displaced FROM focal dimension
        priority = [e for e in tier2_candidates if e["true_dimension"] == focal_dimension]
        others   = [e for e in tier2_candidates if e["true_dimension"] != focal_dimension]
        tier2_ordered = priority + others
    else:
        tier2_ordered = tier2_candidates

    tier2_filtered = [
        e for e in tier2_ordered
        if e["ref_id"] not in exclude_ref_ids and e.get("title", "").strip()
    ]
    chosen_t2 = rng.sample(tier2_filtered, min(count, len(tier2_filtered)))
    for e in chosen_t2:
        sampled.append({
            "ref_id":          e["ref_id"],
            "title":           e.get("title", ""),
            "abstract":        e.get("abstract", ""),
            "_is_gt":          False,
            "_true_dimension": e["true_dimension"],
            "_noise_tier":     f"tier2_displaced_from_{e['true_dimension']}",
        })

    # Tier3
    count = ratios.get("tier3", 0)
    tier3_filtered = [
        e for e in noise_pool.get("tier3", [])
        if e["ref_id"] not in exclude_ref_ids and e.get("title", "").strip()
    ]
    chosen_t3 = rng.sample(tier3_filtered, min(count, len(tier3_filtered)))
    for e in chosen_t3:
        sampled.append({
            "ref_id":          e["ref_id"],
            "title":           e.get("title", ""),
            "abstract":        e.get("abstract", ""),
            "_is_gt":          False,
            "_true_dimension": "",
            "_noise_tier":     f"tier3_ct_confusion_{e.get('dimension','')}",
        })

    return sampled


def _build_candidate_pool(
    anchor: dict,
    noise_pool: dict,
    sample_type: str,
    rng: random.Random,
    focal_dimension: str = "",
    gt_include_ratio: float = 1.0,
) -> Tuple[List[dict], dict]:
    """
    Build and shuffle candidate pool.

    gt_include_ratio: fraction of GT refs to include (1.0 = all, 0.2 = 20%)
    Returns: (pool_items, pool_stats)
    """
    gt_items = []
    gt_ref_ids = set()

    for rid, ref in anchor["gt_refs"].items():
        # For focal_dim: reduce non-focal GT refs
        if focal_dimension and gt_include_ratio < 1.0:
            ref_dims = [d for d, nodes in ref["cognitive_nodes"].items() if nodes]
            if focal_dimension not in ref_dims:
                if rng.random() > gt_include_ratio:
                    continue  # skip this non-focal GT ref

        true_dim = ""
        for d, nodes in ref["cognitive_nodes"].items():
            if nodes:
                true_dim = d
                break

        gt_items.append({
            "ref_id":          rid,
            "title":           ref["title"],
            "abstract":        ref["abstract"],
            "_is_gt":          True,
            "_true_dimension": true_dim,
            "_noise_tier":     "",
        })
        gt_ref_ids.add(rid)

    # Sample noise
    ratios = NOISE_RATIOS[sample_type]
    noise_items = _sample_noise(
        noise_pool, ratios, rng,
        exclude_ref_ids=gt_ref_ids,
        focal_dimension=focal_dimension,
    )

    # Merge and shuffle
    all_items = gt_items + noise_items
    rng.shuffle(all_items)

    # Assign pool_ids
    for i, item in enumerate(all_items):
        item["pool_id"] = f"pool_{i+1:03d}"

    # Stats
    stats = {
        "gt_count":    len(gt_items),
        "noise_count": len(noise_items),
        "total":       len(all_items),
        "noise_tier_distribution": {
            tier: sum(1 for x in noise_items if x["_noise_tier"].startswith(tier))
            for tier in ("tier1_high", "tier1_medium", "tier1_low", "tier2", "tier3")
        },
    }
    return all_items, stats


# ─────────────────────────────────────────
# Sample Type A: Full Coverage
# ─────────────────────────────────────────

def assemble_full_coverage(
    anchor: dict,
    trajectory: dict,
    noise_pool: dict,
    rng: random.Random,
    idx: int = 0,
) -> dict:
    """
    Sample type: full_coverage
    All dimensions, complete GT, balanced noise.
    """
    pool, stats = _build_candidate_pool(
        anchor, noise_pool, "full_coverage", rng,
        gt_include_ratio=1.0,
    )

    return {
        "sample_id":    f"{anchor['anchor_id']}::full_coverage::{idx}",
        "sample_type":  "full_coverage",
        "anchor_id":    anchor["anchor_id"],

        "input_research_question":  trajectory["research_question"],
        "input_candidate_pool":     pool,
        "pool_stats":               stats,

        "output_turn1": trajectory["turn1_nl"],
        "output_turn2": trajectory["turn2_nl"],
        "output_turn3": trajectory["turn3_nl"],
        "output_turn4": trajectory["turn4_nl"],

        "loss_weights":     LOSS_WEIGHTS["full_coverage"],
        "focus_dimension":  "",
        "blur_entities":    [],

        "quality_score":       0.0,
        "validation_passed":   False,
        "validation_issues":   [],
    }


# ─────────────────────────────────────────
# Sample Type B: Focal Dimension
# ─────────────────────────────────────────

def _select_focal_dimensions(anchor: dict, trajectory: dict) -> List[str]:
    """
    Select 2-3 dimensions to create focal samples for.
    Priority:
      1. Dimension with most GT refs
      2. 'contrast' dimension (if has contrastive refs)
      3. 'mechanism' dimension
    """
    dim_index = anchor.get("dimension_index", {})
    if not dim_index:
        return []

    # Sort by ref count
    sorted_dims = sorted(dim_index.items(), key=lambda x: -len(x[1]))

    candidates = []

    # Always include the top dimension by ref count
    if sorted_dims:
        candidates.append(sorted_dims[0][0])

    # Add 'contrast' if it has refs and not already included
    if "contrast" in dim_index and len(dim_index["contrast"]) > 0:
        if "contrast" not in candidates:
            candidates.append("contrast")

    # Add 'mechanism' if it has refs and not already included
    if "mechanism" in dim_index and len(dim_index["mechanism"]) > 0:
        if "mechanism" not in candidates:
            candidates.append("mechanism")

    # Cap at 3
    return candidates[:3]


def _build_focal_turn2_nl(
    anchor: dict,
    trajectory: dict,
    focal_dim: str,
) -> str:
    """
    Build a Turn2 natural language that emphasizes the focal dimension.
    Reuses trajectory's turn2_raw but filters to focal dimension first.
    """
    classifications = trajectory["turn2_raw"].get("classifications", [])

    # Split focal vs non-focal
    focal_items    = [c for c in classifications if c["primary_dimension"] == focal_dim]
    nonfocal_items = [c for c in classifications if c["primary_dimension"] != focal_dim]

    # Build condensed output
    parts = []
    parts.append(f"[Focal Dimension: {focal_dim.upper()}]")
    parts.append(f"Detailed analysis of {len(focal_items)} relevant papers:")

    for item in focal_items:
        ct_note = ""
        if item["citation_type"] == "contrastive":
            ct_note = " ⚡ CONTRASTIVE — challenges mainstream view"
        elif item["citation_type"] == "derivative":
            ct_note = " (derivative — builds on prior work)"
        parts.append(
            f"  • [{item['ref_id']}] {item['title'][:80]}"
            f" → {item['primary_dimension']}{ct_note}"
            f" (confidence: {item['confidence']:.2f})"
            f" | anchor: \"{item['anchor_text'][:80]}\""
        )

    if nonfocal_items:
        parts.append(
            f"\n[Other dimensions — {len(nonfocal_items)} papers assigned, details omitted]"
        )

    return "\n".join(parts)


def assemble_focal_dim_samples(
    anchor: dict,
    trajectory: dict,
    noise_pool: dict,
    rng: random.Random,
) -> List[dict]:
    """
    Generate 2-3 focal dimension samples for this anchor.
    """
    focal_dims = _select_focal_dimensions(anchor, trajectory)
    samples = []

    for idx, focal_dim in enumerate(focal_dims):
        pool, stats = _build_candidate_pool(
            anchor, noise_pool, "focal_dim", rng,
            focal_dimension=focal_dim,
            gt_include_ratio=0.25,   # only 25% of non-focal GT refs
        )

        # Modified Turn2: detailed for focal dim, abbreviated for others
        focal_turn2_nl = _build_focal_turn2_nl(anchor, trajectory, focal_dim)

        # Turn1: add focal hint
        focal_turn1_nl = (
            trajectory["turn1_nl"]
            + f"\n\n[Focus Note] This analysis will emphasize the "
              f"**{focal_dim.upper()}** dimension with detailed paper-level evaluation."
        )

        samples.append({
            "sample_id":   f"{anchor['anchor_id']}::focal_dim_{focal_dim}::{idx}",
            "sample_type": "focal_dim",
            "anchor_id":   anchor["anchor_id"],

            "input_research_question": (
                trajectory["research_question"]
                + f" (Focus on the {focal_dim} dimension and competing interpretations.)"
            ),
            "input_candidate_pool": pool,
            "pool_stats":           stats,

            "output_turn1": focal_turn1_nl,
            "output_turn2": focal_turn2_nl,
            "output_turn3": trajectory["turn3_nl"],
            "output_turn4": trajectory["turn4_nl"],

            "loss_weights":    LOSS_WEIGHTS["focal_dim"],
            "focus_dimension": focal_dim,
            "blur_entities":   [],

            "quality_score":     0.0,
            "validation_passed": False,
            "validation_issues": [],
        })

    return samples


# ─────────────────────────────────────────
# Sample Type C: Knowledge Gap
# ─────────────────────────────────────────

def _has_knowledge_gaps(trajectory: dict) -> bool:
    """Check if this anchor has partial/unresolved dimensions."""
    dim_status = trajectory["turn3_raw"].get("dimension_status", {})
    return any(
        s["status"] in ("partial", "unresolved")
        for s in dim_status.values()
    )


def _build_gap_turn3_nl(trajectory: dict) -> str:
    """
    Build an enhanced Turn3 that explicitly highlights knowledge gaps.
    """
    base_nl = trajectory["turn3_nl"]
    dim_status = trajectory["turn3_raw"].get("dimension_status", {})

    gap_summary_parts = [
        "\n\n[Knowledge Gap Summary]"
    ]

    for dim, status in dim_status.items():
        if status["status"] == "partial":
            gap_summary_parts.append(
                f"  ⚠ {dim.upper()}: PARTIAL — {status.get('gap_description', 'Evidence incomplete.')}"
            )
            if status.get("why_partial"):
                gap_summary_parts.append(f"     Reason: {status['why_partial']}")
            if status.get("what_would_resolve"):
                gap_summary_parts.append(f"     To resolve: {status['what_would_resolve']}")
        elif status["status"] == "unresolved":
            gap_summary_parts.append(
                f"  ✗ {dim.upper()}: UNRESOLVED — No direct evidence found."
            )
        if status.get("tension_description"):
            gap_summary_parts.append(
                f"  ⚡ {dim.upper()}: TENSION — {status['tension_description']}"
            )

    return base_nl + "\n".join(gap_summary_parts)


def assemble_knowledge_gap(
    anchor: dict,
    trajectory: dict,
    noise_pool: dict,
    rng: random.Random,
    idx: int = 0,
) -> Optional[dict]:
    """
    Sample type: knowledge_gap
    Only generated when anchor has partial/unresolved dimensions.
    Turn3 is heavily weighted to teach gap recognition.
    """
    if not _has_knowledge_gaps(trajectory):
        return None

    pool, stats = _build_candidate_pool(
        anchor, noise_pool, "knowledge_gap", rng,
        gt_include_ratio=1.0,
    )

    gap_turn3_nl = _build_gap_turn3_nl(trajectory)

    # Identify the most problematic dimension for the question suffix
    dim_status = trajectory["turn3_raw"].get("dimension_status", {})
    gap_dims = [
        dim for dim, s in dim_status.items()
        if s["status"] in ("partial", "unresolved")
    ]
    gap_hint = (
        f" Pay special attention to evidence gaps in: {', '.join(gap_dims)}."
        if gap_dims else ""
    )

    return {
        "sample_id":   f"{anchor['anchor_id']}::knowledge_gap::{idx}",
        "sample_type": "knowledge_gap",
        "anchor_id":   anchor["anchor_id"],

        "input_research_question": trajectory["research_question"] + gap_hint,
        "input_candidate_pool":    pool,
        "pool_stats":              stats,

        "output_turn1": trajectory["turn1_nl"],
        "output_turn2": trajectory["turn2_nl"],
        "output_turn3": gap_turn3_nl,
        "output_turn4": trajectory["turn4_nl"],

        "loss_weights":    LOSS_WEIGHTS["knowledge_gap"],
        "focus_dimension": "",
        "blur_entities":   [],

        "quality_score":     0.0,
        "validation_passed": False,
        "validation_issues": [],
    }


# ─────────────────────────────────────────
# Sample Type D: Entity Blur
# ─────────────────────────────────────────

def generate_blurred_question(
    research_question: str,
    key_entities: List[str],
) -> dict:
    """
    Call LLM to replace entities with descriptive phrases.
    Returns blur result dict.
    """
    entities_str = ", ".join(key_entities) if key_entities else "unknown"

    result = call_llm_json(
        system_prompt=ENTITY_BLUR_SYSTEM,
        user_prompt=ENTITY_BLUR_USER.format(
            research_question=research_question,
            key_entities=entities_str,
        ),
        default={
            "blurred_research_question": research_question,
            "blur_map": {},
            "hint_for_model": "",
        },
    )
    return result


def assemble_entity_blur(
    anchor: dict,
    trajectory: dict,
    noise_pool: dict,
    rng: random.Random,
    idx: int = 0,
) -> dict:
    """
    Sample type: entity_blur
    Research question has entity names replaced with descriptive phrases.
    Model must infer specific entities from candidate papers.
    """
    blur_result = generate_blurred_question(
        trajectory["research_question"],
        trajectory.get("key_entities", []),
    )

    blurred_rq = blur_result.get(
        "blurred_research_question",
        trajectory["research_question"],
    )
    blur_map    = blur_result.get("blur_map", {})
    blur_hint   = blur_result.get("hint_for_model", "")

    # Append hint to question if available
    if blur_hint:
        blurred_rq = blurred_rq + f" [{blur_hint}]"

    pool, stats = _build_candidate_pool(
        anchor, noise_pool, "entity_blur", rng,
        gt_include_ratio=1.0,
    )

    # Prepend entity-recognition step to Turn1
    entity_prefix = ""
    if blur_map:
        pairs = "; ".join(f'"{k}" → {v}' for k, v in blur_map.items())
        entity_prefix = (
            f"[Entity Resolution Step]\n"
            f"Before planning, I need to identify the specific biological/clinical "
            f"entities from the candidate literature:\n"
            f"  Resolved: {pairs}\n\n"
        )

    return {
        "sample_id":   f"{anchor['anchor_id']}::entity_blur::{idx}",
        "sample_type": "entity_blur",
        "anchor_id":   anchor["anchor_id"],

        "input_research_question": blurred_rq,
        "input_candidate_pool":    pool,
        "pool_stats":              stats,

        "output_turn1": entity_prefix + trajectory["turn1_nl"],
        "output_turn2": trajectory["turn2_nl"],
        "output_turn3": trajectory["turn3_nl"],
        "output_turn4": trajectory["turn4_nl"],

        "loss_weights":    LOSS_WEIGHTS["entity_blur"],
        "focus_dimension": "",
        "blur_entities":   list(blur_map.keys()),

        "quality_score":     0.0,
        "validation_passed": False,
        "validation_issues": [],
    }


# ─────────────────────────────────────────
# Main: Assemble All Samples for One Anchor
# ─────────────────────────────────────────

def assemble_samples_for_anchor(
    anchor: dict,
    trajectory: dict,
    noise_registry: dict,
    seed: int = 42,
) -> List[dict]:
    """
    Generate all 4 sample types for one anchor.
    Returns list of SFTSample dicts.
    """
    anchor_id  = anchor["anchor_id"]
    noise_pool = noise_registry["anchor_noise_candidates"].get(anchor_id)

    if not noise_pool:
        logger.warning(f"No noise pool found for anchor: {anchor_id[:60]}")
        return []

    rng = random.Random(seed)
    samples = []

    # Minimum GT ref check
    if len(anchor["gt_refs"]) < 5:
        logger.warning(
            f"Skipping {anchor_id[:60]}: only {len(anchor['gt_refs'])} GT refs (min=5)"
        )
        return []

    # Type A: Full coverage (always 1)
    logger.debug("  Assembling full_coverage sample...")
    samples.append(
        assemble_full_coverage(anchor, trajectory, noise_pool, rng, idx=0)
    )

    # Type B: Focal dimension (0-3 depending on available dimensions)
    logger.debug("  Assembling focal_dim samples...")
    focal_samples = assemble_focal_dim_samples(anchor, trajectory, noise_pool, rng)
    samples.extend(focal_samples)

    # Type C: Knowledge gap (0 or 1 depending on gaps)
    logger.debug("  Assembling knowledge_gap sample...")
    gap_sample = assemble_knowledge_gap(anchor, trajectory, noise_pool, rng, idx=0)
    if gap_sample:
        samples.append(gap_sample)

    # Type D: Entity blur (always 1)
    logger.debug("  Assembling entity_blur sample...")
    samples.append(
        assemble_entity_blur(anchor, trajectory, noise_pool, rng, idx=0)
    )

    logger.info(
        f"  Generated {len(samples)} samples for {anchor_id[:60]} "
        f"(A={1}, B={len(focal_samples)}, "
        f"C={1 if gap_sample else 0}, D={1})"
    )
    return samples