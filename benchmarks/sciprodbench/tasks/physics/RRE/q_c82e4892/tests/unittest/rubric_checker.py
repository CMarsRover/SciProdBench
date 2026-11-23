#!/usr/bin/env python3
"""
rubric_checker.py — Pure engine for physics sandbox rubric checking.

Per-task rubric specs  →  <task_dir>/rubric.json
Per-task custom logic  →  <task_dir>/rubric_custom.py

This file contains NO task-specific code and never needs to change
when new tasks are added.

Usage:
    python rubric_checker.py                   # all q_* tasks
    python rubric_checker.py <task_dir_path>   # single task
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class Check:
    name: str
    layer: int
    weight: float
    passed: bool
    status: str     # PASS | FAIL | MISSING | ERROR
    observed: str
    expected: str
    citation: str


# ---------------------------------------------------------------------------
# Shared utilities
# Exported so rubric_custom.py files can import them:
#   from rubric_checker import _read_csv, _f, _agg_vals, ...
# ---------------------------------------------------------------------------

def _read_csv(path: Path) -> Optional[List[Dict]]:
    if not path.exists():
        return None
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))

def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""

def _f(val, default=float("nan")) -> float:
    try:
        return float(val) if val not in ("", None) else default
    except (TypeError, ValueError):
        return default

def _unique(rows, col: str) -> set:
    return {r.get(col, "") for r in (rows or [])} - {""}

def _normalized_filter_value(value) -> str:
    """Normalize common CSV boolean spellings without changing other literals."""
    text = str(value).strip()
    lowered = text.lower()
    if lowered in {"1", "true", "yes", "y"}:
        return "__bool_true__"
    if lowered in {"0", "false", "no", "n"}:
        return "__bool_false__"
    return text

def _filter_rows(rows, filt: Dict) -> List[Dict]:
    return [
        r
        for r in (rows or [])
        if all(
            _normalized_filter_value(r.get(k, ""))
            == _normalized_filter_value(v)
            for k, v in filt.items()
        )
    ]

def _agg_vals(rows, col: str, transform: Optional[str] = None) -> List[float]:
    out = []
    for r in rows:
        v = _f(r.get(col))
        if not math.isfinite(v):
            continue
        if transform == "abs":
            v = abs(v)
        out.append(v)
    return out

def _contains_any(text: str, keywords: List[str]) -> bool:
    t = text.lower()
    return any(k.lower() in t for k in keywords)


# ---------------------------------------------------------------------------
# Alias-aware file / column resolution
# Spec keys: file, file_aliases, column, column_aliases, search ("any_csv")
# Aliases are human-curated names only — never pair columns by numeric values.
# ---------------------------------------------------------------------------

_SKIP_CSV_NAMES = {"rubric_check_results.csv"}


def _file_name_list(spec: Dict) -> List[str]:
    names: List[str] = []
    for key in ("file",):
        v = spec.get(key)
        if v:
            names.append(v)
    for v in spec.get("file_aliases") or []:
        if v and v not in names:
            names.append(v)
    return names


def _col_name_list(spec: Dict) -> List[str]:
    names: List[str] = []
    v = spec.get("column")
    if v:
        names.append(v)
    for v in spec.get("column_aliases") or []:
        if v and v not in names:
            names.append(v)
    return names


def _iter_result_csvs(results: Path) -> List[Path]:
    if not results.exists():
        return []
    out = []
    for p in sorted(results.rglob("*.csv")):
        if p.name in _SKIP_CSV_NAMES:
            continue
        out.append(p)
    return out


def _candidate_files(results: Path, spec: Dict) -> List[Path]:
    """Resolve spec['file'] then file_aliases (exact path, then basename rglob)."""
    found: List[Path] = []
    seen = set()
    for name in _file_name_list(spec):
        exact = results / name
        if exact.exists() and exact.is_file() and exact not in seen:
            found.append(exact)
            seen.add(exact)
            continue
        base = Path(name).name
        for q in results.rglob(base) if results.exists() else []:
            if q.is_file() and q not in seen:
                found.append(q)
                seen.add(q)
    return found


def _match_column(rows: Optional[List[Dict]], spec: Dict) -> Optional[str]:
    """Return the actual header matching column / column_aliases (no value matching)."""
    if not rows:
        return None
    cols = list(rows[0].keys())
    wanted = _col_name_list(spec)
    for w in wanted:
        if w in cols:
            return w
    lower = {c.lower(): c for c in cols}
    for w in wanted:
        if w.lower() in lower:
            return lower[w.lower()]
    return None


def _load_for_spec(
    spec: Dict, results: Path
) -> Tuple[Optional[List[Dict]], Optional[Path], Optional[str]]:
    """Load CSV rows for a check.

    Order: named file → file_aliases → if search=='any_csv', any results CSV
    whose header contains column or column_aliases. Never matches by values.
    """
    needed_col = bool(_col_name_list(spec))
    files = _candidate_files(results, spec)
    for p in files:
        rows = _read_csv(p)
        if rows is None:
            continue
        if not needed_col:
            return rows, p, None
        col = _match_column(rows, spec)
        if col:
            return rows, p, col
    if spec.get("search") == "any_csv" and needed_col:
        for p in _iter_result_csvs(results):
            rows = _read_csv(p)
            if not rows:
                continue
            col = _match_column(rows, spec)
            if col:
                return rows, p, col
    if files:
        rows = _read_csv(files[0])
        col = _match_column(rows, spec) if rows else None
        return rows, files[0], col
    return None, None, None


def _rel(results: Path, path: Optional[Path]) -> str:
    if path is None:
        return ""
    try:
        return str(path.relative_to(results))
    except ValueError:
        return path.name


# ---------------------------------------------------------------------------
# Declarative check handlers
# ---------------------------------------------------------------------------

def _h_file_exists(spec: Dict, results: Path) -> Tuple[bool, str]:
    files = _candidate_files(results, spec)
    if files:
        hit = _rel(results, files[0])
        return True, f"{hit} present (canonical {spec.get('file')})"
    return False, f"{spec.get('file')} missing (aliases={spec.get('file_aliases') or []})"


def _h_column_exists(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows, path, col = _load_for_spec(spec, results)
    if path is None or rows is None:
        return False, f"{spec.get('file')} missing"
    if not col:
        return False, (
            f"column '{spec.get('column')}' absent in {_rel(results, path)} "
            f"(aliases={spec.get('column_aliases') or []})"
        )
    return True, f"column '{col}' present in {_rel(results, path)}"


def _h_row_filter_count(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows, path, _col = _load_for_spec(spec, results)
    if path is None or rows is None:
        return False, f"{spec.get('file')} missing"
    filt = spec.get("filter", {})
    n = len(_filter_rows(rows, filt))
    min_c = spec.get("min_count", 1)
    return n >= min_c, f"{n} rows match {filt} in {_rel(results, path)} (need >= {min_c})"


def _h_unique_count(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows, path, col = _load_for_spec(spec, results)
    if path is None or rows is None:
        return False, f"{spec.get('file')} missing"
    if not col:
        return False, f"column '{spec.get('column')}' absent in {_rel(results, path)}"
    vals = _unique(rows, col)
    n = len(vals)
    min_c = spec.get("min_count", 1)
    shown = sorted(str(v) for v in vals)
    return n >= min_c, f"{n} unique value(s) in '{col}' ({_rel(results, path)}): {shown}"


def _h_numeric_agg(spec: Dict, results: Path) -> Tuple[bool, str]:
    rows, path, col = _load_for_spec(spec, results)
    if path is None or rows is None:
        return False, f"{spec.get('file')} missing"
    if not col:
        return False, f"column '{spec.get('column')}' absent in {_rel(results, path)}"
    filt = spec.get("filter", {})
    if filt:
        rows = _filter_rows(rows, filt)
    if not rows:
        return False, f"no rows after filter {filt} in {_rel(results, path)}"
    vals = _agg_vals(rows, col, spec.get("transform"))
    if not vals:
        return False, f"no finite values in '{col}' ({_rel(results, path)}; filter={filt or 'none'})"
    agg = spec.get("aggregate", "max")
    result = {"max": max, "min": min, "mean": lambda v: sum(v) / len(v)}[agg](vals)
    lo, hi = spec.get("min"), spec.get("max")
    ok = (lo is None or result >= lo) and (hi is None or result <= hi)
    bounds = f">= {lo}" if hi is None else (f"<= {hi}" if lo is None else f"in [{lo}, {hi}]")
    extra = (f", filter={filt}" if filt else "") + (
        f", transform={spec['transform']}" if spec.get("transform") else ""
    )
    return ok, (
        f"{agg}('{col}'{extra}) = {result:.4e} in {_rel(results, path)}  (expected {bounds})"
    )


_HANDLERS: Dict[str, Callable] = {
    "file_exists":      _h_file_exists,
    "column_exists":    _h_column_exists,
    "row_filter_count": _h_row_filter_count,
    "unique_count":     _h_unique_count,
    "numeric_agg":      _h_numeric_agg,
}


# ---------------------------------------------------------------------------
# Dynamic loader — no task-specific knowledge here
# ---------------------------------------------------------------------------

def _load_custom_fns(task_dir: Path) -> Dict[str, Callable]:
    """Import CUSTOM_FNS dict from <task_dir>/rubric_custom.py, if present."""
    custom_path = task_dir / "rubric_custom.py"
    if not custom_path.exists():
        return {}
    engine_dir = str(Path(__file__).parent)
    if engine_dir not in sys.path:
        sys.path.insert(0, engine_dir)
    spec = importlib.util.spec_from_file_location("rubric_custom", custom_path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "CUSTOM_FNS", {})


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

def run_task(task_dir: Path) -> Tuple[Optional[List[Check]], Optional[str]]:
    rubric_path = task_dir / "rubric.json"
    if not rubric_path.exists():
        return None, f"rubric.json not found in {task_dir}"

    rubric     = json.loads(rubric_path.read_text(encoding="utf-8"))
    custom_fns = _load_custom_fns(task_dir)
    results    = task_dir / "results"
    if not results.exists():
        return [], "results/ directory absent — agent has not run yet"

    checks = []
    for spec in rubric.get("checks", []):
        name, layer, weight = spec["name"], spec["layer"], spec["weight"]
        expected, citation  = spec.get("expected", ""), spec.get("citation", "")
        ctype               = spec.get("type", "")
        try:
            if ctype == "custom":
                fn_name = spec.get("fn", "")
                fn = custom_fns.get(fn_name)
                if fn is None:
                    passed, observed, status = False, f"fn '{fn_name}' missing from rubric_custom.py", "ERROR"
                else:
                    passed, observed = fn(spec, results)
                    status = "PASS" if passed else "FAIL"
            elif ctype in _HANDLERS:
                passed, observed = _HANDLERS[ctype](spec, results)
                status = "MISSING" if not passed and "missing" in observed.lower() \
                    else ("PASS" if passed else "FAIL")
            else:
                passed, observed, status = False, f"unknown check type '{ctype}'", "ERROR"
        except Exception as exc:
            passed, observed, status = False, f"exception: {exc}", "ERROR"

        checks.append(Check(name, layer, weight, passed, status, observed, expected, citation))

    return checks, None


# ---------------------------------------------------------------------------
# Scoring and reporting
# ---------------------------------------------------------------------------

def _score(checks: List[Check]):
    def wp(lst):
        tw = sum(c.weight for c in lst)
        pw = sum(c.weight for c in lst if c.passed)
        return pw, tw
    return wp([c for c in checks if c.layer == 1]), wp([c for c in checks if c.layer == 2])


def _print_report(task_dir: Path, checks: List[Check], error: Optional[str] = None):
    print(f"# Rubric check — {task_dir.name}")
    if error:
        print(f"ERROR: {error}\n"); return
    (l1p, l1t), (l2p, l2t) = _score(checks)
    tp, tt = l1p + l2p, l1t + l2t
    print(f"Score  {tp:.1f} / {tt:.1f}  ({100*tp/tt:.0f}%)" if tt else "Score  n/a")
    print(f"  Layer 1 (analytical dimensions)  {l1p:.1f} / {l1t:.1f}")
    print(f"  Layer 2 (numerical tolerances)   {l2p:.1f} / {l2t:.1f}\n")
    for passed_filter in (False, True):
        for c in checks:
            if c.passed != passed_filter:
                continue
            mark = "✓" if c.passed else "✗"
            print(f"{mark} {c.name}  [L{c.layer} w={c.weight}]  {c.status}")
            if not c.passed or c.layer == 2:
                print(f"    observed : {c.observed}")
            if not c.passed:
                print(f"    expected : {c.expected}")
            if c.citation:
                print(f"    citation : {c.citation}")
            print()


def _write_csv(task_dir: Path, checks: List[Check]):
    out = task_dir / "results" / "rubric_check_results.csv"
    fields = ["check_name", "layer", "weight", "passed", "status",
              "observed", "expected", "citation"]
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for c in checks:
            w.writerow({"check_name": c.name, "layer": c.layer, "weight": c.weight,
                        "passed": int(c.passed), "status": c.status,
                        "observed": c.observed, "expected": c.expected,
                        "citation": c.citation})


def main():
    base = Path(__file__).resolve().parent
    task_dirs = ([Path(sys.argv[1]).resolve()] if len(sys.argv) > 1
                 else sorted(p for p in base.iterdir()
                             if p.is_dir() and p.name.startswith("q_")))
    summary = []
    for td in task_dirs:
        checks, err = run_task(td)
        _print_report(td, checks or [], err)
        if checks:
            _write_csv(td, checks)
            (l1p, l1t), (l2p, l2t) = _score(checks)
            tt = l1t + l2t
            summary.append({"task": td.name,
                             "l1": f"{l1p:.1f}/{l1t:.1f}",
                             "l2": f"{l2p:.1f}/{l2t:.1f}",
                             "pct": f"{100*(l1p+l2p)/tt:.0f}%" if tt else "N/A",
                             "fail": sum(1 for c in checks if not c.passed)})
    if len(summary) > 1:
        print("=" * 60)
        print(f"{'task':<52} {'L1':>6} {'L2':>6} {'%':>5} {'fail':>4}")
        for r in summary:
            print(f"{r['task']:<52} {r['l1']:>6} {r['l2']:>6} {r['pct']:>5} {r['fail']:>4}")


if __name__ == "__main__":
    main()
