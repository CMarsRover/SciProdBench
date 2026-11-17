"""
Convert MiroFlow deep research logs to standardized QA-trajectory format.

Input:  task_*.json (MiroFlow native log format)
Output: QA trajectory JSON with structured orchestrator + worker turns

Usage:
    python scripts/convert_to_qa_trajectory.py <input_file> [--output <output_file>]
    python scripts/convert_to_qa_trajectory.py <input_dir> --batch [--output-dir <dir>]
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# Read logs through the canonical loader so event-sourced (P2) logs get their
# agent_states/worker_runs derived from the event stream.
sys.path.insert(0, str(Path(__file__).parent.parent))
from miroflow.logging.task_tracer import load_task_log  # noqa: E402


def parse_tool_call_xml(content: str) -> tuple[str, dict | None]:
    """Split assistant content into (reasoning, tool_call_dict | None)."""
    if "<use_mcp_tool>" not in content:
        return content.strip(), None

    parts = content.split("<use_mcp_tool>", 1)
    reasoning = parts[0].strip()

    xml_part = "<use_mcp_tool>" + parts[1]
    server = _extract_xml_tag(xml_part, "server_name")
    tool_name = _extract_xml_tag(xml_part, "tool_name")
    args_str = _extract_xml_tag(xml_part, "arguments")

    tool_call = {
        "server": server or "",
        "name": tool_name or "",
        "arguments": _try_parse_json(args_str),
    }
    return reasoning, tool_call


def _extract_xml_tag(text: str, tag: str) -> str | None:
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.DOTALL)
    return match.group(1).strip() if match else None


def _try_parse_json(s: str | None) -> Any:
    if not s:
        return {}
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError):
        return s


def get_content_text(content) -> str:
    """Extract text from message content (handles both str and list formats)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(item["text"])
        return "\n".join(texts)
    return str(content)


def parse_decision(reasoning: str) -> tuple[str | None, str | None]:
    """Extract DECISION line from reasoning text."""
    match = re.search(
        r"DECISION:\s*(more research needed|sufficient coverage)(.*?)$",
        reasoning,
        re.MULTILINE | re.IGNORECASE,
    )
    if not match:
        return None, None
    decision = "more_research" if "more" in match.group(1).lower() else "sufficient"
    reason = match.group(2).strip(" —\t\n") if match.group(2) else ""
    return decision, reason or None


def convert_worker_messages(messages: list[dict]) -> list[dict]:
    """Convert worker agent message_history to trajectory turns."""
    turns = []
    turn_num = 0

    i = 0
    while i < len(messages):
        msg = messages[i]
        if msg["role"] == "system":
            i += 1
            continue
        if msg["role"] == "user" and turn_num == 0:
            # First user message is the subtask input, skip
            i += 1
            continue

        if msg["role"] == "assistant":
            content = get_content_text(msg.get("content", ""))
            reasoning, tool_call = parse_tool_call_xml(content)

            turn = {"turn": turn_num}
            if reasoning:
                turn["reasoning"] = reasoning
            if tool_call:
                turn["tool_call"] = tool_call
                # Next message should be tool result
                if i + 1 < len(messages) and messages[i + 1]["role"] == "user":
                    result_text = get_content_text(messages[i + 1].get("content", ""))
                    turn["tool_result"] = result_text
                    i += 1  # skip the result message
            turn_num += 1
            turns.append(turn)

        i += 1

    return turns


