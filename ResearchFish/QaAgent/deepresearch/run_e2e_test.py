"""
Offline driver for the trajectory-evolution pipeline.

Loads credentials from ../../config/Claude.yaml (simple key:value YAML),
picks N questions from the e2e_passed_questions_*.json dataset, and runs
the evolution loop end-to-end without going through FastAPI.

Usage:
    python run_e2e_test.py              # 1 question, default config
    python run_e2e_test.py -n 3         # 3 questions
    python run_e2e_test.py -c gpt       # pick ../../config/gpt.yaml
    python run_e2e_test.py --max-iters 2
"""

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]   # …/DRA


def _parse_simple_yaml(path: Path) -> dict:
    """Minimal YAML parser — these configs are flat key:value only."""
    out: dict = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, _, v = line.partition(":")
        out[k.strip()] = v.strip()
    return out


def _set_env_from_config(cfg_name: str) -> dict:
    cfg_path = REPO / "ResearchFish" / "config" / f"{cfg_name}.yaml"
    if not cfg_path.exists():
        print(f"[!] config not found: {cfg_path}")
        sys.exit(1)
    cfg = _parse_simple_yaml(cfg_path)

    os.environ["OPENAI_API_KEY"]  = cfg["api_key"]
    os.environ["OPENAI_BASE_URL"] = cfg["api_base_url"]
    os.environ["OPENAI_MODEL"]    = cfg["model_name"]
    os.environ["EU_MODEL"]        = cfg["model_name"]
    os.environ["SERPER_API_KEY"]  = cfg["serper_api_key"]
    os.environ["STORE_PATH"]      = str(HERE / "trajectories_test")

    print(f"[+] loaded config: {cfg_path.name}")
    print(f"    provider   = {cfg.get('provider')}")
    print(f"    model      = {cfg['model_name']}")
    print(f"    api_base   = {cfg['api_base_url']}")
    print(f"    serper_key = {cfg['serper_api_key'][:8]}…")
    return cfg


async def run_one(engine, extract_training_tuples, Trajectory, question: str,
                  seed_context: str | None, max_iters: int) -> dict:
    tau = Trajectory(
        id=f"test_{uuid.uuid4().hex[:8]}",
        Q=question,
        Q_history=[question],  # 初始化 Q_history
        max_iters=max_iters,
        emit_threshold=0.80,
        seed_paper_context=seed_context,
        status="running",
    )
    t0 = time.time()
    tau = await engine.run_loop(tau)
    dt = time.time() - t0

    tuples = extract_training_tuples(tau) if tau.A else []
    return {
        "qid":             tau.id,
        "status":          tau.status,
        "iters":           tau.iter,
        "elapsed_s":       round(dt, 1),
        "final_score":     tau.scores.overall if tau.scores else None,
        "score_history":   [round(s, 3) for s in tau.score_history],
        "failure_flags":   sorted(tau.failure_flags or []),
        "red_line_diag":   getattr(tau.scores, "red_line_diagnostics", {}) if tau.scores else {},
        "dim_scores":      {k: round(v, 3) for k, v in (tau.scores.dim_scores.items() if tau.scores else {})},
        "n_sources":       len(tau.last_sources or []),
        "answer_len":      len(tau.A or ""),
        "dag_parse_failed": tau.dag_parse_failed,
        "dag_parse_error": tau.dag_parse_error,
        "dag_summary":     tau.DAG.summary() if tau.DAG else None,
        "n_tuples":        len(tuples),
        "answer_preview":  (tau.A or "")[:400],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", "--num", type=int, default=1, help="how many questions to run")
    ap.add_argument("-c", "--config", default="Claude",
                    help="config name (Claude / gpt / gemini)")
    ap.add_argument("--dataset",
                    default=str(REPO / "ResearchFish/QaAgent/"
                                       "e2e_passed_questions_20260417_174303.json"))
    ap.add_argument("--max-iters", type=int, default=3,
                    help="cap evolution iters to save tokens during smoke-test")
    ap.add_argument("--out",
                    default=str(HERE / "e2e_test_results.json"))
    args = ap.parse_args()

    _set_env_from_config(args.config)

    # Import AFTER env is set so Config picks up the vars.
    sys.path.insert(0, str(HERE))
    from main import engine, extract_training_tuples        # noqa: E402
    from models import Trajectory                            # noqa: E402

    with open(args.dataset) as f:
        data = json.load(f)
    questions = data["passed_questions"][:args.num]
    paper_id = data.get("paper_id", "unknown")
    print(f"[+] dataset: {Path(args.dataset).name}")
    print(f"    paper_id   = {paper_id}")
    print(f"    running    = {len(questions)}/{data.get('total_passed')} question(s)")
    print(f"    max_iters  = {args.max_iters}")
    print()

    results = []
    for i, q in enumerate(questions, 1):
        print(f"━━━ [{i}/{len(questions)}] {q['question_id']}  iter0_score={q['overall_score']:.3f}")
        print(f"    Q: {q['text']}")
        try:
            r = asyncio.run(
                run_one(
                    engine, extract_training_tuples, Trajectory,
                    question=q["text"],
                    seed_context=f"Source paper: {paper_id}",
                    max_iters=args.max_iters,
                )
            )
            r["original_qid"] = q["question_id"]
            results.append(r)
            print(f"    → status={r['status']}  iters={r['iters']}  "
                  f"final={r['final_score']}  flags={r['failure_flags']}  "
                  f"t={r['elapsed_s']}s")
            if r["red_line_diag"]:
                d = r["red_line_diag"]
                if d.get("unsupported_entities"):
                    print(f"    🚨 RL1 entities: {d['unsupported_entities']}")
                if d.get("year_inline_misses"):
                    print(f"    🚨 RL2 misses:   {d['year_inline_misses'][:2]}")
                if d.get("newest_source_year"):
                    print(f"    newest source year: {d['newest_source_year']}  "
                          f"ceiling_disclosed={d.get('year_ceiling_disclosed')}")
            print()
        except Exception as e:
            print(f"    [!] error: {type(e).__name__}: {e}")
            results.append({
                "original_qid": q["question_id"],
                "error": f"{type(e).__name__}: {e}",
            })

    with open(args.out, "w") as f:
        json.dump({"results": results}, f, ensure_ascii=False, indent=2)
    print(f"[+] saved → {args.out}")


if __name__ == "__main__":
    main()
