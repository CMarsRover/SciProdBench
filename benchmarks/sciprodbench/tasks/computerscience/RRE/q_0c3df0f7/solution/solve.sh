#!/bin/bash
# Oracle for q_0c3df0f7. Scientific stack is already in the image.
# This script is not copied into the runtime image.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"

python3 - <<'PY'
"""Fail non-zero if the required scientific stack is missing."""
from __future__ import annotations

import importlib
import subprocess
import sys

required = {
    "numpy": "numpy",
    "pandas": "pandas",
    "scipy": "scipy",
    "networkx": "networkx"
}
missing: list[str] = []
for pip_name, mod_name in required.items():
    try:
        mod = importlib.import_module(mod_name)
        ver = getattr(mod, "__version__", "?")
        print(f"verified import: {mod_name} {ver}")
    except Exception as exc:  # noqa: BLE001
        missing.append(f"{pip_name} ({mod_name}): {exc}")
        print(f"FAILED import: {mod_name}: {exc}", file=sys.stderr)

show = subprocess.run(
    [sys.executable, "-m", "pip", "show", *required.keys()],
    check=False,
    capture_output=True,
    text=True,
)
if show.returncode != 0:
    missing.append("pip show failed for one or more required packages")
    if show.stderr:
        print(show.stderr, file=sys.stderr)
else:
    for line in show.stdout.splitlines():
        if line.startswith(("Name:", "Version:", "Location:")):
            print(f"pip show {line}")

if missing:
    print("package verification failed:", *missing, sep="\n", file=sys.stderr)
    sys.exit(1)
print("package verification ok")
PY

cp -f "$HERE/oracle.py" "$APP/coding/sc_insert_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/sc_insert_oracle.py"
