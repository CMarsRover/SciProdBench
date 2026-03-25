# step01_noise_pool_builder.py
"""
Build global noise candidate library.

Input:  anchor data files under anchors_dir
Output: noise_registry.json
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from llm_client import call_llm_json
from prompts import ANCHOR_SIMILARITY_SYSTEM, ANCHOR_SIMILARITY_USER

logger = logging.getLogger(__name__)

ALL_DIMENSIONS = [
    "claim", "mechanism", "evidence", "assumption",
    "boundary", "contrast", "open", "formulation"
]

def _extract_anchor_intro_from_eu(eu_nodes: dict, gt_refs: dict) -> str:
    """
    由于没有parsed_pdf，从EU节点和citation_context重建intro语境。
    
    Strategy:
      1. 优先使用 source_section="INTRODUCTION" 的EU节点文本
      2. 补充contrast/assumption节点（通常来自intro）
      3. 加入最高频被引用的citation_context片段
    """
    parts = []
    
    # 来自INTRODUCTION section的EU节点
    intro_eus = [
        eu for eu in eu_nodes.values()
        if eu.get("source_section", "").upper() in ("INTRODUCTION", "INTRO")
    ]
    for eu in intro_eus[:3]:
        parts.append(eu["text"][:200])
    
    # 如果没有INTRODUCTION节点，用contrast/open节点（通常描述背景）
    if not parts:
        bg_eus = [
            eu for eu in eu_nodes.values()
            if eu.get("dimension") in ("contrast", "open", "assumption")
        ]
        for eu in bg_eus[:2]:
            parts.append(eu["text"][:200])
    
    # 加入出现在最多引用的citation_context（背景性陈述）
    ctx_freq: dict = {}
    for ref in gt_refs.values():
        ctx = ref.get("citation_context", "")
        if ctx and len(ctx) > 50:
            # 取前100字作为key
            key = ctx[:100]
            ctx_freq[key] = ctx_freq.get(key, 0) + 1
    
    # 最常见的citation_context很可能是intro的背景句
    if ctx_freq:
        most_common_ctx = max(ctx_freq, key=ctx_freq.get)
        parts.append(most_common_ctx[:300])
    
    return " ".join(parts)



# ─────────────────────────────────────────
# Data Loading
# ─────────────────────────────────────────

def load_single_anchor(
    align_path: Path,
    eu_path: Path,
    graph_path: Path,
) -> Optional[dict]:
    """
    Load one anchor's three data files into a unified dict.
    Returns None if any critical file is missing or malformed.
    """
    try:
        aligned = json.loads(align_path.read_text(encoding="utf-8"))
        eu      = json.loads(eu_path.read_text(encoding="utf-8"))
        graph   = json.loads(graph_path.read_text(encoding="utf-8"))

        anchor_id = aligned["paper_id"]

        # ── EU nodes ────────────────────────────────────────────
        eu_nodes = {}
        for unit in eu.get("units", []):
            props = unit.get("properties", unit)
            lid   = props.get("local_id")
            if lid:
                eu_nodes[lid] = {
                    "local_id":      lid,
                    "dimension":     props.get("dimension", ""),
                    "text":          props.get("text", ""),
                    "status":        props.get("status", "unresolved"),
                    "confidence":    float(props.get("confidence", 0.0)),
                    "trigger_phrase": props.get("trigger_phrase", ""),
                    "search_queries": props.get("search_queries", {}),
                    "source_section": props.get("source_section", ""),
                }

        # ── GT references ────────────────────────────────────────
        gt_refs = {}
        ref_lookup = {}
        for ref_entry in graph.get("references", []):
            paper = ref_entry.get("paper", {})
            rid   = paper.get("paper_id", "")
            if rid:
                ref_lookup[rid] = paper

        for aln in aligned.get("alignments", []):
            rid = aln.get("ref_id", "")
            paper = ref_lookup.get(rid, {})
            abstract_raw = paper.get("abstract") or ""
            gt_refs[rid] = {
                "ref_id":              rid,
                "title":               paper.get("title", ""),
                "abstract":            abstract_raw[:500],   # cap at 500 chars
                "year":                paper.get("year"),
                "citation_type":       aln.get("citation_type", "supportive"),
                "citation_context":    paper.get("citation_context", ""),
                "citation_type_reasoning": paper.get("citation_type_reasoning", ""),
                "cognitive_nodes":     aln.get("cognitive_nodes", {}),
            }

        # ── Anchor meta ──────────────────────────────────────────
        anchor_paper = graph.get("anchor", {})
        
        # 修复: 从 paper_id 字段（即文件路径名）提取真实标题
        # aligned_data["paper_id"] 就是真实标题（Kent论文验证过）
        anchor_id    = aligned.get("paper_id", "")
        anchor_title = anchor_paper.get("title", "")
        
        # 如果title是无意义的占位符，用paper_id代替
        PLACEHOLDER_TITLES = {"article", "paper", "manuscript", "", "unknown"}
        if anchor_title.lower().strip() in PLACEHOLDER_TITLES:
            anchor_title = anchor_id   # ← paper_id就是真实标题
        
        # abstract：尝试从references的citation_context里重建
        anchor_abstract = anchor_paper.get("abstract") or ""
        anchor_intro = _extract_anchor_intro_from_eu(eu_nodes, gt_refs)

        # dimension_index: dimension -> [ref_id]
        dimension_index = defaultdict(list)
        for rid, ref in gt_refs.items():
            for dim, nodes in ref["cognitive_nodes"].items():
                if nodes:
                    dimension_index[dim].append(rid)

        return {
            "anchor_id":       anchor_id,
            "anchor_title":    anchor_title,
            "anchor_abstract": anchor_abstract,
            "anchor_intro":    anchor_intro,
            "eu_nodes":        eu_nodes,
            "gt_refs":         gt_refs,
            "dimension_index": dict(dimension_index),
        }

    except Exception as e:
        logger.error(f"load_single_anchor failed for {align_path}: {e}")
        return None


def discover_anchor_files(
    align_root: Path,
    graph_root: Path,
) -> List[Tuple[Path, Path, Path]]:
    """
    Discover all (align_path, eu_path, graph_path) triples.

    align_root: output_align/
    graph_root: output_graphs/
    """
    triples = []
    for paper_dir in align_root.iterdir():
        if not paper_dir.is_dir():
            continue
        vlm_dir = paper_dir / "vlm"
        if not vlm_dir.exists():
            continue

        align_files = sorted(vlm_dir.glob("*_cognitive_nodes_aligned_llm.json"))
        eu_files    = sorted(vlm_dir.glob("*_epistemic_units_corrected.json"))

        if not align_files or not eu_files:
            logger.debug(f"Skipping {paper_dir.name}: missing align or EU file")
            continue

        # Find corresponding graph dir
        graph_dir = graph_root / paper_dir.name
        if not graph_dir.exists():
            logger.debug(f"Skipping {paper_dir.name}: no graph dir")
            continue

        graph_files = sorted(graph_dir.glob("*_v2_graph_Final.json"))
        if not graph_files:
            logger.debug(f"Skipping {paper_dir.name}: no graph file")
            continue

        triples.append((align_files[0], eu_files[0], graph_files[0]))

    logger.info(f"Discovered {len(triples)} anchor file triples")
    return triples


# ─────────────────────────────────────────
# Global Paper Index
# ─────────────────────────────────────────

def build_global_paper_index(all_anchor_data: List[dict]) -> dict:
    """
    Merge all GT references from all anchors into a single de-duplicated index.
    Global ref_id format: {anchor_id}::{original_ref_id}

    Returns:
        {
          global_ref_id: {
            "ref_id":           global_ref_id,
            "original_ref_id":  ref_id,
            "title":            ...,
            "abstract":         ...,
            "year":             ...,
            "source_anchor_id": ...,
            "source_citation_type": ...,
          }
        }
    """
    index = {}
    for anchor in all_anchor_data:
        aid = anchor["anchor_id"]
        for rid, ref in anchor["gt_refs"].items():
            global_id = f"{aid}::{rid}"
            index[global_id] = {
                "ref_id":                global_id,
                "original_ref_id":       rid,
                "title":                 ref["title"],
                "abstract":              ref["abstract"],
                "year":                  ref.get("year"),
                "source_anchor_id":      aid,
                "source_citation_type":  ref["citation_type"],
            }
    logger.info(f"Global paper index: {len(index)} entries from {len(all_anchor_data)} anchors")
    return index


# ─────────────────────────────────────────
# Anchor Similarity
# ─────────────────────────────────────────

def compute_keyword_overlap(anchor_a: dict, anchor_b: dict) -> float:
    """
    Fast keyword-based overlap score (0.0-1.0).
    Uses abstract + eu_node texts.
    No LLM needed for pre-filtering.
    """
    def extract_words(anchor: dict) -> set:
        text = anchor["anchor_abstract"] + " " + anchor["anchor_title"]
        for eu in anchor["eu_nodes"].values():
            text += " " + eu["text"]
        # Keep words longer than 3 chars, lowercase
        words = {w.lower().strip(".,;:()[]") for w in text.split() if len(w) > 3}
        return words

    words_a = extract_words(anchor_a)
    words_b = extract_words(anchor_b)
    if not words_a or not words_b:
        return 0.0
    intersection = len(words_a & words_b)
    union = len(words_a | words_b)
    return intersection / union if union > 0 else 0.0


def determine_similarity_tier_rule(anchor_a: dict, anchor_b: dict) -> str:
    """
    Rule-based similarity tier without LLM.
    Falls back to LLM only for ambiguous cases.

    Returns: "high" / "medium" / "low"
    """
    overlap = compute_keyword_overlap(anchor_a, anchor_b)
    if overlap >= 0.25:
        return "high"
    elif overlap >= 0.10:
        return "medium"
    else:
        return "low"


def determine_similarity_tier_llm(anchor_a: dict, anchor_b: dict) -> str:
    """
    LLM-based similarity determination for borderline cases.
    """
    abs_a = anchor_a["anchor_abstract"][:300] or anchor_a["anchor_title"]
    abs_b = anchor_b["anchor_abstract"][:300] or anchor_b["anchor_title"]

    result = call_llm_json(
        system_prompt=ANCHOR_SIMILARITY_SYSTEM,
        user_prompt=ANCHOR_SIMILARITY_USER.format(
            title_a=anchor_a["anchor_title"],
            abstract_a=abs_a,
            title_b=anchor_b["anchor_title"],
            abstract_b=abs_b,
        ),
        default={"similarity_tier": "medium"},
    )
    tier = result.get("similarity_tier", "medium")
    return tier if tier in ("high", "medium", "low") else "medium"


def build_anchor_similarity_matrix(
    all_anchor_data: List[dict],
    use_llm_threshold: float = 0.12,
    fast_debug: bool = False,
) -> Dict[str, Dict[str, str]]:
    """
    Build pairwise similarity matrix for all anchors.
    """
    n = len(all_anchor_data)
    matrix: Dict[str, Dict[str, str]] = {a["anchor_id"]: {} for a in all_anchor_data}

    logger.info(f"Computing similarity for {n*(n-1)//2} anchor pairs...")
    llm_calls = 0

    for i in range(n):
        for j in range(i + 1, n):
            a = all_anchor_data[i]
            b = all_anchor_data[j]
            overlap = compute_keyword_overlap(a, b)

            if overlap < 0.08:
                tier = "low"
            elif overlap > 0.20:
                tier = "high"
            else:
                # Borderline: use LLM
                if fast_debug:
                    tier = "medium"
                else:
                    tier = determine_similarity_tier_llm(a, b)
                    llm_calls += 1

            matrix[a["anchor_id"]][b["anchor_id"]] = tier
            matrix[b["anchor_id"]][a["anchor_id"]] = tier

    logger.info(f"Similarity matrix built. LLM calls used: {llm_calls}")
    return matrix


# ─────────────────────────────────────────
# Tier 1: Cross-anchor Noise
# ─────────────────────────────────────────

def build_tier1_noise(
    target_anchor: dict,
    all_anchor_data: List[dict],
    similarity_matrix: Dict[str, Dict[str, str]],
) -> Dict[str, list]:
    """
    For target_anchor, collect GT refs from other anchors as noise candidates.

    Returns:
        {
          "high":   [Tier1Entry, ...],
          "medium": [...],
          "low":    [...],
        }
    """
    target_id   = target_anchor["anchor_id"]
    target_refs = set(target_anchor["gt_refs"].keys())

    tier1: Dict[str, list] = {"high": [], "medium": [], "low": []}

    for other_anchor in all_anchor_data:
        other_id = other_anchor["anchor_id"]
        if other_id == target_id:
            continue

        similarity = similarity_matrix.get(target_id, {}).get(other_id, "low")

        for rid, ref in other_anchor["gt_refs"].items():
            # Skip if this ref is already in target's GT
            if rid in target_refs:
                continue
            # Skip if title is empty (low quality)
            if not ref["title"].strip():
                continue

            global_id = f"{other_id}::{rid}"
            entry = {
                "ref_id":           global_id,
                "original_ref_id":  rid,
                "source_anchor_id": other_id,
                "difficulty":       similarity,
                "difficulty_reason": (
                    f"Source anchor similarity to target: {similarity}. "
                    f"Original citation_type in source: {ref['citation_type']}"
                ),
                "title":    ref["title"],
                "abstract": ref["abstract"],
                "year":     ref.get("year"),
            }
            tier1[similarity].append(entry)

    # Deduplicate by title within each tier
    for tier_key in tier1:
        seen_titles: set = set()
        deduped = []
        for entry in tier1[tier_key]:
            title_norm = entry["title"].lower().strip()[:80]
            if title_norm not in seen_titles and title_norm:
                seen_titles.add(title_norm)
                deduped.append(entry)
        tier1[tier_key] = deduped

    return tier1


# ─────────────────────────────────────────
# Tier 2: Dimension-displaced Noise
# ─────────────────────────────────────────

def build_tier2_noise(target_anchor: dict) -> list:
    """
    For each GT ref of target_anchor, generate displaced entries
    for each dimension it does NOT belong to.

    These are the most precise noise entries: same anchor's own refs
    placed in wrong dimensions.
    """
    tier2 = []

    for rid, ref in target_anchor["gt_refs"].items():
        # Collect true dimensions for this ref
        true_dimensions = set()
        for dim, nodes in ref["cognitive_nodes"].items():
            if nodes:
                true_dimensions.add(dim)

        if not true_dimensions:
            continue  # ref not aligned to any node → skip

        # Generate displaced entries for wrong dimensions
        for wrong_dim in ALL_DIMENSIONS:
            if wrong_dim in true_dimensions:
                continue  # this IS a correct dimension → not a displaced noise

            # Only displace to dimensions that exist in this anchor's EU nodes
            anchor_dims = {
                eu["dimension"]
                for eu in target_anchor["eu_nodes"].values()
            }
            if wrong_dim not in anchor_dims:
                continue

            tier2.append({
                "ref_id":               rid,
                "title":                ref["title"],
                "abstract":             ref["abstract"],
                "true_dimension":       list(true_dimensions)[0],
                "displaced_to":         wrong_dim,
                "is_own_anchor_ref":    True,
                "source_citation_type": ref["citation_type"],
            })

    return tier2


# ─────────────────────────────────────────
# Tier 3: Citation-type Confusion Noise
# ─────────────────────────────────────────

def build_tier3_noise(
    target_anchor: dict,
    all_anchor_data: List[dict],
    similarity_matrix: Dict[str, Dict[str, str]],
) -> list:
    """
    Find refs from other anchors whose citation_type is opposite
    to some contrastive ref in target_anchor, on similar topics.

    Logic:
      Target has a contrastive ref in CONTRAST dimension
      → find supportive refs from similar anchors that address the same dimension
      → model must distinguish: "this ref supports, but target needs contrastive"
    """
    target_id = target_anchor["anchor_id"]

    # Collect target's contrastive refs and their dimensions
    target_contrastive = {}  # ref_id -> dims
    for rid, ref in target_anchor["gt_refs"].items():
        if ref["citation_type"] == "contrastive":
            dims = [d for d, nodes in ref["cognitive_nodes"].items() if nodes]
            if dims:
                target_contrastive[rid] = dims

    if not target_contrastive:
        return []

    tier3 = []
    target_refs = set(target_anchor["gt_refs"].keys())

    for other_anchor in all_anchor_data:
        other_id = other_anchor["anchor_id"]
        if other_id == target_id:
            continue

        similarity = similarity_matrix.get(target_id, {}).get(other_id, "low")
        if similarity == "low":
            continue  # only use similar anchors for Tier3

        for rid, ref in other_anchor["gt_refs"].items():
            if rid in target_refs:
                continue
            if ref["citation_type"] != "supportive":
                continue

            # Check if this ref covers dimensions that target has contrastive refs in
            ref_dims = [d for d, nodes in ref["cognitive_nodes"].items() if nodes]
            for _target_ref_id, target_dims in target_contrastive.items():
                overlap_dims = set(ref_dims) & set(target_dims)
                if overlap_dims:
                    tier3.append({
                        "ref_id":           f"{other_id}::{rid}",
                        "original_ref_id":  rid,
                        "title":            ref["title"],
                        "abstract":         ref["abstract"],
                        "source_anchor_id": other_id,
                        "original_ct":      "supportive",
                        "confuses_with_ct": "contrastive",
                        "dimension":        list(overlap_dims)[0],
                    })
                    break  # one entry per ref is enough

    return tier3


# ─────────────────────────────────────────
# Main Builder
# ─────────────────────────────────────────

def build_noise_registry(
    align_root: Path,
    graph_root: Path,
    output_path: Path,
    fast_debug: bool = False,
) -> dict:
    """
    Full noise registry construction pipeline.
    """
    logger.info("=== Noise Pool Builder Start ===")

    # Step 1: Discover and load all anchor files
    triples = discover_anchor_files(align_root, graph_root)
    if not triples:
        raise ValueError(f"No anchor files found under {align_root}")

    # LIMIT for quick debugging
    if fast_debug:
        triples = triples[:5]

    all_anchor_data = []
    for align_p, eu_p, graph_p in triples:
        anchor = load_single_anchor(align_p, eu_p, graph_p)
        if anchor:
            all_anchor_data.append(anchor)
    logger.info(f"Loaded {len(all_anchor_data)} anchors successfully")

    # Step 2: Global paper index
    global_index = build_global_paper_index(all_anchor_data)

    # Step 3: Similarity matrix
    sim_matrix = build_anchor_similarity_matrix(all_anchor_data, fast_debug=fast_debug)

    # Step 4: Per-anchor noise pools
    anchor_noise_candidates = {}
    for anchor in all_anchor_data:
        aid = anchor["anchor_id"]
        logger.info(f"Building noise pool for: {aid[:60]}...")

        t1 = build_tier1_noise(anchor, all_anchor_data, sim_matrix)
        t2 = build_tier2_noise(anchor)
        t3 = build_tier3_noise(anchor, all_anchor_data, sim_matrix)

        anchor_noise_candidates[aid] = {
            "tier1": t1,
            "tier2": t2,
            "tier3": t3,
            "stats": {
                "tier1_high":   len(t1["high"]),
                "tier1_medium": len(t1["medium"]),
                "tier1_low":    len(t1["low"]),
                "tier2":        len(t2),
                "tier3":        len(t3),
            },
        }

    # Step 5: Assemble registry
    registry = {
        "version":                  "1.0",
        "built_at":                 datetime.utcnow().isoformat(),
        "total_anchors":            len(all_anchor_data),
        "global_paper_index":       global_index,
        "anchor_noise_candidates":  anchor_noise_candidates,
        "anchor_similarity":        sim_matrix,
    }

    output_path.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    logger.info(f"Noise registry saved to {output_path}")
    return registry