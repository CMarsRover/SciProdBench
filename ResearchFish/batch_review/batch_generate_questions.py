"""Batch driver for generating questions across multiple papers.

Wraps QaAgent.e2e_test to process N papers in parallel, capturing full logs,
preserving generation records for resume-after-failure, and copying each paper's
output JSON into a stable batch directory.

Each run is assigned a `group` label (e.g. ``run2_tier_S``) so multiple review
experiments can co-exist in one ``generation_record.json`` without overwriting.
Within the same group, batches can be split across invocations -- already
completed papers are skipped.

Tier-based selection reads ``paper_tiers.json`` (produced by ``grade_papers.py``)
and runs papers in score-descending order. Without ``--tier`` the original
random sampling is used.

Usage:
    # tier-based, fixed-order, 9 at a time, concurrent=3 (default group: run2_tier_S)
    python batch_generate_questions.py --tier S --n 9

    # continue same group with the next 9 S-tier papers (skips already completed)
    python batch_generate_questions.py --tier S --n 9

    # exhaust the S tier (sets n very high)
    python batch_generate_questions.py --tier S --n 99 --group run2_tier_S

    # original random sampling (legacy mode)
    python batch_generate_questions.py --n 9 --seed 42 --group run1_random_seed42

    # rerun papers currently marked failed
    python batch_generate_questions.py --retry-failed

    # preview without executing
    python batch_generate_questions.py --tier S --n 9 --dry-run
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

logger = logging.getLogger("batch_generate_questions")

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
RESEARCHFISH_ROOT: Final[Path] = REPO_ROOT / "ResearchFish"
OUTPUT_CLEAN: Final[Path] = REPO_ROOT / "output_clean"
BATCH_REVIEW: Final[Path] = RESEARCHFISH_ROOT / "batch_review"
RUNS_DIR: Final[Path] = BATCH_REVIEW / "runs"
RECORD_PATH: Final[Path] = BATCH_REVIEW / "generation_record.json"
PAPER_TIERS_PATH: Final[Path] = BATCH_REVIEW / "paper_tiers.json"
QA_OUTPUT_DIR: Final[Path] = RESEARCHFISH_ROOT / "QaAgent"

# Group labels distinguish review-experiment rounds.
# - run1_random_seed42  ← original 9 random pilot papers (2026-05-12)
# - run2_tier_S         ← S-tier batch driven by paper_tiers.json
LEGACY_GROUP: Final[str] = "run1_random_seed42"
DEFAULT_TIER_GROUP: Final[str] = "run2_tier_S"

_record_lock = threading.Lock()


@dataclass(frozen=True)
class BatchConfig:
    n: int
    concurrency: int
    seed: int
    retry_failed: bool
    dry_run: bool
    tier: str | None
    group: str


# ───────────────────────── persistent generation record ──────────────────────

def load_record() -> dict[str, Any]:
    if RECORD_PATH.exists():
        return json.loads(RECORD_PATH.read_text(encoding="utf-8"))
    return {"seed": None, "created_at": None, "runs": {}}


def save_record_atomic(record: dict[str, Any]) -> None:
    tmp = RECORD_PATH.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(RECORD_PATH)


def update_record(paper_id: str, **fields: Any) -> None:
    with _record_lock:
        rec = load_record()
        existing = rec["runs"].get(paper_id, {})
        existing.update(fields)
        rec["runs"][paper_id] = existing
        save_record_atomic(rec)


# ───────────────────────── paper sampling ────────────────────────────────────

def list_candidate_papers() -> list[str]:
    """Return paper_ids that have both hierarchy and paper_graph JSON files."""
    if not OUTPUT_CLEAN.exists():
        raise FileNotFoundError(f"output_clean not found: {OUTPUT_CLEAN}")
    candidates: list[str] = []
    for p in sorted(OUTPUT_CLEAN.iterdir()):
        if not p.is_dir():
            continue
        graph_file = p / f"{p.name}_paper_graph.json"
        hier_file = p / f"{p.name}_hierarchy.json"
        if graph_file.exists() and hier_file.exists():
            candidates.append(p.name)
    return candidates


def sample_new_papers(n: int, seed: int) -> list[str]:
    rec = load_record()
    completed = {pid for pid, r in rec["runs"].items()
                 if r.get("status") == "completed"}
    candidates = [p for p in list_candidate_papers() if p not in completed]
    rng = random.Random(seed)
    rng.shuffle(candidates)
    return candidates[:n]


# ───────────────────────── tier-based selection ──────────────────────────────

def load_paper_tiers() -> list[dict[str, Any]]:
    """Return rankings from paper_tiers.json (already sorted by score desc)."""
    if not PAPER_TIERS_PATH.exists():
        raise FileNotFoundError(
            f"paper_tiers.json not found at {PAPER_TIERS_PATH}. "
            "Run `python grade_papers.py` first."
        )
    data = json.loads(PAPER_TIERS_PATH.read_text(encoding="utf-8"))
    rankings = data.get("rankings", [])
    if not rankings:
        raise ValueError("paper_tiers.json has no rankings")
    return rankings


def sample_tier_papers(tier: str, n: int) -> list[str]:
    """Pick the next ``n`` papers in tier in score-descending order, skipping
    any already-completed paper (regardless of group)."""
    rec = load_record()
    completed = {pid for pid, r in rec["runs"].items()
                 if r.get("status") == "completed"}
    rankings = load_paper_tiers()
    in_tier = [r["paper_id"] for r in rankings if r.get("tier") == tier]
    if not in_tier:
        raise ValueError(f"no papers found in tier {tier!r}")
    pending = [pid for pid in in_tier if pid not in completed]
    return pending[:n]


# ───────────────────────── one-shot legacy migration ─────────────────────────

def migrate_legacy_group(default_group: str = LEGACY_GROUP) -> int:
    """Tag any pre-existing record entries lacking a ``group`` field.

    Returns the number of entries migrated. Idempotent — safe to call on every
    invocation.
    """
    with _record_lock:
        rec = load_record()
        migrated = 0
        for pid, info in rec["runs"].items():
            if "group" not in info:
                info["group"] = default_group
                migrated += 1
        if migrated:
            save_record_atomic(rec)
        return migrated


# ───────────────────────── single paper runner ───────────────────────────────

def find_e2e_output(paper_id: str, started_real: float) -> Path | None:
    """Find the e2e_passed_questions_*.json file produced by this run."""
    candidates = sorted(
        QA_OUTPUT_DIR.glob("e2e_passed_questions_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for p in candidates:
        if p.stat().st_mtime < started_real - 5:
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if data.get("paper_id") == paper_id:
                return p
        except (json.JSONDecodeError, OSError):
            continue
    return None


def run_one_paper(paper_id: str, group: str) -> dict[str, Any]:
    input_dir = OUTPUT_CLEAN / paper_id
    paper_run_dir = RUNS_DIR / paper_id
    paper_run_dir.mkdir(parents=True, exist_ok=True)

    log_path = paper_run_dir / "run.log"
    meta_path = paper_run_dir / "run_metadata.json"

    started_at_iso = datetime.now().isoformat(timespec="seconds")
    started_mono = time.monotonic()
    started_real = time.time()

    update_record(
        paper_id,
        status="running",
        group=group,
        started_at=started_at_iso,
        finished_at=None,
        elapsed_seconds=None,
        error=None,
    )

    cmd = [
        sys.executable, "-m", "QaAgent.e2e_test",
        "--input-dir", str(input_dir),
    ]

    logger.info("[%s] starting", paper_id)

    try:
        with log_path.open("w", encoding="utf-8") as logf:
            logf.write(f"# batch run for {paper_id}\n")
            logf.write(f"# started: {started_at_iso}\n")
            logf.write(f"# cwd:     {RESEARCHFISH_ROOT}\n")
            logf.write(f"# cmd:     {' '.join(cmd)}\n")
            logf.write("# " + "=" * 70 + "\n\n")
            logf.flush()

            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONIOENCODING"] = "utf-8"

            proc = subprocess.Popen(
                cmd,
                cwd=str(RESEARCHFISH_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
            )

            assert proc.stdout is not None
            for line in proc.stdout:
                logf.write(line)
                logf.flush()

            ret = proc.wait()

        elapsed = time.monotonic() - started_mono
        finished_iso = datetime.now().isoformat(timespec="seconds")

        if ret != 0:
            update_record(
                paper_id,
                status="failed",
                finished_at=finished_iso,
                elapsed_seconds=round(elapsed, 1),
                error=f"subprocess exit code {ret}",
            )
            meta_path.write_text(json.dumps({
                "paper_id": paper_id, "status": "failed",
                "group": group,
                "started_at": started_at_iso, "finished_at": finished_iso,
                "elapsed_seconds": round(elapsed, 1),
                "exit_code": ret,
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.error("[%s] FAILED (exit %s) in %.0fs", paper_id, ret, elapsed)
            return {"paper_id": paper_id, "status": "failed", "error": f"exit {ret}"}

        output_json = find_e2e_output(paper_id, started_real)
        if not output_json:
            update_record(
                paper_id,
                status="failed",
                finished_at=finished_iso,
                elapsed_seconds=round(elapsed, 1),
                error="output JSON not found in QaAgent/",
            )
            logger.error("[%s] no output JSON found", paper_id)
            return {"paper_id": paper_id, "status": "failed", "error": "no output"}

        target = paper_run_dir / "all_questions.json"
        shutil.copy2(output_json, target)
        data = json.loads(target.read_text(encoding="utf-8"))

        meta = {
            "paper_id": paper_id,
            "status": "completed",
            "group": group,
            "started_at": started_at_iso,
            "finished_at": finished_iso,
            "elapsed_seconds": round(elapsed, 1),
            "total_generated": data.get("total_generated"),
            "total_final": data.get("total_final"),
            "total_passed": data.get("total_passed"),
            "total_failed": data.get("total_failed"),
            "source_e2e_output": str(output_json.resolve()),
        }
        meta_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        update_record(
            paper_id,
            status="completed",
            finished_at=finished_iso,
            elapsed_seconds=round(elapsed, 1),
            total_generated=data.get("total_generated"),
            total_final=data.get("total_final"),
            total_passed=data.get("total_passed"),
            total_failed=data.get("total_failed"),
            output_path=str(target.relative_to(BATCH_REVIEW).as_posix()),
        )
        logger.info(
            "[%s] completed in %.0fs  gen=%s  passed=%s",
            paper_id, elapsed,
            data.get("total_generated"), data.get("total_passed"),
        )
        return {"paper_id": paper_id, "status": "completed"}

    except Exception as e:
        elapsed = time.monotonic() - started_mono
        err_msg = f"{type(e).__name__}: {e}"
        update_record(
            paper_id,
            status="failed",
            finished_at=datetime.now().isoformat(timespec="seconds"),
            elapsed_seconds=round(elapsed, 1),
            error=err_msg,
        )
        logger.exception("[%s] unexpected error: %s", paper_id, err_msg)
        return {"paper_id": paper_id, "status": "failed", "error": err_msg}


# ───────────────────────── main entry point ──────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=9, help="number of papers to sample")
    ap.add_argument("--concurrency", type=int, default=3, help="parallel workers")
    ap.add_argument("--seed", type=int, default=42,
                    help="random seed (only used when --tier is omitted)")
    ap.add_argument("--tier", type=str, default=None, choices=["S", "A", "B", "C"],
                    help="select papers from a given tier (paper_tiers.json), "
                         "score-descending order, skipping already-completed")
    ap.add_argument("--group", type=str, default=None,
                    help=f"group label for this batch (default: {DEFAULT_TIER_GROUP} "
                         f"when --tier is used, else {LEGACY_GROUP})")
    ap.add_argument("--retry-failed", action="store_true",
                    help="re-run only papers currently marked failed")
    ap.add_argument("--dry-run", action="store_true",
                    help="show what would run; do not execute")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-7s  %(message)s",
        datefmt="%H:%M:%S",
    )

    # Default group inferred from mode: tier sampling vs random sampling.
    group = args.group or (DEFAULT_TIER_GROUP if args.tier else LEGACY_GROUP)

    cfg = BatchConfig(
        n=args.n,
        concurrency=args.concurrency,
        seed=args.seed,
        retry_failed=args.retry_failed,
        dry_run=args.dry_run,
        tier=args.tier,
        group=group,
    )

    BATCH_REVIEW.mkdir(parents=True, exist_ok=True)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    # One-time migration: tag any existing record without a group as legacy.
    migrated = migrate_legacy_group(LEGACY_GROUP)
    if migrated:
        logger.info("migrated %d existing records to group=%r", migrated, LEGACY_GROUP)

    rec = load_record()
    if rec.get("seed") is None:
        rec["seed"] = cfg.seed
        rec["created_at"] = datetime.now().isoformat(timespec="seconds")
        save_record_atomic(rec)

    if cfg.retry_failed:
        papers = [pid for pid, r in rec["runs"].items()
                  if r.get("status") == "failed"]
        logger.info("retrying %d failed papers: %s", len(papers), papers)
    elif cfg.tier:
        papers = sample_tier_papers(cfg.tier, cfg.n)
        logger.info(
            "tier=%s | group=%s | picked %d papers (fixed order by score desc):",
            cfg.tier, cfg.group, len(papers),
        )
        # Show score for traceability.
        try:
            rank_by_id = {r["paper_id"]: r for r in load_paper_tiers()}
        except (FileNotFoundError, ValueError):
            rank_by_id = {}
        for p in papers:
            r = rank_by_id.get(p)
            if r:
                logger.info("  - [%s score=%.2f] %s", r["tier"], r["score"], p)
            else:
                logger.info("  - %s", p)
    else:
        papers = sample_new_papers(cfg.n, cfg.seed)
        logger.info(
            "random mode | seed=%d | group=%s | sampled %d new papers:",
            cfg.seed, cfg.group, len(papers),
        )
        for p in papers:
            logger.info("  - %s", p)

    if not papers:
        logger.info("nothing to do (tier exhausted or all completed)")
        return 0

    if cfg.dry_run:
        logger.info("dry-run mode: stopping before execution")
        return 0

    logger.info("starting batch with concurrency=%d  group=%s",
                cfg.concurrency, cfg.group)
    logger.info("=" * 70)

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=cfg.concurrency) as ex:
        futures = {ex.submit(run_one_paper, p, cfg.group): p for p in papers}
        for fut in as_completed(futures):
            try:
                results.append(fut.result())
            except Exception as e:
                logger.exception("unexpected error in worker: %s", e)

    logger.info("=" * 70)
    rec = load_record()
    n_done = sum(1 for r in rec["runs"].values() if r.get("status") == "completed")
    n_fail = sum(1 for r in rec["runs"].values() if r.get("status") == "failed")
    by_group: dict[str, int] = {}
    for r in rec["runs"].values():
        if r.get("status") == "completed":
            g = r.get("group", "(no group)")
            by_group[g] = by_group.get(g, 0) + 1
    logger.info("batch complete. cumulative: completed=%d  failed=%d", n_done, n_fail)
    logger.info("by group:")
    for g, cnt in sorted(by_group.items()):
        logger.info("  %s: %d", g, cnt)
    logger.info("record: %s", RECORD_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
