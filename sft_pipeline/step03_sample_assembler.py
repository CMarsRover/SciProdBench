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
    meta = trajectory["generation_meta"]
    sample_id = f"{sample_type}_{trajectory['anchor_id'].replace('/', '_')}"

    # Extract all unique references across all rounds
    all_refs = {}
    for r in trajectory["search_rounds"]:
        # Simulator returned dicts with title/abstract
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
        "rounds":                  [], # to be populated per type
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
        c for c in new_round["turn2_classifications"] if c["ref_id"] in allowed_ref_ids
    ]
    new_round["results_count"] = len(new_round["search_results"])

    # We do NOT regenerate Turn2_NL here for simplicity,
    # it might contain mentions of removed noise, which is generally fine
    # (LLM learned to ignore them). But for strict clean data,
    # one could re-run call_llm here. We leave it as is.
    return new_round


# ─────────────────────────────────────────
# Type 1: Full Coverage (Ideal Path)
# ─────────────────────────────────────────

def build_full_coverage_samples(trajectory: dict) -> List[dict]:
    """
    Standard generation: intact research question, full trajectory,
    balanced loss weights across all turns.
    """
    sample = _build_base_sample(trajectory, "full_coverage")

    # Add all rounds directly
    for rdata in trajectory["search_rounds"]:
        sample["rounds"].append({
            "round_id":        rdata["round_id"],
            "input_turn0":     rdata["turn0_queries"], # Used to format the intermediate user prompt
            "output_turn0":    rdata["turn0_nl"],
            "search_results":  rdata["search_results"],
            "output_turn2":    rdata["turn2_nl"],
            "output_turn3":    rdata["turn3_nl"],
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"],
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            }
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

    # ✅ Correct way: collect from search_rounds classifications
    allowed_refs = set()
    for r in trajectory["search_rounds"]:
        for cls in r["turn2_classifications"]:
            if cls.get("assigned_dimension") == target_dim and cls.get("is_relevant"):
                allowed_refs.add(cls["ref_id"])

    # Fallback to all refs if none specifically collected via classification
    if not allowed_refs:
        for r in trajectory["search_rounds"]:
            for sres in r["search_results"]:
                allowed_refs.add(sres["ref_id"])

    # Overwrite RQ to focus on this dimension
    focal_rq = (
        f"Focus strictly on the '{target_dim}' aspect of: "
        f"{trajectory['research_question']}"
    )

    sample = _build_base_sample(trajectory, "focal_dim", override_rq=focal_rq)
    
    # Add all rounds directly but with higher loss weight on the first and last turn
    for rdata in trajectory["search_rounds"]:
        filtered_round = _filter_round_results(rdata, allowed_refs)
        sample["rounds"].append({
            "round_id":        rdata["round_id"],
            "input_turn0":     rdata["turn0_queries"],
            "output_turn0":    rdata["turn0_nl"],
            "search_results":  filtered_round["search_results"],
            "output_turn2":    rdata["turn2_nl"],
            "output_turn3":    rdata["turn3_nl"],
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"] * 1.2,
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            }
        })

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"] * 1.2,  # important to learn the dimension reduction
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
    # Simply use the standard trajectory but heavily weight Turn 3 (stopping decision)
    sample = _build_base_sample(trajectory, "knowledge_gap")

    for rdata in trajectory["search_rounds"]:
        sample["rounds"].append({
            "round_id":        rdata["round_id"],
            "input_turn0":     rdata["turn0_queries"],
            "output_turn0":    rdata["turn0_nl"],
            "search_results":  rdata["search_results"],
            "output_turn2":    rdata["turn2_nl"],
            "output_turn3":    rdata["turn3_nl"],
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"],
                "turn2": LOSS_WEIGHTS["turn2"],
                # Triple the weight on the stopping decision for this sample type
                "turn3": LOSS_WEIGHTS["turn3"] * 3.0, 
            }
        })

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"],
        "turn4": LOSS_WEIGHTS["turn4"] * 1.5, # the final report of gaps is important
    }
    return [sample]


# ─────────────────────────────────────────
# Type 4: Entity Blur
# ─────────────────────────────────────────

def build_entity_blur_samples(trajectory: dict) -> List[dict]:
    """
    Same structural trajectory as full_coverage, but we blur the main entities
    in the research question and all inputs to force conceptual capability.
    """
    # E.g. replace main entity with [Target Entity]
    entities = trajectory.get("key_entities", [])
    if not entities:
        return []

    target_entity = entities[0]
    blurred_rq = trajectory["research_question"].replace(target_entity, "[CONCEPT/SYSTEM]")

    sample = _build_base_sample(trajectory, "entity_blur", override_rq=blurred_rq)
    sample["blur_entities"] = [target_entity]

    for rdata in trajectory["search_rounds"]:
        # Blur the queries too!
        blurred_input_turn0 = []
        for q in rdata["turn0_queries"]:
            bq = dict(q)
            bq["query_text"] = bq["query_text"].replace(target_entity, "[CONCEPT]")
            blurred_input_turn0.append(bq)

        sample["rounds"].append({
            "round_id":        rdata["round_id"],
            "input_turn0":     blurred_input_turn0,
            "output_turn0":    rdata["turn0_nl"].replace(target_entity, "[CONCEPT]"),
            "search_results":  rdata["search_results"],
            "output_turn2":    rdata["turn2_nl"].replace(target_entity, "[CONCEPT]"),
            "output_turn3":    rdata["turn3_nl"].replace(target_entity, "[CONCEPT]"),
            "loss_weights": {
                "turn0": LOSS_WEIGHTS["turn0"] * 1.5,
                "turn2": LOSS_WEIGHTS["turn2"],
                "turn3": LOSS_WEIGHTS["turn3"],
            }
        })

    sample["output_turn1"] = sample["output_turn1"].replace(target_entity, "[CONCEPT]")
    sample["output_turn4"] = sample["output_turn4"].replace(target_entity, "[CONCEPT]")

    sample["loss_weights"] = {
        "turn1": LOSS_WEIGHTS["turn1"],
        "turn4": LOSS_WEIGHTS["turn4"],
    }
    return [sample]


# ─────────────────────────────────────────
# Main Assembly Entry
# ─────────────────────────────────────────

def assemble_samples_for_anchor(
    multi_round_trajectory: dict,
    noise_pool: dict = None, # passed for compatibility if needed
) -> List[dict]:
    """
    Entry point. Takes a multi-round trajectory and outputs N sample dicts.
    """
    all_samples = []

    # 1. Full Coverage
    for _ in range(SAMPLES_PER_ANCHOR["full_coverage"]):
        all_samples.extend(build_full_coverage_samples(multi_round_trajectory))

    # 2. Focal Dimension
    for _ in range(SAMPLES_PER_ANCHOR["focal_dim"]):
        all_samples.extend(build_focal_dim_samples(multi_round_trajectory))

    # 3. Knowledge Gap
    for _ in range(SAMPLES_PER_ANCHOR["knowledge_gap"]):
        all_samples.extend(build_knowledge_gap_samples(multi_round_trajectory))

    # 4. Entity Blur
    for _ in range(SAMPLES_PER_ANCHOR["entity_blur"]):
        all_samples.extend(build_entity_blur_samples(multi_round_trajectory))

    return all_samples