#!/bin/bash
# Harbor verifier: grade /app artifacts; write 1/0 to /logs/verifier/reward.txt
set -euo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
mkdir -p /logs/verifier
APP="${APP:-/app}"
export APP
export WORKSPACE="$APP"
if [ -z "${TEST_DIR:-}" ]; then
  TEST_DIR="/tests"
fi
export TEST_DIR
cd "$APP"
# Prefer preinstalled pytest; fall back to Tsinghua mirror (PyPI SSL often flakes).
python3 -c 'import pytest' 2>/dev/null || \
  python3 -m pip install -q pytest numpy pandas scipy -i https://pypi.tuna.tsinghua.edu.cn/simple
set +e
python3 -m pytest "${TEST_DIR}/test_outputs.py" -rA -p no:cacheprovider
rc=$?
set -e
if [ "$rc" -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
exit "$rc"
