"""Score saved SciProdBench reports or recompute scores from matching verdicts."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from . import config, judge
from .scoring import aggregate, report_score

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_ROOT = REPO_ROOT / "benchmarks" / "sciprodbench"


def benchmark_rubrics() -> dict[tuple[str, str, str], Path]:
    """Index the bundled tasks using the paths relative to the benchmark directory."""
    manifest = DATASET_ROOT / "tasks" / "manifest.json"
    entries = json.loads(manifest.read_text(encoding="utf-8"))["tasks"]
    return {
        (entry["subject"], entry["qid"], entry["mode"]): DATASET_ROOT / entry["path"] / entry["rubric_file"]
        for entry in entries
    }


def verifier_from_log(path: Path) -> int:
    """Require one complete pytest run and a pass for every required check."""
    log = re.sub(r"\x1b\[[0-9;]*m", "", path.read_text(encoding="utf-8-sig"))
    if re.search(r"(?m)^\s*(?:!+\s*)?(?:KeyboardInterrupt|Interrupted:|INTERNALERROR>)", log):
        raise ValueError(f"{path}: interrupted pytest run")
    summary = re.compile(r"((?:\d+ \w+|no tests ran).*) in \d+(?:\.\d+)?s(?: \([\d:]+\))?")
    results = [m[1] for line in log.splitlines() if (m := summary.fullmatch(line.strip("= \t")))]
    if len(results) != 1:
        raise ValueError(f"{path}: expected one complete pytest summary for a single trial")

    states = set()
    for part in results[0].split(", "):
        match = re.fullmatch(r"[1-9]\d* (passed|failed|errors?|skipped|xfailed|xpassed|warnings?)", part)
        if not match or match[1] in states:
            raise ValueError(f"{path}: invalid pytest summary")
        states.add(match[1])
    states -= {"warning", "warnings"}
    if not states:
        raise ValueError(f"{path}: no test results")
    if re.search(r"(?m)^\s*(?:FAILED |ERROR |verifier failed with rc=)", log):
        return 0
    return int(states == {"passed"})


def load_manifest(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data.get("tasks") if isinstance(data, dict) else data
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("Manifest must contain a nonempty tasks list")
    identities = set()
    rubrics = None
    for task in tasks:
        if not isinstance(task, dict):
            raise TypeError("Each manifest task must be an object")
        if not isinstance(task.get("report_missing", False), bool):
            raise TypeError("report_missing must be a JSON boolean")
        for key in ("model", "subject", "query_id", "mode"):
            if not isinstance(task.get(key), str) or not task[key].strip():
                raise ValueError(f"Task requires a nonempty {key}")
        identity = (task["model"], task["subject"], task["query_id"])
        if identity in identities:
            raise ValueError("Manifest contains a duplicate task slot")
        identities.add(identity)
        if task["subject"] not in config.SUBJECTS or task["mode"] not in {"RR", "RRE"}:
            raise ValueError("Unknown task domain or mode")
        if "verifier_log_path" in task:
            log_path = task["verifier_log_path"]
            if task["mode"] != "RRE" or task.get("verifier") is not None:
                raise ValueError("Use verifier_log_path only for RRE and supply either the log or verifier")
            if not isinstance(log_path, str) or not log_path.strip():
                raise ValueError("verifier_log_path must be a nonempty path string")
            task["verifier"] = verifier_from_log((path.parent / log_path).resolve())
        if task.get("verifier") is not None and task["verifier"] not in (0, 1):
            raise ValueError("verifier must be a same-trial binary 0 or 1")
        for field in ("report_path", "rubrics_path"):
            if task.get(field):
                if not isinstance(task[field], str):
                    raise ValueError(f"{field} must be a path string")
                task[field] = str((path.parent / task[field]).resolve())
        if not task.get("report_missing"):
            if "rubrics_path" not in task:
                if rubrics is None:
                    rubrics = benchmark_rubrics()
                task_key = (task["subject"], task["query_id"], task["mode"])
                if task_key not in rubrics:
                    raise ValueError(
                        f"Unknown SciProdBench task {task_key}. Check subject, query_id and mode or set rubrics_path."
                    )
                task["rubrics_path"] = str(rubrics[task_key])
            for field in ("report_path", "rubrics_path"):
                if not task.get(field) or not Path(task[field]).is_file():
                    raise ValueError(f"Missing {field}; use report_missing=true only for an explicit absent report slot")
            judge.load_rubrics(Path(task["rubrics_path"]))
            judge.strip_report_wrapper_metadata(Path(task["report_path"]).read_text(encoding="utf-8"))
    return tasks


def task_result(task: dict, rows: list[dict]) -> dict:
    if not task.get("report_missing"):
        expected = judge.load_rubrics(Path(task["rubrics_path"]))
        expected_ids = [str(item["id"]) for item in expected]
        row_ids = [str(row.get("id", "")) for row in rows]
        if sorted(expected_ids) != sorted(row_ids):
            raise ValueError("A complete one-to-one verdict set is required for every task rubric")
        by_id = {str(row["id"]): row for row in rows}
        report_text = Path(task["report_path"]).read_text(encoding="utf-8")
        expected_report = hashlib.sha256(report_text.encode("utf-8")).hexdigest()
        policy = judge.JUDGE_POLICY
        groups = defaultdict(list)
        for item in expected:
            groups[item["dimension_code"]].append(item)
        fingerprints = {
            axis: judge.request_hash(
                model=config.judge_model("gemini"), base_url=config.load_env()[0],
                params=config.JUDGE_PARAMS["gemini"], system=judge.system_for_policy(policy),
                prompt=judge.build_dim_prompt(items, report_text, axis, include_aux=False, strip_wrapper_metadata=True),
            ) for axis, items in groups.items()
        }
        for item in expected:
            row = by_id[str(item["id"])]
            if any(row.get(key) != item[key] for key in ("level", "polarity")) or row.get("axis") != item["dimension_code"]:
                raise ValueError("Verdict metadata differs from the rubric")
            expected_meta = {
                "report_model": task["model"], "subject": task["subject"], "query_id": task["query_id"],
                "criterion": item["criterion"], "rubric_hash": judge.rubric_hash(item),
                "report_hash": expected_report, "judge_policy": policy,
                "system_hash": judge.system_hash(judge.system_for_policy(policy)),
                "judge_model": config.judge_model("gemini"), "grading": "binary", "rep": 0,
                "request_hash": fingerprints[row["axis"]],
            }
            if any(row.get(key) != value for key, value in expected_meta.items()):
                raise ValueError("Verdicts must match this report, rubric, task and judge configuration")
    score = None if task.get("report_missing") else report_score(rows)
    return {key: task[key] for key in ("model", "subject", "query_id", "mode")} | {
        "report_score": score, "verifier": task.get("verifier"),
    }


async def evaluate(tasks: list[dict], args: argparse.Namespace) -> tuple[list[dict], list[dict]]:
    base_url, api_key = config.load_env()
    if not api_key:
        raise ValueError("Set JUDGE_API_KEY before model evaluation")
    if config.judge_model("gemini").startswith("openai/") and not (base_url or "").strip():
        raise ValueError("Set JUDGE_BASE_URL explicitly for the OpenAI-compatible judge")
    semaphore = asyncio.Semaphore(args.concurrency)
    outputs, scores = [], []
    for task in tasks:
        if task.get("report_missing"):
            scores.append(task_result(task, []))
            continue
        items = judge.load_rubrics(Path(task["rubrics_path"]))
        groups = defaultdict(list)
        for index, item in enumerate(items):
            groups[item["dimension_code"]].append((index, item))
        meta = {"subject": task["subject"], "model": task["model"], "query_id": task["query_id"], "judge": "gemini", "rep": 0}
        text = Path(task["report_path"]).read_text(encoding="utf-8")
        report_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        batches = await asyncio.gather(*[
            judge.evaluate_one_dimension(
                judge="gemini", unit_meta=meta, report_text=text, items=entries,
                dimension=axis, rep=0, sem=semaphore, result_dir=args.output_dir / task["subject"] / report_hash,
                base_url=base_url, api_key=api_key, timeout=args.timeout,
                stream_judge=True, judge_policy=judge.JUDGE_POLICY,
                strip_wrapper_metadata=True, max_attempts=args.max_attempts,
            ) for axis, entries in groups.items()
        ])
        rows = [record for batch in batches for record, _ in batch]
        outputs.extend(rows)
        scores.append(task_result(task, rows))
    return outputs, scores


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", required=True, type=Path,
        help="Evaluation JSON with model, subject, query_id, mode and report_path. "
             "Omit rubrics_path to use the bundled SciProdBench task manifest.",
    )
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--verdicts", type=Path, help="Offline scoring from successful verdict JSONL")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-attempts", type=int, default=3)
    args = parser.parse_args()
    args.output_dir = args.output_dir.expanduser().resolve()
    if args.output_dir == REPO_ROOT or REPO_ROOT in args.output_dir.parents:
        parser.error("--output-dir must be outside the source repository")
    if min(args.concurrency, args.timeout, args.max_attempts) < 1:
        parser.error("concurrency, timeout and max-attempts must be positive")
    try:
        tasks = load_manifest(args.manifest.resolve())
        if args.dry_run:
            print(json.dumps({"tasks": len(tasks), "policy": judge.JUDGE_POLICY, "model_calls": 0}))
            return
        if args.verdicts:
            output = args.output_dir / "verdicts.jsonl"
            if output.exists() and output.samefile(args.verdicts):
                raise ValueError("Use a separate output directory to preserve the input verdicts")
            with args.verdicts.open(encoding="utf-8") as source:
                rows = [judge.normalize_verdict(json.loads(line)) for line in source if line.strip()]
            grouped = defaultdict(list)
            for row in rows:
                grouped[(row["report_model"], row["subject"], row["query_id"])].append(row)
            scores = [task_result(task, grouped[(task["model"], task["subject"], task["query_id"])]) for task in tasks]
        else:
            rows, scores = asyncio.run(evaluate(tasks, args))
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "verdicts.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        (args.output_dir / "task_scores.json").write_text(json.dumps(scores, ensure_ascii=False, indent=2), encoding="utf-8")
        (args.output_dir / "summary.json").write_text(json.dumps(aggregate(scores), ensure_ascii=False, indent=2), encoding="utf-8")
    except (TypeError, ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Evaluation failed: {error}\n")


if __name__ == "__main__":
    main()
