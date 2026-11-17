#!/usr/bin/env bash
# Start the web backend so that it can run the review harness
# (config/agent_review_harness.yaml) on a local Docker sandbox.
#
#   web_app/run_review_web.sh            start the sandbox container and the backend
#   web_app/run_review_web.sh --reset    empty /app in the sandbox first
#   web_app/run_review_web.sh --stop     remove the sandbox container
#
# The harness works in one task container under /app. Harbor provides it during
# evaluation; here one long-lived container is created from the local sandbox image.
# Each task submitted from the web page gets a fresh /app: the backend empties it
# and puts the file uploaded with the task into /app/data (a .zip is unpacked
# there). Because all tasks share this one container, run one task at a time.
#
# Then start the frontend in another terminal: cd web_app/frontend && npm run dev
#
# Environment (optional): WEB_SANDBOX_NAME, SANDBOX_IMAGE, SANDBOX_MEM_LIMIT,
# LLM_YAML, REVIEWER_YAML, EULERFLOW_WEB_MODEL, EULERFLOW_TOOL_PROTOCOL, MIROFLOW_PORT.

set -euo pipefail

EULERFLOW_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_ROOT="$(cd "$EULERFLOW_ROOT/../../.." && pwd)"
NAME="${WEB_SANDBOX_NAME:-eulerflow-web-sandbox}"
IMAGE="${SANDBOX_IMAGE:-miroflow-sandbox:latest}"

case "${1:-}" in
    --stop)  docker rm -f "$NAME" >/dev/null 2>&1 && echo "removed $NAME" || echo "no container $NAME"; exit 0 ;;
    --reset) RESET=1 ;;
    "")      RESET=0 ;;
    *)       sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac

docker image inspect "$IMAGE" >/dev/null 2>&1 || {
    echo "Error: image $IMAGE not found. Build it: $EULERFLOW_ROOT/docker/sandbox/build.sh" >&2; exit 1; }

if [[ -z "$(docker ps -q -f "name=^${NAME}$")" ]]; then
    docker rm -f "$NAME" >/dev/null 2>&1 || true
    docker run -d --name "$NAME" --user root -w /app \
        --memory "${SANDBOX_MEM_LIMIT:-3g}" "$IMAGE" sleep infinity >/dev/null
    echo "started sandbox container $NAME ($IMAGE)"
else
    echo "using running sandbox container $NAME"
fi
[[ "$RESET" == 1 ]] && docker exec "$NAME" sh -c 'rm -rf /app/* /app/.[!.]* 2>/dev/null; true' && echo "emptied /app"
# The image's Python packages (numpy, pandas, ...) are installed for its user `user`,
# so the tools run as that user and /app belongs to it.
docker exec "$NAME" sh -c 'mkdir -p /app/data /app/results /app/coding /app/logs && chown -R user /app'

# Model credentials: coordinator/workers (OPENAI_*) and reviewer (ANTHROPIC_*).
# shellcheck disable=SC1091
source "$REPO_ROOT/harborformat/scripts/_llm_env.sh"
export ANTHROPIC_API_KEY ANTHROPIC_BASE_URL
export EULERFLOW_WEB_MODEL="${EULERFLOW_WEB_MODEL:-${MODEL#openai/}}"
export HARBOR_SANDBOX_CONTAINER="$NAME" HARBOR_SANDBOX_WORKDIR=/app HARBOR_SANDBOX_USER="${HARBOR_SANDBOX_USER:-user}"
export SANDBOX_KEEP_ALIVE=1
export EULERFLOW_WEB_SANDBOX_PREP="${EULERFLOW_WEB_SANDBOX_PREP:-1}"   # fresh /app + uploaded data per task
export MIROFLOW_DEFAULT_CONFIG="${MIROFLOW_DEFAULT_CONFIG:-config/agent_review_harness.yaml}"

echo "config:   $MIROFLOW_DEFAULT_CONFIG (first in the page's config list)"
echo "model:    $EULERFLOW_WEB_MODEL via $OPENAI_BASE_URL; reviewer via $ANTHROPIC_BASE_URL"
echo "protocol: ${EULERFLOW_TOOL_PROTOCOL:-text}"
echo "sandbox:  docker exec -it $NAME bash   (files under /app)"

cd "$EULERFLOW_ROOT"
exec .venv/bin/python -m web_app.main
