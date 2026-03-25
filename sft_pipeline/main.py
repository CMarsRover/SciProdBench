# main.py
"""
SFT Pipeline Main Entry Point.

Usage:
  # Process single anchor (debug mode)
  python main.py --mode single --anchor-id "10-year analysis..."

  # Process all anchors sequentially
  python main.py --mode all

  # Process all anchors in parallel
  python main.py --mode parallel --workers 4
"""

import sys
import json
import logging
import argparse
import traceback
from pathlib import Path
from datetime import datetime
from typing import Optional
from concurrent.futures import ProcessPoolExecutor, as_completed

# ─────────────────────────────────────────
# Path Configuration
# ─────────────────────────────────────────

BASE_DIR    = Path(__file__).parent.parent   # project root (parent of sft_pipeline/)
ALIGN_ROOT  = BASE_DIR / "output_align"
GRAPH_ROOT  = BASE_DIR / "output_graphs"
OUTPUT_ROOT = BASE_DIR / "sft_pipeline" / "outputs"

NOISE_REGISTRY_PATH     = OUTPUT_ROOT / "noise_registry.json"
GT_TRAJECTORIES_DIR     = OUTPUT_ROOT / "gt_trajectories"
SFT_SAMPLES_DIR         = OUTPUT_ROOT / "sft_samples"
VALIDATED_DIR           = OUTPUT_ROOT / "validated"
FINAL_DIR               = OUTPUT_ROOT / "final"

# ─────────────────────────────────────────
# Logging Setup
# ─────────────────────────────────────────

def setup_logging(log_level: str = "INFO") -> None:
    log_dir = OUTPUT_ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    timestamp  = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file   = log_dir / f"pipeline_{timestamp}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format=fmt,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )
    logging.info(f"Logging to {log_file}")


logger = logging.getLogger(__name__)


# ─────────────────────────────────────────
# Import Pipeline Modules
# ─────────────────────────────────────────

# Add sft_pipeline to path
sys.path.insert(0, str(Path(__file__).parent))

from step01_noise_pool_builder import (
    discover_anchor_files,
    load_single_anchor,
    build_noise_registry,
)
from step02_gt_trajectory_gen import generate_gt_trajectory
from step03_sample_assembler  import assemble_samples_for_anchor
from step04_quality_validator import validate_samples, save_validation_results
from step05_sft_formatter     import format_and_save


# ─────────────────────────────────────────
# Ensure Output Directories
# ─────────────────────────────────────────

def ensure_dirs() -> None:
    for d in [
        OUTPUT_ROOT,
        GT_TRAJECTORIES_DIR,
        SFT_SAMPLES_DIR,
        VALIDATED_DIR,
        FINAL_DIR,
    ]:
        d.mkdir(parents=True, exist_ok=True)


# ─────────────────────────────────────────
# Stage 0: Build Noise Registry (once)
# ─────────────────────────────────────────

def stage0_build_noise_registry(force: bool = False, fast_debug: bool = False) -> dict:
    if NOISE_REGISTRY_PATH.exists() and not force and not fast_debug:
        logger.info(f"Loading existing noise registry from {NOISE_REGISTRY_PATH}")
        return json.loads(NOISE_REGISTRY_PATH.read_text(encoding="utf-8"))

    logger.info("=== Stage 0: Building Noise Registry ===")
    registry = build_noise_registry(
        align_root=ALIGN_ROOT,
        graph_root=GRAPH_ROOT,
        output_path=NOISE_REGISTRY_PATH,
        fast_debug=fast_debug,
    )
    logger.info(f"Noise registry built: {registry['total_anchors']} anchors")
    return registry


# ─────────────────────────────────────────
# Per-Anchor Pipeline
# ─────────────────────────────────────────

