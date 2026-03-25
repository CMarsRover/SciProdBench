# step04_quality_validator.py  (v2 — Multi-Round SFT Samples)
"""
Validate SFT samples for quality.

v2 Checks (multi-round structure):
  1. Multi-round structure integrity   — rounds present, required fields exist
  2. Turn0 query narration             — each round contains query generation
  3. Turn3 stopping logic consistency  — intermediate=continue, final=stop
  4. Output completeness               — Turn1 / Turn4 / per-round output length
  5. Entity blur resolution            — resolution mention + verbatim check

v1 Legacy checks are delegated to step04_quality_validator_legacy.run_rule_checks().
"""

import json
import random
import logging
from pathlib import Path
from typing import List, Tuple, Dict, Any
from collections import Counter

from llm_client import call_llm_json
from prompts import QUALITY_CHECK_SYSTEM, QUALITY_CHECK_USER

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# v2 Rule-based Checks
# ─────────────────────────────────────────────────────────────

def check_multi_round_structure(sample: dict) -> List[str]:
    """
    v2: Verify multi-round structure integrity.
    """
    issues = []
    rounds = sample.get("rounds", [])
    if not rounds:
        issues.append("CRITICAL: no search rounds found in v2 sample")
        return issues
    # Check each round has required fields
    for rd in rounds:
        rid = rd.get("round_id", "?")
        # ✅ Using step03 actual field names
        if not rd.get("search_results"):
            issues.append(f"WARNING: Round {rid} has empty search results")
        if not rd.get("output_turn0") and not rd.get("output_turn2"):
            issues.append(f"WARNING: Round {rid} has empty Turn0/Turn2 output")
        # decision is in a nested field
        stopping = rd.get("turn3_stopping_decision", {})
        if "decision" not in stopping:
            issues.append(f"WARNING: Round {rid} missing stopping decision")

    last_round    = rounds[-1]
    last_decision = last_round.get("turn3_stopping_decision", {}).get("decision")
    if last_decision != "stop":
        issues.append(
            f"WARNING: last round does not have decision=stop (got: {last_decision})"
        )
    return issues


def check_turn0_query_present(sample: dict) -> List[str]:
    """
    v2: Verify Turn0 query generation is present in each round.
    """
    issues = []
    rounds = sample.get("rounds", [])
    for rd in rounds:
        rid    = rd.get("round_id", "?")
        output = rd.get("output_turn0", "")  # ✅ Correct field
        if "Query Generation" not in output and "queries submitted" not in output.lower():
            issues.append(
                f"WARNING: Round {rid} Turn0 output missing query generation narration"
            )
    return issues


def check_turn3_stopping_logic(sample: dict) -> List[str]:
    """
    v2: Verify Turn3 stopping decisions are logically consistent.
    - For knowledge_gap samples: at least one round must discuss knowledge boundary
    - For multi-round samples: intermediate rounds must have decision=continue
    """
    issues  = []
    rounds  = sample.get("rounds", [])
    stype   = sample.get("sample_type", "")
    if len(rounds) > 1:
        # Intermediate rounds should have decision=continue
        for rd in rounds[:-1]:
            rid = rd.get("round_id", "?")
            # ✅ Read decision from nested structure
            dec = rd.get("turn3_stopping_decision", {}).get("decision", "")
            if dec == "stop":
                issues.append(
                    f"WARNING: Round {rid} (non-final) has decision=stop "
                    "but more rounds follow — inconsistent"
                )
    if stype == "knowledge_gap":
        # At least one round should mention boundary/gap in Turn3
        all_output = " ".join(
            rd.get("output_turn3", "") for rd in rounds
        ).lower()
        boundary_markers = [
            "knowledge boundary", "knowledge_boundary",
            "retrieval gap", "retrieval_gap",
            "genuinely unknown", "open question",
        ]
        if not any(m in all_output for m in boundary_markers):
            issues.append(
                "WARNING: knowledge_gap sample has no boundary/gap "
                "classification in any round's Turn3"
            )
    return issues


def check_output_completeness_v2(sample: dict) -> List[str]:
    """
    v2: Verify Turn1 and Turn4 are non-empty, and all rounds have outputs.
    """
    issues = []
    # Turn1
    turn1 = sample.get("output_turn1", "")
    if not turn1 or len(turn1.strip()) < 50:
        issues.append(
            f"WARNING: output_turn1 too short (len={len(turn1.strip())})"
        )
    # Turn4
    turn4 = sample.get("output_turn4", "")
    if not turn4 or len(turn4.strip()) < 100:
        issues.append(
            f"WARNING: output_turn4 too short (len={len(turn4.strip())})"
        )
    # Each round
    for rd in sample.get("rounds", []):
        rid = rd.get("round_id", "?")
        # ✅ Check each field separately
        for field in ("output_turn0", "output_turn2", "output_turn3"):
            val = rd.get(field, "")
            if len(val.strip()) < 30:
                issues.append(
                    f"WARNING: Round {rid} {field} too short "
                    f"(len={len(val.strip())})"
                )
    return issues


