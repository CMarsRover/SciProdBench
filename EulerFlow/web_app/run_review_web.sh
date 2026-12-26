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
# The backend serves the built frontend at http://127.0.0.1:8000/.
#
# Environment (optional): WEB_SANDBOX_NAME, SANDBOX_IMAGE, SANDBOX_MEM_LIMIT,
# EULERFLOW_WEB_MODEL, MIROFLOW_PORT.

set -euo pipefail

EULERFLOW_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO_ROOT="$(cd "$EULERFLOW_ROOT/../../.." && pwd)"
NAME="${WEB_SANDBOX_NAME:-eulerflow-web-sandbox}"
IMAGE="${SANDBOX_IMAGE:-miroflow-sandbox:latest}"

# Hold the same advisory lease as the detached runner during container setup.
mkdir -p "$EULERFLOW_ROOT/web_app/sessions/.runtime"
exec 9>>"$EULERFLOW_ROOT/web_app/sessions/.runtime/sandbox.lock"
BUSY=0
"$EULERFLOW_ROOT/.venv/bin/python" -c '
import fcntl
try:
    fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit(75)
' || BUSY=$?
if [[ "$BUSY" != 0 && "$BUSY" != 75 ]]; then exit "$BUSY"; fi
if [[ "$BUSY" == 75 && -n "${1:-}" ]]; then
    echo "A research task owns the sandbox. Stop the task before resetting or removing it." >&2
    exit 1
fi

case "${1:-}" in
    --stop)  docker rm -f "$NAME" >/dev/null 2>&1 && echo "removed $NAME" || echo "no container $NAME"; exit 0 ;;
    --reset) RESET=1 ;;
    "")      RESET=0 ;;
    *)       sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac

# Validate credentials before starting or resetting a container.
# shellcheck disable=SC1091
source "$REPO_ROOT/harborformat/scripts/_llm_env.sh" web

if [[ "$BUSY" == 0 ]]; then
docker image inspect "$IMAGE" >/dev/null || {
    echo "Cannot inspect $IMAGE. Check Docker access first. If the image is missing, run $EULERFLOW_ROOT/docker/sandbox/build.sh" >&2
    exit 1
}
fi

cd "$EULERFLOW_ROOT"
export MIROFLOW_HOST="${MIROFLOW_HOST:-127.0.0.1}"
export MIROFLOW_PORT="${MIROFLOW_PORT:-8000}"
# Check the port before changing the shared sandbox or rebuilding static assets.
.venv/bin/python - <<'PY'
import os
import socket

host, port = os.environ["MIROFLOW_HOST"], int(os.environ["MIROFLOW_PORT"])
try:
    with socket.create_server((host, port), family=socket.AF_INET6 if ":" in host else socket.AF_INET):
        pass
except OSError as exc:
    raise SystemExit(f"Cannot listen on {host}:{port}: {exc}. Check permissions or set MIROFLOW_PORT.")
PY

if [[ ! -x web_app/frontend/node_modules/.bin/vite ]]; then
    npm --prefix web_app/frontend ci
fi
npm --prefix web_app/frontend run build

if [[ "$BUSY" == 0 ]]; then
if ! docker container inspect "$NAME" >/dev/null 2>&1; then
    docker run -d --name "$NAME" --user root -w /app \
        --memory "${SANDBOX_MEM_LIMIT:-3g}" "$IMAGE" sleep infinity >/dev/null
    echo "started sandbox container $NAME ($IMAGE)"
else
    if [[ "$(docker inspect -f '{{.State.Running}}' "$NAME")" != true ]]; then
        docker start "$NAME" >/dev/null
    fi
    echo "reusing sandbox container $NAME"
fi
[[ "$RESET" == 1 ]] && docker exec "$NAME" sh -c 'rm -rf /app/* /app/.[!.]* 2>/dev/null; true' && echo "emptied /app"
# The image's Python packages (numpy, pandas, ...) are installed for its user `user`,
# so the tools run as that user and /app belongs to it.
docker exec "$NAME" sh -c 'mkdir -p /app/data /app/results /app/coding /app/logs && chown -R user /app'
fi

export EULERFLOW_WEB_MODEL="${EULERFLOW_WEB_MODEL:-${MODEL#openai/}}"
export HARBOR_SANDBOX_CONTAINER="$NAME" HARBOR_SANDBOX_WORKDIR=/app HARBOR_SANDBOX_USER="${HARBOR_SANDBOX_USER:-user}"
export SANDBOX_KEEP_ALIVE=1
export EULERFLOW_WEB_SANDBOX_PREP="${EULERFLOW_WEB_SANDBOX_PREP:-1}"   # fresh /app + uploaded data per task
export MIROFLOW_DEFAULT_CONFIG="${MIROFLOW_DEFAULT_CONFIG:-config/agent_review_harness.yaml}"

# Test the same user and transfer path as the live artifacts panel.
if [[ "$BUSY" == 0 ]]; then
docker exec --user "$HARBOR_SANDBOX_USER" "$NAME" sh -ec '
    for dir in /app/coding /app/results; do
        probe=$(mktemp "$dir/.web-check.XXXXXX")
        rm "$probe"
    done'
docker exec -i --user "$HARBOR_SANDBOX_USER" "$NAME" python -I - < web_app/core/snapshot_outputs.py |
    .venv/bin/python -c 'import io, sys, zipfile
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as archive:
    if archive.testzip() or archive.comment == b"partial":
        sys.exit("Sandbox snapshot check failed")
    print("Sandbox OK: coding/results writable, snapshot readable,", len(archive.filelist), "files")'
else
    echo "Reconnecting Web to active runner; leaving the sandbox untouched."
fi
exec 9>&-

echo "config:   $MIROFLOW_DEFAULT_CONFIG (first in the page's config list)"
echo "model:    $EULERFLOW_WEB_MODEL (default config), reviewer config: $EULERFLOW_REVIEWER_LLM"
echo "protocol: openai"
echo "sandbox:  docker exec -it $NAME bash   (files under /app)"

echo "EulerFlow Web: http://$MIROFLOW_HOST:$MIROFLOW_PORT/"
exec .venv/bin/python -m web_app.main