def process_single_anchor(
    align_path: Path,
    eu_path: Path,
    graph_path: Path,
    noise_registry: dict,
    seed: int = 42,
) -> dict:
    """
    Run the full pipeline for one anchor.
    Returns a result summary dict.
    """
    result = {
        "anchor_id":        "",
        "status":           "failed",
        "samples_generated": 0,
        "samples_passed":   0,
        "error":            "",
    }

    try:
        # ── Load anchor ──────────────────────────────────────────
        logger.info(f"Loading anchor: {align_path.stem[:60]}...")
        anchor = load_single_anchor(align_path, eu_path, graph_path)
        if not anchor:
            result["error"] = "Failed to load anchor data"
            return result

        anchor_id        = anchor["anchor_id"]
        result["anchor_id"] = anchor_id

        # ── Stage 1: GT Trajectory ───────────────────────────────
        logger.info(f"[{anchor_id[:50]}] Stage 1: GT Trajectory")
        # Extract noise pool for this anchor
        anchor_noise = noise_registry.get("anchor_noise_candidates", {}).get(anchor_id, {})
        trajectory = generate_gt_trajectory(anchor, GT_TRAJECTORIES_DIR, noise_pool=anchor_noise)

        # ── Stage 2: Sample Assembly ─────────────────────────────
        logger.info(f"[{anchor_id[:50]}] Stage 2: Sample Assembly")
        samples = assemble_samples_for_anchor(
            multi_round_trajectory=trajectory,
            noise_pool=noise_registry.get(
                "anchor_noise_candidates", {}
            ).get(anchor["anchor_id"], {}),
        )
        result["samples_generated"] = len(samples)

        if not samples:
            result["error"] = "No samples generated"
            return result

        # Save raw samples
        safe_id     = anchor_id.replace("/", "_").replace("\\", "_")[:100]
        raw_out     = SFT_SAMPLES_DIR / f"{safe_id}_raw_samples.jsonl"
        with raw_out.open("w", encoding="utf-8") as f:
            for s in samples:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")

        # ── Stage 3: Validation ──────────────────────────────────
        logger.info(f"[{anchor_id[:50]}] Stage 3: Validation")
        passed, rejected = validate_samples(
            samples,
            llm_check_ratio=0.10,
            quality_threshold=0.55,
            seed=seed,
        )
        result["samples_passed"] = len(passed)

        # Save per-anchor validated samples
        anchor_validated_dir = VALIDATED_DIR / safe_id
        anchor_validated_dir.mkdir(parents=True, exist_ok=True)
        save_validation_results(passed, rejected, anchor_validated_dir)

        result["status"] = "success"
        logger.info(
            f"[{anchor_id[:50]}] Done: "
            f"{len(samples)} generated, {len(passed)} passed"
        )

    except Exception as e:
        result["error"] = str(e)
        result["traceback"] = traceback.format_exc()
        logger.error(
            f"process_single_anchor failed for {align_path.stem[:60]}: {e}",
            exc_info=True,
        )

    return result


# ─────────────────────────────────────────
# Collect All Validated Samples
# ─────────────────────────────────────────

def collect_all_validated(validated_dir: Path) -> Path:
    """
    Merge all per-anchor validated_samples.jsonl into one file.
    Returns path to merged file.
    """
    merged_path = validated_dir / "_all_validated.jsonl"
    total = 0

    with merged_path.open("w", encoding="utf-8") as out_f:
        for anchor_dir in sorted(validated_dir.iterdir()):
            if not anchor_dir.is_dir():
                continue
            vpath = anchor_dir / "validated_samples.jsonl"
            if vpath.exists():
                with vpath.open("r", encoding="utf-8") as in_f:
                    for line in in_f:
                        line = line.strip()
                        if line:
                            out_f.write(line + "\n")
                            total += 1

    logger.info(f"Merged {total} validated samples → {merged_path}")
    return merged_path


# ─────────────────────────────────────────
# Sequential Processing
# ─────────────────────────────────────────

def run_all_sequential(noise_registry: dict, seed: int = 42) -> list:
    """Process all anchors one by one."""
    triples = discover_anchor_files(ALIGN_ROOT, GRAPH_ROOT)
    logger.info(f"Processing {len(triples)} anchors sequentially...")

    results = []
    for i, (align_p, eu_p, graph_p) in enumerate(triples):
        logger.info(f"─── Anchor {i+1}/{len(triples)}: {align_p.parent.name[:60]} ───")
        r = process_single_anchor(align_p, eu_p, graph_p, noise_registry, seed=seed)
        results.append(r)

        # Progress checkpoint every 10 anchors
        if (i + 1) % 10 == 0:
            n_ok  = sum(1 for r in results if r["status"] == "success")
            n_err = sum(1 for r in results if r["status"] == "failed")
            logger.info(f"Progress: {i+1}/{len(triples)} — OK:{n_ok}, ERR:{n_err}")

    return results


# ─────────────────────────────────────────
# Parallel Processing
# ─────────────────────────────────────────

def _worker_fn(args: tuple) -> dict:
    """Worker function for parallel processing."""
    align_p, eu_p, graph_p, registry_path, seed = args
    # Re-load registry in worker process
    registry = json.loads(Path(registry_path).read_text(encoding="utf-8"))
    return process_single_anchor(align_p, eu_p, graph_p, registry, seed=seed)


