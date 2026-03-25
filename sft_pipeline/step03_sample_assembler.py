# step03_sample_assembler.py  (v2 — Multi-Round SFT Samples)
"""
Assemble multi-round trajectories into distinct SFT sample types.

Sample Types:
  1. full_coverage: The ideal, happy-path multi-round search gathering all info.
  2. focal_dim: Search narrowed to a specific dimension.
  3. knowledge_gap: Search that stops early due to failure to find specific remaining info.
  4. entity_blur: Same as full_coverage but with entities blurred to force conceptual search.

Each sample output contains the Turn 1-4 conversations adapted for its specific type.
"""

import copy
import json
import logging
import random
import re
from pathlib import Path
from typing import List, Dict

logger = logging.getLogger(__name__)

# Control how many of each sample type to generate per anchor
SAMPLES_PER_ANCHOR = {
    "full_coverage": 1,
    "focal_dim":     1,
    "knowledge_gap": 1,
    "entity_blur":   1,
}

LOSS_WEIGHTS = {
    "system":   0.0,
    "user":     0.0,
    "turn1":    1.0,
    "turn0":    1.0,
    "turn2":    1.0,
    "turn3":    1.5,
    "turn4":    1.0,
}

# ─────────────────────────────────────────
# Builder Helpers
# ─────────────────────────────────────────

def _build_base_sample(
    trajectory: dict,
    sample_type: str,
    override_rq: str = None,
) -> dict:
    """Create the base multi-round SFT sample structure."""
    sample_id = f"{sample_type}_{trajectory['anchor_id'].replace('/', '_')}"

    # Extract all unique references across all rounds
    all_refs = {}
    for r in trajectory["search_rounds"]:
        for sres in r["search_results"]:
            rid = sres["ref_id"]
            if rid not in all_refs:
                all_refs[rid] = {
                    "ref_id":   rid,
                    "title":    sres["title"],
                    "abstract": sres.get("abstract_snippet", ""),
                    "_is_gt":   sres.get("_is_gt", False),
                    "_dim":     sres.get("_dimension", ""),
                }

    return {
        "sample_id":               sample_id,
        "sample_type":             sample_type,
        "anchor_id":               trajectory["anchor_id"],
        "input_research_question": override_rq or trajectory["research_question"],
        "input_candidate_pool":    list(all_refs.values()),
        "rounds":                  [],  # to be populated per type
        "output_turn1":            trajectory["turn1_nl"],
        "output_turn4":            trajectory["turn4_nl"],
        "pool_stats": {
            "gt_count":    sum(1 for ref in all_refs.values() if ref["_is_gt"]),
            "noise_count": sum(1 for ref in all_refs.values() if not ref["_is_gt"]),
            "total":       len(all_refs),
        },
        "quality_score":      1.0,
        "validation_passed":  False,
        "validation_issues":  [],
    }


def _filter_round_results(
    round_data: dict,
    allowed_ref_ids: set,
) -> dict:
    """Filter search results and classifications to only allowed refs."""
    new_round = copy.deepcopy(round_data)
    new_round["search_results"] = [
        r for r in new_round["search_results"] if r["ref_id"] in allowed_ref_ids
    ]
    new_round["turn2_classifications"] = [
        c for c in new_round.get("turn2_classifications", [])
        if c["ref_id"] in allowed_ref_ids
    ]
    new_round["results_count"] = len(new_round["search_results"])
    return new_round


def _entity_appears_in(entity: str, text: str) -> bool:
    """
    Check if entity or its base form (stripped trailing 's') appears in text.
    Case-insensitive. Handles singular/plural variation.
    """
    text_lower = text.lower()
    entity_lower = entity.lower()
    if entity_lower in text_lower:
        return True
    # Try base form (remove trailing 's' or 'es')
    for suffix in ("es", "s"):
        if entity_lower.endswith(suffix):
            base = entity_lower[:-len(suffix)]
            if len(base) >= 3 and base in text_lower:
                return True
    return False


def _build_blur_pattern(entity: str) -> re.Pattern:
    """
    Build a regex pattern that matches the entity and its common morphological
    variants (singular/plural, case-insensitive).
    E.g. 'CD4+ T-cells' matches 'CD4+ T-cell', 'CD4+ T-cells', 'cd4+ t-cells'
    """
    base = re.escape(entity)
    # Also match with/without trailing 's' or 'es'
    if entity.endswith("es"):
        base_no_suffix = re.escape(entity[:-2])
        pattern = rf"(?:{base}|{base_no_suffix}(?:es)?)"
    elif entity.endswith("s"):
        base_no_s = re.escape(entity[:-1])
        pattern = rf"(?:{base}|{base_no_s}s?)"
    else:
        pattern = rf"(?:{base}s?|{base}es?)"
    return re.compile(pattern, re.IGNORECASE)


