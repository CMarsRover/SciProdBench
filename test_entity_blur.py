"""Quick test for entity_blur fix using cached trajectory."""
import sys, json
sys.path.insert(0, ".")
sys.path.insert(0, "sft_pipeline")

from sft_pipeline.step03_sample_assembler import (
    _pick_blur_entity,
    build_entity_blur_samples,
    build_knowledge_gap_samples,
)

traj_path = "sft_pipeline/outputs/gt_trajectories/10.1101_2020.05.04.075119_multi_trajectory.json"
traj = json.loads(open(traj_path, encoding="utf-8").read())

# ── Entity selection ─────────────────────────────
entity = _pick_blur_entity(traj)
print(f"Selected blur entity : [{entity}]")
print(f"RQ (first 100)       : {traj['research_question'][:100]}")
print(f"Entity found in RQ   : {entity.lower() in traj['research_question'].lower()}")
print()

# ── Full build ───────────────────────────────────
samples = build_entity_blur_samples(traj)
if samples:
    s = samples[0]
    print(f"blur_entities        : {s['blur_entities']}")
    print(f"Blurred RQ           : {s['input_research_question'][:120]}")
    q0 = s["rounds"][0]["input_turn0"][0]["query_text"]
    print(f"R1 query (blurred)   : {q0}")
    occ1 = s["output_turn1"].count("[CONCEPT/SYSTEM]")
    occ4 = s["output_turn4"].count("[CONCEPT/SYSTEM]")
    print(f"[CONCEPT/SYSTEM] in Turn1: {occ1}")
    print(f"[CONCEPT/SYSTEM] in Turn4: {occ4}")
else:
    print("ERROR: no entity_blur samples generated")

print()

# ── knowledge_gap meta ───────────────────────────
kg = build_knowledge_gap_samples(traj)
if kg:
    print(f"Gap dimensions: {kg[0].get('gap_dimensions', [])}")
else:
    print("ERROR: no knowledge_gap samples")
