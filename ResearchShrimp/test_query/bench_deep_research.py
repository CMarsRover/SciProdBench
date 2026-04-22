"""
Deep Research Model Benchmark — RESEARCHRUBRICS evaluation framework.

Implements the 6-axis rubric from:
  "RESEARCHRUBRICS: A Benchmark of Prompts and Rubrics For Evaluating Deep Research Agents"
  Sharma et al., Scale AI, 2025.

Evaluation axes (Eq. 1 from paper):
  Sk = Σ(w_ri * m_ri) / Σ(w_ri>0)
  m_ri ∈ {1.0 Satisfied, 0.5 Partially, 0.0 Not Satisfied}

Models under test:
  1. gemini-3.1-pro-preview-thinking  — Gemini 3.1 Pro w/ Thinking + native search
  2. qwen-plus-latest                 — Tongyi Qianwen Deep Researcher (open-source rep.)
  3. TODO: Maromi/Maromide            — Chen Tianqiao team model (API availability TBD)
"""

import os
import re
import sys
import time
import json
import textwrap
from dataclasses import dataclass, asdict
from typing import Optional

from openai import OpenAI

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

API_BASE = os.environ.get("RESEARCH_LLM_API_URL", "http://35.220.164.252:3888/v1/")
API_KEY  = os.environ.get("RESEARCH_LLM_API_KEY",
                          "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH")

MODELS = [
    {
        "id":   "gemini-3.1-pro-preview-thinking",
        "name": "Gemini 3.1 Pro (Thinking + Search)",
        "extra_body": {"google_search_retrieval": True},
    },
    {
        "id":   "qwen-plus-latest",
        "name": "Qwen Deep Researcher",
        "extra_body": {},
    },
    # Uncomment once Maromi/Maromide API is confirmed:
    # {
    #     "id":   "maromi-research-v1",
    #     "name": "Maromi/Maromide (Chen Tianqiao team)",
    #     "extra_body": {},
    # },
]

# Judge model — Gemini-2.5-Pro achieves highest human alignment (0.76 F1 binary)
# per Table 6; using thinking variant available on this proxy.
JUDGE_MODEL = "gemini-3.1-pro-preview-thinking"

QUERIES = [
    {
        "id": "q_bio",
        "domain": "Biology",
        "question": (
            "How does the rapid clearance of the type strain ATCC13950 from mouse lungs within four weeks constrain the design of the intratracheal Tn mutant library infection experiment using M. intracellulare 198 or 27, and what kinds of in vivo fitness genes might therefore remain untestable in this system?"  # ← 把你的 prompt 填在这里
        ),
    },
]

# ---------------------------------------------------------------------------
# RESEARCHRUBRICS — 6-axis rubric (Table 3 from paper)
# Weights follow paper convention: ±4/5 = mandatory, ±1–3 = optional
# ---------------------------------------------------------------------------

