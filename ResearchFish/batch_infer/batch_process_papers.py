# python batch_process_papers.py --claude_key "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH" --v1_workers 30 --v2_workers 15


import os
import sys
import glob
import json
import signal
import subprocess
import argparse
import logging
from pathlib import Path
from datetime import datetime

try:
    from tqdm import tqdm
    HAS_TQDM = True
except ImportError:
    HAS_TQDM = False

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("BatchProcessor")

def get_long_path(p: Path) -> str:
    """Return a path string that supports long paths (>260 chars) on Windows."""
    path_str = str(p.resolve())
    if os.name == 'nt' and not path_str.startswith('\\\\?\\'):
        return '\\\\?\\' + path_str
    return path_str


def long_path_exists(p: Path) -> bool:
    """Check if a path exists, correctly handling Windows paths >260 chars.
    
    Python's Path.exists() silently returns False for paths exceeding the
    Windows MAX_PATH (260 chars) limit unless the \\?\\  prefix is used.
    """
    try:
        return os.path.exists(get_long_path(p))
    except (OSError, ValueError):
        return False


def long_path_size(p: Path) -> int:
    """Return file size in bytes, correctly handling Windows paths >260 chars.
    Returns 0 if the file does not exist or cannot be stat'd.
    """
    try:
        return os.path.getsize(get_long_path(p))
    except (OSError, ValueError):
        return 0


# ─────────────────────────────────────────────
# V1 quality audit
# ─────────────────────────────────────────────

# Thresholds for anomaly detection
_ABSTRACT_COVERAGE_WARN_THRESHOLD = 0.30  # warn if <30% of refs have abstracts


def audit_v1_output(v1_path: Path) -> dict:
    """Read a V1 graph JSON and check for quality anomalies.

    Returns a dict::

        {
            "ok": bool,             # True if no anomalies detected
            "issues": [str],        # list of human-readable issue descriptions
            "meta": dict,           # raw meta block for reference
        }
    """
    issues = []
    meta = {}
    try:
        with open(get_long_path(v1_path), encoding="utf-8") as fh:
            data = json.load(fh)
        meta = data.get("meta", {})
        refs = data.get("references", [])

        total_in_doc  = meta.get("total_refs_in_doc", 0)
        max_processed = meta.get("max_refs_processed", 0)
        refs_kept     = meta.get("refs_kept_after_year_filter", len(refs))
        refs_resolved = meta.get("refs_resolved", 0)
        abs_filled    = meta.get("abstract_filled_total", 0)

        # --- Anomaly 1: no reference entries parsed from the document at all
        if total_in_doc == 0:
            issues.append(
                "NO_REFS_PARSED: document produced 0 raw reference strings — "
                "likely a parsing failure (reference list not detected)."
            )

        # --- Anomaly 2: references parsed but NONE resolved via S2 (all local_ref_*)
        elif refs_kept > 0 and refs_resolved == 0:
            issues.append(
                f"ZERO_S2_HITS: {refs_kept} references kept but 0 resolved on "
                "Semantic Scholar — S2 may be unavailable or all titles failed to match."
            )

        # --- Anomaly 3: abstract coverage critically low
        if refs_kept > 0:
            coverage = abs_filled / refs_kept
            if coverage < _ABSTRACT_COVERAGE_WARN_THRESHOLD:
                issues.append(
                    f"LOW_ABSTRACT_COVERAGE: only {abs_filled}/{refs_kept} refs "
                    f"({coverage:.0%}) have abstracts — backfill may have failed broadly."
                )

    except Exception as exc:
        issues.append(f"AUDIT_ERROR: could not parse V1 JSON — {exc}")

    return {"ok": len(issues) == 0, "issues": issues, "meta": meta}

def run_and_stream(cmd, lf):
    """Run command and stream stdout/stderr line by line to both log file and terminal.
    
    Handles KeyboardInterrupt gracefully: terminates the child process before re-raising,
    preventing orphan processes and noisy codec-level tracebacks.
    """
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding='utf-8',
        errors='replace',
        # Isolate child from the parent's Ctrl+C signal group on Windows so we
        # can decide ourselves when to terminate it.
        creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0) if os.name == 'nt' else 0,
    )
    try:
        if process.stdout:
            for line in process.stdout:
                line_clean = line.rstrip()
                lf.write(line_clean + "\n")
                lf.flush()
                if HAS_TQDM:
                    tqdm.write(line_clean)
                else:
                    print(line_clean)
        process.wait()
    except KeyboardInterrupt:
        # Gracefully stop the child process before propagating the interrupt.
        _terminate_process(process)
        raise
    
    if process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, cmd)


def _terminate_process(process: subprocess.Popen):
    """Attempt graceful termination of a subprocess, falling back to kill."""
    if process.poll() is not None:
        return  # already finished
    try:
        if os.name == 'nt':
            # On Windows, send CTRL_BREAK_EVENT to our isolated process group.
            process.send_signal(getattr(signal, 'CTRL_BREAK_EVENT', signal.SIGTERM))
        else:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    except OSError:
        pass  # process may have already exited