def run_all_parallel(noise_registry: dict, n_workers: int = 4, seed: int = 42) -> list:
    """Process all anchors in parallel using ProcessPoolExecutor."""
    triples = discover_anchor_files(ALIGN_ROOT, GRAPH_ROOT)
    logger.info(f"Processing {len(triples)} anchors with {n_workers} workers...")

    # Prepare args for worker processes
    worker_args = [
        (align_p, eu_p, graph_p, str(NOISE_REGISTRY_PATH), seed + i)
        for i, (align_p, eu_p, graph_p) in enumerate(triples)
    ]

    results = []
    completed = 0

    with ProcessPoolExecutor(max_workers=n_workers) as executor:
        future_to_idx = {
            executor.submit(_worker_fn, args): i
            for i, args in enumerate(worker_args)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            completed += 1
            try:
                r = future.result(timeout=600)   # 10 min timeout per anchor
                results.append(r)
                status_icon = "✓" if r["status"] == "success" else "✗"
                logger.info(
                    f"[{completed}/{len(triples)}] {status_icon} "
                    f"{r.get('anchor_id','?')[:50]} — "
                    f"generated={r.get('samples_generated',0)}, "
                    f"passed={r.get('samples_passed',0)}"
                )
            except Exception as e:
                logger.error(f"Worker failed for anchor idx={idx}: {e}")
                results.append({
                    "anchor_id":         f"anchor_idx_{idx}",
                    "status":            "failed",
                    "samples_generated": 0,
                    "samples_passed":    0,
                    "error":             str(e),
                })

            # Progress checkpoint every 10 completions
            if completed % 10 == 0:
                n_ok  = sum(1 for r in results if r["status"] == "success")
                n_err = sum(1 for r in results if r["status"] == "failed")
                logger.info(
                    f"Parallel progress: {completed}/{len(triples)} — "
                    f"OK:{n_ok}, ERR:{n_err}"
                )

    return results


# ─────────────────────────────────────────
# Pipeline Summary
# ─────────────────────────────────────────

def save_pipeline_summary(results: list, output_path: Path) -> None:
    """Save a JSON summary of the full pipeline run."""
    n_total     = len(results)
    n_success   = sum(1 for r in results if r["status"] == "success")
    n_failed    = sum(1 for r in results if r["status"] == "failed")
    total_gen   = sum(r.get("samples_generated", 0) for r in results)
    total_pass  = sum(r.get("samples_passed",    0) for r in results)

    summary = {
        "run_at":                datetime.utcnow().isoformat(),
        "total_anchors":         n_total,
        "successful_anchors":    n_success,
        "failed_anchors":        n_failed,
        "total_samples_generated": total_gen,
        "total_samples_passed":    total_pass,
        "pass_rate":             round(total_pass / max(1, total_gen), 3),
        "per_anchor_results":    results,
    }

    output_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    logger.info(
        f"\n{'='*60}\n"
        f"Pipeline Summary:\n"
        f"  Anchors:  {n_success}/{n_total} succeeded\n"
        f"  Samples:  {total_pass}/{total_gen} passed validation\n"
        f"  Pass rate:{total_pass/max(1,total_gen):.1%}\n"
        f"  Summary → {output_path}\n"
        f"{'='*60}"
    )


# ─────────────────────────────────────────
# Mode: Single Anchor (Debug)
# ─────────────────────────────────────────

def run_single_anchor_mode(anchor_id_hint: str, noise_registry: dict) -> None:
    """
    Find and process exactly one anchor matching the hint string.
    Useful for debugging without running the full pipeline.
    """
    triples = discover_anchor_files(ALIGN_ROOT, GRAPH_ROOT)

    matched = None
    for align_p, eu_p, graph_p in triples:
        if anchor_id_hint.lower() in str(align_p).lower():
            matched = (align_p, eu_p, graph_p)
            break

    if matched is None:
        # Try partial match on parent dir name
        for align_p, eu_p, graph_p in triples:
            if anchor_id_hint.lower() in align_p.parent.parent.name.lower():
                matched = (align_p, eu_p, graph_p)
                break

    if matched is None:
        logger.error(
            f"No anchor found matching hint: '{anchor_id_hint}'\n"
            f"Available anchors:\n"
            + "\n".join(f"  {t[0].parent.parent.name[:80]}" for t in triples[:20])
        )
        sys.exit(1)

    logger.info(f"Single mode: processing {matched[0].parent.parent.name[:80]}")
    align_p, eu_p, graph_p = matched

    result = process_single_anchor(
        align_p, eu_p, graph_p, noise_registry, seed=42
    )

    logger.info(f"\nSingle anchor result:\n{json.dumps(result, indent=2)}")

    # Also run final formatting for this one anchor
    if result["status"] == "success":
        safe_id      = result["anchor_id"].replace("/","_").replace("\\","_")[:100]
        validated_f  = VALIDATED_DIR / safe_id / "validated_samples.jsonl"
        if validated_f.exists():
            single_out = FINAL_DIR / "single_debug"
            single_out.mkdir(parents=True, exist_ok=True)
            format_and_save(
                validated_path=validated_f,
                output_dir=single_out,
                eval_ratio=0.20,
                max_pool_size=150,
                seed=42,
            )
            logger.info(f"Formatted output → {single_out}")


# ─────────────────────────────────────────
# Mode: All Anchors (Sequential or Parallel)
# ─────────────────────────────────────────

def run_all_mode(noise_registry: dict, parallel: bool, n_workers: int) -> None:
    """
    Process all discovered anchors, then collect, format and save.
    """
    # Stage 1-3: per-anchor processing
    if parallel:
        logger.info(f"=== Running ALL anchors in PARALLEL (workers={n_workers}) ===")
        results = run_all_parallel(noise_registry, n_workers=n_workers)
    else:
        logger.info("=== Running ALL anchors SEQUENTIALLY ===")
        results = run_all_sequential(noise_registry)

    # Save per-run summary
    summary_path = OUTPUT_ROOT / "pipeline_summary.json"
    save_pipeline_summary(results, summary_path)

    # Stage 4: Collect all validated samples
    logger.info("=== Stage 4: Collecting all validated samples ===")
    merged_path = collect_all_validated(VALIDATED_DIR)

    # Stage 5: Final formatting and train/eval split
    logger.info("=== Stage 5: Formatting final SFT dataset ===")
    format_and_save(
        validated_path=merged_path,
        output_dir=FINAL_DIR,
        eval_ratio=0.10,
        max_pool_size=150,
        seed=42,
    )

    logger.info(f"=== Pipeline complete. Final data → {FINAL_DIR} ===")


# ─────────────────────────────────────────
# Argument Parser
# ─────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SFT Pipeline: build training data from anchor papers",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--mode",
        choices=["single", "all", "parallel"],
        default="single",
        help=(
            "single   : process one anchor (use --anchor-id)\n"
            "all      : process all anchors sequentially\n"
            "parallel : process all anchors in parallel"
        ),
    )
    parser.add_argument(
        "--anchor-id",
        type=str,
        default="Kent microbial keratitis",
        help="Partial anchor ID or title for single mode (case-insensitive substring match)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of parallel workers (parallel mode only, default=4)",
    )
    parser.add_argument(
        "--rebuild-noise",
        action="store_true",
        default=False,
        help="Force rebuild of noise registry even if it already exists",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging level (default=INFO)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for reproducibility (default=42)",
    )
    parser.add_argument(
        "--fast-debug",
        action="store_true",
        default=False,
        help="Skip LLM similarity check and limit to 5 anchors for quick debugging",
    )
    return parser.parse_args()


