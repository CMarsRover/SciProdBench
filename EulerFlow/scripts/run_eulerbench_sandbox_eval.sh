#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2025 MiromindAI
# SPDX-License-Identifier: Apache-2.0
#
# EulerBench 沙盒题批量评测：多模型 × 生物/化学/物理/CS 沙盒 query 集。
# 使用 agent_baseline_search_code（search + code sandbox），默认依次跑 glm-5.1 与 kimi-k2.7。
#
# Usage:
#   ./scripts/run_eulerbench_sandbox_eval.sh
#   ./scripts/run_eulerbench_sandbox_eval.sh --physics-only
#   ./scripts/run_eulerbench_sandbox_eval.sh --computerscience-only
#   ./scripts/run_eulerbench_sandbox_eval.sh --model config/llm/base_gpt.yaml
#   ./scripts/run_eulerbench_sandbox_eval.sh --dry-run
#   ./scripts/run_eulerbench_sandbox_eval.sh --resume-from logs/eval_batch/eulerbench_sandbox/physics/batch_20260627_154832/default/reports
#
# 输出目录（默认）:
#   logs/eval_batch/eulerbench_sandbox/{biology,chemistry,physics,computerscience}/batch_<timestamp>/<model>/

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

AGENT_CONFIG="config/eulerbench/agent_baseline_search_code.yaml"
OUTPUT_BASE="logs/eval_batch/eulerbench_sandbox"
MAX_CONCURRENT=1

DEFAULT_MODELS=(
    config/llm/base_glm51.yaml
    config/llm/base_kimi27.yaml
)

RUN_BIOLOGY=1
RUN_PHYSICS=1
RUN_CHEMISTRY=1
RUN_COMPUTERSCIENCE=1
DRY_RUN=0
RESUME_FROM=()
EXTRA_ARGS=()
MODELS=("${DEFAULT_MODELS[@]}")

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

