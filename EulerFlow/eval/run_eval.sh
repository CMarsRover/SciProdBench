#!/usr/bin/env bash
# Usage: eval/run_eval.sh single|multi [options]
#        eval/run_eval.sh ablation [batch options]
#
#   single   one agent, search and code (Harbor baseline)
#   multi    multi-agent deep research and compute (MDR)
#   --review full|coordinator|none   multi only, default full
#   ablation compare multi/full, multi/none and single on the same task list
#
#   --task <directory>      foreground Harbor task
#   --tasks <file|name>     tmux batch, e.g. reviewtask (default: 12 tasks)
#   --model <name>          override EULERFLOW_MODEL in EulerFlow/.env
#   --protocol openai       OpenAI function tools for every role (default)
#   --logs <dir>            default EulerFlow/logs/eval
#   --name <run>            batch directory and session name
#   --parallel <n>          concurrent batch trials (default 2)
#   --memory <mb> --cpus <n>   batch container limits
#   --status | --follow [-v] | --stop    manage a batch
#   --dry-run               show the plan without starting Harbor
#
# Examples from EulerFlow/:
#   eval/run_eval.sh single --task ../../../harborformat/chemistry/q_909fa571
#   eval/run_eval.sh multi --tasks reviewtask --name my_run
#   eval/run_eval.sh multi --review none --tasks reviewtask --dry-run
#   eval/run_eval.sh ablation --dry-run
#
# Credentials: copy .env.template to .env and fill in the providers in use.
# Legacy commands: baseline, review, coordinator, none keep their run names.

set -euo pipefail
EULERFLOW_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_ROOT="$(cd "$EULERFLOW_ROOT/../../.." && pwd)"
SCRIPTS="$REPO_ROOT/harborformat/scripts"
usage() { sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'; }
die() { echo "$*" >&2; exit 1; }

[[ $# -ge 1 ]] || { usage; exit 1; }
COMMAND="$1"; shift
REVIEW=""
case "$COMMAND" in
    single|baseline) MODE=single ;;
    multi) MODE=multi ;;
    review) MODE=multi; REVIEW=full ;;
    none|coordinator) MODE=multi; REVIEW="$COMMAND" ;;
    ablation) MODE=ablation ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown command: $COMMAND (single | multi | ablation)" ;;
esac

PROTOCOL="${EULERFLOW_TOOL_PROTOCOL:-openai}"
TASK=""
TASKS_FILE=""
RUN_NAME=""
LOGS_ROOT="$EULERFLOW_ROOT/logs/eval"
PASS=()
DRY_RUN=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --review)
            [[ "$COMMAND" == multi && -z "$REVIEW" ]] || die "Use --review once with multi"
            REVIEW="${2:?expected full, coordinator or none}"; shift 2 ;;
        --protocol) PROTOCOL="$2"; shift 2 ;;
        --task) TASK="$2"; shift 2 ;;
        --tasks) TASKS_FILE="$2"; shift 2 ;;
        --name) RUN_NAME="$2"; shift 2 ;;
        --model) export MODEL="openai/${2#openai/}"; shift 2 ;;
        --logs) LOGS_ROOT="$2"; shift 2 ;;
        --parallel|--memory|--cpus) PASS+=("$1" "$2"); shift 2 ;;
        --status|--follow|--stop|-v) PASS+=("$1"); shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $1" ;;
    esac
done

LABEL="$COMMAND"
case "$MODE" in
    single) ARMS=baseline; CONFIG=config/eulerbench/agent_baseline_search_code_harbor.yaml ;;
    multi)
        ARMS="${REVIEW:-full}"
        case "$ARMS" in
            full) CONFIG=config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml ;;
            none|coordinator)
                CONFIG="config/eulerbench/ablation/multi_deep_research_compute_phased_review_${ARMS}.yaml"
                if [[ "$COMMAND" == multi ]]; then LABEL="multi_$ARMS"; fi ;;
            *) die "Invalid --review: $ARMS (full | coordinator | none)" ;;
        esac ;;
    ablation) ARMS="full none baseline"; CONFIG="" ;;
esac
case "$PROTOCOL" in
    openai|native) PROTOCOL=openai ;;
    *) die "--protocol must be openai. Text and XML tool calls are disabled." ;;
esac
export EULERFLOW_TOOL_PROTOCOL="$PROTOCOL"
if [[ "${MODEL:-}" == *claude-opus-4-8-anthropic* ]]; then
    die "Use --model claude-opus-4-8 with an OpenAI-compatible endpoint."
fi
[[ "$LOGS_ROOT" == /* ]] || LOGS_ROOT="$PWD/$LOGS_ROOT"
[[ -n "$TASK" && "$TASK" != /* ]] && TASK="$PWD/$TASK"
if [[ -n "$TASKS_FILE" && ! -f "$TASKS_FILE" && -f "$EULERFLOW_ROOT/eval/tasks_$TASKS_FILE.txt" ]]; then
    TASKS_FILE="$EULERFLOW_ROOT/eval/tasks_$TASKS_FILE.txt"
fi
[[ -n "$TASKS_FILE" && "$TASKS_FILE" != /* ]] && TASKS_FILE="$PWD/$TASKS_FILE"
cd "$REPO_ROOT"

if [[ -n "$TASK" ]]; then
    [[ -n "$CONFIG" ]] || die "ablation requires a task list"
    [[ -z "$TASKS_FILE" && ${#PASS[@]} -eq 0 ]] || die "--task cannot be combined with batch options"
    export EULERFLOW_HARBOR_CONFIG="$CONFIG"
    [[ "$MODE" == single ]] && export MAX_TURNS="${MAX_TURNS:-200}"
    export JOBS_DIR="${JOBS_DIR:-$LOGS_ROOT/single/$LABEL}"
    if [[ "$DRY_RUN" == 1 ]]; then
        [[ -f "$TASK/task.toml" && -f "$EULERFLOW_ROOT/$CONFIG" ]] || die "Missing task or config"
        echo "mode=$MODE arm=$ARMS config=$CONFIG protocol=$PROTOCOL task=$TASK"
        exit 0
    fi
    exec "$SCRIPTS/run_phased_review.sh" "$TASK"
fi

if [[ "$DRY_RUN" == 1 ]]; then
    for option in ${PASS[@]+"${PASS[@]}"}; do
        case "$option" in --stop|--status|--follow) die "--dry-run cannot manage a batch" ;; esac
    done
fi
ARGS=(--arms "$ARMS" --name "${RUN_NAME:-$LABEL}" --logs "$LOGS_ROOT")
[[ -n "$TASKS_FILE" ]] && ARGS+=(--tasks "$TASKS_FILE")
[[ "$DRY_RUN" == 1 ]] && ARGS+=(--dry-run)
exec "$SCRIPTS/run_review_ablation.sh" "${ARGS[@]}" ${PASS[@]+"${PASS[@]}"}
