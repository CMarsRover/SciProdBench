#!/usr/bin/env python3
"""Build run_eval_batch JSONL from execu-cases *_reset.json or eulerbench finaltasks.

Sandbox reset JSONL: intent_calibration > text (same rule as chemistry_queries.jsonl).
Finaltasks JSONL: query > intent_calibration > text from text.json / text_source.

Usage:
    uv run python scripts/build_sandbox_queries_jsonl.py --preset biology-sandbox
    uv run python scripts/build_sandbox_queries_jsonl.py --preset chemistry-sandbox
    uv run python scripts/build_sandbox_queries_jsonl.py --preset physics-sandbox
    uv run python scripts/build_sandbox_queries_jsonl.py --all
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT.parents[2]

SANDBOX_PRESETS = {
    "biology-sandbox": {
        "source": REPO_ROOT / "execu-cases/biology_reset.json",
        "output": ROOT / "data/biology_sandbox_queries.jsonl",
    },
    "chemistry-sandbox": {
        "source": REPO_ROOT / "execu-cases/chemistry_reset.json",
        "output": ROOT / "data/chemistry_sandbox_queries.jsonl",
    },
    "physics-sandbox": {
        "source": REPO_ROOT / "execu-cases/physics_reset.json",
        "output": ROOT / "data/physics_sandbox_queries.jsonl",
    },
}

CS_SANDBOX_TASK_IDS = (
    "q_49d771c9",
    "q_05e3d05d",
    "q_e29b63ae",
    "q_0c3df0f7",
    "q_878bbde8",
    "q_f71ec116",
    "q_1bb54c1a",
)

FINALTASKS_PRESETS = {
    "biology": (
        REPO_ROOT / "eulerbench/finaltasks/biology",
        ROOT / "data/biology_queries.jsonl",
    ),
    "physics": (
        REPO_ROOT / "eulerbench/finaltasks/physics",
        ROOT / "data/physics_queries.jsonl",
    ),
    "computerscience": (
        REPO_ROOT / "eulerbench/finaltasks/computerscience",
        ROOT / "data/computerscience_queries.jsonl",
    ),
    "computerscience-sandbox": (
        REPO_ROOT / "eulerbench/finaltasks/computerscience",
        ROOT / "data/computerscience_sandbox_queries.jsonl",
    ),
}

RL2025_SOURCE = REPO_ROOT.parent / "rl2025.json"


def _query_text(task: Dict[str, Any]) -> str:
    for key in ("intent_calibration", "text"):
        value = task.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _query_text_from_json(data: Dict[str, Any]) -> str:
    for key in ("query", "intent_calibration", "text"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def build_queries(source: Path) -> List[Dict[str, str]]:
    tasks = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(tasks, list):
        raise ValueError(f"Expected JSON array in {source}")

    rows: List[Dict[str, str]] = []
    for task in tasks:
        if task.get("state") != "sandbox":
            continue
        task_id = task.get("id") or task.get("task_id")
        query = _query_text(task)
        if not task_id:
            raise ValueError(f"Sandbox task missing id in {source}")
        if not query:
            raise ValueError(f"Sandbox task {task_id} has empty query text in {source}")
        rows.append({"query": query, "task_id": task_id})
    return rows


def build_finaltasks_queries(finaltasks_dir: Path) -> List[Dict[str, str]]:
    manifest_path = finaltasks_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tasks = manifest.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError(f"Expected tasks[] in {manifest_path}")

    rows: List[Dict[str, str]] = []
    for task in tasks:
        task_id = task.get("question_id") or task.get("id") or task.get("task_id")
        if not task_id:
            raise ValueError(f"Task missing question_id in {manifest_path}")

        text_path = finaltasks_dir / task_id / "text.json"
        text_source = task.get("text_source", "")
        if text_path.is_file():
            data = json.loads(text_path.read_text(encoding="utf-8"))
        elif text_source:
            data = json.loads(Path(text_source).read_text(encoding="utf-8"))
        else:
            raise ValueError(f"Task {task_id} has no text.json or text_source")

        query = _query_text_from_json(data)
        if not query:
            raise ValueError(f"Task {task_id} has empty query text")
        rows.append({"query": query, "task_id": task_id})
    return rows


def build_rl2025_queries(source: Path = RL2025_SOURCE) -> List[Dict[str, str]]:
    data = json.loads(source.read_text(encoding="utf-8"))
    items = data.get("items")
    if not isinstance(items, list):
        raise ValueError(f"Expected items[] in {source}")

    rows: List[Dict[str, str]] = []
    for item in items:
        task_id = item.get("question_id") or item.get("id") or item.get("task_id")
        query = _query_text_from_json(item)
        if not task_id:
            raise ValueError(f"RL2025 item missing question_id in {source}")
        if not query:
            raise ValueError(f"RL2025 item {task_id} has empty query text")
        rows.append({"query": query, "task_id": task_id})
    return rows


def merge_query_rows(*groups: List[Dict[str, str]]) -> List[Dict[str, str]]:
    merged: List[Dict[str, str]] = []
    seen: set[str] = set()
    for rows in groups:
        for row in rows:
            task_id = row["task_id"]
            if task_id in seen:
                raise ValueError(f"Duplicate task_id while merging queries: {task_id}")
            seen.add(task_id)
            merged.append(row)
    return merged


def write_jsonl(rows: List[Dict[str, str]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    output.write_text(body + ("\n" if body else ""), encoding="utf-8")


def build_one(source: Path, output: Path) -> int:
    if not source.is_file():
        print(f"Error: source not found: {source}", file=sys.stderr)
        return 1
    rows = build_queries(source)
    write_jsonl(rows, output)
    print(f"Wrote {len(rows)} sandbox queries -> {output}")
    for row in rows:
        print(f"  {row['task_id']}")
    return 0


def build_cs_sandbox_queries(finaltasks_dir: Path) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    for task_id in CS_SANDBOX_TASK_IDS:
        text_path = finaltasks_dir / task_id / "text.json"
        if not text_path.is_file():
            raise ValueError(f"CS sandbox task text.json not found: {text_path}")
        data = json.loads(text_path.read_text(encoding="utf-8"))
        query = _query_text_from_json(data)
        if not query:
            raise ValueError(f"CS sandbox task {task_id} has empty query text")
        rows.append({"query": query, "task_id": task_id})
    return rows


def build_finaltasks(name: str) -> int:
    if name not in FINALTASKS_PRESETS:
        print(f"Error: unknown finaltasks preset: {name}", file=sys.stderr)
        return 1
    finaltasks_dir, output = FINALTASKS_PRESETS[name]
    if not finaltasks_dir.is_dir():
        print(f"Error: {name} finaltasks not found: {finaltasks_dir}", file=sys.stderr)
        return 1
    if name == "computerscience-sandbox":
        rows = build_cs_sandbox_queries(finaltasks_dir)
        write_jsonl(rows, output)
        print(f"Wrote {len(rows)} {name} queries -> {output}")
        for row in rows:
            print(f"  {row['task_id']}")
        return 0
    rows = build_finaltasks_queries(finaltasks_dir)
    if name == "computerscience":
        if not RL2025_SOURCE.is_file():
            print(f"Error: rl2025 source not found: {RL2025_SOURCE}", file=sys.stderr)
            return 1
        rl_rows = build_rl2025_queries(RL2025_SOURCE)
        rows = merge_query_rows(rows, rl_rows)
        print(f"  merged {len(rl_rows)} rl2025 queries from {RL2025_SOURCE}")
    write_jsonl(rows, output)
    print(f"Wrote {len(rows)} {name} queries -> {output}")
    for row in rows:
        print(f"  {row['task_id']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build sandbox query JSONL for run_eval_batch")
    parser.add_argument("--source", type=Path, help="Source *_reset.json path")
    parser.add_argument("--output", type=Path, help="Output .jsonl path")
    preset_choices = sorted(SANDBOX_PRESETS) + sorted(FINALTASKS_PRESETS)
    parser.add_argument(
        "--preset",
        choices=preset_choices,
        help="Use built-in sandbox or finaltasks source/output paths",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Regenerate all preset JSONL files",
    )
    args = parser.parse_args()

    if args.all:
        code = 0
        for name in sorted(SANDBOX_PRESETS):
            preset = SANDBOX_PRESETS[name]
            if build_one(preset["source"], preset["output"]) != 0:
                code = 1
        for name in sorted(FINALTASKS_PRESETS):
            if build_finaltasks(name) != 0:
                code = 1
        return code

    if args.preset in FINALTASKS_PRESETS:
        return build_finaltasks(args.preset)

    if args.preset:
        preset = SANDBOX_PRESETS[args.preset]
        return build_one(preset["source"], preset["output"])

    if not args.source or not args.output:
        parser.error("Provide --source and --output, or --preset, or --all")

    return build_one(args.source, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