def _pick_blur_entity(trajectory: dict) -> str:
    """
    Pick the best entity to blur from the trajectory's key_entities list.

    Priority:
      1. Entities that appear verbatim (or as base form) in the RQ, longest first.
      2. Prefer multi-word (contains space) or longer (≥8 chars) terms.
      3. Skip very short abbreviations if longer alternatives exist.
      4. Fallback: first entity present in the list (len >= 3).
    """
    rq       = trajectory.get("research_question", "")
    entities = trajectory.get("key_entities", [])

    if not entities:
        return ""

    # Filter to entities that appear in RQ (with morphological flexibility)
    in_rq = [
        e for e in entities
        if e and len(e) >= 3 and _entity_appears_in(e, rq)
    ]

    if not in_rq:
        in_rq = [e for e in entities if len(e) >= 3]

    if not in_rq:
        return entities[0] if entities else ""

    # Prefer longer entities and multi-word terms
    in_rq.sort(key=lambda e: (0 if " " in e or len(e) >= 8 else 1, -len(e)))

    return in_rq[0]


# ─────────────────────────────────────────
# Type 1: Full Coverage (Ideal Path)
# ─────────────────────────────────────────

def build_full_coverage_samples(trajectory: dict) -> List[dict]:
    """
    Standard generation: intact research question, full trajectory,
    balanced loss weights across all turns.
    """
    sample = _build_base_sample(trajectory, "full_coverage")

    for rdata in trajectory["search_rounds"]:
        sample["rounds"].append({
            "round_id":                rdata["round_id"],
            "input_turn0":             rdata["turn0_queries"],
            "output_turn0":            rdata["turn0_nl"],
            "search_results":          rdata["search_results"],
            "output_turn2":            rdata["turn2_nl"],
            "output_turn3":            rdata["turn3_nl"],
            "turn3_stopping_decision": rdata.get("turn3_stopping_decision", {}),
            "turn2_classifications":   rdata.get("turn2_classifications", []),
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"],
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            },
        })

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"],
        "turn4": LOSS_WEIGHTS["turn4"],
    }
    return [sample]


# ─────────────────────────────────────────
# Type 2: Focal Dimension
# ─────────────────────────────────────────

def build_focal_dim_samples(trajectory: dict) -> List[dict]:
    """
    Search isolated to ONE specific dimension (ignoring others).
    """
    turn1 = trajectory["turn1_raw"]
    if not turn1["dimensions"]:
        return []

    # Pick a random dimension with some expected refs
    valid_dims = [d for d in turn1["dimensions"] if d["expected_ref_count"] > 0]
    if not valid_dims:
        valid_dims = turn1["dimensions"]
    target_dim = random.choice(valid_dims)["name"]

    # Collect refs classified under this dimension
    allowed_refs = set()
    for r in trajectory["search_rounds"]:
        for cls in r.get("turn2_classifications", []):
            if cls.get("assigned_dimension") == target_dim and cls.get("is_relevant"):
                allowed_refs.add(cls["ref_id"])

    # Fallback to all refs if none specifically matched
    if not allowed_refs:
        for r in trajectory["search_rounds"]:
            for sres in r["search_results"]:
                allowed_refs.add(sres["ref_id"])

    focal_rq = (
        f"Focus strictly on the '{target_dim}' aspect of: "
        f"{trajectory['research_question']}"
    )

    sample = _build_base_sample(trajectory, "focal_dim", override_rq=focal_rq)
    sample["focus_dimension"] = target_dim

    for rdata in trajectory["search_rounds"]:
        filtered_round = _filter_round_results(rdata, allowed_refs)
        sample["rounds"].append({
            "round_id":                rdata["round_id"],
            "input_turn0":             rdata["turn0_queries"],
            "output_turn0":            rdata["turn0_nl"],
            "search_results":          filtered_round["search_results"],
            "output_turn2":            rdata["turn2_nl"],
            "output_turn3":            rdata["turn3_nl"],
            "turn3_stopping_decision": rdata.get("turn3_stopping_decision", {}),
            "turn2_classifications":   filtered_round.get("turn2_classifications", []),
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"] * 1.2,
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            },
        })

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"] * 1.2,
        "turn4": LOSS_WEIGHTS["turn4"],
    }
    return [sample]


# ─────────────────────────────────────────
# Type 3: Knowledge Gap (Early Stop)
# ─────────────────────────────────────────

