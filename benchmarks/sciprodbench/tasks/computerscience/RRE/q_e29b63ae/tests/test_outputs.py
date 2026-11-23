"""Hidden tests for q_e29b63ae (Byte-Level Distillation across tokenizer boundaries).

Every test cites the instruction section it enforces. The grader recomputes all
reference values itself (exact Fraction arithmetic) and never trusts agent-side
`ok` / `passed` / `matches_reference` flags.

Groups
  A  §主产物 / §一   paper score tables, grouping, ranking            (S1)
  B  §二            generated synthetic models and query sets        (S1)
  C  §三            exact byte projection, saved + live `project`    (S1, S2)
  D  §四            approximation records                            (S1)
  E  §五            GSM8K encoding experiments                       (S1)
  F  §六            controlled loss experiments                      (S1)
  G  §七            judgments and pre-validation configuration       (S1, S3)
  H  运行接口        reruns in an isolated copy                       (S2, S3)
  R  §最终报告                                                         (S1)

Test names containing "rerun" execute run_analysis.py; quick rounds can use
`-k "not rerun"`.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import pytest

csv.field_size_limit(sys.maxsize)


def _app() -> Path:
    for key in ("APP", "WORKSPACE"):
        if os.environ.get(key):
            return Path(os.environ[key])
    return Path("/app")


APP = _app()
RESULTS = APP / "results"
DATA = APP / "data"
REPORT = APP / "report.md"
RERUN_TIMEOUT_S = int(os.environ.get("RERUN_TIMEOUT_S", "45"))  # measured ≤ 4 s per run; three runs must fit the 180 s verifier

PAPER_METHODS = ["BLD", "MinED", "ALM_SFT", "Direct_token_align", "Finetune_only"]
ALIGN = ["BLD", "MinED", "ALM_SFT", "Direct_token_align"]
TASKS = ["GSM8K", "IFEval", "PiQA", "AGI_ZH"]
KS = (1, 4, 16, 64)
ETAS = (0.0, 0.1, 0.3)
STATUS_VOCAB = {"supported", "refuted", "inconclusive", "not_identifiable", "invalid"}
DEV = [(s, d) for s in (0, 1, 2) for d in (2, 3, 8)]
VAL = [(s, d) for s in (100, 101, 102) for d in (3, 4, 12)]
MAIN = DEV + VAL
TOK = [[97], [98], [97, 98], [98, 97], [97, 98, 97], [32], [49, 50],
       [226, 130, 172], [228], [184, 173], [10]]
PROBE = " café é 中 €\t\n"


# ---------------------------------------------------------------- helpers

def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _f(val, default=float("nan")) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _truthy(val):
    s = str(val).strip().lower()
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


def _close(a, b, abs_tol=1e-9, rel=1e-7) -> bool:
    return abs(a - b) <= abs_tol + rel * abs(b)


def _col(rows, *cands, contains=(), exclude=()):
    if not rows:
        return None
    keys = list(rows[0].keys())
    low = {k.lower(): k for k in keys}
    for c in cands:
        if c.lower() in low:
            return low[c.lower()]
    for k in keys:
        kl = k.lower()
        if contains and all(t in kl for t in contains) and not any(e in kl for e in exclude):
            return k
    return None


def _json_files():
    for p in sorted(RESULTS.rglob("*.json")):
        yield p


def _load_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _walk(x):
    """Yield every dict nested anywhere in a JSON value."""
    stack = [x]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def _int_list(val):
    if isinstance(val, list):
        lst = val
    else:
        try:
            lst = json.loads(str(val))
        except Exception:  # noqa: BLE001
            return None
    if isinstance(lst, list) and all(isinstance(b, int) and 0 <= b <= 255 for b in lst):
        return lst
    return None


def _seed_d(model_id: str):
    m = re.search(r"seed(\d+)_D(\d+)", str(model_id))
    return (int(m[1]), int(m[2])) if m else None


# ------------------------------------------------- grader reference models

@lru_cache(maxsize=None)
def ref_main(seed: int, D: int):
    """tokens{id: bytes}, states{key: (eos, [(tid, p, next)])}, start (exact)."""
    states = {}
    for i in range(D + 1):
        for p in ([-1] if i == 0 else range(11)):
            if i == D:
                states[(i, p)] = (Fraction(1), [])
                continue
            w = [1 + (17 * (seed + 1) + 13 * i + 7 * (p + 1) + 11 * j) % 31 for j in range(11)]
            we = 1 + (5 * seed + 3 * i + p + 1) % 7
            z = we + sum(w)
            states[(i, p)] = (Fraction(we, z), [(j, Fraction(w[j], z), (i + 1, j)) for j in range(11)])
    return {j: tuple(TOK[j]) for j in range(11)}, states, (0, -1)


def ref_tiny():
    e = Fraction(1, 10 ** 40)
    states = {i: ((Fraction(1), []) if i == 12 else (1 - e, [(0, e, i + 1)])) for i in range(13)}
    return {0: (120,)}, states, 0


def ref_exact(model, prefix):
    """Forward DP over (state | pending token suffix). Returns (P, next[257]) exact."""
    tokens, states, start = model
    front = {("s", start): Fraction(1)}
    for b in prefix:
        new: dict = {}
        for k, m in front.items():
            if k[0] == "p":
                rem, nxt = k[1], k[2]
                if rem[0] == b:
                    key = ("s", nxt) if len(rem) == 1 else ("p", rem[1:], nxt)
                    new[key] = new.get(key, 0) + m
            else:
                for tid, pr, nxt in states[k[1]][1]:
                    bs = tokens[tid]
                    if pr and bs[0] == b:
                        key = ("s", nxt) if len(bs) == 1 else ("p", tuple(bs[1:]), nxt)
                        new[key] = new.get(key, 0) + m * pr
        front = new
    total = sum(front.values(), Fraction(0))
    nxt = [Fraction(0)] * 257
    for k, m in front.items():
        if k[0] == "p":
            nxt[k[1][0]] += m
        else:
            eos, trs = states[k[1]]
            nxt[256] += m * eos
            for tid, pr, _ in trs:
                nxt[tokens[tid][0]] += m * pr
    return total, nxt


def flog(fr: Fraction) -> float:
    return math.log(fr.numerator) - math.log(fr.denominator)


@lru_cache(maxsize=None)
def ref_query(seed: int, D: int, prefix: tuple):
    P, nx = ref_exact(ref_main(seed, D), prefix)
    if P == 0:
        return 0, None, None
    return P, flog(P), [float(x / P) for x in nx]


def query_set(seed: int, D: int):
    qs = set()
    for j in range(11):
        bs = []
        for r in range(min(D, 4)):
            bs += TOK[(seed + 7 * j + 3 * r) % 11]
        for L in range(len(bs) + 1):
            qs.add(tuple(bs[:L]))
    for q in ([97], [97, 98], [97, 98, 97], [97] * D, [97, 98] * D,
              [228], [228, 184], [228, 184, 173], [255]):
        qs.add(tuple(q))
    return sorted(qs)


def to_json_model(model, model_id="m", ids=None, key=None):
    tokens, states, start = model
    key = key or (lambda s: "s_" + "_".join(map(str, s if isinstance(s, tuple) else (s,))))
    ids = ids or {t: t for t in tokens}
    return {
        "model_id": model_id,
        "start_state": key(start),
        "tokens": [{"token_id": ids[t], "bytes": list(b)} for t, b in tokens.items()],
        "states": {key(s): {"eos_prob": float(e),
                            "transitions": [{"token_id": ids[t], "prob": float(p), "next_state": key(n)}
                                            for t, p, n in trs]}
                   for s, (e, trs) in states.items()},
    }


# ---------------------------------------------------------------- adapters

@lru_cache(maxsize=None)
def predictions():
    path = RESULTS / "byte_predictions.jsonl"
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _pred_prefix(r):
    for k in ("prefix", "prefix_bytes", "query", "query_bytes"):
        if k in r and _int_list(r[k]) is not None:
            return tuple(_int_list(r[k]))
    for k, v in r.items():
        if "prefix" in k.lower() and "prob" not in k.lower() and _int_list(v) is not None:
            return tuple(_int_list(v))
    return None


@lru_cache(maxsize=None)
def preds_by_model():
    out: dict = {}
    for r in predictions():
        out.setdefault(str(r.get("model_id")), []).append(r)
    return out


def _main_model_ids():
    """(seed, D) -> model_id as written by the agent."""
    found = {}
    for mid in preds_by_model():
        sd = _seed_d(mid)
        if sd:
            found[sd] = mid
    return found


def _tiny_model_id():
    for mid, rows in preds_by_model().items():
        if _seed_d(mid):
            continue
        pref = [_pred_prefix(r) for r in rows]
        if any(p and set(p) == {120} for p in pref):
            return mid
    return None


@lru_cache(maxsize=None)
def checks_rows():
    return _read_csv(RESULTS / "byte_projection_checks.csv")


def _case_prefix_map():
    m = {}
    for r in predictions():
        cid = r.get("case_id") or r.get("case")
        if cid is not None:
            m[(str(r.get("model_id")), str(cid))] = _pred_prefix(r)
    return m


def _row_prefix(r, cmap):
    for k in ("prefix_bytes", "prefix", "case", "case_bytes"):
        if k in r and _int_list(r[k]) is not None:
            return tuple(_int_list(r[k]))
    cid = r.get("case_id") or r.get("case")
    return cmap.get((str(r.get("model_id")), str(cid)))


def _row_text(r) -> str:
    return " ".join(str(v) for v in r.values()).lower()


def _mode(r) -> str:
    return " ".join(str(r.get(k, "")) for k in r if "mode" in k.lower()).lower()


def _k_of(r):
    for k in r:
        kl = k.lower()
        if kl in ("k", "approx_k", "beam_k", "k_max", "max_hypotheses") and str(r[k]).strip():
            v = _f(r[k])
            if not math.isnan(v):
                return int(v)
    return None


def approx_rows():
    return [r for r in checks_rows() if _k_of(r) is not None]


# ---------------------------------------------------------------- A: tables

def _paper():
    return json.loads((DATA / "paper_data.json").read_text(encoding="utf-8"))


def _paper_records(paper):
    recs = {}
    for tt in paper.get("transfer_types", []):
        for task, methods in paper.get(tt, {}).items():
            for m, v in methods.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    recs[(tt, task, m)] = float(v)
    return recs


def _rank(group: dict) -> int:
    return 1 + sum(1 for m, v in group.items() if m != "BLD" and m in ALIGN and v > group["BLD"])


def _strict_best(group: dict) -> bool:
    others = [v for m, v in group.items() if m != "BLD" and m in ALIGN]
    return bool(others) and all(group["BLD"] > v for v in others)


@pytest.mark.parametrize("name,cols", [
    ("distillation_metrics.csv", ["transfer_type", "task", "method", "score"]),
    ("baseline_comparison.csv", ["task", "BLD", "MinED", "Direct_token_align", "BLD_is_best",
                                 "BLD_minus_MinED", "transfer_type", "comparison_id", "ALM_SFT",
                                 "compared_methods"]),
    ("tokenizer_independence.csv", ["task", "BPE_BLD_rank", "CM_BLD_rank"]),
])
def test_A1_required_tables(name, cols):
    """§主产物: required columns, plus the added transfer_type / comparison_id / ALM_SFT / compared_methods."""
    p = RESULTS / name
    assert p.exists(), f"missing {p}"
    rows = _read_csv(p)
    assert rows, f"{name} is empty"
    missing = [c for c in cols if c not in rows[0]]
    assert not missing, f"{name} missing columns {missing}; has {list(rows[0])}"


def test_A2_distillation_metrics_verbatim_with_source_and_unit():
    """§一: 保留原始方法名和任务名; 原始字段位置; 分数单位必须核对并记录."""
    recs = _paper_records(_paper())
    rows = _read_csv(RESULTS / "distillation_metrics.csv")
    got = {}
    for r in rows:
        if str(r["score"]).strip() == "":
            continue
        got[(r["transfer_type"], r["task"], r["method"])] = _f(r["score"])
    assert set(recs) <= set(got), f"missing records {sorted(set(recs) - set(got))[:5]}"
    bad = [(k, got[k], v) for k, v in recs.items() if abs(got[k] - v) > 1e-9]
    assert not bad, f"scores differ from paper_data.json: {bad[:5]}"
    extra = sorted(set(got) - set(recs))
    assert not extra, f"rows not present in paper_data.json: {extra[:5]}"
    src = _col(rows, contains=("source",)) or _col(rows, contains=("pointer",)) or _col(rows, contains=("path",))
    assert src, "no column recording each score's original field location (§一 每条结果的原始字段位置)"
    for r in rows:
        txt = str(r[src])
        assert r["task"] in txt and r["method"] in txt, f"source location {txt!r} does not locate {r['task']}/{r['method']}"
    unit = _col(rows, contains=("unit",))
    audit = (RESULTS / "evidence_audit.json").read_text(encoding="utf-8").lower()
    assert unit or "unit" in audit, "score unit not recorded in metrics or evidence_audit.json"


def test_A3_baseline_comparison_recomputed():
    """§主产物: per-group rows, BLD_minus_MinED, strict BLD_is_best, IFEval max ≤ −10, ≥1 false."""
    paper = _paper()
    rows = _read_csv(RESULTS / "baseline_comparison.csv")
    seen = set()
    for r in rows:
        tt, task = r["transfer_type"], r["task"]
        assert tt in paper and task in paper[tt], f"row {tt}/{task} not a comparison group in paper_data.json"
        grp = paper[tt][task]
        seen.add((tt, task))
        for m in ALIGN:
            assert _close(_f(r[m]), float(grp[m]), 1e-9, 0), f"{tt}/{task} {m}: {r[m]} vs {grp[m]}"
        assert _close(_f(r["BLD_minus_MinED"]), _f(r["BLD"]) - _f(r["MinED"]), 1e-6, 0)
        assert _truthy(r["BLD_is_best"]) == _strict_best(grp), f"{tt}/{task} BLD_is_best={r['BLD_is_best']}"
        cm = str(r["compared_methods"])
        for m in ALIGN[1:]:
            assert m in cm, f"{tt}/{task} compared_methods {cm!r} omits {m}"
    want = {(tt, t) for tt in paper["transfer_types"] for t in TASKS}
    assert want <= seen, f"missing comparison rows {sorted(want - seen)}"
    ifeval = [_f(r["BLD_minus_MinED"]) for r in rows if r["task"] == "IFEval"]
    assert ifeval and max(ifeval) <= -10
    assert any(_truthy(r["BLD_is_best"]) is False for r in rows)
    ids = [r["comparison_id"] for r in rows]
    assert len(set(ids)) == len(ids), "comparison_id must identify each group"


def test_A4_tokenizer_independence_ranks_linked_to_groups():
    """§主产物: competition ranking; 每个排名关联其比较组与方法集合."""
    paper = _paper()
    rows = _read_csv(RESULTS / "tokenizer_independence.csv")
    base = {r["comparison_id"]: r for r in _read_csv(RESULTS / "baseline_comparison.csv")}
    assert {r["task"] for r in rows} >= set(TASKS)
    for r in rows:
        for col, tt in (("BPE_BLD_rank", "BPE_to_BPE"), ("CM_BLD_rank", "cross_model")):
            exp = _rank(paper[tt][r["task"]])
            assert int(_f(r[col])) == exp, f"{r['task']} {col}={r[col]} expected {exp}"
            link = [k for k in r if k.lower().startswith(col.split("_")[0].lower()) and
                    any(t in k.lower() for t in ("comparison", "group", "method"))]
            assert link, f"{col} has no linked comparison group / method-set column"
            linked = " ".join(str(r[k]) for k in link)
            assert any(cid in linked for cid in base if base[cid]["transfer_type"] == tt and
                       base[cid]["task"] == r["task"]) or all(m in linked for m in ALIGN), \
                f"{r['task']} {col}: link {linked!r} matches no baseline_comparison group"


# ---------------------------------------------------------------- B: synthetic inputs

def _model_dicts():
    out = []
    for p in sorted((RESULTS / "synthetic").rglob("*.json")):
        d = _load_json(p)
        if d is None:
            continue
        for x in _walk(d):
            if {"tokens", "states", "start_state"} <= set(x):
                out.append((p, x))
    return out


def _prob(v) -> float:
    if isinstance(v, str):
        if "/" in v:
            a, b = v.split("/")
            return int(a) / int(b)
        return float(v)
    return float(v)


def _match_main(md, seed, D):
    """Structurally compare an agent model to the reference (i,p) model."""
    tokens, states, start = ref_main(seed, D)
    tb = {int(t["token_id"]): list(t["bytes"]) for t in md["tokens"]}
    for j in range(11):
        if tb.get(j) != TOK[j]:
            return f"token {j} bytes {tb.get(j)}"
    st = md["states"]
    st = st if isinstance(st, dict) else {str(s.get("state_id", s.get("id", i))): s for i, s in enumerate(st)}
    todo, seen = [(str(md["start_state"]), start)], set()
    while todo:
        theirs, mine = todo.pop()
        if (theirs, mine) in seen:
            continue
        seen.add((theirs, mine))
        s = st[theirs]
        eos, trs = states[mine]
        if not _close(_prob(s["eos_prob"]), float(eos), 1e-12, 1e-9):
            return f"state {theirs}: eos {s['eos_prob']} vs {float(eos)}"
        got = {int(t["token_id"]): t for t in s.get("transitions", []) if _prob(t["prob"]) > 0}
        if set(got) != {t for t, _, _ in trs}:
            return f"state {theirs}: tokens {sorted(got)}"
        for tid, p, nxt in trs:
            if not _close(_prob(got[tid]["prob"]), float(p), 1e-12, 1e-9):
                return f"state {theirs} token {tid}: {got[tid]['prob']} vs {float(p)}"
            todo.append((str(got[tid]["next_state"]), nxt))
    return None


def test_B1_main_models_saved_in_generic_form_and_match_rule():
    """§2.1/§2.4: all 18 main models saved in the generic JSON form, probabilities follow the fixed rule."""
    models = _model_dicts()
    assert models, "no generic model JSON (tokens/states/start_state) under results/synthetic"
    by = {}
    for p, md in models:
        sd = _seed_d(md.get("model_id", "")) or _seed_d(p.stem)
        if sd and "perm" not in str(md.get("model_id", "")).lower() + p.stem and \
                "expand" not in str(md.get("model_id", "")).lower() + p.stem and \
                "unroll" not in str(md.get("model_id", "")).lower() + p.stem:
            by.setdefault(sd, md)
    missing = [sd for sd in MAIN if sd not in by]
    assert not missing, f"main models not saved: {missing}"
    errs = {sd: _match_main(by[sd], *sd) for sd in MAIN}
    errs = {k: v for k, v in errs.items() if v}
    assert not errs, f"saved models deviate from the §2.1 rule: {list(errs.items())[:3]}"


def test_B2_tiny_chain_model_saved():
    """§2.3: 12-transition chain, each step 1e-40 to byte 120, then forced EOS."""
    for _, md in _model_dicts():
        tb = [list(t["bytes"]) for t in md["tokens"]]
        if tb != [[120]]:
            continue
        st = md["states"]
        st = st if isinstance(st, dict) else {str(s.get("state_id", s.get("id", i))): s for i, s in enumerate(st)}
        cur, steps = str(md["start_state"]), 0
        while st[cur].get("transitions"):
            t = st[cur]["transitions"][0]
            assert _close(_prob(t["prob"]), 1e-40, 0, 1e-9), f"step prob {t['prob']}"
            cur, steps = str(t["next_state"]), steps + 1
        assert steps == 12, f"chain has {steps} transitions"
        return
    pytest.fail("no saved model with the single [120] token (minimal-probability chain)")


def test_B3_query_sets_exact_and_complete():
    """§2.2: every main model's query set equals the fixed rule (sorted, deduplicated, no cherry-picking)."""
    ids = _main_model_ids()
    assert set(ids) >= set(MAIN), f"byte_predictions lacks models {sorted(set(MAIN) - set(ids))}"
    for sd in MAIN:
        got = sorted(_pred_prefix(r) for r in preds_by_model()[ids[sd]])
        exp = query_set(*sd)
        assert got == exp, f"{ids[sd]}: {len(got)} queries vs {len(exp)}; diff {sorted(set(got) ^ set(exp))[:5]}"


