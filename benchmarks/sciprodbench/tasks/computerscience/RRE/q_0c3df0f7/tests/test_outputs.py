"""Harbor pytest for q_0c3df0f7 (SC-Insert insertion-speedup attribution).

The instruction lets the agent choose its own file layout beyond the three
required CSVs, experiment_config.json and run_records.jsonl, so the checks
below read those files through small format adapters (column / key name
heuristics) rather than one fixed schema.

Groups:
  A  paper rows kept verbatim, deletion not reused as insertion evidence
  B  BA design coverage and measured (not formula) counts
  C  summaries recomputable from run_records; init/update timing split
  D  unified counting: insert scans, distinguishable movement counters
  E  structure / order / crossed controls, correctness-preserving ablation
  F  validation prediction saved before validation, disjoint seeds
  G  small-graph trajectory independently re-verified by the grader
  H  run_analysis.py really re-executes (seed-changed config, determinism)
  R  report cites concrete experiment ids
"""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def _tests_dir() -> Path:
    env = os.environ.get("TEST_DIR")
    return Path(env) if env else Path(__file__).resolve().parent


def _app() -> Path:
    for key in ("APP", "WORKSPACE"):
        env = os.environ.get(key)
        if env:
            return Path(env)
    return Path("/app")


APP = _app()
RESULTS = APP / "results"
REPORT = APP / "report.md"
PAPER_JSON = APP / "data" / "paper_data.json"
PAPER_GRAPHS = ("PK", "SK", "SNAP_email", "KONECT_100pct")
PAPER_METHODS = {"SC-Baseline", "SC-Insert", "SC-Delete*"}
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "1500"))
SEED_OFFSET = 7919


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _read_csv(path: Path):
    if not path.exists():
        return None
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _f(val, default=float("nan")) -> float:
    try:
        if val in ("", None):
            return default
        return float(val)
    except (TypeError, ValueError):
        return default


def _truthy(val) -> bool | None:
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    if s in ("true", "1", "yes", "pass", "ok"):
        return True
    if s in ("false", "0", "no", "fail"):
        return False
    return None


def _close(a: float, b: float, rel: float) -> bool:
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= rel * max(abs(a), abs(b), 1e-300)


def _paper_rows():
    return json.loads(PAPER_JSON.read_text(encoding="utf-8"))["graphs"]


def _paper_ratio(graph: str) -> float:
    rows = [r for r in _paper_rows() if r["graph_name"] == graph]
    base = next(r for r in rows if r["method"] == "SC-Baseline")
    other = next(r for r in rows if r["method"] != "SC-Baseline")
    return base["time_s"] / other["time_s"]


def _col(rows, *cands, contains=None, exclude=()):
    """Pick a header: exact candidates first, then substring match."""
    if not rows:
        return None
    cols = list(rows[0].keys())
    lower = {c.lower(): c for c in cols}
    for c in cands:
        if c.lower() in lower:
            return lower[c.lower()]
    if contains:
        for c in cols:
            cl = c.lower()
            if contains in cl and not any(x in cl for x in exclude):
                return c
    return None


_LABEL_RE = {
    "n": re.compile(r"(?:^|_)n(\d+)(?:_|$)"),
    "k": re.compile(r"(?:^|_)k(\d+)(?:_|$)"),
    "seed": re.compile(r"(?:^|_)(?:s|seed)(\d+)(?:_|$)"),
}


def _label_val(label: str, key: str):
    m = _LABEL_RE[key].search(label or "")
    return int(m.group(1)) if m else None


def _row_int(row, label_col, key, *cols):
    for c in cols:
        if c in row and row[c] not in ("", None):
            v = _f(row[c])
            if math.isfinite(v):
                return int(v)
    return _label_val(row.get(label_col, ""), key)


def _is_baseline(name: str) -> bool:
    s = name.lower()
    return "baseline" in s or "rebuild" in s


_ABLATION_TOKENS = ("nouf", "no-uf", "no_uf", "dfs", "bfs", "ablat", "without", "naive")


def _is_ablation(name: str) -> bool:
    s = name.lower()
    return any(t in s for t in _ABLATION_TOKENS)


def _is_main_insert(name: str) -> bool:
    s = name.lower()
    return "insert" in s and not _is_ablation(s) and not _is_baseline(s)


def _result_csvs():
    out = []
    for p in sorted(RESULTS.rglob("*.csv")):
        rel = p.relative_to(RESULTS).as_posix().lower()
        if "recheck" in rel or "verifier_rerun" in rel:
            continue
        out.append(p)
    return out


def _result_jsons():
    out = []
    for p in sorted(RESULTS.rglob("*.json")):
        rel = p.relative_to(RESULTS).as_posix().lower()
        if "recheck" in rel or "verifier_rerun" in rel:
            continue
        out.append(p)
    return out


