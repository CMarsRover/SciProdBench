#!/bin/bash
# Oracle for q_cd32182a. Base image has no scientific stack.
# Gold runner is stdlib-only (csv / json / math); no scientific pip deps.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 - <<'PY'
"""Fail non-zero if the required (stdlib) modules are missing."""
from __future__ import annotations
import importlib
import sys
required = {"csv": "csv", "json": "json", "math": "math"}
missing: list[str] = []
for pip_name, mod_name in required.items():
    try:
        mod = importlib.import_module(mod_name)
        ver = getattr(mod, "__version__", "stdlib")
        print(f"verified import: {mod_name} {ver}")
    except Exception as exc:  # noqa: BLE001
        missing.append(f"{pip_name} ({mod_name}): {exc}")
        print(f"FAILED import: {mod_name}: {exc}", file=sys.stderr)
if missing:
    print("package verification failed:", *missing, sep="\n", file=sys.stderr)
    sys.exit(1)
print("package verification ok")
PY
cp -f "$HERE/oracle.py" "$APP/coding/cobalt_cross_coupling_oracle.py"

if [ -f "$HERE/config.json" ]; then
  cp -f "$HERE/config.json" "$APP/coding/config.json"
fi
export APP
cd "$APP"
python3 "$APP/coding/cobalt_cross_coupling_oracle.py"
