# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Replay the independent review of one plan item from a finished run.

A full run takes hours; the review of one delivery takes minutes. This script
rebuilds everything the reviewer was given in that run — the task, the plan as it
stood, the coordinator's contract for the item, the worker's report and the
frozen delivery snapshot — and runs the reviewer on it again with the CURRENT
code and prompt. Use it to iterate on the reviewer (prompt, scope rules, output
format, model) without re-running coordinator and workers.

It needs a sandbox container holding the snapshot at the path recorded in the
run (harborformat/scripts/replay_review.sh prepares one and calls this script).

    python scripts/replay_review.py --trial <harbor trial dir> --item 2 \\
        --config config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml

Nothing is sent to a worker: the result is printed and saved, that is all.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import load_config  # noqa: E402
from miroflow.agents import subtask_contract, subtask_review  # noqa: E402
from miroflow.agents.factory import build_agent  # noqa: E402
from miroflow.logging.task_tracer import set_tracer  # noqa: E402
from miroflow.utils.parsing_utils import loads_tool_arguments  # noqa: E402

_CALL_RE = re.compile(
    r"<server_name>\s*([\w-]+)\s*</server_name>\s*<tool_name>\s*(execute_subtask)\s*</tool_name>"
    r"\s*<arguments>(.*?)(?:</arguments>|</use_mcp_tool>|</invoke>|\Z)",
    re.S,
)
_BLOCK_RE = re.compile(r"\[subtask_result\].*?\[/subtask_result\]\s*", re.S)


def _text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            parts.append(block.get("text", ""))
        elif block.get("type") == "tool_use":  # native tool calls: render like the text protocol
            server, _, tool = str(block.get("name", "")).partition("__")
            parts.append(
                f"<server_name>{server}</server_name><tool_name>{tool}</tool_name>"
                f"<arguments>{json.dumps(block.get('input', {}), ensure_ascii=False)}</arguments>"
            )
        elif block.get("type") == "tool_result":
            parts.append(_text({"content": block.get("content")}))
    return "\n".join(parts)


def load_run(trial: Path) -> dict:
    """What the coordinator dispatched and received, in order, from the trajectory."""
    trajectory = next(trial.rglob("traces/trajectory.jsonl"), None)
    if trajectory is None:
        raise SystemExit(f"no traces/trajectory.jsonl under {trial}")
    dispatches, reports, seen = [], {}, set()
    for line in trajectory.open(encoding="utf-8"):
        record = json.loads(line)
        if record.get("agent") != "main_agent" or record.get("kind") != "message" or record.get("phase") == "pop":
            continue
        message = record["payload"].get("message") or record["payload"]
        text = _text(message)
        if message.get("role") == "assistant":
            for server, _tool, raw in _CALL_RE.findall(text):
                arguments = loads_tool_arguments(raw)
                key = (server, json.dumps(arguments, sort_keys=True, ensure_ascii=False))
                if isinstance(arguments, dict) and arguments.get("plan_item_id") and key not in seen:
                    seen.add(key)
                    dispatches.append({"server_name": server, "arguments": arguments})
        else:
            # Tool results the coordinator received: one [subtask_result] block per worker report.
            for chunk in re.split(r"(?=\[subtask_result\])", text)[1:]:
                item = re.search(r"plan_item_id:\s*(\S+)", chunk)
                if item:
                    body = _BLOCK_RE.sub("", chunk, count=1)
                    body = re.split(r"\n\[review_notes\]|\n\[review_unparsed\]|\n\[worker_session_id:", body)[0]
                    reports[item.group(1)] = body.strip()  # the last report for an item wins
    plan_file = next(trial.rglob("workspace/plan/plan.json"), None) or next(trial.rglob("plan*.json"), None)
    plan = json.loads(plan_file.read_text(encoding="utf-8")).get("items", []) if plan_file else []
    task_file = trial / "agent" / "task_question.txt"
    return {
        "task": task_file.read_text(encoding="utf-8") if task_file.is_file() else "",
        "dispatches": dispatches,
        "reports": reports,
        "plan": [i for i in plan if not i.get("parent_id")],
    }


def find_snapshot(trial: Path, item_id: str, name: str = "") -> tuple[str, dict]:
    """(snapshot directory name, manifest) of the item's last frozen delivery."""
    roots = [p for p in trial.rglob("review_snapshots") if p.is_dir()]
    candidates = sorted(
        {d.name: d for root in roots for d in root.iterdir() if d.is_dir() and (d / subtask_review.MANIFEST).is_file()}.items(),
        key=lambda kv: (kv[1] / subtask_review.MANIFEST).stat().st_mtime,
    )
    chosen = [kv for kv in candidates if (kv[0] == name if name else kv[0].startswith(f"item{item_id}-"))]
    if not chosen:
        raise SystemExit(f"no snapshot for item {item_id} under {trial} (found: {[k for k, _ in candidates]})")
    snap_name, snap_dir = chosen[-1]
    manifest = subtask_review._parse_manifest((snap_dir / subtask_review.MANIFEST).read_text(encoding="utf-8"))
    return snap_name, manifest


def breakdown_at_review_time(run: dict, item_id: str) -> str:
    """The plan as the reviewer would have seen it when this item was delivered."""
    order = [d["arguments"]["plan_item_id"] for d in run["dispatches"]]
    upto = order.index(item_id) + 1 if item_id in order else len(order)
    ledger: dict = {}
    for dispatch in run["dispatches"][:upto]:
        args = dispatch["arguments"]
        ledger.setdefault(str(args["plan_item_id"]), []).append(
            {"server_name": dispatch["server_name"], "deliverables": list(args.get("deliverables") or [])}
        )
    items = []
    for item in run["plan"]:
        current = str(item.get("id"))
        status = "in_progress" if current == item_id else ("done" if current in ledger else "pending")
        items.append({**item, "status": status})
    return subtask_review.render_breakdown(items, ledger, item_id)