RUBRIC_AXES = [
    {
        "axis": "explicit_requirements",
        "label": "Explicit Requirements",
        "criteria": [
            {"id": "E1", "weight": 4,  "text": "The answer addresses every sub-question or deliverable explicitly asked in the prompt."},
            {"id": "E2", "weight": 4,  "text": "Key claims are factually correct and not contradicted by mainstream scientific consensus."},
            {"id": "E3", "weight": -4, "text": "The answer contains factually incorrect statements or misattributions (penalise)."},
        ],
    },
    {
        "axis": "implicit_requirements",
        "label": "Implicit Requirements",
        "criteria": [
            {"id": "I1", "weight": 3,  "text": "The answer covers background context a well-informed reader would expect, even if not explicitly requested."},
            {"id": "I2", "weight": 2,  "text": "Limitations, caveats, or open questions are mentioned where relevant."},
            {"id": "I3", "weight": 2,  "text": "Counter-arguments or alternative perspectives are considered."},
            {"id": "I4", "weight": -2, "text": "Important implicit expectations are entirely missing without justification (penalise)."},
        ],
    },
    {
        "axis": "synthesis",
        "label": "Synthesis of Information",
        "criteria": [
            {"id": "S1", "weight": 4,  "text": "The answer integrates findings from multiple sources/sub-topics into coherent arguments rather than listing isolated facts."},
            {"id": "S2", "weight": 3,  "text": "Overarching trends, patterns, or causal mechanisms are identified and explained."},
            {"id": "S3", "weight": 2,  "text": "Conflicting findings are reconciled or their tension is explicitly acknowledged."},
            {"id": "S4", "weight": -3, "text": "The answer is a flat enumeration with no cross-source integration (penalise)."},
        ],
    },
    {
        "axis": "references",
        "label": "References & Citation Quality",
        "criteria": [
            {"id": "R1", "weight": 3,  "text": "Specific papers, datasets, or authoritative sources are cited for key factual claims."},
            {"id": "R2", "weight": 3,  "text": "Each citation is linked to the specific claim it supports (not appended as a generic list)."},
            {"id": "R3", "weight": 2,  "text": "A dedicated References section is present and formatted consistently."},
            {"id": "R4", "weight": -3, "text": "Citations are fabricated, unverifiable, or clearly hallucinated (penalise)."},
        ],
    },
    {
        "axis": "communication",
        "label": "Communication Quality",
        "criteria": [
            {"id": "C1", "weight": 2,  "text": "The answer is logically structured with clear headings and a coherent flow."},
            {"id": "C2", "weight": 2,  "text": "Technical depth is appropriate for a research-literate audience."},
            {"id": "C3", "weight": -1, "text": "The answer contains excessive repetition, padding, or off-topic tangents (penalise)."},
        ],
    },
    {
        "axis": "instruction_following",
        "label": "Instruction Following",
        "criteria": [
            {"id": "F1", "weight": 4,  "text": "The answer follows all explicit formatting or structural instructions (e.g., headings, bullet points, references section)."},
            {"id": "F2", "weight": 3,  "text": "Response length is appropriate — comprehensive without gratuitous padding."},
        ],
    },
]

# Flat list for iteration
ALL_CRITERIA = [c for ax in RUBRIC_AXES for c in ax["criteria"]]

# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

VERDICT_SCORE = {"satisfied": 1.0, "partially": 0.5, "not_satisfied": 0.0}


@dataclass
class CriterionResult:
    criterion_id: str
    weight: int
    verdict: str          # "satisfied" | "partially" | "not_satisfied"
    score: float          # weight * verdict_score
    reasoning: str


@dataclass
class RubricScore:
    axis_scores: dict[str, float]   # axis -> normalised score [0,1]
    overall: float                   # Sk from Eq. 1
    criterion_results: list[CriterionResult]

    def to_dict(self) -> dict:
        return {
            "axis_scores": self.axis_scores,
            "overall": self.overall,
            "criterion_results": [asdict(cr) for cr in self.criterion_results],
        }


@dataclass
class Result:
    model_id: str
    model_name: str
    query_id: str
    question: str
    domain: str
    answer: str = ""
    elapsed_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    error: Optional[str] = None
    rubric: Optional[RubricScore] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["rubric"] = self.rubric.to_dict() if self.rubric else None
        return d


# ---------------------------------------------------------------------------
# LLM-as-Judge evaluation (binary grading achieves ~0.76 F1 per Table 6;
# we implement ternary for partial-credit scoring as in Eq. 1)
# ---------------------------------------------------------------------------

_JUDGE_SYSTEM = (
    "You are a rigorous research quality evaluator. "
    "You will be given a research question and a model's answer. "
    "For each rubric criterion, output a ternary verdict: "
    "\"satisfied\", \"partially\", or \"not_satisfied\", plus a one-sentence reason. "
    "Return ONLY valid JSON matching the schema described in the user message. "
    "Do not add any text outside the JSON object."
)

def _build_judge_prompt(question: str, answer: str) -> str:
    criteria_block = "\n".join(
        f'  {{"id": "{c["id"]}", "weight": {c["weight"]}, '
        f'"criterion": "{c["text"]}"}}'
        for c in ALL_CRITERIA
    )
    return f"""\
## Research Question
{question}

## Model Answer
{answer[:12000]}{"... [truncated]" if len(answer) > 12000 else ""}

## Rubric Criteria
[
{criteria_block}
]

## Instructions
Evaluate the model answer against each criterion above.
Return a JSON object with this exact schema:
{{
  "evaluations": [
    {{
      "id": "<criterion_id>",
      "verdict": "satisfied" | "partially" | "not_satisfied",
      "reason": "<one sentence>"
    }},
    ...
  ]
}}
Include one entry per criterion in the same order as listed.
"""


