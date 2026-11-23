#!/bin/bash
# Oracle for q_7f7155b2. Base image has no scientific stack.
# analyze_dvs gold is stdlib-only; pip keeps the Harbor family convention.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 -m pip install -q numpy pandas
cp -f "$HERE/oracle.py" "$APP/coding/dvs_supg_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/dvs_supg_oracle.py"