def main():
    parser = argparse.ArgumentParser(description="Batch process parsed papers: run V1 then V2")
    parser.add_argument("--input_dir", type=str, default="../parsed_papers", help="Directory containing the parsed papers (e.g. ../parsed_papers)")
    parser.add_argument("--output_dir", type=str, default="./output_graphs", help="Directory where processed graphs will be saved")
    parser.add_argument("--claude_key", type=str, required=True, help="Claude API Key for V2 processing")
    parser.add_argument("--skip_s2", action="store_true", default=True, help="Skip Semantic Scholar API calls (default: True)")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of papers to process (0 = all)")
    parser.add_argument("--v1_workers", type=int, default=10, help="Number of concurrent workers inside V1 (default: 10)")
    parser.add_argument("--v2_workers", type=int, default=5, help="Number of concurrent workers inside V2 (default: 5)")
    parser.add_argument("--skip_search", action="store_true", default=True, help="Skip Claude web search for missing abstracts in V2 (default: True)")
    
    args = parser.parse_args()
    
    # Optional tip for tqdm
    if not HAS_TQDM:
        logger.warning("tqdm library is not installed. You will not see a real-time progress bar.")
        logger.warning("Please run: `pip install tqdm` to get the progress bar experience.")
    
    input_dir = Path(args.input_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    
    if not input_dir.exists():
        logger.error(f"Input directory not found: {input_dir}")
        logger.error("Please provide the correct path using --input_dir")
        sys.exit(1)
        
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Target output directory: {output_dir}")
    
    current_dir = Path(__file__).parent.resolve()
    v1_script = current_dir / "step01_citation_graph_builder.py"
    v2_script = current_dir / "step01_citation_graph_builder_v2.py"
    
    if not v1_script.exists() or not v2_script.exists():
        logger.error("Could not find citation_graph_builder(v2).py in the script's directory.")
        sys.exit(1)

    search_pattern = str(input_dir / "*" / "vlm" / "*_content_list_v2.json")
    target_files = glob.glob(search_pattern)
    
    if args.limit > 0:
        target_files = target_files[:args.limit]
        logger.info(f"Limiting execution to {args.limit} papers.")
    
    if not target_files:
        logger.warning(f"No valid JSON files found with pattern: {search_pattern}")
        sys.exit(0)
        
    logger.info(f"Found {len(target_files)} papers to process. Subprocess terminal logs will be cleanly written to text files.")
    
    python_exec = sys.executable

    # ── anomaly tracking across the whole batch ──
    anomaly_records: list[dict] = []   # [{paper_id, issues, meta}]
    v1_failed_papers: list[str] = []   # papers where V1 subprocess itself failed
    v2_failed_papers: list[str] = []   # papers where V2 subprocess itself failed

    # Wrap around tqdm if available
    iterable = tqdm(target_files, desc="Processing Papers", unit="paper", dynamic_ncols=True) if HAS_TQDM else target_files

    try:
      for idx, file_path in enumerate(iterable, 1):
        file_path_obj = Path(file_path)
        paper_id = file_path_obj.parent.parent.name
        
        if HAS_TQDM:
            # Set the progress bar trailing postfix to show current paper
            displayed_id = paper_id[:35] + ".." if len(paper_id) > 35 else paper_id
            iterable.set_postfix(current=displayed_id)
        else:
            logger.info(f"[{idx}/{len(target_files)}] --- Processing paper: {paper_id} ---")
        
        paper_out_dir = output_dir / paper_id
        paper_out_dir.mkdir(parents=True, exist_ok=True)
        
        v1_out = paper_out_dir / f"{paper_id}_v1_graph.json"
        v2_out = paper_out_dir / f"{paper_id}_v2_graph_Final.json"
        log_file = paper_out_dir / "worker.log"
        
        # Open a dedicated log file for this paper to keep terminal clean!
        lf_path = get_long_path(log_file)
        with open(lf_path, "a", encoding="utf-8") as lf:
            # ===== Resume capability check =====
            if long_path_exists(v2_out) and long_path_size(v2_out) > 0:
                skip_msg = f"[{paper_id}] V2 final graph already exists. Skipping entirely."
                lf.write(skip_msg + "\n")
                if HAS_TQDM:
                    tqdm.write(skip_msg)
                else:
                    logger.info(skip_msg)
                continue
                
            # ===== Run V1 =====
            if not long_path_exists(v1_out) or long_path_size(v1_out) == 0:
                lf.write(f"\n[V1] Initiating for {paper_id}...\n")
                v1_cmd = [
                    python_exec, str(v1_script),
                    get_long_path(file_path_obj),
                    "--min-year", "0",
                    "--workers", str(args.v1_workers),
                    "--out", get_long_path(v1_out)
                ]
                if args.skip_s2: v1_cmd.append("--skip-s2")
                    
                try:
                    run_and_stream(v1_cmd, lf)
                    lf.write("[V1] Finished successfully.\n")

                    # ── audit V1 output for logic-level anomalies ──
                    audit = audit_v1_output(v1_out)
                    if not audit["ok"]:
                        for issue in audit["issues"]:
                            warn_msg = f"[ANOMALY][{paper_id}] {issue}"
                            lf.write(warn_msg + "\n")
                            if HAS_TQDM:
                                tqdm.write("⚠ " + warn_msg)
                            else:
                                logger.warning(warn_msg)
                        anomaly_records.append({
                            "paper_id": paper_id,
                            "issues": audit["issues"],
                            "meta": audit["meta"],
                        })

                except subprocess.CalledProcessError as e:
                    msg = f"V1 failed with exit code {e.returncode}. Skipping to next paper."
                    lf.write(f"[ERROR] {msg}\n")
                    if HAS_TQDM:
                        tqdm.write(msg)
                    else:
                        logger.error(msg)
                    v1_failed_papers.append(paper_id)
                    continue
            
            # ===== Run V2 =====
            lf.write(f"\n[V2] Initiating for {paper_id}...\n")
            v2_cmd = [
                python_exec, str(v2_script),
                get_long_path(file_path_obj),
                "--ref-abstracts-json", get_long_path(v1_out),
                "--claude-key", args.claude_key,
                "--workers", str(args.v2_workers),
                "--out", get_long_path(v2_out)
            ]
            if args.skip_s2: v2_cmd.append("--skip-s2")
            if args.skip_search: v2_cmd.append("--skip-search")
                
            try:
                run_and_stream(v2_cmd, lf)
                lf.write("[V2] Finished successfully.\n")
            except subprocess.CalledProcessError as e:
                msg = f"V2 failed with exit code {e.returncode}."
                lf.write(f"[ERROR] {msg}\n")
                if HAS_TQDM:
                    tqdm.write(msg)
                else:
                    logger.error(msg)
                v2_failed_papers.append(paper_id)

    except KeyboardInterrupt:
        logger.warning("\n⚠ Batch processing interrupted by user (Ctrl+C). "
                       "Progress has been saved; re-run to resume from where it stopped.")
        # Still print whatever summary we have so far before exiting
        _print_batch_summary(anomaly_records, v1_failed_papers, v2_failed_papers,
                             output_dir, len(target_files), interrupted=True)
        sys.exit(130)

    if HAS_TQDM:
        logger.info("Batch processing workflow finished! Details can be found in worker.log within each paper's directory.")

    _print_batch_summary(anomaly_records, v1_failed_papers, v2_failed_papers,
                         output_dir, len(target_files), interrupted=False)

if __name__ == "__main__":
    main()


# ─────────────────────────────────────────────
# Batch summary report
# ─────────────────────────────────────────────

def _print_batch_summary(
    anomaly_records: list,
    v1_failed: list,
    v2_failed: list,
    output_dir: Path,
    total_papers: int,
    interrupted: bool,
) -> None:
    """Print a structured summary of batch anomalies and write it to batch_summary.log."""
    sep  = "=" * 70
    sep2 = "-" * 70
    ts   = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status = "INTERRUPTED" if interrupted else "FINISHED"

    lines = [
        "",
        sep,
        f"  BATCH SUMMARY  [{status}]  {ts}",
        f"  Total papers in queue : {total_papers}",
        f"  V1 subprocess failures: {len(v1_failed)}",
        f"  V2 subprocess failures: {len(v2_failed)}",
        f"  V1 logic anomalies    : {len(anomaly_records)}",
        sep,
    ]

    if v1_failed:
        lines.append("\n[V1 SUBPROCESS FAILURES]")
        for pid in v1_failed:
            lines.append(f"  ✗ {pid}")

    if v2_failed:
        lines.append("\n[V2 SUBPROCESS FAILURES]")
        for pid in v2_failed:
            lines.append(f"  ✗ {pid}")

    if anomaly_records:
        lines.append("\n[V1 LOGIC ANOMALIES — papers where citation resolution failed]")
        lines.append(sep2)
        for rec in anomaly_records:
            meta = rec["meta"]
            lines.append(f"\n  Paper : {rec['paper_id']}")
            lines.append(f"  Meta  : total_refs_in_doc={meta.get('total_refs_in_doc', '?')}  "
                         f"refs_kept={meta.get('refs_kept_after_year_filter', '?')}  "
                         f"refs_resolved={meta.get('refs_resolved', '?')}  "
                         f"abstracts={meta.get('abstract_filled_total', '?')}")
            for issue in rec["issues"]:
                lines.append(f"  ⚠ {issue}")
            lines.append(sep2)
    else:
        lines.append("\n  ✓ No logic anomalies detected across all processed papers.")

    lines.append("")
    report = "\n".join(lines)

    # Print to terminal
    for line in lines:
        logger.info(line) if line.strip() else print()

    # Write to file
    summary_path = output_dir / "batch_summary.log"
    try:
        with open(get_long_path(summary_path), "a", encoding="utf-8") as sf:
            sf.write(report + "\n")
        logger.info(f"  Batch summary written to: {summary_path}")
    except Exception as exc:
        logger.warning(f"Could not write batch_summary.log: {exc}")