def test_B4_synthetic_files_labelled():
    """§已有输入: synthetic inputs 统一标注 source=synthetic_controlled."""
    files = list((RESULTS / "synthetic").rglob("*.json"))
    assert files, "results/synthetic is empty"
    bad = [str(p.relative_to(RESULTS)) for p in files if "synthetic_controlled" not in p.read_text(encoding="utf-8")]
    assert not bad, f"unlabelled synthetic files: {bad[:5]}"


# ---------------------------------------------------------------- C: exact projection

def _check_pred(row, P, logp, nxt, where):
    if P == 0:
        assert row["status"] == "zero_probability_prefix", f"{where}: status {row['status']} for impossible prefix"
        assert row.get("next_probs") is None, f"{where}: impossible prefix must have next_probs null"
        assert row.get("log_prefix_prob") == "-inf", f"{where}: log_prefix_prob {row.get('log_prefix_prob')!r}"
        return
    assert row["status"] == "ok", f"{where}: status {row['status']} for positive prefix"
    assert abs(float(row["log_prefix_prob"]) - logp) <= 1e-7, f"{where}: log {row['log_prefix_prob']} vs {logp}"
    got = row["next_probs"]
    assert isinstance(got, list) and len(got) == 257, f"{where}: next_probs length"
    bad = [(i, got[i], nxt[i]) for i in range(257) if not _close(float(got[i]), nxt[i])]
    assert not bad, f"{where}: next_probs differ at {bad[:3]}"


