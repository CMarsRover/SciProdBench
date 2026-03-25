# 00_enrich_eu_status.py
"""
Enrich EU node status fields based on alignment data.
Reads epistemic_units_corrected.json + cognitive_nodes_aligned_llm.json
Writes back updated status + confidence into epistemic_units_corrected.json

Run this ONCE after align_cognitive_nodes.py, before the SFT pipeline.

Status rules:
  indegree == 0          → unresolved
  1 <= indegree <= 2     → partial
  indegree >= 3          → resolved
  listed in _missing     → missing (unchanged)

Confidence:
  min(1.0, indegree / 10.0)  — same as graph_sampler.py
"""

import json
import logging
from pathlib import Path
from collections import defaultdict

logger = logging.getLogger(__name__)


def compute_eu_status_from_alignment(
    eu_path: Path,
    aligned_path: Path,
    write_back: bool = True,
) -> dict:
    """
    Compute EU node status from alignment data.
    
    Returns:
        {local_id: {"status": ..., "confidence": ..., "indegree": ..., "citing_papers": {...}}}
    """
    eu_data      = json.loads(eu_path.read_text(encoding="utf-8"))
    aligned_data = json.loads(aligned_path.read_text(encoding="utf-8"))

    # ── Step 1: Count indegree from alignment ────────────────────
    indegree_map:      dict[str, int]                    = defaultdict(int)
    citing_papers_map: dict[str, dict[str, list]]        = defaultdict(lambda: defaultdict(list))

    for aln in aligned_data.get("alignments", []):
        ref_id   = aln.get("ref_id", "")
        ct       = aln.get("citation_type", "supportive")
        cog      = aln.get("cognitive_nodes", {})

        for dim, nodes in cog.items():
            if not isinstance(nodes, list):
                continue
            for n in nodes:
                if not isinstance(n, dict):
                    continue
                lid = n.get("local_id", "")
                if lid:
                    indegree_map[lid] += 1
                    citing_papers_map[lid][ct].append(ref_id)

    # ── Step 2: Derive status ────────────────────────────────────
    enriched = {}
    for lid, indegree in indegree_map.items():
        confidence = round(min(1.0, indegree / 10.0), 3)
        if indegree >= 3:
            status = "resolved"
        elif indegree >= 1:
            status = "partial"
        else:
            status = "unresolved"

        enriched[lid] = {
            "status":         status,
            "confidence":     confidence,
            "indegree":       indegree,
            "citing_papers":  dict(citing_papers_map[lid]),
        }

    # Nodes with zero indegree keep "unresolved"
    for unit in eu_data.get("units", []):
        props = unit.get("properties", unit)
        lid   = props.get("local_id")
        if lid and lid not in enriched:
            enriched[lid] = {
                "status":        "unresolved",
                "confidence":    0.0,
                "indegree":      0,
                "citing_papers": {},
            }

    # Missing nodes stay "missing"
    for m in eu_data.get("_missing", []):
        mp  = m.get("properties", m)
        lid = mp.get("local_id")
        if lid:
            enriched[lid] = {
                "status":        "missing",
                "confidence":    0.0,
                "indegree":      0,
                "citing_papers": {},
            }

    # ── Step 3: Write back to EU JSON ────────────────────────────
    if write_back:
        for unit in eu_data.get("units", []):
            props = unit.get("properties", unit)
            lid   = props.get("local_id")
            if lid and lid in enriched:
                props["status"]     = enriched[lid]["status"]
                props["confidence"] = enriched[lid]["confidence"]
                # Store indegree for reference
                props["indegree"]   = enriched[lid]["indegree"]

        eu_path.write_text(
            json.dumps(eu_data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(f"Written back enriched status to {eu_path}")

    return enriched


def print_status_summary(enriched: dict) -> None:
    """Print a summary of EU node status distribution."""
    from collections import Counter
    status_counts = Counter(v["status"] for v in enriched.values())
    print("\n=== EU Node Status After Enrichment ===")
    for status, count in sorted(status_counts.items()):
        nodes = [lid for lid, v in enriched.items() if v["status"] == status]
        print(f"  {status:12s}: {count:3d}  →  {nodes}")

    print(f"\n  Indegree distribution:")
    for lid, v in sorted(enriched.items(), key=lambda x: -x[1]["indegree"]):
        ct_str = ", ".join(
            f"{ct}:{len(ids)}"
            for ct, ids in v["citing_papers"].items()
        )
        print(
            f"    {lid:25s}  indegree={v['indegree']:2d}  "
            f"status={v['status']:12s}  [{ct_str}]"
        )


def enrich_all_anchors(
    align_root: Path,
    write_back: bool = True,
) -> dict:
    """
    Enrich EU status for all anchors under align_root.
    
    align_root: output_align/
    
    Expected directory structure:
      output_align/{paper_title}/vlm/
        {paper_title}_epistemic_units_corrected.json
        {paper_title}_cognitive_nodes_aligned_llm.json
    """
    results = {}

    for paper_dir in sorted(align_root.iterdir()):
        if not paper_dir.is_dir():
            continue
        vlm_dir = paper_dir / "vlm"
        if not vlm_dir.exists():
            continue

        eu_files     = sorted(vlm_dir.glob("*_epistemic_units_corrected.json"))
        aligned_files = sorted(vlm_dir.glob("*_cognitive_nodes_aligned_llm.json"))

        if not eu_files or not aligned_files:
            logger.debug(f"Skipping {paper_dir.name}: missing EU or alignment file")
            continue

        eu_path      = eu_files[0]
        aligned_path = aligned_files[0]

        logger.info(f"Enriching: {paper_dir.name[:60]}...")
        try:
            enriched = compute_eu_status_from_alignment(
                eu_path, aligned_path, write_back=write_back
            )
            results[paper_dir.name] = enriched

            # Log summary
            from collections import Counter
            status_counts = Counter(v["status"] for v in enriched.values())
            logger.info(
                f"  {paper_dir.name[:50]}: "
                + ", ".join(f"{s}={c}" for s, c in sorted(status_counts.items()))
            )
        except Exception as e:
            logger.error(f"Failed to enrich {paper_dir.name}: {e}")

    return results


# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    parser = argparse.ArgumentParser(
        description="Enrich EU node status from alignment data"
    )
    parser.add_argument(
        "--mode",
        choices=["single", "all"],
        default="single",
        help="single: one anchor pair / all: all anchors under align_root",
    )
    parser.add_argument(
        "--eu",
        default=None,
        help="Path to epistemic_units_corrected.json (single mode)",
    )
    parser.add_argument(
        "--aligned",
        default=None,
        help="Path to cognitive_nodes_aligned_llm.json (single mode)",
    )
    parser.add_argument(
        "--align-root",
        default="../output_align",
        help="Root directory of all anchors (all mode)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Compute but do NOT write back to EU JSON",
    )
    args = parser.parse_args()

    if args.mode == "single":
        if not args.eu or not args.aligned:
            print("ERROR: --eu and --aligned required for single mode")
            sys.exit(1)

        eu_path      = Path(args.eu)
        aligned_path = Path(args.aligned)

        print(f"EU file:      {eu_path}")
        print(f"Aligned file: {aligned_path}")
        print(f"Write back:   {not args.dry_run}")

        enriched = compute_eu_status_from_alignment(
            eu_path, aligned_path,
            write_back=not args.dry_run,
        )
        print_status_summary(enriched)

    else:  # all
        align_root = Path(args.align_root)
        if not align_root.exists():
            print(f"ERROR: align_root not found: {align_root}")
            sys.exit(1)

        results = enrich_all_anchors(
            align_root=align_root,
            write_back=not args.dry_run,
        )
        print(f"\nEnriched {len(results)} anchors")