def build_knowledge_gap_samples(trajectory: dict) -> List[dict]:
    """
    Forces the model to recognize missing information and make a correct
    stopping/continuation decision (usually ending in a 'gap' assessment).
    """
    gap_dimensions = [
        dim for dim, cov in trajectory.get("final_coverage", {}).items()
        if cov.get("status") in ("partial", "uncovered")
    ]

    sample = _build_base_sample(trajectory, "knowledge_gap")
    sample["gap_dimensions"] = gap_dimensions

    for rdata in trajectory["search_rounds"]:
        sample["rounds"].append({
            "round_id":                rdata["round_id"],
            "input_turn0":             rdata["turn0_queries"],
            "output_turn0":            rdata["turn0_nl"],
            "search_results":          rdata["search_results"],
            "output_turn2":            rdata["turn2_nl"],
            "output_turn3":            rdata["turn3_nl"],
            "turn3_stopping_decision": rdata.get("turn3_stopping_decision", {}),
            "turn2_classifications":   rdata.get("turn2_classifications", []),
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"],
                "turn2": LOSS_WEIGHTS["turn2"],
                # Triple the weight on the stopping decision
                "turn3": LOSS_WEIGHTS["turn3"] * 3.0,
            },
        })

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"],
        "turn4": LOSS_WEIGHTS["turn4"] * 1.5,
    }
    return [sample]


# ─────────────────────────────────────────
# Type 4: Entity Blur
# ─────────────────────────────────────────

def build_entity_blur_samples(trajectory: dict) -> List[dict]:
    """
    Same structural trajectory as full_coverage, but the main entity in the
    research question is replaced with [CONCEPT/SYSTEM] to force conceptual search.

    Uses _pick_blur_entity() to intelligently select the most meaningful entity
    from the current anchor's key_entities that actually appears in the RQ.
    """
    target_entity = _pick_blur_entity(trajectory)
    if not target_entity:
        logger.debug("entity_blur: no entity to blur, skipping")
        return []

    rq = trajectory["research_question"]
    if target_entity.lower() not in rq.lower():
        logger.debug(
            f"entity_blur: entity '{target_entity}' not found in RQ, skipping"
        )
        return []

    # Build pattern that handles morphological variants
    blur_pattern = _build_blur_pattern(target_entity)

    def blur_text(text: str) -> str:
        """Case-insensitive replacement of entity and its morphological variants."""
        return blur_pattern.sub("[CONCEPT/SYSTEM]", text)

    blurred_rq = blur_text(rq)
    sample = _build_base_sample(trajectory, "entity_blur", override_rq=blurred_rq)
    sample["blur_entities"] = [target_entity]

    for rdata in trajectory["search_rounds"]:
        # Blur the query texts
        blurred_queries = []
        for q in rdata["turn0_queries"]:
            bq = dict(q)
            bq["query_text"] = blur_text(bq["query_text"])
            blurred_queries.append(bq)

        sample["rounds"].append({
            "round_id":                rdata["round_id"],
            "input_turn0":             blurred_queries,
            "output_turn0":            blur_text(rdata["turn0_nl"]),
            "search_results":          rdata["search_results"],
            "output_turn2":            blur_text(rdata["turn2_nl"]),
            "output_turn3":            blur_text(rdata["turn3_nl"]),
            "turn3_stopping_decision": rdata.get("turn3_stopping_decision", {}),
            "turn2_classifications":   rdata.get("turn2_classifications", []),
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"] * 1.5,
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            },
        })

    sample["output_turn1"] = blur_text(sample["output_turn1"])
    sample["output_turn4"] = blur_text(sample["output_turn4"])
    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"],
        "turn4": LOSS_WEIGHTS["turn4"],
    }

    logger.debug(
        f"entity_blur: blurred '{target_entity}' → [CONCEPT/SYSTEM]"
    )
    return [sample]


# ─────────────────────────────────────────
# Main Assembly Entry
# ─────────────────────────────────────────

def assemble_samples_for_anchor(
    multi_round_trajectory: dict,
    noise_pool: dict = None,  # passed for compatibility if needed
) -> List[dict]:
    """
    Entry point. Takes a multi-round trajectory and outputs N sample dicts.
    """
    all_samples = []

    for _ in range(SAMPLES_PER_ANCHOR["full_coverage"]):
        all_samples.extend(build_full_coverage_samples(multi_round_trajectory))

    for _ in range(SAMPLES_PER_ANCHOR["focal_dim"]):
        all_samples.extend(build_focal_dim_samples(multi_round_trajectory))

    for _ in range(SAMPLES_PER_ANCHOR["knowledge_gap"]):
        all_samples.extend(build_knowledge_gap_samples(multi_round_trajectory))

    for _ in range(SAMPLES_PER_ANCHOR["entity_blur"]):
        all_samples.extend(build_entity_blur_samples(multi_round_trajectory))

    return all_samples