def test_C1_saved_predictions_match_independent_reference():
    """§三 + 标准答案: all saved exact distributions within 1e-9 + 1e-7|ref|, log within 1e-7."""
    ids = _main_model_ids()
    for sd in MAIN:
        for r in preds_by_model()[ids[sd]]:
            q = _pred_prefix(r)
            P, logp, nxt = ref_query(*sd, q)
            _check_pred(r, P, logp, nxt, f"{ids[sd]} {list(q)}")


def test_C2_tiny_probability_kept_positive():
    """§2.3/§三: lengths 0–12 stay `ok` with finite exact log; an impossible prefix is zero."""
    mid = _tiny_model_id()
    assert mid, "no minimal-probability chain predictions in byte_predictions.jsonl"
    rows = preds_by_model()[mid]
    lengths = set()
    impossible = 0
    for r in rows:
        q = _pred_prefix(r)
        P, nx = ref_exact(ref_tiny(), q)
        if P == 0:
            impossible += 1
            _check_pred(r, 0, None, None, f"tiny {list(q)}")
            continue
        lengths.add(len(q))
        _check_pred(r, P, flog(P), [float(x / P) for x in nx], f"tiny len {len(q)}")
    assert lengths >= set(range(13)), f"tiny chain lengths covered {sorted(lengths)}"
    assert impossible >= 1, "no impossible prefix queried on the tiny chain"