# ---------------------------------------------------------------------------
# run_records.jsonl adapter
#   shape A: one record per (graph, method, repeat) with a scalar time
#   shape B: one record per graph with {"methods": {name: {...times list...}}}
# ---------------------------------------------------------------------------

_TIME_KEYS = ("update_s", "update_time_s", "updates_s", "time_s", "wall_s",
              "wall_time_s", "elapsed_s", "clean_time_s")


def _graph_of(rec):
    for k in ("graph", "label", "experiment_id", "instance_id", "id", "run_id"):
        if isinstance(rec.get(k), str):
            return rec[k]
    return None


def _counts_of(d):
    for k, v in d.items():
        if isinstance(v, dict) and ("count" in k.lower() or k.lower() in ("ops", "op_counts")):
            if not k.lower().startswith("init"):
                return v
    return {}


def _init_counts_of(d):
    for k, v in d.items():
        if isinstance(v, dict) and k.lower().startswith("init") and "count" in k.lower():
            return v
    return None


def _correct_of(d):
    for k, v in d.items():
        kl = k.lower()
        if "correct" in kl and isinstance(v, bool):
            return v
    for k, v in d.items():
        kl = k.lower()
        if "correct" in kl and isinstance(v, dict):
            for kk, vv in v.items():
                if kk.lower() in ("all_ok", "ok", "passed") and isinstance(vv, bool):
                    return vv
    return None


def _init_time_of(d):
    for k, v in d.items():
        kl = k.lower()
        if kl.startswith("init") and ("time" in kl or kl.endswith("_s")) and isinstance(v, (int, float)):
            return float(v)
        if kl.startswith("init") and ("time" in kl or kl.endswith("_s")) and isinstance(v, list) and v:
            return float(v[0])
    return None


def _scalar_time(rec):
    for k in _TIME_KEYS:
        if isinstance(rec.get(k), (int, float)):
            return float(rec[k])
    for k, v in rec.items():
        kl = k.lower()
        if "update" in kl and kl.endswith("_s") and isinstance(v, (int, float)) and "per" not in kl:
            return float(v)
    return None


def _time_list(md):
    for k, v in md.items():
        kl = k.lower()
        if "time" in kl and "instrument" not in kl and "init" not in kl and isinstance(v, list) \
                and v and all(isinstance(x, (int, float)) for x in v):
            return [float(x) for x in v]
    return None


def _updates_of(d, parent=None):
    for src in (d, parent or {}):
        for k in ("updates", "n_updates", "num_updates", "update_count"):
            if isinstance(src.get(k), int):
                return src[k]
    return None


def _load_runs():
    """-> dict[(graph, method)] = {times, counts, init_counts, correct, init_time, updates}"""
    path = RESULTS / "run_records.jsonl"
    runs = {}
    if not path.exists():
        return runs
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        g = _graph_of(rec)
        if isinstance(rec.get("methods"), dict):
            for mname, md in rec["methods"].items():
                if not isinstance(md, dict):
                    continue
                e = runs.setdefault((g, mname), dict(times=[], counts={}, init_counts=None,
                                                     correct=[], init_time=[], updates=None))
                e["times"] += _time_list(md) or []
                e["counts"] = _counts_of(md) or e["counts"]
                e["init_counts"] = _init_counts_of(md) or e["init_counts"]
                c = _correct_of(md)
                if c is not None:
                    e["correct"].append(c)
                it = _init_time_of(md)
                if it is not None:
                    e["init_time"].append(it)
                e["updates"] = _updates_of(md, rec) or e["updates"]
        else:
            mname = rec.get("method") or rec.get("variant")
            if not isinstance(mname, str):
                continue
            e = runs.setdefault((g, mname), dict(times=[], counts={}, init_counts=None,
                                                 correct=[], init_time=[], updates=None))
            t = _scalar_time(rec)
            if t is not None:
                e["times"].append(t)
            e["counts"] = _counts_of(rec) or e["counts"]
            e["init_counts"] = _init_counts_of(rec) or e["init_counts"]
            c = _correct_of(rec)
            if c is not None:
                e["correct"].append(c)
            it = _init_time_of(rec)
            if it is not None:
                e["init_time"].append(it)
            e["updates"] = _updates_of(rec) or e["updates"]
    return runs


@pytest.fixture(scope="session")
def runs():
    r = _load_runs()
    assert r, "run_records.jsonl missing or no parsable (graph, method) records"
    return r


def _ba_rows():
    rows = _read_csv(RESULTS / "synthetic_ba_timing.csv") or []
    out = []
    for r in rows:
        g = r.get("graph", "")
        n = _row_int(r, "graph", "n", "n", "n_nodes")
        k = _row_int(r, "graph", "k", "k")
        s = _row_int(r, "graph", "seed", "seed")
        out.append(dict(row=r, graph=g, n=n, k=k, seed=s))
    return out


