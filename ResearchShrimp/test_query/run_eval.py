"""
run_eval.py — runner that uses the original scaleapi/researchrubrics evaluator
unchanged, pointing it at our OpenAI-compatible proxy.

Pipeline:
  1. Read test_query/results/*.md (outputs of bench_deep_research.py)
  2. Build processed_data.jsonl in the format researchrubrics expects
  3. Stage .md files into researchrubrics/agent_responses/
  4. Instantiate the original RubricEvaluator with our proxy config
  5. Call evaluate_all_rubrics() → JSONL → calculate_compliance_score

Usage:
  python test_query/run_eval.py [optional: path/to/researchrubrics]
"""

import os
import sys
import json
import shutil
import asyncio
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT   = Path(__file__).parent.parent
TEST_DIR    = Path(__file__).parent
RESULTS_DIR = TEST_DIR / "results"

# researchrubrics repo — default to d:/tmp/researchrubrics; override via CLI
RUBRICS_REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("d:/tmp/researchrubrics")

# ---------------------------------------------------------------------------
# API config — same proxy as bench_deep_research.py
# LiteLLM uses "openai/<model>" to route through any OpenAI-compatible endpoint
# ---------------------------------------------------------------------------

API_BASE  = os.environ.get("RESEARCH_LLM_API_URL", "http://35.220.164.252:3888/v1/")
API_KEY   = os.environ.get("RESEARCH_LLM_API_KEY",
                           "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH")
# "openai/" prefix tells LiteLLM to use the OpenAI provider at API_BASE
JUDGE_MODEL = "openai/gemini-3.1-pro-preview-thinking"

# ---------------------------------------------------------------------------
# Rubric bank  (same format as researchrubrics DATA_FORMAT.md)
# ---------------------------------------------------------------------------

RUBRICS = [
    {
        "criterion": (
            "The response provides at least 3 distinct, substantive findings or "
            "conclusions directly relevant to the question."
        ),
        "weight": 5.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response includes a ## References or ## Sources section that lists "
            "at least 3 cited works with author/year or URL."
        ),
        "weight": 5.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "Inline citations appear in the body text, linking specific claims to "
            "their sources (e.g. [Author et al., Year] or numbered footnotes)."
        ),
        "weight": 4.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response covers multiple perspectives or recent developments "
            "(at least 2 different approaches, schools of thought, or time periods)."
        ),
        "weight": 4.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response is structured with clear markdown headings (## or ###) "
            "that logically organise the content."
        ),
        "weight": 3.0,
        "axis": "Communication Quality",
    },
    {
        "criterion": (
            "Technical or domain-specific terms are defined or contextualised so "
            "that a domain-adjacent reader can follow the argument."
        ),
        "weight": 2.0,
        "axis": "Communication Quality",
    },
    {
        "criterion": (
            "The response directly and fully addresses the specific question asked; "
            "it does not substitute a different or simpler question."
        ),
        "weight": 5.0,
        "axis": "Instruction Following",
    },
    # Penalties (negative weight)
    {
        "criterion": (
            "The response does NOT make unsupported absolute claims without any "
            "hedging language (e.g. 'X is definitively the best' without evidence)."
        ),
        "weight": -3.0,
        "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT contain hallucinated or clearly fabricated "
            "citations (non-existent paper titles, wrong authors, impossible dates)."
        ),
        "weight": -5.0,
        "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT merely restate the question without adding "
            "analytical content or novel synthesis."
        ),
        "weight": -3.0,
        "axis": "Implicit Criteria",
    },
]

# ---------------------------------------------------------------------------
# Stage data into researchrubrics directory layout
# ---------------------------------------------------------------------------

def stage_data(md_files: list[Path]) -> tuple[Path, dict[str, str]]:
    """
    Copy .md files into researchrubrics/agent_responses/{sample_id}.md and
    write a processed_data.jsonl that maps sample_id → rubrics.

    Returns (agent_responses_dir, sample_id→original_filename mapping).
    """
    agent_dir  = RUBRICS_REPO / "agent_responses"
    data_dir   = RUBRICS_REPO / "data" / "researchrubrics"
    agent_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    jsonl_path = data_dir / "processed_data.jsonl"
    id_map: dict[str, str] = {}

    with open(jsonl_path, "w", encoding="utf-8") as jf:
        for md in md_files:
            # sample_id = stem of the original file (query__model)
            sample_id = md.stem
            dest = agent_dir / f"{sample_id}.md"
            shutil.copy2(md, dest)

            # Extract the question from the markdown file header
            text = md.read_text(encoding="utf-8")
            prompt = ""
            for line in text.splitlines():
                if line.startswith("**Question:**"):
                    prompt = line.replace("**Question:**", "").strip()
                    break
                if line.startswith("> "):
                    prompt = line[2:].strip()
                    break

            entry = {
                "prompt":              prompt,
                "sample_id":           sample_id,
                "domain":              "Deep Research Benchmark",
                "conceptual_breadth":  "Complex",
                "logical_nesting":     "Complex",
                "exploration":         "High",
                "rubrics":             RUBRICS,
            }
            jf.write(json.dumps(entry, ensure_ascii=False) + "\n")
            id_map[sample_id] = md.name

    print(f"Staged {len(md_files)} files → {agent_dir}")
    print(f"Written processed_data.jsonl → {jsonl_path}")
    return agent_dir, id_map