def evaluate_with_rubric(client: OpenAI, result: Result) -> RubricScore:
    if result.error or not result.answer:
        # Unevaluable — everything is not_satisfied
        crs = [
            CriterionResult(c["id"], c["weight"], "not_satisfied", 0.0, "No answer produced.")
            for c in ALL_CRITERIA
        ]
        return _compute_score(crs)

    prompt = _build_judge_prompt(result.question, result.answer)
    try:
        resp = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[
                {"role": "system", "content": _JUDGE_SYSTEM},
                {"role": "user",   "content": prompt},
            ],
            temperature=0.0,
            max_tokens=2048,
        )
        raw = resp.choices[0].message.content or ""
        # Strip markdown code fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw.strip())
        raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        evals: dict[str, dict] = {e["id"]: e for e in data["evaluations"]}
    except Exception as exc:
        # Fallback: mark all as partially to avoid silent zero-scores
        crs = [
            CriterionResult(c["id"], c["weight"], "partially", 0.0,
                            f"Judge error: {exc}")
            for c in ALL_CRITERIA
        ]
        return _compute_score(crs)

    crs = []
    for c in ALL_CRITERIA:
        e = evals.get(c["id"], {})
        verdict = e.get("verdict", "not_satisfied")
        if verdict not in VERDICT_SCORE:
            verdict = "not_satisfied"
        vs = VERDICT_SCORE[verdict]
        contribution = c["weight"] * vs
        crs.append(CriterionResult(
            criterion_id=c["id"],
            weight=c["weight"],
            verdict=verdict,
            score=contribution,
            reasoning=e.get("reason", ""),
        ))
    return _compute_score(crs)


def _compute_score(crs: list[CriterionResult]) -> RubricScore:
    # Eq. 1: Sk = Σ(w * m) / Σ(w for w > 0)
    pos_weight_sum = sum(c["weight"] for c in ALL_CRITERIA if c["weight"] > 0)
    weighted_sum   = sum(cr.score for cr in crs)
    overall = max(0.0, weighted_sum / pos_weight_sum) if pos_weight_sum else 0.0

    # Per-axis normalised scores
    axis_scores: dict[str, float] = {}
    cr_map = {cr.criterion_id: cr for cr in crs}
    for ax in RUBRIC_AXES:
        ax_pos = sum(c["weight"] for c in ax["criteria"] if c["weight"] > 0)
        ax_sum = sum(cr_map[c["id"]].score for c in ax["criteria"])
        axis_scores[ax["axis"]] = max(0.0, ax_sum / ax_pos) if ax_pos else 0.0

    return RubricScore(axis_scores=axis_scores, overall=overall,
                       criterion_results=crs)


# ---------------------------------------------------------------------------
# Core query runner
# ---------------------------------------------------------------------------

def run_query(client: OpenAI, model_cfg: dict, query: dict) -> Result:
    result = Result(
        model_id=model_cfg["id"],
        model_name=model_cfg["name"],
        query_id=query["id"],
        question=query["question"],
        domain=query["domain"],
    )

    system_prompt = (
        "You are an expert research assistant performing deep research. "
        "Requirements:\n"
        "1. Structure your answer with clear markdown headings (##, ###).\n"
        "2. Enumerate key findings with bullet points.\n"
        "3. After every factual claim, cite a source inline as [Author et al., Year] "
        "or [Source Name, Year].\n"
        "4. End with a ## References section listing all cited works in full.\n"
        "5. Reason step by step before drawing conclusions.\n"
        "Do NOT omit the References section."
    )

    t0 = time.time()
    try:
        resp = client.chat.completions.create(
            model=model_cfg["id"],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": query["question"]},
            ],
            temperature=0.3,
            max_tokens=4096,
            extra_body=model_cfg.get("extra_body") or {},
        )
        result.elapsed_s     = time.time() - t0
        result.answer        = resp.choices[0].message.content or ""
        result.input_tokens  = getattr(resp.usage, "prompt_tokens",     0) or 0
        result.output_tokens = getattr(resp.usage, "completion_tokens", 0) or 0
    except Exception as exc:
        result.elapsed_s = time.time() - t0
        result.error = str(exc)

    return result


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

SEP  = "=" * 80
SEP2 = "-" * 80