usage() {
    cat <<'EOF'
EulerBench 沙盒题多模型批量评测

Usage:
  ./scripts/run_eulerbench_sandbox_eval.sh [options] [-- extra run_eval_batch args]

Options:
  --biology-only          只跑 data/biology_sandbox_queries.jsonl
  --physics-only          只跑 data/physics_sandbox_queries.jsonl
  --chemistry-only        只跑 data/chemistry_sandbox_queries.jsonl
  --computerscience-only  只跑 data/computerscience_sandbox_queries.jsonl
  --model <path>          指定 LLM 配置（可重复；默认 base_glm51 + base_kimi27）
  --max-concurrent <n>    每个模型内部并发数（默认 1）
  --output-base <dir>     输出根目录（默认 logs/eval_batch/eulerbench_sandbox）
  --config <path>         Agent 配置（默认 config/eulerbench/agent_baseline_search_code.yaml）
  --dry-run               只检查待跑 task，不调用 LLM
  --resume-from <dir>     续跑：跳过已完成 report（可多次）
  -h, --help              显示帮助

默认模型:
  base_glm51, base_kimi27

示例:
  ./scripts/run_eulerbench_sandbox_eval.sh
  ./scripts/run_eulerbench_sandbox_eval.sh --computerscience-only
  ./scripts/run_eulerbench_sandbox_eval.sh --physics-only --model config/llm/base_gpt.yaml
  ./scripts/run_eulerbench_sandbox_eval.sh -- --task-max-retry 2
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --biology-only)
            RUN_BIOLOGY=1
            RUN_PHYSICS=0
            RUN_CHEMISTRY=0
            RUN_COMPUTERSCIENCE=0
            shift
            ;;
        --physics-only)
            RUN_BIOLOGY=0
            RUN_PHYSICS=1
            RUN_CHEMISTRY=0
            RUN_COMPUTERSCIENCE=0
            shift
            ;;
        --chemistry-only)
            RUN_BIOLOGY=0
            RUN_PHYSICS=0
            RUN_CHEMISTRY=1
            RUN_COMPUTERSCIENCE=0
            shift
            ;;
        --computerscience-only)
            RUN_BIOLOGY=0
            RUN_PHYSICS=0
            RUN_CHEMISTRY=0
            RUN_COMPUTERSCIENCE=1
            shift
            ;;
        --model)
            if [[ $# -lt 2 ]]; then
                echo -e "${RED}Error: --model requires a path${NC}" >&2
                exit 1
            fi
            if [[ "${MODELS[0]}" == "${DEFAULT_MODELS[0]}" && ${#MODELS[@]} -eq ${#DEFAULT_MODELS[@]} ]]; then
                MODELS=()
            fi
            MODELS+=("$2")
            shift 2
            ;;
        --max-concurrent)
            MAX_CONCURRENT="$2"
            shift 2
            ;;
        --output-base)
            OUTPUT_BASE="$2"
            shift 2
            ;;
        --config)
            AGENT_CONFIG="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --resume-from)
            if [[ $# -lt 2 ]]; then
                echo -e "${RED}Error: --resume-from requires a directory${NC}" >&2
                exit 1
            fi
            RESUME_FROM+=("$2")
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        --)
            shift
            EXTRA_ARGS+=("$@")
            break
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}" >&2
            usage
            exit 1
            ;;
    esac
done

if [[ ${#MODELS[@]} -eq 0 ]]; then
    echo -e "${RED}Error: no models selected${NC}" >&2
    exit 1
fi

if [[ ! -f "$AGENT_CONFIG" ]]; then
    echo -e "${RED}Error: agent config not found: $AGENT_CONFIG${NC}" >&2
    exit 1
fi

for model in "${MODELS[@]}"; do
    if [[ ! -f "$model" ]]; then
        echo -e "${RED}Error: model config not found: $model${NC}" >&2
        exit 1
    fi
done

QUERY_JOBS=()
if [[ "$RUN_BIOLOGY" -eq 1 ]]; then
    QUERY_JOBS+=("biology:data/biology_sandbox_queries.jsonl")
fi
if [[ "$RUN_CHEMISTRY" -eq 1 ]]; then
    QUERY_JOBS+=("chemistry:data/chemistry_sandbox_queries.jsonl")
fi
if [[ "$RUN_PHYSICS" -eq 1 ]]; then
    QUERY_JOBS+=("physics:data/physics_sandbox_queries.jsonl")
fi
if [[ "$RUN_COMPUTERSCIENCE" -eq 1 ]]; then
    QUERY_JOBS+=("computerscience:data/computerscience_sandbox_queries.jsonl")
fi

if [[ ${#QUERY_JOBS[@]} -eq 0 ]]; then
    echo -e "${RED}Error: no query sets selected${NC}" >&2
    exit 1
fi

for job in "${QUERY_JOBS[@]}"; do
    label="${job%%:*}"
    queries="${job#*:}"
    if [[ ! -f "$queries" ]]; then
        echo -e "${RED}Error: queries file not found: $queries${NC}" >&2
        exit 1
    fi
done

# 与手动 deepseek 命令一致：避免 .env 里的 OPENAI_* 覆盖各 base_*.yaml 中的 relay 配置
unset OPENAI_API_KEY OPENAI_BASE_URL SUMMARY_LLM_API_KEY SUMMARY_LLM_BASE_URL || true

echo "============================================================"
echo "EulerBench Sandbox Eval — multi-model batch"
echo "============================================================"
echo -e "${YELLOW}Agent config:${NC}     $AGENT_CONFIG"
echo -e "${YELLOW}Max concurrent:${NC}   $MAX_CONCURRENT"
echo -e "${YELLOW}Output base:${NC}      $OUTPUT_BASE"
echo -e "${YELLOW}Models (${#MODELS[@]}):${NC}"
for model in "${MODELS[@]}"; do
    echo "  - $model"
done
echo -e "${YELLOW}Query sets:${NC}"
for job in "${QUERY_JOBS[@]}"; do
    echo "  - ${job#*:}  (${job%%:*})"
done
if [[ ${#RESUME_FROM[@]} -gt 0 ]]; then
    echo -e "${YELLOW}Resume from:${NC}"
    for dir in "${RESUME_FROM[@]}"; do
        echo "  - $dir"
    done
fi
if [[ "$DRY_RUN" -eq 1 ]]; then
    echo -e "${YELLOW}Mode:${NC}             dry-run"
fi
echo ""

OVERALL_EXIT=0

for job in "${QUERY_JOBS[@]}"; do
    label="${job%%:*}"
    queries="${job#*:}"

    echo ""
    echo "============================================================"
    echo -e "${GREEN}Starting: $label${NC}"
    echo "  queries: $queries"
    echo "  output:  $OUTPUT_BASE/$label/"
    echo "============================================================"

    CMD=(
        uv run python scripts/run_eval_batch.py
        --queries "$queries"
        --config "$AGENT_CONFIG"
        --model "${MODELS[@]}"
        --max-concurrent "$MAX_CONCURRENT"
        --output-dir "$OUTPUT_BASE/$label"
    )

    if [[ "$DRY_RUN" -eq 1 ]]; then
        CMD+=(--dry-run)
    fi

    if [[ ${#RESUME_FROM[@]} -gt 0 ]]; then
        CMD+=(--skip-completed-from "${RESUME_FROM[@]}")
    fi

    if [[ ${#EXTRA_ARGS[@]} -gt 0 ]]; then
        CMD+=("${EXTRA_ARGS[@]}")
    fi

    echo -e "${YELLOW}Command:${NC}"
    printf '  %q' "${CMD[@]}"
    echo ""
    echo ""

    if ! "${CMD[@]}"; then
        echo -e "${RED}✗ Failed: $label${NC}" >&2
        OVERALL_EXIT=1
    else
        echo -e "${GREEN}✓ Completed: $label${NC}"
    fi
done

echo ""
if [[ "$OVERALL_EXIT" -eq 0 ]]; then
    echo -e "${GREEN}All query sets finished successfully.${NC}"
else
    echo -e "${RED}Some query sets failed. Check logs under $OUTPUT_BASE${NC}" >&2
fi

exit "$OVERALL_EXIT"