def convert_orchestrator(
    main_messages: list[dict],
    worker_runs_all: list[list[dict]] | None,
    worker_call_count: int,
) -> list[dict]:
    """Convert main_agent message_history to orchestrator trajectory.

    Args:
        main_messages: The main agent's message history.
        worker_runs_all: List of worker trajectories (one per worker call), or None.
            Each element is a list of turn dicts from convert_worker_messages().
            If a run is unavailable, the element may be None.
        worker_call_count: Total number of worker calls detected.
    """
    turns = []
    turn_num = 0
    current_worker_call = 0

    i = 0
    while i < len(main_messages):
        msg = main_messages[i]

        if msg["role"] in ("system", "user") and turn_num == 0 and msg["role"] == "system":
            i += 1
            continue
        if msg["role"] == "user" and turn_num == 0:
            i += 1
            continue

        if msg["role"] == "assistant":
            content = get_content_text(msg.get("content", ""))
            reasoning, tool_call = parse_tool_call_xml(content)

            turn = {"turn": turn_num}
            if reasoning:
                turn["reasoning"] = reasoning

            decision, decision_reason = parse_decision(reasoning)
            if decision:
                turn["decision"] = decision
                if decision_reason:
                    turn["decision_reason"] = decision_reason

            if tool_call:
                turn["tool_call"] = tool_call

                if i + 1 < len(main_messages) and main_messages[i + 1]["role"] == "user":
                    result_text = get_content_text(main_messages[i + 1].get("content", ""))
                    turn["tool_result"] = result_text
                    i += 1

                    if tool_call.get("name") == "execute_subtask":
                        current_worker_call += 1
                        idx = current_worker_call - 1
                        if (
                            worker_runs_all
                            and idx < len(worker_runs_all)
                            and worker_runs_all[idx] is not None
                        ):
                            turn["worker_trajectory"] = worker_runs_all[idx]
                        else:
                            turn["worker_trajectory_note"] = (
                                f"Worker call {current_worker_call}/{worker_call_count}: "
                                "internal trajectory not preserved (only last invocation stored)"
                            )
            else:
                turn["signals_stop"] = True

            turn_num += 1
            turns.append(turn)

        elif msg["role"] == "user" and turn_num > 0:
            i += 1
            continue

        i += 1

    return turns


def extract_plan_from_system_prompt(messages: list[dict]) -> list[dict] | None:
    """Extract the final plan snapshot from system prompt (dynamically injected)."""
    for msg in messages:
        if msg["role"] == "system":
            content = get_content_text(msg.get("content", ""))
            # Find the Current Research Plan section
            match = re.search(
                r"## Current Research Plan\n(.+?)(?=\n##|\Z)", content, re.DOTALL
            )
            if match:
                plan_text = match.group(1).strip()
                return _parse_plan_text(plan_text)
    return None


def _parse_plan_text(text: str) -> list[dict]:
    """Parse plan text into structured items."""
    items = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        # Match patterns like [✓] 0. description — notes
        # or [→] 0.1. description — notes
        match = re.match(
            r"\[([✓→○✗])\]\s*(\d+(?:\.\d+)?)\.\s*(.+?)(?:\s+—\s+(.+))?$", line
        )
        if match:
            status_map = {"✓": "done", "→": "in_progress", "○": "pending", "✗": "cancelled"}
            items.append({
                "id": match.group(2),
                "status": status_map.get(match.group(1), "unknown"),
                "description": match.group(3).strip(),
                "notes": match.group(4).strip() if match.group(4) else "",
            })
    return items if items else None


def extract_config_from_system(messages: list[dict]) -> dict:
    """Extract configuration hints from system prompt."""
    config = {}
    for msg in messages:
        if msg["role"] == "system":
            content = get_content_text(msg.get("content", ""))
            # Extract max_worker_calls
            match = re.search(r"at most \*\*(\d+) times\*\*", content)
            if match:
                config["max_worker_calls"] = int(match.group(1))
            # Extract model info from step_logs if available
            break
    return config