# ─────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────

def main() -> None:
    args = parse_args()
    setup_logging(args.log_level)
    ensure_dirs()

    logger.info(
        f"\n{'='*60}\n"
        f"SFT Pipeline Starting\n"
        f"  Mode:          {args.mode}\n"
        f"  Align root:    {ALIGN_ROOT}\n"
        f"  Graph root:    {GRAPH_ROOT}\n"
        f"  Output root:   {OUTPUT_ROOT}\n"
        f"  Rebuild noise: {args.rebuild_noise}\n"
        f"  Random seed:   {args.seed}\n"
        f"{'='*60}"
    )

    # ── Validate input directories ───────────────────────────────
    if not ALIGN_ROOT.exists():
        logger.error(f"ALIGN_ROOT not found: {ALIGN_ROOT}")
        sys.exit(1)
    if not GRAPH_ROOT.exists():
        logger.error(f"GRAPH_ROOT not found: {GRAPH_ROOT}")
        sys.exit(1)

    # ── Stage 0: Noise Registry ──────────────────────────────────
    noise_registry = stage0_build_noise_registry(force=args.rebuild_noise, fast_debug=args.fast_debug)

    # ── Dispatch by mode ─────────────────────────────────────────
    if args.mode == "single":
        run_single_anchor_mode(args.anchor_id, noise_registry)

    elif args.mode == "all":
        run_all_mode(noise_registry, parallel=False, n_workers=1)

    elif args.mode == "parallel":
        if args.workers < 1:
            logger.error("--workers must be >= 1")
            sys.exit(1)
        run_all_mode(noise_registry, parallel=True, n_workers=args.workers)


if __name__ == "__main__":
    main()