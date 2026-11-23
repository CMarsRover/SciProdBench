#!/bin/bash
# Oracle for q_d7ad3072. Base image has no scientific stack.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 -m pip install -q numpy pandas scipy
cp -f "$HERE/oracle.py" "$APP/coding/kappa_sensitivity_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/kappa_sensitivity_oracle.py"