def convert_file(input_path: Path) -> dict:
    """Convert a single MiroFlow log file to QA-trajectory format."""
    data = load_task_log(input_path)

    task_meta = data.get("task_meta", {})
    agent_states = data.get("agent_states", {})
    step_logs = data.get("step_logs", [])

    # Main agent
    main_state = agent_states.get("main_agent", {}).get("state", {})
    main_messages = main_state.get("message_history", [])
    summary = main_state.get("summary", "")

    # Count worker calls from main_agent messages
    worker_call_count = sum(
        1
        for m in main_messages
        if m["role"] == "assistant" and "execute_subtask" in get_content_text(m.get("content", ""))
    )

    # Build worker trajectories for all calls
    worker_runs_data = data.get("worker_runs", {}).get("agent-worker", [])

    if worker_runs_data:
        # New format: all worker runs preserved in worker_runs field
        worker_runs_all = []
        for run_entry in worker_runs_data:
            run_state = run_entry.get("state", {})
            run_messages = run_state.get("message_history", [])
            if run_messages:
                worker_runs_all.append(convert_worker_messages(run_messages))
            else:
                worker_runs_all.append(None)
    else:
        # Legacy format: only last worker invocation in agent_states
        worker_state = agent_states.get("agent-worker", {}).get("state", {})
        worker_messages = worker_state.get("message_history", [])
        last_trajectory = convert_worker_messages(worker_messages) if worker_messages else None
        # Place last trajectory at the correct index
        worker_runs_all = [None] * worker_call_count
        if last_trajectory and worker_call_count > 0:
            worker_runs_all[worker_call_count - 1] = last_trajectory

    # Convert orchestrator trajectory
    orchestrator_turns = convert_orchestrator(main_messages, worker_runs_all, worker_call_count)

    # Extract plan
    plan_snapshot = extract_plan_from_system_prompt(main_messages)

    # Extract config
    config = extract_config_from_system(main_messages)

    # Extract model info from step_logs
    for log in step_logs:
        if log.get("type") == "log_debug" and "service_tier" in log.get("msg", ""):
            config.setdefault("service_tier", re.search(r"service_tier='(\w+)'", log["msg"]).group(1) if re.search(r"service_tier='(\w+)'", log["msg"]) else None)
            break

    # Compute metadata
    duration_s = None
    if task_meta.get("start_time") and task_meta.get("end_time"):
        from datetime import datetime

        start = datetime.fromisoformat(task_meta["start_time"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(task_meta["end_time"].replace("Z", "+00:00"))
        duration_s = int((end - start).total_seconds())

    # Count worker turns per call (approximate from tool_result lengths)
    worker_turns_per_call = []
    for turn in orchestrator_turns:
        if turn.get("tool_call", {}).get("name") == "execute_subtask":
            if "worker_trajectory" in turn:
                worker_turns_per_call.append(len(turn["worker_trajectory"]))
            else:
                worker_turns_per_call.append(None)

    result = {
        "question": task_meta.get("task_description", ""),
        "config": config,
        "trajectory": {
            "orchestrator": orchestrator_turns,
        },
        "final_answer": summary or task_meta.get("final_boxed_answer", ""),
        "plan_snapshot": plan_snapshot,
        "metadata": {
            "task_id": task_meta.get("task_id", ""),
            "status": task_meta.get("status", ""),
            "total_orchestrator_turns": len(orchestrator_turns),
            "total_worker_calls": worker_call_count,
            "worker_turns_per_call": worker_turns_per_call,
            "duration_s": duration_s,
            "source_file": input_path.name,
        },
    }

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Convert MiroFlow logs to QA-trajectory format"
    )
    parser.add_argument("input", help="Input file or directory")
    parser.add_argument("--output", "-o", help="Output file path")
    parser.add_argument("--output-dir", help="Output directory for batch mode")
    parser.add_argument("--batch", action="store_true", help="Process all task_*.json in directory")
    parser.add_argument("--pretty", action="store_true", help="Pretty print JSON output")
    args = parser.parse_args()

    input_path = Path(args.input)

    if args.batch:
        if not input_path.is_dir():
            print(f"Error: {input_path} is not a directory", file=sys.stderr)
            sys.exit(1)

        output_dir = Path(args.output_dir) if args.output_dir else input_path / "qa_trajectories"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Legacy monoliths + Path B run dirs (traces/trajectory.jsonl).
        files = sorted(input_path.rglob("task_*.json"))
        files += [p.parent for p in input_path.rglob("traces/meta.json")]
        print(f"Found {len(files)} task files")

        for f in files:
            try:
                result = convert_file(f)
                # Path B target is a traces dir ("traces"); name output by the
                # run dir so batch outputs stay distinct.
                stem = f.parent.name if f.name == "traces" else f.stem
                out_name = stem + "_qa.json"
                out_path = output_dir / out_name
                with open(out_path, "w", encoding="utf-8") as out:
                    json.dump(result, out, ensure_ascii=False, indent=2 if args.pretty else None)
                print(f"  ✓ {f.name} → {out_name}")
            except Exception as e:
                print(f"  ✗ {f.name}: {e}", file=sys.stderr)

        print(f"\nDone. Output in: {output_dir}")

    else:
        if not input_path.is_file():
            print(f"Error: {input_path} is not a file", file=sys.stderr)
            sys.exit(1)

        result = convert_file(input_path)

        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2 if args.pretty else None)
            print(f"Output: {out_path}")
        else:
            json.dump(result, sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()