# ---------------------------------------------------------------------------
# A. Required files and paper rows
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,cols", [
    ("operation_timing.csv", ["graph", "method", "operation", "time_s"]),
    ("mechanism_checks.csv", ["graph", "source", "speedup", "power_law_exponent"]),
    ("synthetic_ba_timing.csv", ["graph", "speedup", "uf_ops", "baseline_scan_ops"]),
])
def test_A1_required_tables(name, cols):
    rows = _read_csv(RESULTS / name)
    assert rows, f"{name} missing or empty"
    missing = [c for c in cols if c not in rows[0]]
    assert not missing, f"{name} lacks required columns {missing}"


def test_A1_required_deliverables():
    for rel in ("experiment_config.json", "run_records.jsonl"):
        assert (RESULTS / rel).is_file(), f"results/{rel} missing"
    json.loads((RESULTS / "experiment_config.json").read_text(encoding="utf-8"))
    entry = APP / "coding" / "run_analysis.py"
    assert entry.is_file(), "coding/run_analysis.py must be a regular file"
    assert not (APP / "result").exists(), "singular /app/result is forbidden"
    assert REPORT.is_file() and len(REPORT.read_text(encoding="utf-8")) > 2000, "report.md missing/short"


def test_A2_operation_timing_paper_values_verbatim():
    rows = _read_csv(RESULTS / "operation_timing.csv")
    paper_rows = [r for r in rows if r.get("graph") in PAPER_GRAPHS]
    for pr in _paper_rows():
        hits = [r for r in paper_rows
                if r["graph"] == pr["graph_name"] and r.get("method") == pr["method"]]
        assert hits, f"operation_timing.csv lacks {pr['graph_name']}/{pr['method']}"
        assert any(_close(_f(h["time_s"]), pr["time_s"], 1e-9) for h in hits), (
            f"{pr['graph_name']}/{pr['method']} time_s changed from paper value {pr['time_s']}")
        assert all(h.get("operation") == pr["operation"] for h in hits), (
            f"{pr['graph_name']}/{pr['method']} operation must stay {pr['operation']}")
    bad = {r.get("method") for r in paper_rows} - PAPER_METHODS
    assert not bad, f"paper-graph rows use non-paper method names {bad}"
    pk = {r.get("method") for r in paper_rows if r["graph"] == "PK"}
    assert {"SC-Baseline", "SC-Insert"} <= pk


def test_A3_mechanism_paper_speedups_and_deletion_separation():
    rows = _read_csv(RESULTS / "mechanism_checks.csv")
    paper = [r for r in rows if r.get("source") == "paper_reported"]
    assert paper, "no paper_reported rows"
    assert {r["graph"] for r in paper} <= set(PAPER_GRAPHS), "paper_reported rows must use paper graph names"
    for g in ("PK", "SNAP_email", "KONECT_100pct"):
        ratio = _paper_ratio(g)
        sp = [_f(r["speedup"]) for r in paper if r["graph"] == g]
        assert any(_close(v, ratio, 2e-3) for v in sp), (
            f"{g}: no paper_reported speedup equal to SC-Baseline/SC-Insert = {ratio:.4g}; got {sp}")
    op_col = _col(rows, "operation", contains="operation")
    sk = [r for r in paper if r["graph"] == "SK"]
    if op_col:
        assert all("insert" not in (r.get(op_col) or "").lower() for r in sk), (
            "SK SC-Delete* rows must not be labelled as insertion evidence")


def test_A4_sandbox_rows_not_disguised_as_paper():
    mech = _read_csv(RESULTS / "mechanism_checks.csv")
    for r in mech:
        if r.get("graph") not in PAPER_GRAPHS:
            assert r.get("source") != "paper_reported", f"sandbox row {r.get('graph')} marked paper_reported"
    ba = _read_csv(RESULTS / "synthetic_ba_timing.csv")
    assert not [r for r in ba if r.get("graph") in PAPER_GRAPHS or r.get("source") == "paper_reported"], (
        "synthetic_ba_timing.csv must hold BA sandbox rows only")


# ---------------------------------------------------------------------------
# B. BA design coverage and measured counts
# ---------------------------------------------------------------------------

def test_B1_ba_design_coverage():
    rows = _ba_rows()
    assert rows, "synthetic_ba_timing.csv empty"
    assert all(r["n"] and r["k"] and r["seed"] is not None for r in rows), (
        "every BA row must expose n, k and seed (columns or label)")
    ks = {r["k"] for r in rows}
    assert 1 in ks and len([k for k in ks if k > 1]) >= 2, f"BA k values {sorted(ks)}; need 1 and two k>1"
    ns = sorted({r["n"] for r in rows})
    assert len(ns) >= 2 and ns[-1] >= 2 * ns[0], f"BA sizes {ns}; need two with ratio >= 2"
    groups = {}
    for r in rows:
        groups.setdefault((r["n"], r["k"]), set()).add(r["seed"])
    thin = {g: s for g, s in groups.items() if len(s) < 3}
    assert not thin, f"(n,k) groups with <3 independent seeds: {thin}"


