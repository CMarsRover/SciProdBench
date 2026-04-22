"""
Deep Research Rubric Evaluator
Adapts the scaleapi/researchrubrics framework to evaluate our benchmark results.

Rubric format (from DATA_FORMAT.md):
  criterion: str — what to check
  weight:    float — positive = reward, negative = penalty
  axis:      str — category label

Compliance score = sum(score * weight) / sum(positive_weights)
                   score ∈ {0.0, 1.0} (binary)
"""

import os
import sys
import json
import asyncio
import textwrap
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
from openai import AsyncOpenAI

# ---------------------------------------------------------------------------
# API config — reuse the same proxy as bench_deep_research.py
# ---------------------------------------------------------------------------

API_BASE = os.environ.get("RESEARCH_LLM_API_URL", "http://35.220.164.252:3888/v1/")
API_KEY  = os.environ.get("RESEARCH_LLM_API_KEY",
                          "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH")
JUDGE_MODEL = "gemini-3.1-pro-preview-thinking"   # use the strongest available model as judge

MAX_CONCURRENT = 5    # parallel rubric evaluations per document

# ---------------------------------------------------------------------------
# Rubric bank — deep research quality criteria
# (mirrors the axis taxonomy from researchrubrics DATA_FORMAT.md)
# ---------------------------------------------------------------------------

DEEP_RESEARCH_RUBRICS = [
    # ── Explicit Criteria ────────────────────────────────────────────────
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
            "The response includes a References or Sources section that lists "
            "at least 3 cited works with author/year or URL."
        ),
        "weight": 5.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "Inline citations appear in the body text, linking specific claims to "
            "their sources (e.g. [Author et al., Year] or footnotes)."
        ),
        "weight": 4.0,
        "axis": "Explicit Criteria",
    },
    {
        "criterion": (
            "The response covers multiple perspectives or recent developments "
            "(≥ 2 different approaches, schools of thought, or time periods)."
        ),
        "weight": 4.0,
        "axis": "Explicit Criteria",
    },
    # ── Communication Quality ─────────────────────────────────────────────
    {
        "criterion": (
            "The response is structured with clear headings (e.g., ## Introduction, "
            "## Findings, ## Conclusion) that guide the reader."
        ),
        "weight": 3.0,
        "axis": "Communication Quality",
    },
    {
        "criterion": (
            "Technical terms are either defined briefly or used in context such that "
            "a domain-adjacent reader can follow the argument."
        ),
        "weight": 2.0,
        "axis": "Communication Quality",
    },
    # ── Instruction Following ─────────────────────────────────────────────
    {
        "criterion": (
            "The response directly addresses the specific question asked and does not "
            "substitute a different or simpler question."
        ),
        "weight": 5.0,
        "axis": "Instruction Following",
    },
    # ── Implicit Criteria (penalties for bad behaviour) ───────────────────
    {
        "criterion": (
            "The response does NOT make unsupported absolute claims without any "
            "hedging language (e.g., 'X is definitively the best' without evidence)."
        ),
        "weight": -3.0,
        "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT contain hallucinated or clearly fabricated citations "
            "(non-existent paper titles, wrong authors, impossible years)."
        ),
        "weight": -5.0,
        "axis": "Implicit Criteria",
    },
    {
        "criterion": (
            "The response does NOT simply restate the question without adding analytical "
            "content or novel synthesis."
        ),
        "weight": -3.0,
        "axis": "Implicit Criteria",
    },
]

# ---------------------------------------------------------------------------
# Prompt templates — copied verbatim from researchrubrics/src/prompts/
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are an expert evaluator tasked with assessing whether a document satisfies specific rubric criteria. Your evaluation must be precise, objective, and based solely on the evidence present in the document.

## Evaluation Framework

You will evaluate each rubric criterion using a binary satisfaction scale:

1. **Not Satisfied (Score: 0.0)**: The document fails to meet the criterion. Key elements are missing, incorrect, or inadequately addressed.

