import sys
import json
from pathlib import Path

# Provide access to llm_client and prompts which are in the root or sft_pipeline dir...
# Wait, let's see where they are
base_dir = Path(r"d:\science\github\Deep-Research-Analysis-Agent")
sys.path.append(str(base_dir))
sys.path.append(str(base_dir / "sft_pipeline"))

from sft_pipeline.step01_noise_pool_builder import load_single_anchor
from sft_pipeline.step02_gt_trajectory_gen import extract_research_question

def main():
    base_name = "10-year analysis of microbiological profiles and in vitro antimicrobial susceptibility_ the Kent microbial keratitis study"
    
    align_file = base_dir / "output_align" / base_name / "vlm" / f"{base_name}_cognitive_nodes_aligned_llm.json"
    eu_file = base_dir / "output_align" / base_name / "vlm" / f"{base_name}_epistemic_units_corrected.json"
    graph_file = base_dir / "output_graphs" / base_name / f"{base_name}_v2_graph_Final.json"
    
    print(f"Align file exists: {align_file.exists()}")
    print(f"EU file exists: {eu_file.exists()}")
    print(f"Graph file exists: {graph_file.exists()}")
    
    anchor = load_single_anchor(align_file, eu_file, graph_file)
    if not anchor:
        print("Failed to load anchor")
        return
        
    print(f"Anchor Title: {anchor['anchor_title']}")
    print(f"Anchor Intro preview: {repr(anchor.get('anchor_intro', '')[:100])}...")
    
    print("\nExtracting RQ...")
    rq = extract_research_question(anchor)
    print("\nResearch Question Extracted:")
    print(json.dumps(rq, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
