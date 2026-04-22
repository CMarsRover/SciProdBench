"""Extract the Final Report from a MiroFlow task log JSON file."""

import argparse
import json
import sys
from pathlib import Path


def extract_final_report(data: dict) -> str:
    step_logs = data.get("step_logs", [])

    # Final report is the last log_debug entry whose msg starts with "LLM Response:"
    # produced by SummaryGenerator at the end of the task.
    # First priority: find entry containing "# Final Report"
    for entry in reversed(step_logs):
        if entry.get("type") == "log_debug":
            msg: str = entry.get("msg", "")
            if "# Final Report" in msg:
                prefix = "LLM Response:"
                return msg[len(prefix):].strip() if msg.startswith(prefix) else msg.strip()

    # Second: last LLM Response entry
    for entry in reversed(step_logs):
        if entry.get("type") == "log_debug":
            msg = entry.get("msg", "")
            if msg.startswith("LLM Response:"):
                return msg[len("LLM Response:"):].strip()

    # Fallback: final_boxed_answer in task_meta
    return data.get("task_meta", {}).get("final_boxed_answer", "")


def find_latest_log(log_dir: Path) -> Path:
    candidates = sorted(
        log_dir.glob("**/task_*_attempt_*.json"),
        key=lambda p: p.stat().st_mtime,
    )
    if not candidates:
        print(f"No task log files found under {log_dir}", file=sys.stderr)
        sys.exit(1)
    return candidates[-1]


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Final Report from MiroFlow task log")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--json", type=Path, help="Path to a specific task log JSON file")
    group.add_argument(
        "--latest",
        type=Path,
        metavar="LOG_DIR",
        help="Pick the most recently modified log under this directory",
    )
    parser.add_argument(
        "--output", "-o", type=Path, default=None,
        help="Save report to this .md file (default: print to stdout)",
    )
    args = parser.parse_args()

    json_path = args.json if args.json else find_latest_log(args.latest)

    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    report = extract_final_report(data)

    if not report:
        print("No report found in the log file.", file=sys.stderr)
        sys.exit(1)

    task_question = data.get("task_meta", {}).get("task_question", "")
    output = f"# Research Report\n\n**Question:** {task_question}\n\n---\n\n{report}\n"

    if args.output:
        args.output.write_text(output, encoding="utf-8")
        print(f"Saved to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
