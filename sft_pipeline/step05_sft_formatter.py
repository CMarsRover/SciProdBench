# step05_sft_formatter.py
"""
Convert validated SFTSamples into LoRA training format.

Output format per line:
  {
    "messages": [
      {"role": "system",    "content": SYSTEM_PROMPT},
      {"role": "user",      "content": "<question + pool>"},
      {"role": "assistant", "content": "<turn1>\n\n<turn2>\n\n<turn3>\n\n<turn4>"}
    ],
    "loss_config": { turn boundaries for selective loss masking },
    "metadata": { ... }
  }
"""

import json
import random
import logging
from pathlib import Path
from typing import List, Tuple, Dict

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# System Prompt
# ─────────────────────────────────────────

SYSTEM_PROMPT = """You are a scientific literature analysis assistant specializing in \
structured evidence synthesis. Given a research question and a pool of candidate papers, \
you will perform a four-step cognitive analysis:

Step 1 — Dimension Planning: Identify the key epistemic dimensions required to answer \
the research question (e.g., core claims, mechanisms, evidence, assumptions, boundaries, \
contrasts, open questions). For each dimension, describe what kind of evidence is needed.

Step 2 — Paper Classification: For each relevant paper in the candidate pool, assign it \
to the appropriate epistemic dimension(s), determine its citation type \
(supportive / contrastive / derivative), and extract the key anchor text.

Step 3 — Completeness Evaluation: Assess the overall evidence completeness across all \
dimensions. Identify knowledge gaps (partial or unresolved dimensions), knowledge tensions \
(competing findings), and make a stopping decision.

Step 4 — Structured Report: Synthesize all relevant evidence into a structured \
dimension-by-dimension report, with inline citations and explicit notation of gaps and tensions.

Be precise, cite evidence directly, and clearly distinguish between what is established, \
what is contested, and what remains unknown."""


# ─────────────────────────────────────────
# User Prompt Builder
# ─────────────────────────────────────────

def build_user_prompt(sample: dict, max_pool_size: int = 150) -> str:
    """
    Build the user-facing prompt from research question + candidate pool.
    Truncates pool to max_pool_size to avoid context overflow.
    """
    rq   = sample["input_research_question"]
    pool = sample["input_candidate_pool"]

    # Truncate pool if needed
    if len(pool) > max_pool_size:
        # Keep all GT items, then fill with noise
        gt_items    = [x for x in pool if x.get("_is_gt")]
        noise_items = [x for x in pool if not x.get("_is_gt")]
        noise_items = noise_items[:max(0, max_pool_size - len(gt_items))]
        pool = gt_items + noise_items
        # Re-shuffle with fixed seed for reproducibility
        rng = random.Random(hash(sample["sample_id"]) % (2**32))
        rng.shuffle(pool)
        for i, item in enumerate(pool):
            item["pool_id"] = f"pool_{i+1:03d}"

    # Build pool text
    pool_lines = []
    for item in pool:
        pid      = item.get("pool_id", "")
        title    = item.get("title", "").strip() or "[No title]"
        abstract = (item.get("abstract", "") or "").strip()

        # Truncate abstract to 200 chars for context efficiency
        if abstract:
            abstract_display = abstract[:200] + ("..." if len(abstract) > 200 else "")
        else:
            abstract_display = "[Abstract not available]"

        pool_lines.append(
            f"[{pid}] {title}\n"
            f"       Abstract: {abstract_display}"
        )

    pool_text = "\n\n".join(pool_lines)

    return (
        f"Research Question:\n{rq}\n\n"
        f"Candidate Literature Pool ({len(pool)} papers):\n"
        f"{'─' * 60}\n"
        f"{pool_text}\n"
        f"{'─' * 60}\n\n"
        f"Please perform the four-step analysis described in your system instructions."
    )


# ─────────────────────────────────────────
# Assistant Response Builder
# ─────────────────────────────────────────

def build_assistant_response(sample: dict) -> Tuple[str, Dict[str, Tuple[int, int]]]:
    """
    Build the full assistant response and compute turn boundaries
    for selective loss masking.

    Returns:
        (full_response_text, turn_boundaries)
        turn_boundaries: {"turn1": (start_char, end_char), ...}
    """
    sep = "\n\n"

    t1_header = "## Step 1: Epistemic Dimension Planning\n"
    t2_header = "## Step 2: Paper Classification\n"
    t3_header = "## Step 3: Evidence Completeness Evaluation\n"
    t4_header = "## Step 4: Structured Evidence Report\n"

    t1_text = sample.get("output_turn1", "").strip()
    t2_text = sample.get("output_turn2", "").strip()
    t3_text = sample.get("output_turn3", "").strip()
    t4_text = sample.get("output_turn4", "").strip()

    # Assemble sections with character offset tracking
    parts = []
    boundaries = {}

    cursor = 0

    for key, header, text in [
        ("turn1", t1_header, t1_text),
        ("turn2", t2_header, t2_text),
        ("turn3", t3_header, t3_text),
        ("turn4", t4_header, t4_text),
    ]:
        section = header + text
        if parts:
            full_section = sep + section
        else:
            full_section = section

        start = cursor + (len(sep) if parts else 0)
        end   = cursor + len(full_section)

        boundaries[key] = (start, end)
        parts.append(full_section)
        cursor = end

    full_response = "".join(parts)
    return full_response, boundaries


# ─────────────────────────────────────────
# Format One Sample
# ─────────────────────────────────────────

