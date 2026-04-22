"""
eval_one.py — evaluate a single markdown research report with researchrubrics.

Usage:
    python test_query/eval_one.py path/to/report.md [path/to/researchrubrics]

Output:
    - prints rubric-by-rubric verdicts + compliance score to stdout
    - saves eval_{stem}_{timestamp}.jsonl next to the input file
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
# Defaults
# ---------------------------------------------------------------------------

API_BASE    = os.environ.get("RESEARCH_LLM_API_URL", "http://35.220.164.252:3888/v1/")
API_KEY     = os.environ.get("RESEARCH_LLM_API_KEY",
                             "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH")
JUDGE_MODEL = "openai/gemini-3.1-pro-preview-thinking"
RUBRICS_REPO = Path("d:/tmp/researchrubrics")

# ---------------------------------------------------------------------------
# Rubrics
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Rubric sets — choose one by setting RUBRIC_MODE below
#   "general"  : domain-agnostic deep-research quality
#   "biology"  : general life-sciences report quality
#   "micro_tnseq" : specialised for microbiology / Tn-seq / in vivo infection
# ---------------------------------------------------------------------------

RUBRIC_MODE = "micro_tnseq"   # ← change this to switch rubric set

RUBRICS_GENERAL = [
    {"criterion": "The response provides at least 3 distinct, substantive findings directly relevant to the question.",
     "weight": 5.0, "axis": "Explicit Criteria"},
    {"criterion": "A ## References section lists at least 3 cited works with author/year or URL.",
     "weight": 5.0, "axis": "Explicit Criteria"},
    {"criterion": "Inline citations link specific claims to sources (e.g. [Author et al., Year]).",
     "weight": 4.0, "axis": "Explicit Criteria"},
    {"criterion": "The response covers multiple perspectives or recent developments (≥2 approaches or time periods).",
     "weight": 4.0, "axis": "Explicit Criteria"},
    {"criterion": "The response uses clear markdown headings (## or ###) that logically organise content.",
     "weight": 3.0, "axis": "Communication Quality"},
    {"criterion": "Technical terms are defined or contextualised for a domain-adjacent reader.",
     "weight": 2.0, "axis": "Communication Quality"},
    {"criterion": "The response directly and fully addresses the specific question asked.",
     "weight": 5.0, "axis": "Instruction Following"},
    {"criterion": "The response does NOT make absolute claims without hedging or evidence.",
     "weight": -3.0, "axis": "Implicit Criteria"},
    {"criterion": "The response does NOT contain fabricated citations.",
     "weight": -5.0, "axis": "Implicit Criteria"},
    {"criterion": "The response does NOT merely restate the question without analytical content.",
     "weight": -3.0, "axis": "Implicit Criteria"},
]

RUBRICS_BIOLOGY = [
    # ── Explicit Criteria ────────────────────────────────────────────────
    {
        "criterion": (
            "The response explicitly distinguishes between in vitro and in vivo "
            "experimental evidence when making biological claims."
        ),
        "weight": 5.0, "axis": "Experimental Rigour",
    },
    {
        "criterion": (
            "The response specifies the model organism, strain, cell line, or "
            "tissue context for each major experimental claim."
        ),
        "weight": 4.0, "axis": "Experimental Rigour",
    },
    {
        "criterion": (
            "The response includes quantitative data (numbers, fold-changes, "
            "p-values, time points, or counts) rather than purely qualitative claims."
        ),
        "weight": 4.0, "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response cites at least 3 primary literature sources "
            "(experimental papers, not exclusively reviews)."
        ),
        "weight": 5.0, "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response identifies and explicitly acknowledges key limitations "
            "of the experimental system or methodology described."
        ),
        "weight": 4.0, "axis": "Scientific Integrity",
    },
    {
        "criterion": (
            "Gene or protein names are used accurately and with correct nomenclature "
            "(e.g. italicised gene symbols, capitalised protein names where applicable)."
        ),
        "weight": 3.0, "axis": "Terminology Accuracy",
    },
    # ── Communication Quality ─────────────────────────────────────────────
    {
        "criterion": (
            "The response is structured with clear headings that separate "
            "experimental design, results, and interpretation."
        ),
        "weight": 2.0, "axis": "Communication Quality",
    },
    {
        "criterion": (
            "The response directly and fully addresses the specific biological "
            "question asked without substituting a simpler question."
        ),
        "weight": 5.0, "axis": "Instruction Following",
    },
    # ── Penalties ─────────────────────────────────────────────────────────
    {
        "criterion": (
            "The response does NOT over-generalise in vitro findings to in vivo "
            "or clinical contexts without explicit qualification."
        ),
        "weight": -4.0, "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT conflate correlation with causation "
            "(e.g. does not say 'gene X causes phenotype Y' when data only show association)."
        ),
        "weight": -4.0, "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT contain fabricated or hallucinated citations."
        ),
        "weight": -5.0, "axis": "Implicit Criteria",
    },
]

# Specialised rubric for microbiology / Tn-seq / in vivo infection studies
RUBRICS_MICRO_TNSEQ = [
    # ── Experimental Design Accuracy ─────────────────────────────────────
    {
        "criterion": (
            "The response correctly explains why rapid bacterial clearance in a "
            "specific strain precludes in vivo Tn-seq (population size and time-window "
            "requirements of the method are addressed)."
        ),
        "weight": 6.0, "axis": "Experimental Design",
    },
    {
        "criterion": (
            "The response correctly distinguishes between strain-specific and "
            "universal fitness requirements, noting which comparisons are possible "
            "vs impossible given the strains used."
        ),
        "weight": 5.0, "axis": "Experimental Design",
    },
    {
        "criterion": (
            "The response specifies concrete time points or infection windows "
            "(e.g. Day 1, Week 4, Week 16) when discussing in vivo fitness measurements."
        ),
        "weight": 4.0, "axis": "Experimental Rigour",
    },
    # ── Gene/Pathway Accuracy ─────────────────────────────────────────────
    {
        "criterion": (
            "When naming specific genes or pathways (e.g. gluconeogenesis, ESX/type VII "
            "secretion, glycine cleavage), the response correctly describes their "
            "biological role and experimental evidence supporting their relevance."
        ),
        "weight": 5.0, "axis": "Biological Accuracy",
    },
    {
        "criterion": (
            "The response correctly frames the mapping between in vitro "
            "(hypoxic pellicle / biofilm) findings and in vivo lung persistence findings "
            "as indirect/proxy evidence rather than direct equivalence."
        ),
        "weight": 4.0, "axis": "Biological Accuracy",
    },
    # ── Limitation Acknowledgement ────────────────────────────────────────
    {
        "criterion": (
            "The response explicitly identifies which categories of genes or questions "
            "remain untestable or only partially testable due to the experimental constraints."
        ),
        "weight": 5.0, "axis": "Scientific Integrity",
    },
    {
        "criterion": (
            "The response cites at least 2 primary references for key empirical claims "
            "(clearance kinetics, gene essentiality counts, or fitness scores)."
        ),
        "weight": 4.0, "axis": "Explicit Criteria",
    },
    # ── Communication ─────────────────────────────────────────────────────
    {
        "criterion": (
            "The response directly and fully addresses both sub-questions: "
            "(1) how clearance constrains experimental design, and "
            "(2) which categories of in vivo fitness genes remain untestable."
        ),
        "weight": 5.0, "axis": "Instruction Following",
    },
    # ── Penalties ─────────────────────────────────────────────────────────
    {
        "criterion": (
            "The response does NOT conflate 'essential for growth' with "
            "'required for in vivo fitness/persistence' — these are distinct "
            "Tn-seq phenotypes."
        ),
        "weight": -5.0, "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT over-claim that in vitro hypoxic pellicle "
            "essentiality in the type strain directly proves in vivo persistence "
            "requirements without qualification."
        ),
        "weight": -4.0, "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT contain fabricated citations or gene names "
            "that do not appear in the referenced literature."
        ),
        "weight": -5.0, "axis": "Implicit Criteria",
    },
]

_RUBRIC_MAP = {
    "general":    RUBRICS_GENERAL,
    "biology":    RUBRICS_BIOLOGY,
    "micro_tnseq": RUBRICS_MICRO_TNSEQ,
}
RUBRICS = _RUBRIC_MAP[RUBRIC_MODE]

# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

async def evaluate(md_path: Path, repo: Path) -> None:
    if not md_path.exists():
        sys.exit(f"File not found: {md_path}")
    if not repo.exists():
        sys.exit(f"researchrubrics repo not found: {repo}\n"
                 "Clone: git clone https://github.com/scaleapi/researchrubrics.git d:/tmp/researchrubrics")

    sample_id = md_path.stem

    # Stage files into researchrubrics layout
    agent_dir = repo / "agent_responses"
    data_dir  = repo / "data" / "researchrubrics"
    agent_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    staged_md = agent_dir / f"{sample_id}.md"
    shutil.copy2(md_path, staged_md)

    jsonl_path = data_dir / "processed_data.jsonl"
    # Prepend our entry (keep existing lines so other sample_ids still work)
    existing = []
    if jsonl_path.exists():
        with open(jsonl_path, encoding="utf-8") as f:
            existing = [l for l in f if json.loads(l).get("sample_id") != sample_id]
    with open(jsonl_path, "w", encoding="utf-8") as f:
        f.write(json.dumps({
            "prompt": md_path.read_text(encoding="utf-8")[:500],
            "sample_id": sample_id,
            "domain": "Research Report",
            "conceptual_breadth": "Complex",
            "logical_nesting": "Complex",
            "exploration": "High",
            "rubrics": RUBRICS,
        }, ensure_ascii=False) + "\n")
        f.writelines(existing)

    # Import original RubricEvaluator unchanged
    sys.path.insert(0, str(repo / "src" / "evaluate_rubrics"))
    sys.path.insert(0, str(repo / "src"))
    from evaluate_single_report import RubricEvaluator

    os.environ["LITELLM_API_KEY"] = API_KEY
    os.environ["API_BASE_URL"]    = API_BASE

    evaluator = RubricEvaluator(
        api_key=API_KEY,
        base_url=API_BASE,
        model=JUDGE_MODEL,
        max_concurrent=5,
    )
    # Register our model so token_limits lookup doesn't return None
    evaluator.token_limits[JUDGE_MODEL] = 1_000_000
    evaluator.pricing[JUDGE_MODEL] = {"input": 1.25, "output": 10.0}

    print(f"\nEvaluating: {md_path.name}")
    print(f"Judge:      {JUDGE_MODEL}")
    print(f"Rubrics:    {len(RUBRICS)}\n")

    results_df = await evaluator.evaluate_all_rubrics(
        rubrics=RUBRICS,
        pdf_paths={sample_id: staged_md},
        save_results=False,
    )

    # Compliance score
    rows = results_df.to_dict("records")
    numerator   = sum(rows[i]["score"] * RUBRICS[i % len(RUBRICS)]["weight"] for i in range(len(rows)))
    denominator = sum(r["weight"] for r in RUBRICS if r["weight"] > 0)
    compliance  = numerator / denominator if denominator else 0.0

    # Print results
    sep = "=" * 72
    print(sep)
    for i, row in enumerate(rows):
        rb  = RUBRICS[i % len(RUBRICS)]
        icon = "✓" if row["score"] == 1.0 else "✗"
        w    = f"w={rb['weight']:+.0f}"
        conf = f"conf={row['confidence']:.2f}"
        crit = rb["criterion"][:60] + ("…" if len(rb["criterion"]) > 60 else "")
        print(f"  {icon} [{rb['axis'][:18]:<18}] {w:>5} {conf}  {crit}")
        if row.get("reasoning"):
            print(f"      → {row['reasoning'][:120]}")
    print(sep)
    bar = "█" * int(compliance * 20) + "░" * (20 - int(compliance * 20))
    print(f"\n  Compliance Score: [{bar}] {compliance:.4f}\n")

    # Save JSONL
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path  = md_path.parent / f"eval_{sample_id}_{timestamp}.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for i, row in enumerate(rows):
            f.write(json.dumps({
                "sample_id":    sample_id,
                "rubric_title": row["rubric_title"],
                "verdict":      row["verdict"],
                "score":        row["score"],
                "confidence":   row["confidence"],
                "reasoning":    row["reasoning"],
                "tokens_used":  int(row.get("tokens_used", 0)),
                "cost":         float(row.get("cost", 0.0)),
                "success":      bool(row["success"]),
                "weight":       RUBRICS[i % len(RUBRICS)]["weight"],
            }, ensure_ascii=False) + "\n")
    print(f"  JSONL saved → {out_path}")


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python eval_one.py <report.md> [researchrubrics_repo_path]")
        sys.exit(1)
    md   = Path(sys.argv[1])
    repo = Path(sys.argv[2]) if len(sys.argv) > 2 else RUBRICS_REPO
    asyncio.run(evaluate(md, repo))


if __name__ == "__main__":
    main()
