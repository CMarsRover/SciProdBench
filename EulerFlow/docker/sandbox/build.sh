#!/usr/bin/env bash
# Build the EulerFlow local sandbox image.
#
# Usage:
#   ./docker/sandbox/build.sh                 # tag eulerflow-sandbox:latest
#   ./docker/sandbox/build.sh my-tag          # tag eulerflow-sandbox:my-tag
set -euo pipefail

TAG="${1:-latest}"
IMAGE="eulerflow-sandbox:${TAG}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[build.sh] Building ${IMAGE} from ${SCRIPT_DIR}"
docker build \
  --build-arg "APT_MIRROR=${APT_MIRROR:-https://deb.debian.org/debian}" \
  --build-arg "APT_SECURITY_MIRROR=${APT_SECURITY_MIRROR:-https://deb.debian.org/debian-security}" \
  -t "${IMAGE}" "${SCRIPT_DIR}"

echo "[build.sh] Done. Image: ${IMAGE}"
docker image inspect "${IMAGE}" --format 'Size: {{.Size}} bytes' || true
