#!/usr/bin/env bash
# Build the MiroFlow local sandbox image.
#
# Usage:
#   ./docker/sandbox/build.sh                 # tag miroflow-sandbox:latest
#   ./docker/sandbox/build.sh my-tag          # tag miroflow-sandbox:my-tag
set -euo pipefail

TAG="${1:-latest}"
IMAGE="miroflow-sandbox:${TAG}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[build.sh] Building ${IMAGE} from ${SCRIPT_DIR}"
docker build -t "${IMAGE}" "${SCRIPT_DIR}"

echo "[build.sh] Done. Image: ${IMAGE}"
docker image inspect "${IMAGE}" --format 'Size: {{.Size}} bytes' || true