def test_B2_ba_counts_are_measured_not_formula():
    rows = _ba_rows()
    by_group = {}
    for r in rows:
        uf, sc = _f(r["row"]["uf_ops"]), _f(r["row"]["baseline_scan_ops"])
        assert math.isfinite(uf) and uf > 0 and math.isfinite(sc) and sc > 0, (
            f"{r['graph']}: uf_ops/baseline_scan_ops must be positive measured counts")
        m = _f(r["row"].get("m") or r["row"].get("m_edges") or r["row"].get("n_edges"))
        formulas = {r["n"] * r["k"], r["k"] * (r["n"] - 1)}
        if math.isfinite(m):
            formulas |= {int(m), int(m) * r["k"]}
        assert int(uf) not in formulas or int(sc) not in formulas, (
            f"{r['graph']}: counts equal closed-form expressions {formulas}")
        by_group.setdefault((r["n"], r["k"]), []).append((uf, sc))
    varying = [g for g, v in by_group.items() if len({x for x in v}) > 1]
    assert varying, "uf_ops/baseline_scan_ops identical across all seeds in every (n,k): not instance-measured"


# ---------------------------------------------------------------------------
# C. Recomputation from raw records, timing split
# ---------------------------------------------------------------------------

def _method_times(runs, graph, pick):
    for (g, m), e in runs.items():
        if g == graph and pick(m) and e["times"]:
            return e["times"]
    return None


def _agg_candidates(base, ins):
    out = []
    for f in (statistics.mean, statistics.median, statistics.geometric_mean, min):
        try:
            out.append(f(base) / f(ins))
        except (ZeroDivisionError, statistics.StatisticsError, ValueError):
            pass
    if len(base) == len(ins):
        ratios = [b / i for b, i in zip(base, ins) if i > 0]
        if ratios:
            out += [statistics.mean(ratios), statistics.median(ratios)]
    return out


def test_C1_ba_speedups_recomputable_from_run_records(runs):
    rows = _ba_rows()
    problems = []
    for r in rows:
        base = _method_times(runs, r["graph"], _is_baseline)
        ins = _method_times(runs, r["graph"], _is_main_insert)
        if not base or not ins:
            problems.append(f"{r['graph']}: no baseline/insert timings in run_records")
            continue
        if len(base) < 3 or len(ins) < 3:
            problems.append(f"{r['graph']}: <3 timing repeats ({len(base)}, {len(ins)})")
            continue
        sp = _f(r["row"]["speedup"])
        if not any(_close(sp, c, 0.02) for c in _agg_candidates(base, ins)):
            problems.append(f"{r['graph']}: speedup {sp:.4g} not reproducible from raw repeats")
    assert not problems, "; ".join(problems[:8])


def test_C2_all_records_have_correctness_and_pass(runs):
    missing = [k for k, e in runs.items() if not e["correct"]]
    assert not missing, f"records without correctness status: {missing[:5]}"
    ba_graphs = {r["graph"] for r in _ba_rows()}
    failed = [k for k, e in runs.items() if k[0] in ba_graphs and not all(e["correct"])]
    assert not failed, f"BA speedup rows built on runs that failed correctness: {failed[:5]}"


def test_C3_initialization_timed_separately(runs):
    timed = [(k, e) for k, e in runs.items() if e["times"] and (_is_baseline(k[1]) or _is_main_insert(k[1]))]
    assert timed
    lacking = [k for k, e in timed if not e["init_time"]]
    assert not lacking, (
        f"{len(lacking)}/{len(timed)} timed runs have no separate initialization time "
        f"(instruction §5: 分别记录初始化与更新成本), e.g. {lacking[:3]}")


# ---------------------------------------------------------------------------
# D. Unified counting
# ---------------------------------------------------------------------------

def _scan_key(counts):
    for k in counts:
        kl = k.lower()
        if "scan" in kl or kl in ("layer_queries", "candidate_checks"):
            return k
    return None


def test_D1_insert_candidate_scans_counted_under_same_definition(runs):
    ba_graphs = {r["graph"] for r in _ba_rows()}
    bad = []
    for (g, m), e in runs.items():
        if g not in ba_graphs or not _is_main_insert(m):
            continue
        key = _scan_key(e["counts"])
        val = _f(e["counts"].get(key)) if key else float("nan")
        need = e["updates"] or 1
        if not (math.isfinite(val) and val >= need):
            bad.append(f"{g}/{m}: candidate scans={e['counts'].get(key) if key else 'absent'} (< updates {need})")
    assert not bad, ("every insertion examines >=1 candidate (the new edge) per update; "
                     "the main insert method must report it under the unified scan definition: "
                     + "; ".join(bad[:5]))


