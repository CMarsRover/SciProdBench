# test_075119.py
"""
Test SFT sample generation for anchor: 10.1101_2020.05.04.075119
"""
import sys, json, logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

BASE = Path(r"d:\science\github\Deep-Research-Analysis-Agent")
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "sft_pipeline"))

PAPER_ID = "10.1101_2020.05.04.075119"

align_file = BASE / "output_align" / PAPER_ID / "vlm" / f"{PAPER_ID}_cognitive_nodes_aligned_llm.json"
eu_file    = BASE / "output_align" / PAPER_ID / "vlm" / f"{PAPER_ID}_epistemic_units_corrected.json"
graph_file = BASE / "output_graphs" / PAPER_ID / f"{PAPER_ID}_v2_graph_Final.json"

print(f"align  : {'✓' if align_file.exists() else '✗'}  {align_file.name}")
print(f"eu     : {'✓' if eu_file.exists() else '✗'}  {eu_file.name}")
print(f"graph  : {'✓' if graph_file.exists() else '✗'}  {graph_file.name}")

from sft_pipeline.step01_noise_pool_builder import load_single_anchor
from sft_pipeline.step02_gt_trajectory_gen  import generate_multi_round_trajectory
from sft_pipeline.step03_sample_assembler   import assemble_samples_for_anchor
from sft_pipeline.step05_sft_formatter      import format_multi_round_sample

# ── Load anchor ───────────────────────────────────────────────
anchor = load_single_anchor(align_file, eu_file, graph_file)
assert anchor, "Failed to load anchor"

print(f"\n{'='*65}")
print(f"Anchor title  : {anchor['anchor_title'][:80]}")
print(f"Anchor ID     : {anchor['anchor_id']}")
print(f"GT refs       : {len(anchor['gt_refs'])}")
print(f"EU nodes      : {len(anchor['eu_nodes'])}")
print(f"Dimensions    : {list(anchor.get('dimension_index', {}).keys())}")

# ── Empty noise pool (fast test) ─────────────────────────────
noise_pool = {"tier1": {"high": [], "medium": [], "low": []}, "tier2": [], "tier3": []}

# ── Generate multi-round trajectory ──────────────────────────
out_dir = BASE / "sft_pipeline" / "outputs" / "gt_trajectories"
out_dir.mkdir(parents=True, exist_ok=True)

print(f"\n{'='*65}")
print("Generating multi-round trajectory …")

traj = generate_multi_round_trajectory(
    anchor=anchor,
    noise_pool=noise_pool,
    output_dir=out_dir,
    use_llm_search=True,
)

print(f"\nTrajectory:")
print(f"  Research question : {traj['research_question'][:120]}")
print(f"  Rounds            : {traj['total_rounds']}")
print(f"  Total refs found  : {traj['total_refs_found']}")
print(f"  Final entropy     : {traj['final_entropy']:.3f}")

print(f"\n  Round-by-round:")
for rd in traj["search_rounds"]:
    n_rel = sum(1 for c in rd["turn2_classifications"] if c.get("is_relevant"))
    dec   = rd["turn3_stopping_decision"].get("decision", "?")
    print(f"    Round {rd['round_id']}: {rd['results_count']} results, "
          f"{n_rel} relevant, decision={dec.upper()}")

# ── Final coverage ────────────────────────────────────────────
print(f"\n  Coverage:")
icons = {"covered": "✓", "partial": "⚠", "uncovered": "✗"}
for dim, cov in traj["final_coverage"].items():
    icon = icons.get(cov.get("status",""), "?")
    print(f"    {icon} {dim[:30]:30s}  "
          f"{cov.get('refs_found',0)}/{cov.get('estimated_total',0)}")

# ── Assemble samples ──────────────────────────────────────────
print(f"\n{'='*65}")
print("Assembling SFT samples …")

samples = assemble_samples_for_anchor(
    multi_round_trajectory=traj,
    noise_pool=noise_pool,
)
print(f"Total samples: {len(samples)}")

# ── Per-sample summary ────────────────────────────────────────
for s in samples:
    print(f"\n  ▶ {s['sample_type'].upper()}")
    print(f"    Rounds   : {len(s.get('rounds', []))}")
    print(f"    RQ       : {s['input_research_question'][:100]}")
    print(f"    Turn1    : {s['output_turn1'][:120].strip()} …")
    print(f"    Turn4    : {s['output_turn4'][:120].strip()} …")
    print(f"    pool_stats: {s.get('pool_stats', {})}")

# ── Format sample 0 into conversation ────────────────────────
if samples:
    print(f"\n{'='*65}")
    print("Formatted conversation (sample 0):")
    fmt = format_multi_round_sample(samples[0])
    msgs = fmt["messages"]
    print(f"  Total messages: {len(msgs)}")
    for i, m in enumerate(msgs):
        role = m["role"]
        w    = m.get("weight", 1.0)
        body = m["content"][:120].replace("\n", " ")
        print(f"  [{i:02d}] {role:9s} w={w}  {body}")

# ── Save all samples to JSON for inspection ───────────────────
out_json = BASE / "sft_pipeline" / "outputs" / f"{PAPER_ID}_samples.json"
with out_json.open("w", encoding="utf-8") as f:
    json.dump(samples, f, ensure_ascii=False, indent=2)
print(f"\nFull samples saved → {out_json}")

# Also save formatted conversations
out_fmt = BASE / "sft_pipeline" / "outputs" / f"{PAPER_ID}_formatted.jsonl"
with out_fmt.open("w", encoding="utf-8") as f:
    for s in samples:
        try:
            line = format_multi_round_sample(s)
            line["_sample_type"] = s["sample_type"]
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Format error for {s.get('sample_id')}: {e}")
print(f"Formatted samples saved → {out_fmt}")
print(f"\n{'='*65}")
print("DONE")
