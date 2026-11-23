#!/bin/bash
# Harbor verifier entrypoint for this MLS-Bench task.
set -uo pipefail
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE LD_PRELOAD LD_LIBRARY_PATH
export PYTHONNOUSERSITE=1
mkdir -p /logs/verifier
PYTHON_BIN=/usr/local/bin/python3
[ -x "$PYTHON_BIN" ] || PYTHON_BIN=$(command -v python3)
"$PYTHON_BIN" -I -m pytest /tests/test_outputs.py -q -p no:cacheprovider
rc=$?
if [ ! -s /logs/verifier/reward.txt ]; then
  echo 0 > /logs/verifier/reward.txt
fi
if [ "$rc" -ne 0 ]; then
  echo "verifier failed with rc=$rc" >&2
fi
exit 0
