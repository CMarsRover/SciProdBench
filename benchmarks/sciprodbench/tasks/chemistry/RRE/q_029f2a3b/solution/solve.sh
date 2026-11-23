#!/bin/bash
# Oracle for q_029f2a3b (rewritten to the current instruction.md and 34-test grader).
# Base image has no scientific stack: install it, then run the analysis entry point
# required by §8.3 and build the report from its outputs.
set -euo pipefail
APP="${APP:-/app}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 -m pip install -q --no-cache-dir "numpy==2.3.2" "scipy==1.16.1" "matplotlib==3.10.5"
mkdir -p "$APP/coding" "$APP/results/figures"
cp -f "$HERE/analyze.py" "$APP/coding/analyze.py"
cp -f "$HERE/write_report.py" "$APP/coding/write_report.py"
export MPLBACKEND=Agg MPLCONFIGDIR="$APP/.mplconfig"
cd "$APP"
python3 "$APP/coding/analyze.py" --data-dir "$APP/data" --out-dir "$APP/results"
python3 "$APP/coding/write_report.py" --results "$APP/results" --report "$APP/report.md"
