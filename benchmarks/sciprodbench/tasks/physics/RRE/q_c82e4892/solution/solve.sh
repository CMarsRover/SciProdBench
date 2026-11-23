#!/bin/bash
# Oracle for q_c82e4892. Base image has no scientific stack.
# analyze_polymer gold is stdlib-only; pip keeps the Harbor family convention.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$APP/coding" "$APP/results" "$APP/results/figures"
python3 -m pip install -q numpy pandas
cp -f "$HERE/oracle.py" "$APP/coding/polymer_elastic_range_oracle.py"
export APP
cd "$APP"
python3 "$APP/coding/polymer_elastic_range_oracle.py"