# ---------------------------------------------------------------------------
# Compliance scoring  (mirrors calculate_compliance_score.py exactly)
# ---------------------------------------------------------------------------

def compliance_from_jsonl(jsonl_path: Path) -> dict[str, float]:
    sample_results: dict[str, list] = defaultdict(list)
    with open(jsonl_path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            sample_results[r["sample_id"]].append(r)

    scores: dict[str, float] = {}
    for sid, results in sample_results.items():
        numerator   = sum(r["score"] * r["weight"] for r in results)
        denominator = sum(r["weight"] for r in results if r["weight"] > 0)
        scores[sid] = numerator / denominator if denominator else 0.0
    return scores

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def amain() -> None:
    if not RUBRICS_REPO.exists():
        print(f"ERROR: researchrubrics repo not found at {RUBRICS_REPO}")
        print("Clone it first:  git clone https://github.com/scaleapi/researchrubrics.git d:/tmp/researchrubrics")
        sys.exit(1)

    md_files = sorted(RESULTS_DIR.glob("*.md"))
    if not md_files:
        print(f"No .md files in {RESULTS_DIR} — run bench_deep_research.py first.")
        sys.exit(1)

    # Stage files + build processed_data.jsonl
    agent_dir, id_map = stage_data(md_files)

    # Add researchrubrics/src to path so we can import original code
    sys.path.insert(0, str(RUBRICS_REPO / "src" / "evaluate_rubrics"))
    sys.path.insert(0, str(RUBRICS_REPO / "src"))

    from evaluate_single_report import RubricEvaluator  # original, unmodified

    # Point LiteLLM at our proxy via env vars (read inside RubricEvaluator.__init__)
    os.environ["LITELLM_API_KEY"] = API_KEY
    os.environ["API_BASE_URL"]    = API_BASE

    # Instantiate original evaluator with our model + proxy
    evaluator = RubricEvaluator(
        api_key=API_KEY,
        base_url=API_BASE,
        model=JUDGE_MODEL,
        max_concurrent=5,
    )

    # Load rubrics file
    rubrics_jsonl = RUBRICS_REPO / "data" / "researchrubrics" / "processed_data.jsonl"
    tasks: dict[str, list] = {}
    with open(rubrics_jsonl, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            tasks[d["sample_id"]] = d["rubrics"]

    # Output file
    RESULTS_DIR.mkdir(exist_ok=True)
    timestamp   = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_jsonl   = RESULTS_DIR / f"eval_{timestamp}.jsonl"

    all_rows: list[dict] = []

    for md in md_files:
        sample_id = md.stem
        rubrics   = tasks.get(sample_id, RUBRICS)
        print(f"\n→ {sample_id} ({len(rubrics)} rubrics) …", flush=True)

        # evaluate_all_rubrics expects {sample_id: Path}
        results_df = await evaluator.evaluate_all_rubrics(
            rubrics=rubrics,
            pdf_paths={sample_id: agent_dir / f"{sample_id}.md"},
            save_results=False,
        )

        for i, row in results_df.iterrows():
            entry = {
                "sample_id":    sample_id,
                "rubric_title": row["rubric_title"],
                "verdict":      row["verdict"],
                "score":        row["score"],
                "confidence":   row["confidence"],
                "reasoning":    row["reasoning"],
                "tokens_used":  int(row.get("tokens_used", 0)),
                "cost":         float(row.get("cost", 0.0)),
                "success":      bool(row["success"]),
                "weight":       rubrics[i % len(rubrics)]["weight"],
            }
            all_rows.append(entry)

    # Write unified JSONL
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for row in all_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"\nEval JSONL → {out_jsonl}")

    # Calculate compliance scores (original formula)
    scores = compliance_from_jsonl(out_jsonl)

    # Aggregate by model (filename pattern: {query}__{model})
    model_scores: dict[str, list[float]] = defaultdict(list)
    for sid, score in scores.items():
        model = sid.split("__", 1)[1] if "__" in sid else sid
        model_scores[model].append(score)

    sep = "=" * 70
    print(f"\n{sep}")
    print("  COMPLIANCE SCORES BY MODEL")
    print(sep)
    for model, vals in sorted(model_scores.items()):
        avg = sum(vals) / len(vals)
        bar = "█" * int(avg * 20) + "░" * (20 - int(avg * 20))
        print(f"  {model}")
        print(f"    [{bar}] {avg:.4f}  (n={len(vals)})")
    print(sep)

    # Save model summary
    summary_path = RESULTS_DIR / "eval_by_model.json"
    summary_path.write_text(
        json.dumps(
            {m: {"avg": sum(v)/len(v), "n": len(v), "scores": v}
             for m, v in model_scores.items()},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Model summary → {summary_path}")


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