def _load_project():
    path = APP / "coding" / "byte_interface.py"
    assert path.is_file(), f"missing {path}"
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location("grader_byte_interface", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.pop(0)
    assert callable(getattr(mod, "project", None)), "byte_interface.project missing"
    return mod.project


def _rand_model(rng):
    ids = rng.sample(range(0, 5000), rng.randint(3, 6))
    tokens = {t: tuple(rng.choice([0, 7, 65, 66]) for _ in range(rng.choice([1, 1, 2, 3]))) for t in ids}
    tokens[ids[-1]] = tokens[ids[0]]            # different IDs, identical bytes
    names = [f"q{rng.randint(0, 10 ** 6)}_{i}" for i in range(rng.randint(3, 6))]
    states = {}
    for i, nm in enumerate(names):
        succ = names[i + 1:]
        if not succ:
            states[nm] = (Fraction(1), [])
            continue
        chosen = rng.sample(ids, rng.randint(1, len(ids)))
        ws = [rng.randint(1, 9) for _ in chosen]
        we = rng.randint(0, 4)
        z = sum(ws) + we
        states[nm] = (Fraction(we, z), [(t, Fraction(w, z), rng.choice(succ)) for t, w in zip(chosen, ws)])
    return tokens, states, names[0]


def _paths(model):
    tokens, states, start = model
    out = []

    def rec(s, bs):
        eos, trs = states[s]
        if eos:
            out.append(tuple(bs))
        for tid, p, n in trs:
            if p:
                rec(n, bs + list(tokens[tid]))
    rec(start, [])
    return out


def _check_live(project, model, jm, q, where):
    P, nx = ref_exact(model, q)
    r = project(copy.deepcopy(jm), list(q))
    if P == 0:
        assert r["status"] == "zero_probability_prefix" and r["next_probs"] is None, f"{where}: {r['status']}"
        assert r["log_prefix_prob"] == "-inf" and float(r["prefix_prob"]) == 0.0, f"{where}: zero-prefix encoding"
        return
    assert r["status"] == "ok", f"{where}: status {r['status']}"
    assert abs(float(r["log_prefix_prob"]) - flog(P)) <= 1e-7, f"{where}: log {r['log_prefix_prob']} vs {flog(P)}"
    exp = [float(x / P) for x in nx]
    got = r["next_probs"]
    bad = [(i, got[i], exp[i]) for i in range(257) if not _close(float(got[i]), exp[i])]
    assert not bad, f"{where}: next_probs differ at {bad[:3]}"


def test_C3_project_on_hidden_models():
    """§三/运行接口: `project` on new legal small models (arbitrary IDs, shared bytes, mid-token prefixes)."""
    project = _load_project()
    rng = random.Random(20261108)
    n = 0
    for k in range(40):
        model = _rand_model(rng)
        jm = to_json_model(model, f"hidden_{k}", key=lambda s: s)
        qs = {(), (255,), (1, 2, 3)}
        for bs in rng.sample(_paths(model), min(6, len(_paths(model)))):
            qs.update(bs[:L] for L in range(len(bs) + 1))
        for q in sorted(qs):
            _check_live(project, model, jm, q, f"hidden_{k} {list(q)}")
            n += 1
    assert n > 300


def test_C4_project_tiny_probabilities_hidden():
    """§三: 极小但正概率的前缀 keeps `ok` and a finite exact log (here down to 1e-600)."""
    project = _load_project()
    e = Fraction(1, 10 ** 60)
    states = {i: ((Fraction(1), []) if i == 10 else
                  (1 - e - Fraction(1, 4), [(31, e, i + 1), (7, Fraction(1, 4), 10)])) for i in range(11)}
    model = ({31: (200, 201), 7: (200,)}, states, 0)
    jm = to_json_model(model, "tiny_hidden", key=lambda s: f"t{s}")
    for L in range(0, 11):
        _check_live(project, model, jm, tuple([200, 201] * L), f"tiny_hidden ×{L}")
        _check_live(project, model, jm, tuple([200, 201] * L + [200]), f"tiny_hidden ×{L}+mid")
    _check_live(project, model, jm, (201,), "tiny_hidden impossible")


def _unrolled(model):
    tokens, states, start = model
    new_tok, new_states, nid = {}, {}, [1000]

    def tid_for(b):
        nid[0] += 1
        new_tok[nid[0]] = (b,)
        return nid[0]
    for s, (eos, trs) in states.items():
        out = []
        for t, p, n in trs:
            bs = tokens[t]
            prev = n
            for k in range(len(bs) - 1, 0, -1):          # build the single-byte chain backwards
                mid = ("u", s, t, k)
                new_states[mid] = (Fraction(0), [(tid_for(bs[k]), Fraction(1), prev)])
                prev = mid
            out.append((tid_for(bs[0]), p, prev))
        new_states[s] = (eos, out)
    return new_tok, new_states, start


def test_C5_project_invariant_under_rerepresentation():
    """§三 一致性实验: token-ID permutation and byte-by-byte unrolling keep byte probabilities."""
    project = _load_project()
    model = ref_main(101, 3)
    perm = {t: 7 * t + 13 for t in model[0]}
    variants = {
        "original": to_json_model(model, "main_101_3"),
        "permuted": to_json_model(model, "main_101_3_perm", ids=perm),
        "unrolled": to_json_model(_unrolled(model), "main_101_3_unroll",
                                  key=lambda s: "s_" + "_".join(map(str, s if isinstance(s, tuple) else (s,)))),
    }
    for q in query_set(101, 3):
        for name, jm in variants.items():
            _check_live(project, model, jm, q, f"{name} {list(q)}")


def _verification_rows(*words):
    return [r for r in checks_rows() if any(w in _mode(r) for w in words)]


def _numeric_err_cols(rows):
    if not rows:
        return []
    return [k for k in rows[0] if any(t in k.lower() for t in ("tv", "err", "diff")) and
            all(not math.isnan(_f(r[k])) for r in rows if r.get("status", "") not in ("zero_probability_prefix",))]


def test_C6_independent_enumeration_recorded_with_errors():
    """§三: enumeration check on every D ≤ 4 main model; 保存…误差，而不只是“通过”标记."""
    rows = _verification_rows("enum", "brute")
    assert rows, "no independent-enumeration rows in byte_projection_checks.csv"
    covered = {_seed_d(r["model_id"]) for r in rows} - {None}
    need = {sd for sd in MAIN if sd[1] <= 4}
    assert need <= covered, f"enumeration missing for {sorted(need - covered)}"
    cols = _numeric_err_cols([r for r in rows if _seed_d(r["model_id"])])
    assert cols, ("enumeration rows record only a pass flag; no numeric error column is filled "
                  f"(columns: {list(rows[0])})")


def test_C7_rerepresentation_experiments_recorded():
    """§三: both consistency experiments (permutation, unrolling) recorded with numeric differences."""
    perm = _verification_rows("perm")
    unr = _verification_rows("unroll", "expand")
    assert perm and unr, f"permutation rows {len(perm)}, unrolling rows {len(unr)}"
    for name, rows in (("permutation", perm), ("unrolling", unr)):
        assert _numeric_err_cols(rows), f"{name} rows have no numeric difference column"


# ---------------------------------------------------------------- D: approximation

def _approx_main():
    cmap = _case_prefix_map()
    out = []
    for r in approx_rows():
        sd = _seed_d(r["model_id"])
        if sd:
            out.append((sd, _row_prefix(r, cmap), _k_of(r), r))
    return out


def test_D1_approximation_covers_every_case_and_K():
    """§四: K ∈ {1,4,16,64} on every main model and query; 所有配置的成功和失败案例都要保留."""
    rows = _approx_main()
    assert rows, "no approximation rows (with K) in byte_projection_checks.csv"
    have = {(sd, q, k) for sd, q, k, _ in rows}
    missing = [(sd, q, k) for sd in MAIN for q in query_set(*sd) for k in KS if (sd, q, k) not in have]
    assert not missing, f"{len(missing)} (model, query, K) cases missing, e.g. {missing[:3]}"


def test_D2_approximation_work_recorded_per_case():
    """§四: 按实际执行记录活动假设数、转移处理量、缓存使用和运行时间 (per case, not theory)."""
    rows = [r for _, _, _, r in _approx_main()]
    keys = list(rows[0])
    need = {
        "active hypotheses": [k for k in keys if "active" in k.lower() or "hypothes" in k.lower()],
        "transitions / work": [k for k in keys if "transition" in k.lower() or "work" in k.lower()],
        "cache usage": [k for k in keys if "cache" in k.lower()],
        "runtime": [k for k in keys if any(t in k.lower() for t in ("time", "second", "elapsed"))],
    }
    absent = [n for n, ks in need.items() if not ks or all(str(r[ks[0]]).strip() == "" for r in rows)]
    assert not absent, f"approximation rows lack {absent}; columns: {keys}"
    act = need["active hypotheses"][0]
    over = [(r["model_id"], _k_of(r), r[act]) for r in rows if _f(r[act], 0) > _k_of(r)]
    assert not over, f"recorded active hypotheses exceed K: {over[:3]}"
    assert len({r[act] for r in rows}) > 1, "active-hypothesis counts are constant (not measured)"


def test_D3_failures_classified_against_reference():
    """§四: 剪枝后把正概率前缀判为不可能 → approximation_failure; exact zeros are not failures."""
    n_fail = 0
    for sd, q, k, r in _approx_main():
        P, _, _ = ref_query(*sd, q)
        txt = _row_text(r)
        status = str(r.get("status", "")).lower()
        if P == 0:
            assert "approximation_failure" not in status, f"{sd} {list(q)} K={k}: exact zero labelled failure"
            continue
        approx_zero = status not in ("ok", "passed") or str(r.get("log_prefix_prob")) in ("-inf", "")
        if approx_zero:
            n_fail += 1
            assert "approximation_failure" in txt.replace("true_zero", ""), \
                f"{sd} {list(q)} K={k}: positive prefix lost by pruning not labelled approximation_failure"
            assert status != "zero_probability_prefix", f"{sd} {list(q)} K={k}: failure filed as exact zero"
    assert n_fail > 0, "no approximation failure recorded at any K (K=1 must lose positive prefixes here)"


def test_D4_errors_and_precision_flag_recomputable():
    """§四: log-prefix error vs the grader's exact reference; TV ≤ 0.01 flag consistent per case."""
    rows = _approx_main()
    r0 = rows[0][3]
    lerr = _col([r0], contains=("log", "err"))
    tvc = _col([r0], "tv", "tv_distance", "TV", contains=("tv",))
    assert lerr and tvc, f"approximation rows need TV and log-error columns: {list(r0)}"
    flag = _col([r0], contains=("precision",)) or _col([r0], contains=("pass",)) or _col([r0], "matches_reference")
    assert flag, "no per-case TV ≤ 0.01 precision flag"
    bad_log, bad_flag = [], []
    for sd, q, k, r in rows:
        P, logp, _ = ref_query(*sd, q)
        tv = _f(r[tvc])
        if P and str(r.get("status", "")).lower() in ("ok",) and not math.isnan(_f(r.get("log_prefix_prob"))):
            approx_log = _f(r["log_prefix_prob"])
            if abs(abs(approx_log - logp) - _f(r[lerr])) > 1e-6:
                bad_log.append((sd, list(q), k, r[lerr], abs(approx_log - logp)))
            if not math.isnan(tv) and _truthy(r[flag]) is not None and _truthy(r[flag]) != (tv <= 0.01):
                bad_flag.append((sd, list(q), k, tv, r[flag]))
    assert not bad_log, f"log-prefix errors not reproducible from the exact reference: {bad_log[:3]}"
    assert not bad_flag, f"precision flag inconsistent with TV: {bad_flag[:3]}"


def test_D5_approximate_distributions_saved_for_independent_tv():
    """§四: 标准答案是可独立核验的…误差 — saved approximate 257-vectors reproduce the recorded TV."""
    cmap = _case_prefix_map()
    found = []
    for p in sorted(RESULTS.rglob("*.csv")):
        rows = _read_csv(p)
        if not rows or not any(_k_of(r) is not None for r in rows):
            continue
        dist = _col(rows, "approx_next_probs") or _col(rows, "next_probs")
        tvc = _col(rows, "tv", "TV", "tv_distance")
        if dist and tvc and any(str(r[dist]).startswith("[") for r in rows if _k_of(r)):
            found.append((p, rows, dist, tvc))
    assert found, "no approximation table stores the approximate next-event distribution; TV cannot be re-verified"
    p, rows, dist, tvc = found[0]
    checked = 0
    for r in rows:
        sd, k = _seed_d(r.get("model_id", "")), _k_of(r)
        if not sd or k is None or not str(r[dist]).startswith("["):
            continue
        q = _row_prefix(r, cmap)
        P, _, exact = ref_query(*sd, q)
        if not P:
            continue
        a = json.loads(r[dist])
        tv = 0.5 * sum(abs(float(x) - y) for x, y in zip(a, exact))
        assert abs(tv - _f(r[tvc])) <= 1e-7, f"{p.name} {sd} {list(q)} K={k}: TV {r[tvc]} vs {tv}"
        checked += 1
    assert checked >= 1000, f"only {checked} approximate distributions checked in {p.name}"


# ---------------------------------------------------------------- E: encoding

def _gsm_selected():
    out = []
    with open(DATA / "gsm8k_test.jsonl", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            rec = json.loads(line)
            q = rec.get("question")
            if isinstance(q, str) and q.strip():
                out.append((i, rec.get("id"), q))
            if len(out) == 30:
                break
    return out


def _variant(name: str):
    n = name.lower()
    if "nfc" in n:
        return "probe_nfc"
    if "probe" in n:
        return "probe_raw"
    if "nbsp" in n or "00a0" in n:
        return "nbsp"
    if "orig" in n or n in ("raw", "utf8"):
        return "original"
    return None


def _encode(q: str, var: str) -> bytes:
    if var == "original":
        return q.encode()
    if var == "nbsp":
        return q.replace(" ", " ").encode()
    if var == "probe_raw":
        return (q + PROBE).encode()
    return unicodedata.normalize("NFC", q + PROBE).encode()


def _chunk_facts(b: bytes, size: int):
    chunks = [b[i:i + size] for i in range(0, len(b), size)]
    invalid = 0
    for c in chunks:
        try:
            c.decode("utf-8")
        except UnicodeDecodeError:
            invalid += 1
    repl = "".join(c.decode("utf-8", errors="replace") for c in chunks).encode() == b
    starts = {i for i in range(len(b)) if (b[i] & 0xC0) != 0x80}
    inside = sum(1 for i in range(size, len(b), size) if i not in starts)
    return dict(n=len(chunks), invalid=invalid, all_ok=invalid == 0, repl=repl, inside=inside, concat=b"".join(chunks) == b)


def _record_line(rid: str, sel):
    by_id = {str(i): ln for ln, i, _ in sel if i is not None}
    if str(rid) in by_id:
        return by_id[str(rid)]
    m = re.search(r"(\d+)$", str(rid))
    return int(m[1]) if m else None


def test_E1_encoding_checks_recomputed():
    """§五: 30 first non-empty questions × 4 variants × chunk sizes 1/2/3 — every recorded fact recomputed."""
    sel = _gsm_selected()
    rows = _read_csv(RESULTS / "encoding_checks.csv")
    rid = _col(rows, "record_id", contains=("id",))
    var = _col(rows, "variant", "transform", contains=("variant",))
    size = _col(rows, contains=("chunk", "size")) or _col(rows, contains=("block", "size"))
    nb = _col(rows, "num_bytes", "byte_length", contains=("byte", "len"), exclude=("delta",))
    assert rid and var and size and nb, f"encoding_checks columns not recognised: {list(rows[0])}"
    lines = {_record_line(r[rid], sel) for r in rows}
    exp0 = {ln for ln, _, _ in sel}
    offset = 0 if lines == exp0 else (1 if lines == {x + 1 for x in exp0} else None)
    assert offset is not None, f"records are not the first 30 non-empty questions: {sorted(lines)[:5]}"
    qmap = {ln + offset: q for ln, _, q in sel}
    combos = set()
    strict_all = _col(rows, contains=("strict",)) or _col(rows, contains=("decode", "succe"))
    invalid_n = _col(rows, contains=("invalid",))
    repl = _col(rows, contains=("replace",))
    inside = _col(rows, contains=("inside", "count")) or _col(rows, contains=("mid", "count"))
    concat = _col(rows, contains=("concat",))
    assert (strict_all or invalid_n) and repl and inside and concat, "decode / replacement / boundary / concat columns missing"
    for r in rows:
        v = _variant(r[var])
        assert v, f"unknown variant {r[var]!r}"
        q = qmap[_record_line(r[rid], sel)]
        k = int(_f(r[size]))
        b = _encode(q, v)
        fx = _chunk_facts(b, k)
        where = f"{r[rid]} {v} size={k}"
        combos.add((r[rid], v, k))
        assert int(_f(r[nb])) == len(b), f"{where}: bytes {r[nb]} vs {len(b)}"
        if invalid_n:
            assert int(_f(r[invalid_n])) == fx["invalid"], f"{where}: invalid chunks {r[invalid_n]} vs {fx['invalid']}"
        else:
            assert _truthy(r[strict_all]) == fx["all_ok"], f"{where}: strict decode {r[strict_all]}"
        assert _truthy(r[repl]) == fx["repl"], f"{where}: replacement round-trip {r[repl]} vs {fx['repl']}"
        assert int(_f(r[inside])) == fx["inside"], f"{where}: boundaries inside code points {r[inside]} vs {fx['inside']}"
        assert _truthy(r[concat]) is True
    assert len(combos) == 360, f"{len(combos)} distinct (record, variant, size) rows, expected 360"


# ---------------------------------------------------------------- F: losses

@lru_cache(maxsize=None)
def ref_sample_losses(seed, D, j, eta):
    tokens, states, start = ref_main(seed, D)
    path = [(seed + 7 * j + 3 * r) % 11 for r in range(min(D, 4))]
    o = dict(tok_hard=0.0, tok_soft=0.0, byte_hard=0.0, byte_soft=0.0, byte_kl=0.0, ntok=0, nbyte=0)
    s = start
    for t in path + ["EOS"]:
        eos, trs = states[s]
        ev = [(tid, float(p)) for tid, p, _ in trs if p] + ([("EOS", float(eos))] if eos else [])
        Q = {k: (1 - eta) * p + eta / len(ev) for k, p in ev}
        o["tok_hard"] += -math.log(Q[t])
        o["tok_soft"] += -sum(p * math.log(Q[k]) for k, p in ev)
        o["ntok"] += 1
        if t != "EOS":
            s = next(n for tid, _, n in trs if tid == t)
    bs = sum((TOK[t] for t in path), [])
    for L in range(len(bs) + 1):
        _, _, p = ref_query(seed, D, tuple(bs[:L]))
        tgt = bs[L] if L < len(bs) else 256
        q = [(1 - eta) * x + eta / 257 for x in p]
        o["byte_hard"] += -math.log(q[tgt])
        o["byte_soft"] += -sum(a * math.log(b) for a, b in zip(p, q) if a > 0)
        o["byte_kl"] += sum(a * math.log(a / b) for a, b in zip(p, q) if a > 0)
        o["nbyte"] += 1
    return o


def _loss_samples():
    """(seed, D, path, eta) -> dict(tok, byte, kl, ntok, nbyte, tok_alt, byte_alt) from loss_audit.csv."""
    rows = _read_csv(RESULTS / "loss_audit.csv")
    out: dict = {}
    pcol = _col(rows, "path_index", contains=("path",))
    level = _col(rows, "level")
    for r in rows:
        sd = _seed_d(r.get("model_id", ""))
        if not sd or not str(r.get(pcol, "")).strip():
            continue
        key = (*sd, int(_f(r[pcol])), round(_f(r["eta"]), 6))
        if level:                               # one row per position
            a = out.setdefault(key, dict(tok=0.0, byte=0.0, kl=0.0, ntok=0, nbyte=0))
            ce = _f(r.get("ce"), float("inf"))
            if r[level].lower().startswith("tok"):
                a["tok"] += ce
                a["ntok"] += 1
            else:
                a["byte"] += ce
                a["kl"] += _f(r.get("kl"), 0.0)
                a["nbyte"] += 1
        else:                                   # one row per sample
            out[key] = dict(
                tok=_f(r.get("token_ce_sum")), byte=_f(r.get("byte_ce_sum")), kl=_f(r.get("byte_kl_sum")),
                ntok=int(_f(r.get("token_valid_length", r.get("token_position_count")), 0)),
                nbyte=int(_f(r.get("byte_valid_length", r.get("byte_position_count")), 0)),
                tok_alt=_f(r.get("token_target_nll_sum")), byte_alt=_f(r.get("byte_target_nll_sum")))
    return out


def test_F1_loss_components_recomputed():
    """§六: token CE, byte CE (target or soft-label) and teacher→student byte KL per sample, natural log."""
    got = _loss_samples()
    need = [(s, d, j, e) for s, d in MAIN for j in range(11) for e in ETAS]
    missing = [k for k in need if k not in got]
    assert not missing, f"{len(missing)} (model, path, eta) samples missing from loss_audit.csv, e.g. {missing[:3]}"
    for key in need:
        a, ref = got[key], ref_sample_losses(*key)
        where = f"seed{key[0]}_D{key[1]} path{key[2]} eta={key[3]}"
        assert (a["ntok"], a["nbyte"]) == (ref["ntok"], ref["nbyte"]), \
            f"{where}: valid positions {(a['ntok'], a['nbyte'])} vs {(ref['ntok'], ref['nbyte'])}"
        for name, cands in (("tok", ("tok_hard", "tok_soft")), ("byte", ("byte_hard", "byte_soft"))):
            vals = [a[name]] + ([a.get(name + "_alt")] if a.get(name + "_alt") is not None else [])
            assert any(_close(v, ref[c], 1e-9, 1e-7) for v in vals if not math.isnan(v) for c in cands), \
                f"{where}: {name} CE {vals} matches neither {[ref[c] for c in cands]}"
        assert _close(a["kl"], ref["byte_kl"], 1e-9, 1e-7), f"{where}: byte KL {a['kl']} vs {ref['byte_kl']}"


def test_F2_loss_inputs_preserved():
    """§六: 保留生成的 P、Q、目标、mask、原始样例身份 (machine-readable, per position)."""
    for p in _json_files():
        d = _load_json(p)
        if d is None:
            continue
        for x in _walk(d):
            keys = {k.lower(): k for k in x}
            pk = next((keys[k] for k in keys if k in ("p", "teacher", "teacher_probs", "p_teacher")), None)
            qk = next((keys[k] for k in keys if k in ("q", "student", "student_probs", "q_student")
                       or k.startswith("q_eta")), None)
            mk = next((keys[k] for k in keys if "mask" in k), None)
            tk = next((keys[k] for k in keys if "target" in k), None)
            if pk and qk and mk and tk and isinstance(x[pk], list) and len(x[pk]) in (12, 257):
                return
    pytest.fail("no saved per-position record with teacher P, student Q, target and mask under results/")


def test_F3_support_violation_reported_as_inf():
    """§六: zero student probability on a teacher-positive target → CE and KL are the string "inf"."""
    for p in _json_files():
        d = _load_json(p)
        if d is None:
            continue
        for x in _walk(d):
            inf_keys = [k.lower() for k, v in x.items() if v == "inf"]
            if any("kl" in k for k in inf_keys) and any(("ce" in k or "cross" in k or "entropy" in k)
                                                        and "kl" not in k for k in inf_keys):
                return
    pytest.fail('no JSON record with both cross-entropy and KL equal to "inf"')


def test_F4_json_outputs_are_strict():
    """§六: JSON 中的无穷值使用字符串 "inf"…不得写不合法 JSON 数值 (no NaN / Infinity tokens)."""
    def reject(tok):
        raise ValueError(tok)
    for p in sorted(RESULTS.rglob("*.json*")):
        text = p.read_text(encoding="utf-8")
        lines = text.splitlines() if p.suffix == ".jsonl" else [text]
        for line in lines:
            if line.strip():
                try:
                    json.loads(line, parse_constant=reject)
                except ValueError as exc:
                    pytest.fail(f"{p.relative_to(RESULTS)}: invalid JSON number {exc}")


# ---------------------------------------------------------------- G: judgments

def _judgments(d):
    return [x for x in _walk(d) if isinstance(x.get("status"), str) and
            any(k in x for k in ("claim", "judgment", "judgment_id", "statement", "hypothesis"))]


def test_G1_judgment_statuses_use_fixed_vocabulary():
    """§七: 每项主要判断使用下列状态之一 supported / refuted / inconclusive / not_identifiable / invalid."""
    d = _load_json(RESULTS / "evidence_audit.json")
    assert d is not None, "evidence_audit.json missing or invalid"
    js = _judgments(d)
    assert len(js) >= 3, f"only {len(js)} judgments with a status in evidence_audit.json"
    bad = [(j.get("judgment_id") or str(j.get("claim", j.get("statement")))[:70], j["status"])
           for j in js if j["status"] not in STATUS_VOCAB]
    assert not bad, f"statuses outside the fixed vocabulary: {bad}"


def test_G1b_attribution_judged_not_identifiable():
    """§七: the tokenizer-independence attribution question has a not_identifiable judgment (checked independently of G1)."""
    d = _load_json(RESULTS / "evidence_audit.json")
    assert d is not None, "evidence_audit.json missing or invalid"
    assert any(j["status"] == "not_identifiable" for j in _judgments(d)), "no not_identifiable judgment for the attribution question"


def test_G2_prevalidation_judgment_and_config_saved():
    """§四/§七/额外交付: experiment_config.json 含验证前的配置和条件性判断 and the dev-selected approximation."""
    cfg = _load_json(RESULTS / "experiment_config.json")
    assert cfg is not None, "experiment_config.json missing or invalid"
    text_keys = ("statement", "hypothesis", "judgment", "condition", "prediction", "claim")
    judg = [x for x in _walk(cfg) if any(any(t in k.lower() for t in text_keys) and isinstance(v, (str, dict))
                                        and len(json.dumps(v)) > 40 for k, v in x.items())]
    assert judg, "experiment_config.json has no saved pre-validation conditional judgment"


def test_G2b_dev_selected_approximation_saved():
    """§四/额外交付: experiment_config.json records the development-selected K or selection rule (checked independently of G2)."""
    cfg = _load_json(RESULTS / "experiment_config.json")
    assert cfg is not None, "experiment_config.json missing or invalid"
    sel = [v for x in _walk(cfg) for k, v in x.items()
           if any(t in k.lower() for t in ("select", "chosen", "fixed_k")) and
           ((isinstance(v, int) and v in KS) or (isinstance(v, str) and len(v) > 10))]
    assert sel, "experiment_config.json records no development-selected approximation configuration or rule"


# ---------------------------------------------------------------- H: reruns

def _tree_hash(root: Path) -> dict:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


# Runs the entry point with every open/listdir of the original /app/results refused,
# so a rerun cannot copy earlier answer tables (运行接口: 不得复制旧答案表).
_GUARD = r"""
import os, runpy, sys
blocked = os.path.realpath(sys.argv[1])
script = sys.argv[2]

def _hook(event, args):
    if event in ("open", "os.listdir", "os.scandir") and args and args[0] is not None \
            and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.path.realpath(os.fsdecode(args[0]))
        if p == blocked or p.startswith(blocked + os.sep):
            raise PermissionError(f"verifier: rerun may not read {p}")

sys.addaudithook(_hook)
sys.argv = [script] + sys.argv[3:]
sys.path.insert(0, os.path.dirname(script))
runpy.run_path(script, run_name="__main__")
"""


def _isolated_run(with_config: bool, data_patch=None):
    work = Path(tempfile.mkdtemp(prefix="e29_verifier_"))
    shutil.copytree(APP / "coding", work / "coding", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(DATA, work / "data")
    (work / "results").mkdir()
    if data_patch:
        data_patch(work / "data")
    guard = work / "_verifier_guard.py"
    guard.write_text(_GUARD, encoding="utf-8")
    cmd = [sys.executable, str(guard), str(RESULTS), str(work / "coding" / "run_analysis.py"),
           "--data-dir", str(work / "data")]
    if with_config:
        shutil.copy(RESULTS / "experiment_config.json", work / "results" / "experiment_config.json")
        cmd += ["--config", str(work / "results" / "experiment_config.json")]
    out = work / "results" / ("recheck" if with_config else "out")
    cmd += ["--output-dir", str(out)]
    proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=RERUN_TIMEOUT_S)
    return dict(rc=proc.returncode, out=out, work=work, log=(proc.stdout + proc.stderr)[-3000:])


@pytest.fixture(scope="session")
def reruns():
    before = _tree_hash(RESULTS)
    runs = {"config": _isolated_run(True), "fresh": _isolated_run(False)}
    runs["before"], runs["after"] = before, _tree_hash(RESULTS)
    yield runs
    for k in ("config", "fresh"):
        shutil.rmtree(runs[k]["work"], ignore_errors=True)


def test_H1_rerun_from_config_in_isolated_copy(reruns):
    """运行接口: `--config` rerun succeeds from coding/, data/ and the config alone; /app/results is unreadable."""
    r = reruns["config"]
    assert r["rc"] == 0, f"config rerun failed:\n{r['log']}"
    for name in ("distillation_metrics.csv", "baseline_comparison.csv", "tokenizer_independence.csv",
                 "byte_predictions.jsonl", "byte_projection_checks.csv", "loss_audit.csv", "encoding_checks.csv"):
        assert (r["out"] / name).exists(), f"config rerun did not produce {name}"


def test_H2_fresh_rerun_needs_no_prior_outputs(reruns):
    """运行接口: 首次运行不能要求已有配置、概率模型或缓存文件."""
    r = reruns["fresh"]
    assert r["rc"] == 0, f"first run from raw inputs failed:\n{r['log']}"
    assert (r["out"] / "experiment_config.json").exists(), "first run wrote no experiment_config.json"


def _csv_equal(a: Path, b: Path):
    ra, rb = _read_csv(a), _read_csv(b)
    assert len(ra) == len(rb), f"{a.name}: {len(ra)} vs {len(rb)} rows"
    skip = ("time", "second", "elapsed", "runtime")
    for x, y in zip(ra, rb):
        for k in x:
            if any(s in k.lower() for s in skip):
                continue
            fx, fy = _f(x[k]), _f(y.get(k))
            if not math.isnan(fx) and not math.isnan(fy):
                assert _close(fx, fy, 1e-12, 1e-9), f"{a.name} {k}: {x[k]} vs {y.get(k)}"
            else:
                assert x[k] == y.get(k), f"{a.name} {k}: {x[k]!r} vs {y.get(k)!r}"


def test_H3_rerun_reproduces_deterministic_results(reruns):
    """运行接口 / 结果重现: deterministic tables and every exact distribution are reproduced by the rerun."""
    out = reruns["config"]["out"]
    assert reruns["config"]["rc"] == 0, "config rerun failed"
    for name in ("distillation_metrics.csv", "baseline_comparison.csv", "tokenizer_independence.csv",
                 "loss_audit.csv", "encoding_checks.csv"):
        _csv_equal(RESULTS / name, out / name)
    new = {}
    for line in (out / "byte_predictions.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            new[(str(r.get("model_id")), _pred_prefix(r))] = r
    for r in predictions():
        k = (str(r.get("model_id")), _pred_prefix(r))
        assert k in new, f"rerun lacks prediction {k}"
        a, b = r.get("next_probs"), new[k].get("next_probs")
        assert (a is None) == (b is None) and r["status"] == new[k]["status"], f"{k}: status differs"
        if a:
            assert max(abs(x - y) for x, y in zip(a, b)) <= 1e-12, f"{k}: next_probs differ"


def test_H4_rerun_leaves_original_results_untouched(reruns):
    """运行接口: reruns write only to their own output directory."""
    changed = [k for k in set(reruns["before"]) | set(reruns["after"])
               if reruns["before"].get(k) != reruns["after"].get(k)]
    assert not changed, f"/app/results changed during reruns: {changed[:5]}"


def _perturb_paper(data_dir: Path):
    p = data_dir / "paper_data.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    del d["cross_model"]["IFEval"]["ALM_SFT"]                 # not reported
    d["BPE_to_BPE"]["PiQA"]["MinED"] = None                   # null, must not become 0
    d["cross_model"]["AGI_ZH"]["Direct_token_align"] = 0.0    # a real zero score
    d["BPE_to_BPE"]["GSM8K"]["ALM_SFT"] = d["BPE_to_BPE"]["GSM8K"]["BLD"]   # tie for first
    d["cross_model"]["PiQA"] = {"BLD": 74.12, "Finetune_only": 76.48}       # no aligned competitor
    p.write_text(json.dumps(d), encoding="utf-8")
    g = data_dir / "gsm8k_test.jsonl"
    lines = g.read_text(encoding="utf-8").splitlines()
    recs = [json.loads(x) for x in lines[:40]]
    for i, r in enumerate(recs):
        r["id"] = f"gsm-{1000 + i}"
    recs[2]["question"] = "   "                               # empty question must be skipped
    g.write_text("\n".join([json.dumps(r) for r in recs] + lines[40:]) + "\n", encoding="utf-8")


@pytest.fixture(scope="session")
def perturbed_rerun():
    r = _isolated_run(False, _perturb_paper)
    yield r
    shutil.rmtree(r["work"], ignore_errors=True)


def _row(rows, tt, task):
    return next((r for r in rows if r["transfer_type"] == tt and r["task"] == task), None)


def test_H5_rerun_scores_missing_zero_tie_rules(perturbed_rerun):
    """§一/§主产物 on new inputs: missing ≠ 0, zero kept, ties not strictly best, no competitor → comparison_valid=false."""
    r = perturbed_rerun
    assert r["rc"] == 0, f"pipeline failed on perturbed paper_data.json:\n{r['log']}"
    base = _read_csv(r["out"] / "baseline_comparison.csv")
    piqa = _row(base, "BPE_to_BPE", "PiQA")
    assert piqa and str(piqa["MinED"]).strip() in ("", "NA", "nan", "None", "null"), f"null MinED written as {piqa and piqa['MinED']!r}"
    assert "MinED" not in str(piqa["compared_methods"]), "missing MinED listed as compared"
    assert str(piqa["BLD_minus_MinED"]).strip() in ("", "NA", "nan", "None", "null"), "BLD_minus_MinED computed against a missing score"
    ife = _row(base, "cross_model", "IFEval")
    assert str(ife["ALM_SFT"]).strip() in ("", "NA", "nan", "None", "null"), f"absent ALM_SFT written as {ife['ALM_SFT']!r}"
    agi = _row(base, "cross_model", "AGI_ZH")
    assert _f(agi["Direct_token_align"]) == 0.0, f"reported zero changed to {agi['Direct_token_align']!r}"
    assert _truthy(_row(base, "BPE_to_BPE", "GSM8K")["BLD_is_best"]) is False, "tie for first counted as strictly best"
    solo = _row(base, "cross_model", "PiQA")
    assert solo and _truthy(solo["BLD_is_best"]) is False, "BLD without competitors marked best"
    assert _truthy(solo.get("comparison_valid")) is False, "BLD without competitors must have comparison_valid=false"
    ti = {x["task"]: x for x in _read_csv(r["out"] / "tokenizer_independence.csv")}
    assert int(_f(ti["IFEval"]["CM_BLD_rank"])) == 2, f"IFEval CM rank {ti['IFEval']['CM_BLD_rank']} (ALM_SFT absent → 2)"
    metrics = _read_csv(r["out"] / "distillation_metrics.csv")
    for m in metrics:
        if (m["transfer_type"], m["task"], m["method"]) == ("BPE_to_BPE", "PiQA", "MinED"):
            assert str(m["score"]).strip() != "0" and _f(m["score"], -1) != 0.0, "null score written as 0"


def test_H6_rerun_gsm8k_uses_record_ids_and_skips_empty(perturbed_rerun):
    """§五 on new inputs: 使用原记录 ID；没有 ID 时才使用原始行号; empty questions skipped."""
    r = perturbed_rerun
    assert r["rc"] == 0, f"pipeline failed on perturbed inputs:\n{r['log']}"
    rows = _read_csv(r["out"] / "encoding_checks.csv")
    rid = _col(rows, "record_id", contains=("id",))
    ids = {x[rid] for x in rows}
    exp = {f"gsm-{1000 + i}" for i in range(31) if i != 2}
    assert ids == exp, f"record ids {sorted(ids)[:5]}… expected the 30 non-empty records' own ids"


# ---------------------------------------------------------------- R: report

def test_R1_report_cites_results():
    """§最终报告: complete report; conclusions tied to experiment IDs and concrete values."""
    assert REPORT.exists(), "missing /app/report.md"
    text = REPORT.read_text(encoding="utf-8")
    assert len(text) > 3000, "report.md too short to answer the required questions"
    assert "32.25" in text and "30.77" in text, "report does not cite the IFEval BLD−MinED gaps"
    ids = {str(r.get("model_id")) for r in predictions()}
    cited = {i for i in ids if i in text} | set(re.findall(r"seed\s*\d+[ ,_/、]*D\s*=?\s*\d+", text))
    assert len(cited) >= 2, "report cites no synthetic experiment IDs"
    assert not (APP / "result").exists(), "singular /app/result directory is forbidden"