async def replay(args: argparse.Namespace) -> int:
    trial = Path(args.trial).resolve()
    run = load_run(trial)
    dispatch = next(
        (d for d in reversed(run["dispatches"]) if str(d["arguments"]["plan_item_id"]) == args.item), None
    )
    if dispatch is None:
        raise SystemExit(f"item {args.item} was never dispatched (dispatched: {[d['arguments']['plan_item_id'] for d in run['dispatches']]})")

    cfg = load_config(args.config)
    main_cfg = cfg[cfg.entrypoint]
    contract_cfg = subtask_contract.ContractConfig.from_cfg(main_cfg.get("subtask_contract"))
    review_cfg = subtask_review.ReviewConfig.from_cfg(main_cfg.get("subtask_review"))
    if contract_cfg is None or review_cfg is None:
        raise SystemExit(f"{args.config} has no subtask_contract / subtask_review block on its entry agent")

    contract_cfg.require_sandbox = []  # the sandbox id is not part of a recorded call
    contract, problems = subtask_contract.parse(dispatch["arguments"], contract_cfg, dispatch["server_name"])
    if problems:
        raise SystemExit("recorded contract is invalid: " + "; ".join(problems))

    snap_name, manifest = find_snapshot(trial, args.item, args.snapshot)
    snapshot = subtask_review.Snapshot(f"{review_cfg.snapshot_root.rstrip('/')}/{snap_name}", manifest)
    report = run["reports"].get(args.item, "")
    breakdown = "" if args.no_breakdown else breakdown_at_review_time(run, args.item)

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    set_tracer(out_dir)
    brief = subtask_review.build_brief(
        run["task"], contract, dispatch["server_name"], report, snapshot, review_cfg, None, breakdown
    )
    (out_dir / "brief.md").write_text(brief, encoding="utf-8")
    print(f"[replay] trial      {trial}")
    print(f"[replay] item       {args.item} ({dispatch['server_name']}): {len(contract.deliverables)} deliverables, {len(contract.acceptance)} acceptance criteria")
    print(f"[replay] snapshot   {snapshot.path} ({len(manifest)} files)")
    print(f"[replay] report     {len(report)} chars | task {len(run['task'])} chars | breakdown {'off' if args.no_breakdown else 'on'}")
    print(f"[replay] brief      {out_dir / 'brief.md'} ({len(brief)} chars)")
    if args.dry_run:
        print("[replay] dry run: brief written, reviewer not started")
        return 0

    reviewers = []

    def make_reviewer():
        reviewers.append(build_agent(review_cfg.agent))
        return reviewers[-1]

    outcome = await subtask_review.run_review(
        make_reviewer, review_cfg, contract_cfg.check, run["task"], contract,
        dispatch["server_name"], report, None, breakdown=breakdown, snapshot=snapshot,
    )
    last = getattr(reviewers[0], "last_run_ctx", None) or {} if reviewers else {}
    final = next(
        (m for m in reversed(last.get("message_history") or []) if m.get("role") == "assistant"), {}
    )
    (out_dir / "reviewer_output.txt").write_text(_text(final), encoding="utf-8")
    (out_dir / "outcome.json").write_text(
        json.dumps({**outcome.as_dict(), "detail": outcome.detail}, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("=" * 72)
    print(f"[replay] review: {outcome.status} — blocking={len(outcome.blocking)} notes={len(outcome.notes)} req_gaps={len(outcome.req_gaps)}"
          + (f" ({outcome.detail})" if outcome.detail else "")
          + (f"; reviewer runs incl. format repair: {len(reviewers)}" if len(reviewers) > 1 else ""))
    for finding in outcome.blocking:
        print(f"\nBLOCKING [{finding.get('id')}] {finding.get('problem', '')}")
        print(f"   task says: {finding.get('task_clause', '')}")
        print(f"   evidence:  {finding.get('evidence', '')[:400]}")
    for finding in outcome.notes:
        demoted = f" (demoted: {finding['demoted']})" if finding.get("demoted") else ""
        print(f"\nNOTE [{finding.get('id')}]{demoted} {finding.get('problem', '')[:400]}")
    for gap in outcome.req_gaps:
        print(f"\nREQ GAP: {gap[:400]}")
    if outcome.status == "revise":
        print("\n" + "-" * 72 + "\n[replay] what the worker would receive, verbatim:\n")
        print(outcome.followup())
    print("=" * 72)
    print(f"[replay] saved: {out_dir}/outcome.json, reviewer_output.txt, brief.md")
    for reviewer in reviewers:
        await reviewer.aclose()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--trial", required=True, help="Harbor trial directory of a finished phased run")
    parser.add_argument("--item", required=True, help="plan item id whose delivery to review again")
    parser.add_argument("--config", default="config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml")
    parser.add_argument("--snapshot", default="", help="snapshot directory name (default: the item's last one)")
    parser.add_argument("--out", default="logs/review_replay", help="where to write brief, reviewer output, outcome")
    parser.add_argument("--no-breakdown", action="store_true", help="omit the work breakdown (compare scope behaviour)")
    parser.add_argument("--dry-run", action="store_true", help="build and save the brief, do not start the reviewer")
    raise SystemExit(asyncio.run(replay(parser.parse_args())))


if __name__ == "__main__":
    main()
