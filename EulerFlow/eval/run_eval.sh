#!/usr/bin/env bash
# One entry point for evaluating EulerFlow on Harbor tasks.
#
#   eval/run_eval.sh <mode> [options]
#
# Modes — which agent set-up is evaluated (see eval/README.md):
#   review        multi-agent with artifact review   (the reference harness)
#   none          multi-agent, every review layer off
#   coordinator   multi-agent, independent reviewer off
#   baseline      single agent, search + code
#   ablation      review + none + baseline on the same tasks, with a paired scoreboard
#
# What to run:
#   --task <task_dir>      one task in the foreground, with the live event log
#   --tasks <file|name>    a task list, in a detached tmux session (resumable);
#                          a bare name means eval/tasks_<name>.txt
#                          default: harborformat/scripts/review_ablation_tasks.txt (12 tasks)
#
# Options:
#   --protocol text|native   how tool calls are exchanged with the model (default text)
#   --model <name>           model of the coordinator, the workers and the baseline
#                            (default deepseek-v4-pro-0813). The name picks the client:
#                              claude-opus-4-8-anthropic   Claude over the Anthropic API
#                              claude-opus-4-8             Claude over an OpenAI-compatible relay
#                            The reviewer is always claude-opus-4-8 over the Anthropic API.
#   --parallel <n>           trials at once for a task list (default 2)
#   --logs <dir>             where results go (default env/EulerMind/EulerFlow/logs/eval)
#   --name <run>             run directory under --logs
#                            (default: <mode>, <mode>_native for --protocol native)
#   --status | --follow [-v] | --stop | --dry-run     for a task-list run
#
# Environment (optional): LLM_YAML, REVIEWER_YAML, EULERFLOW_REVIEWER_LLM, MAX_TURNS,
# AGENT_TIMEOUT_MULT — see the scripts under harborformat/scripts/ that this one calls.
#
# Examples:
#   eval/run_eval.sh review --task harborformat/chemistry/q_909fa571
#   eval/run_eval.sh review --task harborformat/chemistry/q_909fa571 --protocol native
#   eval/run_eval.sh baseline --tasks my_tasks.txt --parallel 2
#   eval/run_eval.sh review --tasks eval/tasks_reviewtask.txt --protocol native \
#                    --model claude-opus-4-8-anthropic --name claude48_native
#   eval/run_eval.sh ablation                 # the 12-task review ablation
#   eval/run_eval.sh ablation --status

set -euo pipefail

EULERFLOW_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_ROOT="$(cd "$EULERFLOW_ROOT/../../.." && pwd)"
SCRIPTS="$REPO_ROOT/harborformat/scripts"

usage() { sed -n '2,42p' "$0" | sed 's/^# \{0,1\}//'; }

[[ $# -ge 1 ]] || { usage; exit 1; }
MODE="$1"; shift
case "$MODE" in
    review)      ARMS="full";               CONFIG="config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml" ;;
    none)        ARMS="none";               CONFIG="config/eulerbench/ablation/multi_deep_research_compute_phased_review_none.yaml" ;;
    coordinator) ARMS="coordinator";        CONFIG="config/eulerbench/ablation/multi_deep_research_compute_phased_review_coordinator.yaml" ;;
    baseline)    ARMS="baseline";           CONFIG="config/eulerbench/agent_baseline_search_code_harbor.yaml" ;;
    ablation)    ARMS="full none baseline"; CONFIG="" ;;
    -h|--help)   usage; exit 0 ;;
    *)           echo "Unknown mode: $MODE (review | none | coordinator | baseline | ablation)" >&2; exit 1 ;;
esac

PROTOCOL="text"
TASK=""
TASKS_FILE=""
RUN_NAME=""
LOGS_ROOT="$EULERFLOW_ROOT/logs/eval"
PASS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        --protocol) PROTOCOL="$2"; shift 2 ;;
        --task)     TASK="$2"; shift 2 ;;
        --tasks)    TASKS_FILE="$2"; shift 2 ;;
        --name)     RUN_NAME="$2"; shift 2 ;;
        --model)    export MODEL="openai/${2#openai/}"; shift 2 ;;
        --logs)     LOGS_ROOT="$2"; shift 2 ;;
        --parallel|--memory|--cpus) PASS+=("$1" "$2"); shift 2 ;;
        --status|--follow|--stop|--dry-run|-v) PASS+=("$1"); shift ;;
        -h|--help)  usage; exit 0 ;;
        *)          echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done

# `text` means each config's own text protocol (the baseline's has extra advice on
# writing long files), so nothing is exported for it.
case "$PROTOCOL" in
    text)   unset EULERFLOW_TOOL_PROTOCOL ;;
    native) export EULERFLOW_TOOL_PROTOCOL=native ;;
    *)      echo "--protocol must be text or native" >&2; exit 1 ;;
esac

[[ "$LOGS_ROOT" == /* ]] || LOGS_ROOT="$PWD/$LOGS_ROOT"
[[ -n "$TASK" && "$TASK" != /* ]] && TASK="$PWD/$TASK"
# `--tasks reviewtask` is short for eval/tasks_reviewtask.txt
[[ -n "$TASKS_FILE" && ! -f "$TASKS_FILE" && -f "$EULERFLOW_ROOT/eval/tasks_$TASKS_FILE.txt" ]] && TASKS_FILE="$EULERFLOW_ROOT/eval/tasks_$TASKS_FILE.txt"
[[ -n "$TASKS_FILE" && "$TASKS_FILE" != /* ]] && TASKS_FILE="$PWD/$TASKS_FILE"
cd "$REPO_ROOT"

if [[ -n "$TASK" ]]; then
    [[ -n "$CONFIG" ]] || { echo "--task runs one set-up: use review, none, coordinator or baseline" >&2; exit 1; }
    export EULERFLOW_HARBOR_CONFIG="$CONFIG"
    # The single agent does all the work in one loop; its earlier runs used 200 turns.
    [[ "$MODE" == "baseline" ]] && export MAX_TURNS="${MAX_TURNS:-200}"
    export JOBS_DIR="${JOBS_DIR:-$LOGS_ROOT/single/${MODE}$([[ "$PROTOCOL" == native ]] && echo _native)}"
    exec "$SCRIPTS/run_phased_review.sh" "$TASK"
fi

if [[ -z "$RUN_NAME" ]]; then
    RUN_NAME="$MODE"
    [[ "$PROTOCOL" == "native" ]] && RUN_NAME="${RUN_NAME}_native"
fi
ARGS=(--arms "$ARMS" --name "$RUN_NAME" --logs "$LOGS_ROOT")
[[ -n "$TASKS_FILE" ]] && ARGS+=(--tasks "$TASKS_FILE")
exec "$SCRIPTS/run_review_ablation.sh" "${ARGS[@]}" ${PASS[@]+"${PASS[@]}"}