def save_markdown(r: Result, out_dir: str) -> str:
    safe_model = r.model_id.replace("/", "_").replace(":", "_")
    path = os.path.join(out_dir, f"{r.query_id}__{safe_model}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {r.domain} — {r.query_id}\n\n")
        f.write(f"**Model:** {r.model_name} (`{r.model_id}`)  \n")
        f.write(f"**Time:** {r.elapsed_s:.1f}s | "
                f"tokens in={r.input_tokens} out={r.output_tokens}  \n\n")

        # Rubric scorecard
        if r.rubric:
            rb = r.rubric
            f.write("## RESEARCHRUBRICS Scorecard\n\n")
            f.write(f"**Overall score (Eq. 1):** {rb.overall:.3f}  \n\n")
            f.write("| Axis | Score |\n|------|-------|\n")
            for ax in RUBRIC_AXES:
                score = rb.axis_scores.get(ax["axis"], 0.0)
                bar = "█" * int(score * 10) + "░" * (10 - int(score * 10))
                f.write(f"| {ax['label']} | {score:.2f} {bar} |\n")
            f.write("\n### Criterion-level verdicts\n\n")
            f.write("| ID | Weight | Verdict | Reason |\n")
            f.write("|----|--------|---------|--------|\n")
            cr_map = {cr.criterion_id: cr for cr in rb.criterion_results}
            for ax in RUBRIC_AXES:
                f.write(f"| **{ax['label']}** | | | |\n")
                for c in ax["criteria"]:
                    cr = cr_map.get(c["id"])
                    if cr:
                        icon = {"satisfied": "✅", "partially": "⚠️",
                                "not_satisfied": "❌"}.get(cr.verdict, "?")
                        reason = cr.reasoning.replace("|", "\\|")
                        f.write(f"| {c['id']} | {c['weight']:+d} | "
                                f"{icon} {cr.verdict} | {reason} |\n")
            f.write("\n")

        f.write("---\n\n")
        f.write(f"**Question:**\n\n> {r.question}\n\n---\n\n")
        if r.error:
            f.write(f"**ERROR:** {r.error}\n")
        else:
            f.write(r.answer + "\n")
    return path


def save_summary_json(results: list[Result], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([r.to_dict() for r in results], f, ensure_ascii=False, indent=2)
    print(f"Summary JSON → {path}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    client = OpenAI(base_url=API_BASE, api_key=API_KEY)
    query_filter = set(sys.argv[1:])
    all_results: list[Result] = []

    for model_cfg in MODELS:
        print(f"\n{'#'*80}\n  TESTING: {model_cfg['name']}\n{'#'*80}")
        for query in QUERIES:
            if query_filter and query["id"] not in query_filter:
                continue
            print(f"\n  → [{query['domain']}] {query['id']} ...", flush=True)
            r = run_query(client, model_cfg, query)

            print(f"    Answer: {len(r.answer)} chars, {r.elapsed_s:.1f}s — "
                  f"{'ERROR: ' + r.error[:60] if r.error else 'OK'}")
            print(f"    Running RESEARCHRUBRICS judge ...", flush=True)
            r.rubric = evaluate_with_rubric(client, r)
            print(f"    Overall score: {r.rubric.overall:.3f}")

            all_results.append(r)

    # Write output files
    out_dir = os.path.join(os.path.dirname(__file__), "results")
    os.makedirs(out_dir, exist_ok=True)
    for r in all_results:
        md_path = save_markdown(r, out_dir)
        print(f"  Saved → {md_path}")

    json_path = os.path.join(out_dir, "bench_results.json")
    save_summary_json(all_results, json_path)

    # Comparison table
    axes = [ax["axis"] for ax in RUBRIC_AXES]
    col_w = 8
    header = f"  {'Model':<36} {'Q':<12} {'Overall':>{col_w}}"
    for ax in RUBRIC_AXES:
        header += f" {ax['label'][:7]:>{col_w}}"
    print(f"\n{SEP}\n{header}\n{SEP2}")
    for r in all_results:
        row = f"  {r.model_name:<36} {r.query_id:<12}"
        if r.rubric:
            row += f" {r.rubric.overall:>{col_w}.3f}"
            for ax in RUBRIC_AXES:
                s = r.rubric.axis_scores.get(ax["axis"], 0.0)
                row += f" {s:>{col_w}.3f}"
        else:
            row += f" {'FAIL':>{col_w}}"
        print(row)
    print(SEP)


if __name__ == "__main__":
    main()