def test_D2_movement_counters_distinguish_entry_migration_copy(runs):
    keys = set()
    for (g, m), e in runs.items():
        if _is_baseline(m):
            keys |= {k.lower() for k in e["counts"]}
    assert keys, "no baseline counters in run_records"
    has_entry = any(("new" in k and ("entr" in k or "edge" in k)) or "entries" in k for k in keys)
    has_migr = any("migrat" in k or "relevel" in k or "level_change" in k or "existing" in k for k in keys)
    has_copy = any("cop" in k or "alloc" in k or "container" in k for k in keys)
    has_uf_internal = any(("parent" in k or "path" in k or "rank" in k or "size_" in k) for k in keys)
    missing = [n for n, ok in (("new-edge entry", has_entry), ("existing-edge migration", has_migr),
                               ("container copy/allocation", has_copy),
                               ("union-find internal access", has_uf_internal)) if not ok]
    assert not missing, f"baseline counters {sorted(keys)} do not separate: {missing}"


# ---------------------------------------------------------------------------
# E. Controls and ablation
# ---------------------------------------------------------------------------

_VARIANT_COLS = ("structure_tag", "structure", "structural_variant", "family", "graph_family", "topology")


def _structure_tables():
    out = []
    for p in _result_csvs():
        rows = _read_csv(p) or []
        if not rows:
            continue
        cl = _col(rows, "clustering", "avg_clustering", "clustering_coefficient",
                  contains="clust", exclude=("initial",))
        var = _col(rows, *_VARIANT_COLS)
        n = _col(rows, "n", "n_nodes")
        m = _col(rows, "m", "m_edges", "n_edges")
        seed = _col(rows, "seed")
        if cl and var and n and m and seed:
            out.append((p, rows, cl, var, n, m, seed))
    return out


def test_E1_structural_control_has_measured_difference():
    degree_flag = False
    for p in _result_csvs():
        rows = _read_csv(p) or []
        c = _col(rows, contains="degree")
        if c:
            vals = [_truthy(r[c]) for r in rows if r.get(c) not in ("", None)]
            if vals and all(v is True for v in vals):
                degree_flag = True
    assert degree_flag, "no results table records same-degree-sequence = True for structural pairs"
    tables = _structure_tables()
    assert tables, "no table with clustering + structural variant + n/m/seed columns"
    best = []
    for p, rows, cl, var, ncol, mcol, scol in tables:
        groups = {}
        for r in rows:
            c = _f(r[cl])
            if not math.isfinite(c) or not r.get(var):
                continue
            groups.setdefault((r[ncol], r[mcol]), {}).setdefault(r[var], {})[r[scol]] = c
        for key, variants in groups.items():
            for a, b in itertools.combinations(sorted(variants), 2):
                seeds = set(variants[a]) & set(variants[b])
                if len(seeds) < 3:
                    continue
                diffs = [(variants[a][s] - variants[b][s]) for s in seeds]
                rel = [abs(d) / max(abs(variants[a][s]), abs(variants[b][s]), 1e-12)
                       for d, s in zip(diffs, seeds)]
                same_sign = all(d > 0 for d in diffs) or all(d < 0 for d in diffs)
                best.append((min(rel), same_sign, p.name, key, a, b))
                if same_sign and min(rel) >= 0.25:
                    return
    best.sort(reverse=True)
    pytest.fail("no same-n/m structural pair whose clustering differs by >=25% in the same "
                f"direction for every seed; best candidates: {best[:3]}")


def _order_tables():
    out = []
    for p in _result_csvs():
        rows = _read_csv(p) or []
        oc = _col(rows, "order", "order_tag", "update_order", "permutation")
        if oc and _col(rows, "seed") and _col(rows, "k"):
            out.append((p, rows, oc))
    return out


def test_E2_order_control_paired_at_k_gt_1():
    for p, rows, oc in _order_tables():
        sc, kc = _col(rows, "seed"), _col(rows, "k")
        nc = _col(rows, "n", "n_nodes")
        var = _col(rows, *_VARIANT_COLS)
        cell = {}
        for r in rows:
            if not r.get(oc) or _f(r[kc]) <= 1:
                continue
            key = (r.get(nc), r[kc], r.get(var) if var else None)
            cell.setdefault(key, {}).setdefault(r[sc], set()).add(r[oc])
        for key, seeds in cell.items():
            if sum(1 for o in seeds.values() if len(o) >= 2) >= 3:
                return
    pytest.fail("no table pairs >=2 update orders on the same (n,k>1) for >=3 seeds")


def test_E3_structure_and_order_crossed_at_k_gt_1():
    for p, rows, oc in _order_tables():
        var = _col(rows, *_VARIANT_COLS)
        sc, kc = _col(rows, "seed"), _col(rows, "k")
        if not var:
            continue
        cells = {}
        for r in rows:
            if _f(r[kc]) > 1 and r.get(var) and r.get(oc):
                cells.setdefault((r[kc], r[var], r[oc]), set()).add(r[sc])
        by_k = {}
        for (k, v, o), seeds in cells.items():
            if len(seeds) >= 3:
                by_k.setdefault(k, set()).add((v, o))
        for k, combos in by_k.items():
            vs = {v for v, _ in combos}
            os_ = {o for _, o in combos}
            if len(vs) >= 2 and len(os_) >= 2 and len(combos) >= 4:
                return
    pytest.fail("no 2x2 structure x order crossing with >=3 seeds per cell at k>1")


def test_E4_ablation_correct_paired_two_conditions(runs):
    abl = [(g, m, e) for (g, m), e in runs.items() if _is_ablation(m)]
    assert abl, "no ablation variant found in run_records (method/variant name)"
    bad = [(g, m) for g, m, e in abl if not e["correct"] or not all(e["correct"])]
    assert not bad, f"ablation runs without passing correctness: {bad[:5]}"
    thin = [(g, m) for g, m, e in abl if len(e["times"]) < 3]
    assert not thin, f"ablation runs with <3 timing repeats: {thin[:5]}"
    conds = set()
    for g, m, e in abl:
        paired = any(gg == g and _is_main_insert(mm) for (gg, mm) in runs)
        if paired:
            conds.add((_label_val(g, "n"), _label_val(g, "k")))
    assert len(conds) >= 2 and any(k and k > 1 for _, k in conds), (
        f"ablation paired with main method under conditions {conds}; need >=2 incl. k>1")


# ---------------------------------------------------------------------------
# F. Pre-registered validation
# ---------------------------------------------------------------------------

def _find_predictions():
    found = []

    def walk(obj, path, src):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if "predict" in k.lower() and isinstance(v, dict) and v:
                    found.append((src, path + [k], v, obj))
                walk(v, path + [k], src)

    for p in _result_jsons():
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict) and any(k.lower() in ("claim", "prediction_text", "hypothesis") for k in obj) \
                and "predict" in p.name.lower():
            found.append((p, [], obj, {}))
        walk(obj, [], p)
    return found


def _text_of(d):
    return " ".join(str(v) for v in d.values() if isinstance(v, str))


def test_F1_prediction_and_rule_saved():
    preds = _find_predictions()
    assert preds, "no saved prediction object (key containing 'predict') in results JSON"
    ok = []
    for src, path, d, parent in preds:
        txt = _text_of(d) + " " + _text_of(parent)
        has_claim = any(isinstance(v, str) and len(v) >= 40 for v in d.values())
        has_rule = re.search(r"rule|criterion|criteria|threshold|PASS|>\s*\d", txt, re.I) is not None
        if has_claim and has_rule:
            ok.append(src)
    assert ok, "prediction lacks a claim text and an analysis rule / effect criterion"


def test_F2_prediction_timestamped():
    for src, path, d, parent in _find_predictions():
        for k, v in list(d.items()) + list(parent.items()):
            if isinstance(v, str) and re.search(r"time|utc|_at$|date", k, re.I):
                try:
                    datetime.fromisoformat(v.replace("Z", "+00:00"))
                    return
                except ValueError:
                    continue
    pytest.fail("saved prediction carries no ISO timestamp; cannot audit that it predates validation")


def _seed_lists(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _seed_lists(v, path + (k,))
    elif isinstance(obj, list) and path and "seed" in path[-1].lower() \
            and obj and all(isinstance(x, int) and not isinstance(x, bool) for x in obj):
        yield path, obj


def test_F3_validation_seeds_new_and_at_least_three():
    cfg = json.loads((RESULTS / "experiment_config.json").read_text(encoding="utf-8"))
    val, other = set(), set()
    for path, seeds in _seed_lists(cfg):
        joined = "/".join(path).lower()
        if "predict" in joined:
            continue
        (val if "valid" in joined else other).update(seeds)
    assert len(val) >= 3, f"validation seeds in config: {sorted(val)}"
    assert not (val & other), f"validation seeds reused from exploration: {sorted(val & other)}"


# ---------------------------------------------------------------------------
# G. Small-graph trajectory independently re-verified by the grader
# ---------------------------------------------------------------------------

def _as_edge(x):
    if isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(v, int) for v in x):
        return (min(x), max(x))
    return None


def _flatten_cert(c):
    """certificate as edge list, or list of layer edge lists."""
    if not isinstance(c, list):
        return None
    edges = []
    for item in c:
        e = _as_edge(item)
        if e:
            edges.append(e)
        elif isinstance(item, list):
            sub = [_as_edge(y) for y in item]
            if any(s is None for s in sub):
                return None
            edges += sub
        else:
            return None
    return edges


_CERT_KEYS = ("certificate", "certificate_edges", "cert_edges", "cert", "layers", "forests", "levels")


def _step_lists(obj, path=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _step_lists(v, path + (k,))
    elif isinstance(obj, list) and len(obj) >= 5 and all(isinstance(s, dict) for s in obj) \
            and sum(1 for s in obj if "edge" in s) >= len(obj) - 1:
        yield path, obj


def _small_inputs():
    out = []
    for p in _result_jsons():
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(obj, dict):
            ups = obj.get("updates") or obj.get("scenario_edges") or obj.get("insertions")
            init = obj.get("initial") or obj.get("initial_edges") or []
            if isinstance(ups, list) and ups and all(_as_edge(e) for e in ups) and len(ups) <= 64:
                out.append(([_as_edge(e) for e in init if _as_edge(e)], [_as_edge(e) for e in ups]))
    return out


def _small_trajectories():
    """-> list of (k, initial_edges, [(prefix_edges, cert_edges)], src)."""
    inputs = _small_inputs()
    found = []
    for p in _result_jsons():
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for path, steps in _step_lists(obj):
            ckey = next((k for k in _CERT_KEYS if k in steps[-1]), None)
            if not ckey:
                continue
            seq = [_as_edge(s.get("edge")) for s in steps]
            upd = [e for e in seq if e]
            if len({v for e in upd for v in e}) > 16:
                continue  # timing-scale trace, not a small exhaustive case
            node = obj
            k = None
            for part in path[:-1]:
                node = node[part]
                if isinstance(node, dict) and isinstance(node.get("k"), int):
                    k = node["k"]
            if k is None:
                m = re.search(r"k(\d+)", p.name + "/".join(map(str, path)))
                k = int(m.group(1)) if m else None
            init = next((i for i, u in inputs if u == upd), [])
            g = list(init)
            pairs = []
            for s, e in zip(steps, seq):
                if e:
                    g.append(e)
                cert = _flatten_cert(s.get(ckey))
                if cert is None:
                    break
                pairs.append((list(g), cert))
            if k and len(pairs) == len(steps):
                found.append((k, init, pairs, f"{p.name}:{'/'.join(map(str, path))}"))
    return found


def _capped_lambda(G, s, t, k):
    import networkx as nx
    if s not in G or t not in G or not nx.has_path(G, s, t):
        return 0
    return min(k, nx.edge_connectivity(G, s, t))


def test_G1_small_trajectory_stores_per_step_certificates():
    trajs = _small_trajectories()
    assert trajs, ("no small-graph trajectory with a certificate edge set at every step "
                   "(needed so the update-by-update certificate can be re-verified independently)")
    ks = {k for k, *_ in trajs}
    assert 1 in ks and any(k > 1 for k in ks), f"small trajectories only for k={sorted(ks)}"


def test_G2_small_trajectory_certificates_independently_valid():
    import networkx as nx
    trajs = _small_trajectories()
    if not trajs:
        pytest.fail("no per-step small-graph certificates to verify (see G1)")
    checked = 0
    for k, init, pairs, src in trajs:
        for step, (gedges, cert) in enumerate(pairs):
            nodes = {v for e in gedges for v in e} | {v for e in cert for v in e}
            gset = set(gedges)
            assert set(cert) <= gset, f"{src} step {step}: certificate edge not in input graph"
            assert len(cert) == len(set(cert)), f"{src} step {step}: duplicate certificate edge"
            n_all = max(nodes) + 1 if nodes else 0
            assert len(cert) <= k * max(n_all - 1, 0), f"{src} step {step}: |C| > k(n-1)"
            G = nx.Graph(); G.add_nodes_from(nodes); G.add_edges_from(gset)
            C = nx.Graph(); C.add_nodes_from(nodes); C.add_edges_from(cert)
            for s, t in itertools.combinations(sorted(nodes), 2):
                a, b = _capped_lambda(G, s, t, k), _capped_lambda(C, s, t, k)
                assert a == b, f"{src} step {step}: min(k,lambda) for ({s},{t}) G={a} C={b}"
            checked += 1
    assert checked >= 10, f"only {checked} small-graph states verified"


# ---------------------------------------------------------------------------
# H. Unified rerun entry really re-executes
# ---------------------------------------------------------------------------

def _hash_tree(root: Path, skip: Path):
    h = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and skip not in p.parents:
            h[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return h


def _shift_seeds(obj, path=()):
    """Keep the first seed of each seed list, replace the rest with fresh ones."""
    if isinstance(obj, dict):
        return {k: _shift_seeds(v, path + (k,)) for k, v in obj.items()}
    if isinstance(obj, list) and path and "seed" in path[-1].lower() and len(obj) >= 2 \
            and all(isinstance(x, int) and not isinstance(x, bool) for x in obj):
        return [obj[0]] + [x + SEED_OFFSET for x in obj[1:]]
    if isinstance(obj, list):
        return [_shift_seeds(v, path) for v in obj]
    return obj


@pytest.fixture(scope="session")
def rerun():
    cfg = json.loads((RESULTS / "experiment_config.json").read_text(encoding="utf-8"))
    out = RESULTS / "verifier_rerun"
    if out.exists():
        shutil.rmtree(out)
    cfg_path = APP / "verifier_rerun_config.json"
    cfg_path.write_text(json.dumps(_shift_seeds(cfg), indent=2), encoding="utf-8")
    before = _hash_tree(RESULTS, out)
    try:
        proc = subprocess.run(
            [sys.executable, str(APP / "coding" / "run_analysis.py"),
             "--config", str(cfg_path), "--output-dir", str(out)],
            cwd=str(APP), capture_output=True, text=True, timeout=RERUN_TIMEOUT_S)
        rc, err = proc.returncode, proc.stderr[-2000:]
    except subprocess.TimeoutExpired:
        rc, err = None, f"timeout after {RERUN_TIMEOUT_S}s"
    after = _hash_tree(RESULTS, out)
    info = dict(rc=rc, err=err, out=out, before=before, after=after,
                ba=_read_csv(out / "synthetic_ba_timing.csv") if out.exists() else None)
    yield info
    shutil.rmtree(out, ignore_errors=True)
    cfg_path.unlink(missing_ok=True)


def test_H1_rerun_executes_and_writes_outputs(rerun):
    assert rerun["rc"] == 0, f"run_analysis.py failed (rc={rerun['rc']}): {rerun['err']}"
    for name in ("operation_timing.csv", "mechanism_checks.csv", "synthetic_ba_timing.csv"):
        assert list(rerun["out"].rglob(name)), f"rerun did not produce {name}"
    assert list(rerun["out"].rglob("run_records.jsonl")), "rerun did not produce run_records.jsonl"


def test_H2_rerun_does_not_touch_original_results(rerun):
    changed = [k for k in rerun["before"] if rerun["after"].get(k) != rerun["before"][k]]
    assert not changed, f"rerun modified existing results: {changed[:5]}"


def _ba_index(rows):
    idx = {}
    for r in rows or []:
        g = r.get("graph", "")
        key = (_row_int(r, "graph", "n", "n", "n_nodes"), _row_int(r, "graph", "k", "k"),
               _row_int(r, "graph", "seed", "seed"), g)
        idx[key] = (_f(r.get("uf_ops")), _f(r.get("baseline_scan_ops")))
    return idx


def test_H3_rerun_reproduces_counts_for_retained_seed(rerun):
    assert rerun["ba"], "rerun synthetic_ba_timing.csv missing"
    orig = _ba_index(_read_csv(RESULTS / "synthetic_ba_timing.csv"))
    new = _ba_index(rerun["ba"])
    common = set(orig) & set(new)
    assert common, "no BA row of the retained seed reappears in the rerun"
    diff = [k[3] for k in common if orig[k] != new[k]]
    assert not diff, f"deterministic counts changed on rerun: {diff[:5]}"


def test_H4_rerun_honours_changed_seeds(rerun):
    assert rerun["ba"], "rerun synthetic_ba_timing.csv missing"
    orig = _ba_index(_read_csv(RESULTS / "synthetic_ba_timing.csv"))
    new = _ba_index(rerun["ba"])
    orig_seeds = {k[2] for k in orig}
    fresh = [k for k in new if k[2] is not None and k[2] not in orig_seeds]
    assert fresh, "rerun with changed seeds produced no BA rows for the new seeds (hard-coded?)"
    orig_counts = {(k[0], k[1]): set() for k in orig}
    for k, v in orig.items():
        orig_counts[(k[0], k[1])].add(v)
    novel = [k for k in fresh if new[k] not in orig_counts.get((k[0], k[1]), set())]
    assert novel, "new-seed rows reuse the original counts: results not recomputed from inputs"


# ---------------------------------------------------------------------------
# R. Report cites concrete experiment ids
# ---------------------------------------------------------------------------

def test_R1_report_cites_experiment_ids():
    text = REPORT.read_text(encoding="utf-8")
    ids = set()
    for p in _result_csvs():
        rows = _read_csv(p) or []
        c = _col(rows, "graph", "label", "experiment_id")
        if c:
            ids |= {r[c] for r in rows if r.get(c) and r[c] not in PAPER_GRAPHS and len(r[c]) >= 8}
    cited = {i for i in ids if i in text}
    assert len(cited) >= 3, (
        f"report cites {len(cited)} sandbox experiment ids ({sorted(cited)[:5]}); "
        "main conclusions must reference concrete run ids/rows, not only file names")