def format_sample(sample: dict, max_pool_size: int = 150) -> dict:
    """
    Convert one SFTSample into training-ready format.
    """
    user_prompt       = build_user_prompt(sample, max_pool_size)
    assistant_resp, boundaries = build_assistant_response(sample)

    loss_weights = sample.get("loss_weights", {
        "turn1": 1.0, "turn2": 1.0, "turn3": 1.0, "turn4": 1.0
    })

    return {
        "messages": [
            {"role": "system",    "content": SYSTEM_PROMPT},
            {"role": "user",      "content": user_prompt},
            {"role": "assistant", "content": assistant_resp},
        ],
        "loss_config": {
            "system_loss":  False,
            "user_loss":    False,
            "turn_weights": loss_weights,
            "turn_char_boundaries": boundaries,
        },
        "metadata": {
            "sample_id":       sample["sample_id"],
            "sample_type":     sample["sample_type"],
            "anchor_id":       sample["anchor_id"],
            "quality_score":   sample.get("quality_score", 0.0),
            "pool_gt_count":   sample.get("pool_stats", {}).get("gt_count", 0),
            "pool_total":      sample.get("pool_stats", {}).get("total", 0),
            "focus_dimension": sample.get("focus_dimension", ""),
            "blur_entities":   sample.get("blur_entities", []),
        },
    }


# ─────────────────────────────────────────
# Train / Eval Split
# ─────────────────────────────────────────

def split_train_eval(
    samples: List[dict],
    eval_ratio: float = 0.10,
    seed: int = 42,
) -> Tuple[List[dict], List[dict]]:
    """
    Split samples into train/eval by anchor_id (no leakage).

    Strategy:
      1. Group samples by anchor_id
      2. Select ~eval_ratio of anchors for eval
      3. Ensure all 4 sample types are represented in eval
    """
    # Group by anchor_id
    anchor_to_samples: Dict[str, List[dict]] = {}
    for s in samples:
        aid = s["metadata"]["anchor_id"]
        anchor_to_samples.setdefault(aid, []).append(s)

    anchor_ids = sorted(anchor_to_samples.keys())
    rng = random.Random(seed)
    rng.shuffle(anchor_ids)

    n_eval_anchors = max(1, int(len(anchor_ids) * eval_ratio))

    # Ensure eval set has all 4 sample types
    type_coverage = set()
    eval_anchor_ids = set()
    remaining = list(anchor_ids)

    # First pass: pick anchors that add type coverage
    for aid in list(remaining):
        types_in_anchor = {s["metadata"]["sample_type"] for s in anchor_to_samples[aid]}
        new_types = types_in_anchor - type_coverage
        if new_types and len(eval_anchor_ids) < n_eval_anchors:
            eval_anchor_ids.add(aid)
            type_coverage |= new_types
            remaining.remove(aid)
        if type_coverage >= {"full_coverage", "focal_dim", "knowledge_gap", "entity_blur"}:
            break

    # Second pass: fill remaining eval slots
    for aid in remaining:
        if len(eval_anchor_ids) >= n_eval_anchors:
            break
        eval_anchor_ids.add(aid)

    train_samples = []
    eval_samples  = []
    for aid, slist in anchor_to_samples.items():
        if aid in eval_anchor_ids:
            eval_samples.extend(slist)
        else:
            train_samples.extend(slist)

    logger.info(
        f"Train/eval split: {len(train_samples)} train, {len(eval_samples)} eval "
        f"({len(eval_anchor_ids)}/{len(anchor_ids)} anchors in eval)"
    )
    return train_samples, eval_samples


# ─────────────────────────────────────────
# Main Formatter
# ─────────────────────────────────────────

def format_and_save(
    validated_path: Path,
    output_dir: Path,
    eval_ratio: float = 0.10,
    max_pool_size: int = 150,
    seed: int = 42,
) -> None:
    """
    Load validated samples, format them, split, and save.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load validated samples
    raw_samples = []
    with validated_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                raw_samples.append(json.loads(line))

    logger.info(f"Loaded {len(raw_samples)} validated samples from {validated_path}")

    # Format all samples
    formatted = []
    for s in raw_samples:
        try:
            formatted.append(format_sample(s, max_pool_size))
        except Exception as e:
            logger.warning(f"Failed to format sample {s.get('sample_id','?')}: {e}")

    logger.info(f"Formatted {len(formatted)} samples successfully")

    # Split
    train_samples, eval_samples = split_train_eval(formatted, eval_ratio, seed)

    # Save
    train_path = output_dir / "sft_train.jsonl"
    eval_path  = output_dir / "sft_eval.jsonl"

    with train_path.open("w", encoding="utf-8") as f:
        for s in train_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    with eval_path.open("w", encoding="utf-8") as f:
        for s in eval_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    # Summary stats
    type_counter_train = {}
    type_counter_eval  = {}
    for s in train_samples:
        t = s["metadata"]["sample_type"]
        type_counter_train[t] = type_counter_train.get(t, 0) + 1
    for s in eval_samples:
        t = s["metadata"]["sample_type"]
        type_counter_eval[t] = type_counter_eval.get(t, 0) + 1

    logger.info(f"Saved {len(train_samples)} train samples → {train_path}")
    logger.info(f"Saved {len(eval_samples)} eval  samples → {eval_path}")
    logger.info(f"Train type distribution: {type_counter_train}")
    logger.info(f"Eval  type distribution: {type_counter_eval}")

    # Save split manifest
    manifest = {
        "total_formatted":    len(formatted),
        "total_train":        len(train_samples),
        "total_eval":         len(eval_samples),
        "train_type_counts":  type_counter_train,
        "eval_type_counts":   type_counter_eval,
        "eval_ratio":         eval_ratio,
        "max_pool_size":      max_pool_size,
    }
    manifest_path = output_dir / "format_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )