# step04_quality_validator.py
"""
Validate SFT samples for quality.

Checks:
  1. Pool integrity   — GT refs actually in candidate pool
  2. Turn consistency — Turn2 refs subset of pool, Turn3 consistent with EU status
  3. Output length    — no empty turns
  4. LLM spot-check   — 10% sample quality scoring (optional)
"""

import json
import random
import logging
from pathlib import Path
from typing import List, Tuple
from collections import Counter

from llm_client import call_llm_json
from prompts import QUALITY_CHECK_SYSTEM, QUALITY_CHECK_USER

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────
# Rule-based Checks
# ─────────────────────────────────────────

def check_pool_integrity(sample: dict) -> List[str]:
    """
    Verify that pool is non-empty and has reasonable GT ratio.
    """
    issues = []
    pool      = sample.get("input_candidate_pool", [])
    stats     = sample.get("pool_stats", {})
    gt_count  = stats.get("gt_count", 0)
    total     = stats.get("total", 0)

    if total == 0:
        issues.append("CRITICAL: candidate pool is empty")
        return issues

    if gt_count == 0:
        issues.append("CRITICAL: no GT refs in candidate pool")

    if total > 0 and gt_count / total < 0.10:
        issues.append(
            f"WARNING: GT ratio too low ({gt_count}/{total}={gt_count/total:.2f} < 0.10)"
        )

    if total > 300:
        issues.append(f"WARNING: pool very large ({total} items), may cause context overflow")

    return issues


def check_output_completeness(sample: dict) -> List[str]:
    """
    Verify all four turns are non-empty.
    """
    issues = []
    min_lengths = {
        "output_turn1": 50,
        "output_turn2": 100,
        "output_turn3": 50,
        "output_turn4": 100,
    }
    for field, min_len in min_lengths.items():
        val = sample.get(field, "")
        if not val or len(val.strip()) < min_len:
            issues.append(
                f"WARNING: {field} too short "
                f"(len={len(val.strip() if val else '')}, min={min_len})"
            )
    return issues


def check_turn2_ref_coverage(sample: dict) -> List[str]:
    """
    Verify Turn2 text references at least some pool_ids or ref_ids
    that actually exist in the candidate pool.
    This is a soft check — looks for ref_id substrings in Turn2 text.
    """
    issues = []
    turn2_text = sample.get("output_turn2", "")
    pool       = sample.get("input_candidate_pool", [])

    if not turn2_text or not pool:
        return issues

    gt_items = [item for item in pool if item.get("_is_gt")]
    if not gt_items:
        return issues

    # Check that at least 30% of GT refs are mentioned in Turn2
    mentioned = sum(
        1 for item in gt_items
        if item["ref_id"] in turn2_text or item.get("title", "")[:20] in turn2_text
    )
    ratio = mentioned / len(gt_items)

    if ratio < 0.30:
        issues.append(
            f"WARNING: Turn2 mentions only {mentioned}/{len(gt_items)} "
            f"GT refs ({ratio:.0%} < 30%)"
        )
    return issues


def check_turn3_entropy_consistency(sample: dict) -> List[str]:
    """
    Verify Turn3 text is consistent with the sample type.
    knowledge_gap samples should have gap markers in Turn3.
    """
    issues = []
    if sample.get("sample_type") != "knowledge_gap":
        return issues

    turn3_text = sample.get("output_turn3", "")
    gap_markers = ["⚠", "gap", "partial", "unresolved", "incomplete", "missing"]

    if not any(marker.lower() in turn3_text.lower() for marker in gap_markers):
        issues.append(
            "WARNING: knowledge_gap sample has no gap markers in Turn3"
        )
    return issues


def check_entity_blur_applied(sample: dict) -> List[str]:
    """
    For entity_blur samples, verify the question was actually modified.
    """
    issues = []
    if sample.get("sample_type") != "entity_blur":
        return issues

    blur_entities = sample.get("blur_entities", [])
    rq            = sample.get("input_research_question", "")

    if blur_entities:
        # Check that original entity names don't appear verbatim in the question
        for entity in blur_entities:
            if entity.lower() in rq.lower():
                issues.append(
                    f"WARNING: entity_blur sample still contains '{entity}' in question"
                )
    return issues


def run_rule_checks(sample: dict) -> List[str]:
    """Run all rule-based checks and return combined issues list."""
    all_issues = []
    all_issues.extend(check_pool_integrity(sample))
    all_issues.extend(check_output_completeness(sample))
    all_issues.extend(check_turn2_ref_coverage(sample))
    all_issues.extend(check_turn3_entropy_consistency(sample))
    all_issues.extend(check_entity_blur_applied(sample))
    return all_issues