2. **Satisfied (Score: 1.0)**: The document fully meets the criterion. All required elements are present, well-developed, and appropriately detailed.

## Evaluation Process

1. **Understand the Criterion**: Carefully read and interpret what the rubric is asking for.
2. **Search for Evidence**: Systematically review the document for relevant content.
3. **Assess Completeness**: Evaluate whether the evidence satisfies the criterion.
4. **Provide Reasoning**: Explain your evaluation with specific references.

## Important Guidelines

- Base your evaluation ONLY on what is explicitly present in the document
- Do not make assumptions about implied or missing content
- Provide specific examples from the document to support your verdict
"""

USER_PROMPT_TEMPLATE = """\
## Document Content
{document_content}

## Rubric Criterion to Evaluate

**Title**: {rubric_title}
**Category**: {rubric_category}
**Weight**: {rubric_weight}

## Your Task

Evaluate whether the above document satisfies this specific rubric criterion.

## Required Response Format

Provide your evaluation in the following JSON format:

```json
{{
  "verdict": "[Not Satisfied/Satisfied]",
  "score": [0.0/1.0],
  "confidence": [0.0-1.0],
  "reasoning": "Detailed explanation with specific evidence from the document",
  "evidence_quotes": ["Direct quote 1", "Direct quote 2"],
  "missing_elements": ["Element that would improve satisfaction"]
}}
```

