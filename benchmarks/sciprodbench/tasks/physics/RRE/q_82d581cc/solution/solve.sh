#!/bin/bash
# Oracle for q_82d581cc. Base image has no scientific stack.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 -m pip install -q numpy pandas scipy
cp -f "$HERE/oracle.py" "$APP/coding/climate_asymmetry_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/climate_asymmetry_oracle.py"
