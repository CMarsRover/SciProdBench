# test_multi_round.py
"""
Test multi-round search trajectory generation and sample assembly.
Quick debug run on the Kent microbial keratitis anchor.
"""

import sys
import json
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

base_dir = Path(r"d:\science\github\Deep-Research-Analysis-Agent")
sys.path.append(str(base_dir))
sys.path.append(str(base_dir / "sft_pipeline"))

from sft_pipeline.step01_noise_pool_builder import (
    load_single_anchor,
    build_noise_registry,
    discover_anchor_files,
)
from sft_pipeline.step02_gt_trajectory_gen import generate_multi_round_trajectory
from sft_pipeline.step03_sample_assembler  import assemble_samples_for_anchor
from sft_pipeline.step05_sft_formatter     import format_multi_round_sample


def trunc(s: str, max_chars: int = 400) -> str:
    s = s.strip()
    return s[:max_chars] + "\n... [truncated]" if len(s) > max_chars else s


def print_separator(title: str = "") -> None:
    print("\n" + "=" * 70)
    if title:
        print(f"  {title}")
        print("=" * 70)


def main():
    base_name = (
        "10-year analysis of microbiological profiles and in vitro "
        "antimicrobial susceptibility_ the Kent microbial keratitis study"
    )

    align_file = (
        base_dir / "output_align" / base_name / "vlm"
        / f"{base_name}_cognitive_nodes_aligned_llm.json"
    )
    eu_file = (
        base_dir / "output_align" / base_name / "vlm"
        / f"{base_name}_epistemic_units_corrected.json"
    )
    graph_file = (
        base_dir / "output_graphs" / base_name
        / f"{base_name}_v2_graph_Final.json"
    )

    print(f"align  exists: {align_file.exists()}")
    print(f"eu     exists: {eu_file.exists()}")
    print(f"graph  exists: {graph_file.exists()}")

    # ── Load anchor ──────────────────────────────────────────────
    anchor = load_single_anchor(align_file, eu_file, graph_file)
    if not anchor:
        print("ERROR: Failed to load anchor")
        return
    print(f"\nAnchor: {anchor['anchor_title'][:80]}")
    print(f"GT refs: {len(anchor['gt_refs'])}")
    print(f"EU nodes: {len(anchor['eu_nodes'])}")
    print(f"Dimensions: {list(anchor.get('dimension_index', {}).keys())}")

    # ── Build minimal noise pool ──────────────────────────────────
    # For testing: use empty noise pool (no cross-anchor noise)
    noise_pool = {
        "tier1": {"high": [], "medium": [], "low": []},
        "tier2": [],
        "tier3": [],
    }

    # ── Generate Multi-Round Trajectory ─────────────────────────
    print_separator("GENERATING MULTI-ROUND TRAJECTORY")
    output_dir = base_dir / "sft_pipeline" / "outputs" / "gt_trajectories"
    output_dir.mkdir(parents=True, exist_ok=True)

    trajectory = generate_multi_round_trajectory(
        anchor     = anchor,
        noise_pool = noise_pool,
        output_dir = output_dir,
        use_llm_search = True,
    )

    print(f"\nTrajectory generated:")
    print(f"  Research question: {trajectory['research_question'][:100]}")
    print(f"  Total rounds: {trajectory['total_rounds']}")
    print(f"  Final entropy: {trajectory['final_entropy']:.3f}")
    print(f"  Total refs found: {trajectory['total_refs_found']}")

    # ── Print Round-by-Round Summary ──────────────────────────────
    for rd in trajectory["search_rounds"]:
        rid      = rd["round_id"]
        n_res    = rd["results_count"]
        n_rel    = sum(
            1 for c in rd["turn2_classifications"] if c.get("is_relevant")
        )
        decision = rd["turn3_stopping_decision"].get("decision", "?")
        entropy  = rd["turn3_stopping_decision"].get("current_entropy", 0.0)

        print(f"\n  Round {rid}:")
        print(f"    Queries: {len(rd['turn0_queries'])}")
        print(f"    Results: {n_res} total, {n_rel} relevant")
        print(f"    Coverage delta: {rd['turn2_coverage_delta']}")
        print(f"    Decision: {decision.upper()} (entropy={entropy:.3f})")
        print(f"    Turn0 preview: {trunc(rd['turn0_nl'], 150)}")

    # ── Print Final Coverage ──────────────────────────────────────
    print_separator("FINAL COVERAGE STATE")
    for dim, cov in trajectory["final_coverage"].items():
        status = cov.get("status", "?")
        found  = cov.get("refs_found", 0)
        total  = cov.get("estimated_total", 0)
        icon   = {"covered": "✓", "partial": "⚠", "uncovered": "✗"}.get(status, "?")
        print(f"  {icon} {dim:15s}: {found}/{total} refs ({status})")

    # ── Assemble Samples ──────────────────────────────────────────
    print_separator("ASSEMBLING SFT SAMPLES")
    noise_registry = {
        "anchor_noise_candidates": {
            anchor["anchor_id"]: noise_pool
        }
    }

    samples = assemble_samples_for_anchor(
        multi_round_trajectory=trajectory,
        noise_pool=noise_registry["anchor_noise_candidates"].get(anchor["anchor_id"], {})
    )
    print(f"\nTotal samples assembled: {len(samples)}")

    # ── Print Sample Summaries ────────────────────────────────────
    for s in samples:
        stype  = s["sample_type"]
        n_rds  = len(s.get("rounds", []))
        focus  = s.get("focus_dimension", "")
        blur   = s.get("blur_entities", [])
        gap    = s.get("gap_dimensions", [])

        print(f"\n  ▶ {stype.upper()}"
              + (f" [focus={focus}]" if focus else "")
              + (f" [blur={blur}]"   if blur  else "")
              + (f" [gaps={gap}]"    if gap   else ""))
        print(f"    Rounds: {n_rds}")
        print(f"    RQ: {s['input_research_question'][:100]}")
        print(f"    Turn1 preview: {trunc(s['output_turn1'], 120)}")

        for rd in s.get("rounds", []):
            print(f"    Round {rd['round_id']} decision: {rd.get('decision','?')}")
            print(
                f"    Round {rd['round_id']} output preview (Turn0): "
                f"{trunc(rd.get('output_turn0', ''), 150)}"
            )

        print(f"    Turn4 preview: {trunc(s['output_turn4'], 120)}")

    # ── Format One Sample ─────────────────────────────────────────
    if samples:
        print_separator("FORMATTED CONVERSATION (Sample 0)")
        formatted = format_multi_round_sample(samples[0])
        messages  = formatted["messages"]
        print(f"Total messages: {len(messages)}")
        for i, msg in enumerate(messages):
            role    = msg["role"]
            content = msg["content"]
            print(f"\n  [{i}] {role.upper()}: {trunc(content, 200)}")

        print(f"\nPer-message weights:")
        for i, msg in enumerate(messages):
            role   = msg["role"]
            weight = msg.get("weight", 1.0)
            print(f"  [{i}] {role}: weight={weight}")

    print_separator("DONE")


if __name__ == "__main__":
    main()