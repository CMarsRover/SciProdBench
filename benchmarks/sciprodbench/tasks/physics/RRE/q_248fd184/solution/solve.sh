#!/bin/bash
# Oracle for q_248fd184. Base image has no scientific stack.
# analyze_earendel gold is stdlib-only; pip keeps the Harbor family convention.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 -m pip install -q numpy pandas
cp -f "$HERE/oracle.py" "$APP/coding/earendel_sigma_star_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/earendel_sigma_star_oracle.py"
