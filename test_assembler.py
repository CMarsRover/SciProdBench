import sys
import json
from pathlib import Path

base_dir = Path(r"d:\science\github\Deep-Research-Analysis-Agent")
sys.path.append(str(base_dir))
sys.path.append(str(base_dir / "sft_pipeline"))

from sft_pipeline.step01_noise_pool_builder import load_single_anchor
from sft_pipeline.step03_sample_assembler import assemble_samples_for_anchor


def trunc(s, max_lines=4):
    lines = s.strip().split("\n")
    if len(lines) > max_lines:
        return "\n".join(lines[:max_lines]) + "\n... (truncated)"
    return "\n".join(lines)


def main():
    base_name = "10-year analysis of microbiological profiles and in vitro antimicrobial susceptibility_ the Kent microbial keratitis study"
    
    align_file = base_dir / "output_align" / base_name / "vlm" / f"{base_name}_cognitive_nodes_aligned_llm.json"
    eu_file = base_dir / "output_align" / base_name / "vlm" / f"{base_name}_epistemic_units_corrected.json"
    graph_file = base_dir / "output_graphs" / base_name / f"{base_name}_v2_graph_Final.json"
    
    anchor = load_single_anchor(align_file, eu_file, graph_file)
    if not anchor:
        print("Failed to load anchor")
        return
        
    # Load Trajectory
    traj_path = base_dir / "sft_pipeline" / "outputs" / "gt_trajectories" / f"{base_name[:120]}_gt_trajectory.json"
    # Wait, the path might be slightly different.
    # We can just glob it.
    traj_paths = list((base_dir / "sft_pipeline" / "outputs" / "gt_trajectories").glob("*gt_trajectory.json"))
    if not traj_paths:
        print("Trajectory not found!")
        return
    traj_file = traj_paths[0]
    
    trajectory = json.loads(traj_file.read_text(encoding="utf-8"))
    
    # Fake noise registry
    noise_registry = {
        "anchor_noise_candidates": {
            anchor["anchor_id"]: {
                "tier1": {"high": [], "medium": [], "low": []},
                "tier2": [],
                "tier3": []
            }
        }
    }
    
    samples = assemble_samples_for_anchor(anchor, trajectory, noise_registry)
    
    print("=================== 4种样本类型 Query & Turns 差异对比 ===================\n")
    for s in samples:
        st = s['sample_type']
        if st == 'focal_dim':
            st = f"focal_dim (focus={s.get('focus_dimension')})"
        print(f"▼ Sample Type: {st.upper()}")
        print("-" * 60)
        print(f"[Query]:\n{s['input_research_question']}\n")
        print(f"[Turn1 Preview]:\n{trunc(s['output_turn1'])}\n")
        print(f"[Turn2 Preview]:\n{trunc(s['output_turn2'])}\n")
        print(f"[Turn3 Preview]:\n{trunc(s['output_turn3'])}\n")
        print(f"[Turn4 Preview]:\n{trunc(s['output_turn4'], 5)}\n")
        print("="*80 + "\n")


if __name__ == "__main__":
    main()