def check_entity_blur_v2(sample: dict) -> List[str]:
    """
    v2: For entity_blur samples, verify resolution appears in Turn1 or Round 1 output.
    """
    issues = []
    if sample.get("sample_type") != "entity_blur":
        return issues
    blur_entities = sample.get("blur_entities", [])
    turn1         = sample.get("output_turn1", "")
    round1_output = (
        " ".join([
            sample["rounds"][0].get("output_turn0", ""),
            sample["rounds"][0].get("output_turn2", ""),
            sample["rounds"][0].get("output_turn3", ""),
        ])
        if sample.get("rounds") else ""
    )
    combined = (turn1 + " " + round1_output).lower()
    # Check entity resolution mention
    if blur_entities and "resolv" not in combined and "entity" not in combined:
        issues.append(
            "WARNING: entity_blur sample has no entity resolution mention "
            "in Turn1 or Round 1 output"
        )
    # Check blurred entities don't appear verbatim in research question
    rq = sample.get("input_research_question", "")
    for entity in blur_entities:
        if entity.lower() in rq.lower():
            issues.append(
                f"WARNING: entity '{entity}' still appears verbatim in blurred question"
            )
    return issues


def run_rule_checks(sample: dict) -> List[str]:
    """
    v2: Run all rule-based checks.
    Detects v2 multi-round structure automatically; delegates to legacy checks
    for v1 samples (no 'rounds' key).
    """
    all_issues = []
    # Detect v2 vs v1 structure
    is_v2 = "rounds" in sample
    if is_v2:
        all_issues.extend(check_multi_round_structure(sample))
        all_issues.extend(check_turn0_query_present(sample))
        all_issues.extend(check_turn3_stopping_logic(sample))
        all_issues.extend(check_output_completeness_v2(sample))
        all_issues.extend(check_entity_blur_v2(sample))
    else:
        # Legacy v1 checks
        from step04_quality_validator_legacy import run_rule_checks as _legacy_checks
        all_issues.extend(_legacy_checks(sample))
    return all_issues


# ─────────────────────────────────────────────────────────────
# LLM Spot-check
# ─────────────────────────────────────────────────────────────

def _build_llm_user_prompt(sample: dict) -> str:
    """
    Build the user prompt for LLM quality check (v2 aware).

    Supplies all placeholders required by the v2 QUALITY_CHECK_USER template:
      {sample_type}, {research_question}, {total_rounds},
      {turn1}, {turn0_excerpt}, {last_round}, {turn3_excerpt}, {turn4_excerpt}
    """
    rq     = sample.get("input_research_question", "")[:300]
    turn1  = sample.get("output_turn1", "")[:800]
    turn4  = sample.get("output_turn4", "")[:600]
    rounds = sample.get("rounds", [])

    # turn0_excerpt: first round's Turn0
    turn0_excerpt = rounds[0].get("output_turn0", "")[:400] if rounds else ""

    # turn3_excerpt: last round's Turn3
    turn3_excerpt = (
        rounds[-1].get("output_turn3", "")  # ✅ Use step03 field name
        if rounds
        else sample.get("output_turn3", "")  # v1 fallback
    )[:600]

    total_rounds = len(rounds) if rounds else 1
    last_round   = rounds[-1].get("round_id", total_rounds) if rounds else 1

    return QUALITY_CHECK_USER.format(
        sample_type=sample.get("sample_type", "unknown"),
        research_question=rq,
        total_rounds=total_rounds,
        turn1=turn1,
        turn0_excerpt=turn0_excerpt,
        last_round=last_round,
        turn3_excerpt=turn3_excerpt,
        turn4_excerpt=turn4,
    )


def llm_quality_check(sample: dict) -> dict:
    """
    LLM-based quality check for one sample.
    Returns quality dict with score and issues.
    """
    result = call_llm_json(
        system_prompt=QUALITY_CHECK_SYSTEM,
        user_prompt=_build_llm_user_prompt(sample),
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


# ─────────────────────────────────────────────────────────────
# Main Validator
# ─────────────────────────────────────────────────────────────

def validate_samples(
    samples: List[dict],
    llm_check_ratio: float = 0.10,
    quality_threshold: float = 0.55,
    seed: int = 42,
) -> Tuple[List[dict], List[dict]]:
    """
    Validate all samples (v1 and v2 structures both supported).
    Returns (passed_samples, rejected_samples).

    llm_check_ratio:  fraction of samples to run LLM quality check on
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

        # Rule checks (auto-detects v1 / v2)
        rule_issues     = run_rule_checks(sample)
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
        failed = bool(critical_issues)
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

    scores    = [s["quality_score"] for s in passed if s["quality_score"] > 0]
    avg_score = sum(scores) / len(scores) if scores else 0.0

    all_issues   = []
    for s in rejected:
        all_issues.extend(s.get("validation_issues", []))
    issue_counts = Counter(all_issues)

    report = {
        "total_passed":          len(passed),
        "total_rejected":        len(rejected),
        "pass_rate":             len(passed) / max(1, len(passed) + len(rejected)),
        "avg_quality_score":     round(avg_score, 3),
        "passed_by_type":        dict(type_counts),
        "rejected_by_type":      dict(reject_counts),
        "top_rejection_reasons": dict(issue_counts.most_common(10)),
    }

    report_path = output_dir / "quality_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info(f"Quality report saved to {report_path}")
    logger.info(f"  Pass rate: {report['pass_rate']:.1%}, Avg score: {avg_score:.3f}")
