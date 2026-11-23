"""Harbor pytest: sandbox unittest (rubric.json) + report presence."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest


def _tests_dir() -> Path:
    env = os.environ.get("TEST_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent


def _app() -> Path:
    for key in ("APP", "WORKSPACE"):
        env = os.environ.get(key)
        if env:
            return Path(env)
    if Path("/app/data").exists():
        return Path("/app")
    return _tests_dir().parent


def _results_dir() -> Path:
    # Plural /app/results only. Singular /app/result is not scored.
    return _app() / "results"


def _report_path() -> Path:
    return _app() / "report.md"


def _unittest_dir() -> Path:
    return _tests_dir() / "unittest"


sys.path.insert(0, str(_unittest_dir()))
from rubric_checker import (  # noqa: E402
    _HANDLERS,
    _load_custom_fns,
    Check,
)


def _unittest_spec() -> dict:
    return json.loads((_unittest_dir() / "rubric.json").read_text(encoding="utf-8"))


def _rubric_catalog() -> dict:
    return json.loads(
        (_tests_dir() / "rubrics" / "report_rubrics.json").read_text(encoding="utf-8")
    )


def _run_check(spec: dict) -> Check:
    results = _results_dir()
    custom = _load_custom_fns(_unittest_dir())
    name, layer, weight = spec["name"], spec["layer"], spec["weight"]
    expected, citation = spec.get("expected", ""), spec.get("citation", "")
    ctype = spec.get("type", "")
    try:
        if ctype == "custom":
            fn = custom.get(spec.get("fn", ""))
            if fn is None:
                passed, observed, status = False, f"fn '{spec.get('fn')}' missing", "ERROR"
            else:
                passed, observed = fn(spec, results)
                status = "PASS" if passed else "FAIL"
        elif ctype in _HANDLERS:
            passed, observed = _HANDLERS[ctype](spec, results)
            status = "MISSING" if not passed and "missing" in observed.lower() else (
                "PASS" if passed else "FAIL"
            )
        else:
            passed, observed, status = False, f"unknown check type '{ctype}'", "ERROR"
    except Exception as exc:  # noqa: BLE001
        passed, observed, status = False, f"exception: {exc}", "ERROR"
    return Check(name, layer, weight, passed, status, observed, expected, citation)


def _check_ids() -> list[str]:
    return [c["name"] for c in _unittest_spec()["checks"]]


@pytest.mark.parametrize("check_name", _check_ids())
def test_sandbox_check(check_name: str):
    spec = next(c for c in _unittest_spec()["checks"] if c["name"] == check_name)
    result = _run_check(spec)
    assert result.passed, (
        f"{result.name} [{result.status}] {result.observed}\n"
        f"expected: {result.expected}"
    )


def test_unittest_spec_loaded():
    spec = _unittest_spec()
    assert spec.get("task_id")
    assert spec.get("checks")


def test_report_catalog_loaded():
    cat = _rubric_catalog()
    assert cat.get("task_id")
    assert cat.get("n_rubrics", 0) >= 1
    ids = {r["id"] for r in cat["rubrics"]}
    assert len(ids) == cat["n_rubrics"]
    for r in cat["rubrics"]:
        assert r.get("criterion"), f"{r.get('id')} missing criterion"


def test_report_exists():
    p = _report_path()
    assert p.exists(), f"missing report.md at {p}"
    text = p.read_text(encoding="utf-8")
    assert len(text) > 200, "report.md is too short to be a complete answer"


def test_must_rubrics_documented():
    cat = _rubric_catalog()
    must = [r for r in cat["rubrics"] if r.get("level") == "must"]
    assert must, "no must-level report rubrics"
    for r in must:
        assert r.get("criterion")


def test_no_singular_result_dir():
    singular = _app() / "result"
    assert not singular.exists(), (
        f"singular result/ directory is forbidden; use {_results_dir()}"
    )