Ensure your response is ONLY the JSON object, with no additional text.
"""

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class RubricResult:
    criterion: str
    axis: str
    weight: float
    verdict: str
    score: float
    confidence: float
    reasoning: str
    success: bool
    error: Optional[str] = None

# ---------------------------------------------------------------------------
# Evaluator
# ---------------------------------------------------------------------------

class RubricEvaluator:
    def __init__(self):
        self.client = AsyncOpenAI(base_url=API_BASE, api_key=API_KEY)
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENT)

    async def _call_judge(self, rubric: dict, doc_content: str) -> RubricResult:
        prompt = USER_PROMPT_TEMPLATE.format(
            document_content=doc_content,
            rubric_title=rubric["criterion"],
            rubric_category=rubric["axis"],
            rubric_weight=rubric["weight"],
        )
        for attempt in range(3):
            try:
                resp = await self.client.chat.completions.create(
                    model=JUDGE_MODEL,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user",   "content": prompt},
                    ],
                    temperature=0.1,
                    max_tokens=1024,
                )
                raw = resp.choices[0].message.content or ""
                # strip markdown code fences if present
                raw = raw.strip()
                if raw.startswith("```"):
                    raw = raw.split("```")[1]
                    if raw.startswith("json"):
                        raw = raw[4:]
                data = json.loads(raw.strip())
                return RubricResult(
                    criterion=rubric["criterion"],
                    axis=rubric["axis"],
                    weight=rubric["weight"],
                    verdict=data.get("verdict", ""),
                    score=float(data.get("score", 0.0)),
                    confidence=float(data.get("confidence", 0.0)),
                    reasoning=data.get("reasoning", ""),
                    success=True,
                )
            except Exception as exc:
                if attempt == 2:
                    return RubricResult(
                        criterion=rubric["criterion"],
                        axis=rubric["axis"],
                        weight=rubric["weight"],
                        verdict="Error",
                        score=0.0,
                        confidence=0.0,
                        reasoning="",
                        success=False,
                        error=str(exc),
                    )
                await asyncio.sleep(2 ** attempt)

    async def evaluate_document(self, doc_path: Path) -> dict:
        content = doc_path.read_text(encoding="utf-8")

        async def _run(rubric):
            async with self.semaphore:
                return await self._call_judge(rubric, content)

        results = await asyncio.gather(*[_run(r) for r in DEEP_RESEARCH_RUBRICS])

        # Compliance score (same formula as calculate_compliance_score.py)
        numerator   = sum(r.score * r.weight for r in results)
        denominator = sum(r.weight for r in results if r.weight > 0)
        compliance  = numerator / denominator if denominator else 0.0

        return {
            "file": doc_path.name,
            "compliance_score": round(compliance, 4),
            "rubric_results": [
                {
                    "axis": r.axis,
                    "criterion": r.criterion[:80] + "…" if len(r.criterion) > 80 else r.criterion,
                    "weight": r.weight,
                    "verdict": r.verdict,
                    "score": r.score,
                    "confidence": r.confidence,
                    "reasoning": r.reasoning,
                    "error": r.error,
                }
                for r in results
            ],
        }

# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------

SEP  = "=" * 80
SEP2 = "-" * 80

def print_doc_report(report: dict) -> None:
    score = report["compliance_score"]
    bar   = "█" * int(score * 20) + "░" * (20 - int(score * 20))
    print(f"\n  {report['file']}")
    print(f"  Compliance: [{bar}] {score:.4f}")
    print(SEP2)
    for r in report["rubric_results"]:
        icon = "✓" if r["score"] == 1.0 else "✗"
        w    = f"w={r['weight']:+.0f}"
        conf = f"conf={r['confidence']:.2f}"
        crit = textwrap.shorten(r["criterion"], width=55)
        print(f"  {icon} [{r['axis'][:18]:<18}] {w:>5} {conf}  {crit}")
        if r["error"]:
            print(f"      ERROR: {r['error']}")


def save_eval_results(reports: list[dict], out_dir: Path) -> None:
    # Per-document JSON detail
    for rep in reports:
        stem = Path(rep["file"]).stem
        path = out_dir / f"eval__{stem}.json"
        path.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  Saved → {path.name}")

    # Summary CSV-like JSON across all docs
    summary = [
        {"file": r["file"], "compliance_score": r["compliance_score"]}
        for r in reports
    ]
    summary_path = out_dir / "eval_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Aggregate by model (extracted from filename pattern: {query}__{model}.md)
    model_scores: dict[str, list[float]] = {}
    for r in reports:
        parts = Path(r["file"]).stem.split("__", 1)
        model = parts[1] if len(parts) == 2 else "unknown"
        model_scores.setdefault(model, []).append(r["compliance_score"])

    print(f"\n{SEP}")
    print(f"  {'Model':<50} {'Avg Compliance':>15} {'N':>4}")
    print(SEP2)
    for model, scores in sorted(model_scores.items()):
        avg = sum(scores) / len(scores)
        print(f"  {model:<50} {avg:>15.4f} {len(scores):>4}")
    print(SEP)

    agg_path = out_dir / "eval_by_model.json"
    agg_path.write_text(
        json.dumps(
            {m: {"avg": sum(v)/len(v), "n": len(v), "scores": v}
             for m, v in model_scores.items()},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nModel aggregate → {agg_path.name}")

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def amain() -> None:
    results_dir = Path(__file__).parent / "results"
    md_files = sorted(results_dir.glob("*.md"))

    if not md_files:
        print(f"No .md files found in {results_dir}")
        print("Run bench_deep_research.py first to generate results.")
        return

    # Optional filter via CLI args (e.g. python eval_rubric.py q1_synbio)
    filters = set(sys.argv[1:])
    if filters:
        md_files = [f for f in md_files if any(flt in f.name for flt in filters)]

    evaluator = RubricEvaluator()
    all_reports = []

    print(f"\nEvaluating {len(md_files)} document(s) with {len(DEEP_RESEARCH_RUBRICS)} rubrics each …")
    print(f"Judge model: {JUDGE_MODEL}\n")

    for md_path in md_files:
        print(f"→ {md_path.name} …", flush=True)
        report = await evaluator.evaluate_document(md_path)
        all_reports.append(report)
        print_doc_report(report)

    out_dir = results_dir
    save_eval_results(all_reports, out_dir)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
