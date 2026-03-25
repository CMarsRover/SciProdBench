import json
import logging
from pathlib import Path
from typing import List, Dict, Any

from prompts import (
    SFT_SYSTEM_PROMPT,
    TURN0_INITIAL_SYSTEM,
    TURN0_REFINEMENT_SYSTEM,
    TURN2_ROUND_SYSTEM,
    TURN3_ROUND_SYSTEM,
    TURN1_NL_SYSTEM,
    TURN4_NL_SYSTEM,
)
from step06_search_simulator import format_results_for_prompt

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# Multi-Round Formatter Helper
# ─────────────────────────────────────────

def format_multi_round_sample(sample: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format a multi-round SFT sample (Turn 0-4) into the conversational
    messages array. Also applies masking based on custom loss weights.
    """
    messages = []
    
    # 1. System Prompt (Global)
    messages.append({
        "role":    "system",
        "content": SFT_SYSTEM_PROMPT,
        "weight":  0.0
    })

    rq = sample["input_research_question"]
    
    # Extract meta/weights
    weights = sample.get("loss_weights", {})
    t1_weight = weights.get("turn1", 1.0)
    t4_weight = weights.get("turn4", 1.0)
    
    # 2. Turn 1 (Dimension Planning)
    # User prompts require formatting. We use the updated format templates.
    # Note: We don't have the exact Turn 1 USER prompt structure readily available 
    # here without repeating it from prompts.py, so we reconstruct a simplified 
    # version that matches the expected SFT behavior: User gives the RQ.
    t1_user = f"Research Question: {rq}\n\nPlease analyze this research question and propose a structured dimension plan for your literature search."
    
    messages.append({
        "role":    "user",
        "content": t1_user,
        "weight":  0.0
    })
    messages.append({
        "role":    "assistant",
        "content": f"[TURN 1: DIMENSION PLANNING]\n{sample['output_turn1']}",
        "weight":  t1_weight
    })

    # 3. Intermediate Rounds (Turn0, Search Result, Turn2, Turn3)
    for rdata in sample["rounds"]:
        round_id = rdata["round_id"]
        r_weights = rdata.get("loss_weights", {})
        
        # Turn0 (Query Generation) User context
        sys_turn0 = TURN0_INITIAL_SYSTEM if round_id == 1 else TURN0_REFINEMENT_SYSTEM
        t0_user = f"[SYSTEM MSG: Proceeding to Turn 0 for Round {round_id}]\nGenerate your search queries based on the current plan and gaps."
        messages.append({
            "role":    "user",
            "content": t0_user,
            "weight":  0.0
        })
        messages.append({
            "role":    "assistant",
            "content": f"[TURN 0: QUERY GENERATION]\n{rdata['output_turn0']}",
            "weight":  r_weights.get("turn0", 1.0)
        })

        # Turn2 (Result Classification)
        t2_user = f"[SYSTEM MSG: Executed queries. {len(rdata['search_results'])} results returned.]\nReview results and extract relevant evidence."
        messages.append({
            "role":    "user",
            "content": t2_user,
            "weight":  0.0
        })
        messages.append({
            "role":    "assistant",
            "content": f"[TURN 2: RESULT CLASSIFICATION]\n{rdata['output_turn2']}",
            "weight":  r_weights.get("turn2", 1.0)
        })

        # Turn3 (Stopping Decision)
        t3_user = f"[SYSTEM MSG: Classification complete. Evaluate coverage and decide whether to stop or continue.]\n"
        messages.append({
            "role":    "user",
            "content": t3_user,
            "weight":  0.0
        })
        messages.append({
            "role":    "assistant",
            "content": f"[TURN 3: STOPPING DECISION]\n{rdata['output_turn3']}",
            "weight":  r_weights.get("turn3", 1.5)
        })

    # 4. Turn 4 (Final Report)
    t4_user = f"[SYSTEM MSG: Search phase complete. Generate your final comprehensive report based on all gathered evidence across all rounds.]"
    messages.append({
        "role":    "user",
        "content": t4_user,
        "weight":  0.0
    })
    messages.append({
        "role":    "assistant",
        "content": f"[TURN 4: FINAL REPORT]\n{sample['output_turn4']}",
        "weight":  t4_weight
    })

    return {
        "messages": messages
    }


# ─────────────────────────────────────────
# Main File Formatter
# ─────────────────────────────────────────

def format_and_save(
    validated_path: Path,
    output_dir: Path,
    eval_ratio: float = 0.10,
    max_pool_size: int = 150,
    seed: int = 42,
):
    """
    Given a path to validated_samples.jsonl, format them for SFT
    and split into train/eval sets.
    """
    import random
    logger.info(f"Formatting records from {validated_path} to SFT format.")
    
    if not validated_path.exists():
        logger.warning(f"File {validated_path} not found.")
        return

    with validated_path.open("r", encoding="utf-8") as f:
        input_records = [json.loads(line) for line in f if line.strip()]

    formatted_data = []
    for idx, sample in enumerate(input_records):
        try:
            formatted = format_multi_round_sample(sample)
            formatted["_meta"] = {
                "sample_id":   sample["sample_id"],
                "sample_type": sample["sample_type"],
                "anchor_id":   sample["anchor_id"]
            }
            formatted_data.append(formatted)
        except Exception as e:
            logger.error(f"Failed formatting sample {sample.get('sample_id')}: {e}")

    # Split into train / eval
    random.seed(seed)
    random.shuffle(formatted_data)

    n_eval = int(len(formatted_data) * eval_ratio)
    eval_data  = formatted_data[:n_eval]
    train_data = formatted_data[n_eval:]

    train_out = output_dir / "sft_train.jsonl"
    eval_out  = output_dir / "sft_eval.jsonl"

    with train_out.open("w", encoding="utf-8") as f:
        for item in train_data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    with eval_out.open("w", encoding="utf-8") as f:
        for item in eval_data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    logger.info(
        f"Saved SFT dataset to {output_dir}:\n"
        f"  Train: {len(train_data)} samples\n"
        f"  Eval:  {len(eval_data)} samples"
    )

# END_OF_PART_2