# ─────────────────────────────────────────
# LLM Spot-check
# ─────────────────────────────────────────

def llm_quality_check(sample: dict) -> dict:
    """
    LLM-based quality check for one sample.
    Returns quality dict with score and issues.
    """
    turn1    = sample.get("output_turn1", "")[:800]
    turn3    = sample.get("output_turn3", "")[:600]
    rq       = sample.get("input_research_question", "")[:300]
    stats    = sample.get("pool_stats", {})

    result = call_llm_json(
        system_prompt=QUALITY_CHECK_SYSTEM,
        user_prompt=QUALITY_CHECK_USER.format(
            sample_type=sample.get("sample_type", "unknown"),
            research_question=rq,
            turn1=turn1,
            turn3_excerpt=turn3,
            gt_count=stats.get("gt_count", 0),
            noise_count=stats.get("noise_count", 0),
        ),
        default={
            "quality_score":    0.5,
            "turn1_coherence":  0.5,
            "turn3_accuracy":   0.5,
            "issues":           ["LLM check failed, using default score"],
            "passed":           True,
            "brief_reason":     "Default score applied",
        },
    )
    return result


# ─────────────────────────────────────────
# Main Validator
# ─────────────────────────────────────────

def validate_samples(
    samples: List[dict],
    llm_check_ratio: float = 0.10,
    quality_threshold: float = 0.55,
    seed: int = 42,
) -> Tuple[List[dict], List[dict]]:
    """
    Validate all samples.
    Returns (passed_samples, rejected_samples).

    llm_check_ratio: fraction of samples to run LLM quality check on
    quality_threshold: minimum quality_score to pass
    """
    rng = random.Random(seed)

    # Select samples for LLM spot-check
    n_llm = max(1, int(len(samples) * llm_check_ratio))
    llm_check_ids = set(
        s["sample_id"]
        for s in rng.sample(samples, min(n_llm, len(samples)))
    )

    passed   = []
    rejected = []

    for sample in samples:
        sid = sample["sample_id"]

        # Rule checks
        rule_issues = run_rule_checks(sample)
        critical_issues = [i for i in rule_issues if i.startswith("CRITICAL")]

        # LLM check (for selected samples)
        llm_result = None
        if sid in llm_check_ids:
            logger.debug(f"  Running LLM quality check for {sid[:60]}...")
            llm_result = llm_quality_check(sample)

        # Determine pass/fail
        quality_score = 1.0  # default if no LLM check
        llm_issues    = []

        if llm_result:
            quality_score = float(llm_result.get("quality_score", 0.5))
            llm_issues    = llm_result.get("issues", [])

        all_issues = rule_issues + llm_issues

        # Fail conditions
        failed = False
        if critical_issues:
            failed = True
        if llm_result and quality_score < quality_threshold:
            failed = True

        # Update sample in-place
        sample["quality_score"]     = quality_score
        sample["validation_passed"] = not failed
        sample["validation_issues"] = all_issues

        if failed:
            rejected.append(sample)
        else:
            passed.append(sample)

    logger.info(
        f"Validation complete: {len(passed)} passed, {len(rejected)} rejected "
        f"(LLM-checked: {len(llm_check_ids)})"
    )
    return passed, rejected


def save_validation_results(
    passed: List[dict],
    rejected: List[dict],
    output_dir: Path,
) -> None:
    """Save validated and rejected samples plus a quality report."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Validated samples
    validated_path = output_dir / "validated_samples.jsonl"
    with validated_path.open("w", encoding="utf-8") as f:
        for s in passed:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    # Rejected samples
    rejected_path = output_dir / "rejected_samples.jsonl"
    with rejected_path.open("w", encoding="utf-8") as f:
        for s in rejected:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    # Quality report
    type_counts   = Counter(s["sample_type"] for s in passed)
    reject_counts = Counter(s["sample_type"] for s in rejected)

    scores = [s["quality_score"] for s in passed if s["quality_score"] > 0]
    avg_score = sum(scores) / len(scores) if scores else 0.0

    all_issues = []
    for s in rejected:
        all_issues.extend(s.get("validation_issues", []))
    issue_counts = Counter(all_issues)

    report = {
        "total_passed":         len(passed),
        "total_rejected":       len(rejected),
        "pass_rate":            len(passed) / max(1, len(passed) + len(rejected)),
        "avg_quality_score":    round(avg_score, 3),
        "passed_by_type":       dict(type_counts),
        "rejected_by_type":     dict(reject_counts),
        "top_rejection_reasons": dict(issue_counts.most_common(10)),
    }

    report_path = output_dir / "quality_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    logger.info(f"Quality report saved to {report_path}")
    logger.info(f"  Pass rate: {report['pass_rate']:.1%}, Avg score: {avg_score:.3f}")