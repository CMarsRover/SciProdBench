#!/bin/bash
# Oracle for q_eb8c7eed. Base image has no scientific stack.
# Install and verify the locked table-analysis stack here (not in the image).
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"

# Source run.py uses pandas/numpy/scipy. Old MLS-Bench requirements also
# listed scikit-learn as the core scientific stack. Do not pull torch/CUDA.
python3 -m pip install -q numpy pandas scipy scikit-learn matplotlib

python3 - <<'PY'
"""Fail non-zero if the required scientific stack is missing."""
from __future__ import annotations

import importlib
import subprocess
import sys

# pip name -> import name
required = {
    "numpy": "numpy",
    "pandas": "pandas",
    "scipy": "scipy",
    "scikit-learn": "sklearn",
    "matplotlib": "matplotlib",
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

# torch / torchvision were in the old MLS-Bench training image only.
# Proxy grid is a numpy logistic head; no torch needed.
print("skip torch/torchvision: proxy experiment is numpy-only")

if missing:
    print("package verification failed:", *missing, sep="\n", file=sys.stderr)
    sys.exit(1)
print("package verification ok")
PY

cp -f "$HERE/oracle.py" "$APP/coding/batch_size_mechanism_oracle.py"
cp -f "$HERE/proxy_protocol.py" "$APP/coding/proxy_protocol.py"
export APP
cd "$APP"
python3 "$APP/coding/batch_size_mechanism_oracle.py"
