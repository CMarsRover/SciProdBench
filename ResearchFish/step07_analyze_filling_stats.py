import json
from pathlib import Path
from collections import Counter

def analyze_eu_filling_stats(align_root: Path):
    all_status_counts = Counter()
    total_papers = 0
    paper_stats = []

    for paper_dir in sorted(align_root.iterdir()):
        if not paper_dir.is_dir():
            continue
        vlm_dir = paper_dir / "vlm"
        if not vlm_dir.exists():
            continue

        eu_files = sorted(vlm_dir.glob("*_epistemic_units_corrected.json"))
        if not eu_files:
            continue

        try:
            with open(eu_files[0], 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            total_papers += 1
            units = data.get("units", [])
            # Also consider _missing if needed, but usually we care about units
            
            current_paper_statuses = Counter()
            for unit in units:
                props = unit.get("properties", unit)
                status = props.get("status", "unknown")
                current_paper_statuses[status] += 1
                all_status_counts[status] += 1
            
            # Count missing from _missing section
            missing_count = len(data.get("_missing", []))
            current_paper_statuses["missing"] += missing_count
            all_status_counts["missing"] += missing_count

            paper_stats.append({
                "name": paper_dir.name,
                "stats": dict(current_paper_statuses),
                "total": sum(current_paper_statuses.values())
            })
        except Exception as e:
            print(f"Error reading {paper_dir.name}: {e}")

    # Results formatting
    print(f"=== Aggregate EU Status Analysis (Total Papers: {total_papers}) ===")
    total_nodes = sum(all_status_counts.values())
    print(f"Total EU Nodes: {total_nodes}")
    print("-" * 40)
    for status, count in sorted(all_status_counts.items()):
        percentage = (count / total_nodes * 100) if total_nodes > 0 else 0
        print(f"  {status:12s}: {count:5d} ({percentage:5.1f}%)")
    
    print("\n=== Top 5 Papers with Most Resolved Nodes ===")
    sorted_by_resolved = sorted(paper_stats, key=lambda x: x["stats"].get("resolved", 0), reverse=True)
    for p in sorted_by_resolved[:5]:
        res = p["stats"].get("resolved", 0)
        print(f"  {p['name'][:60]:60s} | Resolved: {res:2d} / Total: {p['total']:2d}")

    print("\n=== Top 5 Papers with Most Unresolved Nodes ===")
    sorted_by_unresolved = sorted(paper_stats, key=lambda x: x["stats"].get("unresolved", 0), reverse=True)
    for p in sorted_by_unresolved[:5]:
        unres = p["stats"].get("unresolved", 0)
        print(f"  {p['name'][:60]:60s} | Unresolved: {unres:2d} / Total: {p['total']:2d}")

if __name__ == "__main__":
    analyze_eu_filling_stats(Path("output_align"))
