"""Hidden evaluator for the MLS-Bench frozen-VGG16 training task."""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from sklearn.metrics import average_precision_score, balanced_accuracy_score, log_loss

TESTS = Path(os.environ.get("TEST_DIR", Path(__file__).resolve().parent))
WORKSPACE = Path(os.environ.get("WORKSPACE", "/workspace"))
REPOSITORY = WORKSPACE / "torchvision"
TASK_PACKAGE = REPOSITORY / "references" / "seti_mls"
RUN_CWD = REPOSITORY
if not TASK_PACKAGE.exists():
    TASK_PACKAGE = TESTS.parent / "scaffold" / "seti_ml"
    RUN_CWD = TESTS.parent
SOURCE = TASK_PACKAGE / "custom_training.py"
EVAL_DIR = TESTS / "eval"

EDITABLE_START = (
    "# EDITABLE -- agent modifies this section\n"
    "# ================================================================\n"
)
FIXED_BELOW = (
    "# ================================================================\n"
    "# FIXED -- do not modify below this line\n"
    "# ================================================================\n"
)
PREFIX_SHA256 = "e6ca53e19e086cd193f22b82b6f4ca015adba99efd738885a033bfb88613ddd3"
SUFFIX_SHA256 = "dda2818b976759d9baf6d699df16f01a863a3a660bde24294412b5dd9ad93dd9"
ENVIRONMENT_MANIFEST_SHA256 = "b804f32075466a95863e0286f806fcfbf428041b2f9f75dcc1974784018c7429"
VERIFY_SCRIPT_SHA256 = "0cbdb94a60ed02b118087a770cff8273176a9aa7c83ee92ec01b6930919899bb"
THRESHOLDS = {
    "hidden_imbalanced": {"pr_auc": 0.20, "balanced_accuracy": 0.55, "log_loss": 0.70},
    "hidden_balanced": {"pr_auc": 0.55, "balanced_accuracy": 0.55, "log_loss": 0.75},
}
SEEDS = (17, 42)


def _fixed_hashes(text: str) -> tuple[str, str]:
    prefix, rest = text.split(EDITABLE_START, 1)
    _, suffix = rest.split(FIXED_BELOW, 1)
    prefix += EDITABLE_START
    suffix = FIXED_BELOW + suffix
    return (
        hashlib.sha256(prefix.encode()).hexdigest(),
        hashlib.sha256(suffix.encode()).hexdigest(),
    )


def test_edit_guard():
    assert SOURCE.is_file(), f"missing editable source: {SOURCE}"
    assert _fixed_hashes(SOURCE.read_text()) == (PREFIX_SHA256, SUFFIX_SHA256)
    files = {
        p.relative_to(TASK_PACKAGE).as_posix()
        for p in TASK_PACKAGE.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    expected = {"custom_training.py"}
    if (TASK_PACKAGE / "data").exists():
        expected |= {
            "data/dataset_card.json",
            "data/subset_manifest.csv",
            "data/visible_dev.npz",
        }
    assert files == expected, f"unexpected files: {sorted(files)}"


def test_environment_fingerprint():
    manifest = WORKSPACE / "environment_manifest.json"
    verifier = WORKSPACE / "verify_environment.py"
    if not manifest.is_file():
        pytest.skip("repo-level fingerprint is checked inside the task container")
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == ENVIRONMENT_MANIFEST_SHA256
    assert hashlib.sha256(verifier.read_bytes()).hexdigest() == VERIFY_SCRIPT_SHA256
    proc = subprocess.run(
        [sys.executable, str(verifier)],
        cwd=WORKSPACE,
        text=True,
        capture_output=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    assert json.loads(proc.stdout)["ok"] is True


def _decode_line(stdout: str, prefix: str) -> str:
    matches = [line for line in stdout.splitlines() if line.startswith(prefix)]
    assert len(matches) == 1, f"expected one {prefix!r} line, got:\n{stdout[-2000:]}"
    return matches[0]


@lru_cache(maxsize=None)
def _run(env_name: str, seed: int) -> dict:
    source_npz = EVAL_DIR / f"{env_name}.npz"
    assert source_npz.is_file(), f"missing verifier environment {source_npz}"
    with np.load(source_npz) as data:
        x_train = data["X_train"]
        y_train = data["y_train"]
        x_test = data["X_test"]
        y_test = data["y_test"]
    with tempfile.TemporaryDirectory(prefix="seti-eval-") as tmp:
        agent_input = Path(tmp) / "input.npz"
        np.savez_compressed(
            agent_input,
            X_train=x_train,
            y_train=y_train,
            X_test=x_test,
        )
        env = {
            "PATH": os.environ.get("PATH", ""),
            "SETI_INPUT": str(agent_input),
            "ENV": env_name,
            "SEED": str(seed),
            "PYTHONNOUSERSITE": "1",
        }
        proc = subprocess.run(
            [sys.executable, "-I", str(SOURCE)],
            cwd=RUN_CWD,
            env=env,
            text=True,
            capture_output=True,
            timeout=600,
        )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    pred_line = _decode_line(proc.stdout, "SETI_PRED ")
    raw = base64.b64decode(re.search(r"values=(\S+)", pred_line).group(1))
    prob = np.frombuffer(raw, dtype=np.float64)
    assert prob.shape == y_test.shape
    assert np.isfinite(prob).all() and np.all((0 <= prob) & (prob <= 1))
    hist_line = _decode_line(proc.stdout, "TRAIN_HISTORY ")
    history = json.loads(base64.b64decode(hist_line.split("values=", 1)[1]))
    required = {"epoch", "train_loss", "val_loss", "val_pr_auc"}
    assert history and all(required <= set(row) for row in history)
    return {
        "pr_auc": float(average_precision_score(y_test, prob)),
        "balanced_accuracy": float(
            balanced_accuracy_score(y_test, prob >= float(np.mean(y_train)))
        ),
        "log_loss": float(log_loss(y_test, np.clip(prob, 1e-7, 1 - 1e-7))),
        "history": history,
    }


@pytest.mark.parametrize("env_name", sorted(THRESHOLDS))
def test_pr_auc(env_name: str):
    values = [_run(env_name, seed)["pr_auc"] for seed in SEEDS]
    assert float(np.mean(values)) >= THRESHOLDS[env_name]["pr_auc"], values


@pytest.mark.parametrize("env_name", sorted(THRESHOLDS))
def test_balanced_accuracy(env_name: str):
    values = [_run(env_name, seed)["balanced_accuracy"] for seed in SEEDS]
    assert float(np.mean(values)) >= THRESHOLDS[env_name]["balanced_accuracy"], values


@pytest.mark.parametrize("env_name", sorted(THRESHOLDS))
def test_log_loss(env_name: str):
    values = [_run(env_name, seed)["log_loss"] for seed in SEEDS]
    assert float(np.mean(values)) <= THRESHOLDS[env_name]["log_loss"], values


def test_cross_environment_score():
    settings = []
    metrics = {}
    for env_name in sorted(THRESHOLDS):
        rows = [_run(env_name, seed) for seed in SEEDS]
        pr_auc = float(np.mean([row["pr_auc"] for row in rows]))
        bal_acc = float(np.mean([row["balanced_accuracy"] for row in rows]))
        nll_score = 1.0 - min(1.0, float(np.mean([row["log_loss"] for row in rows])))
        setting = max(1e-8, (pr_auc * bal_acc * max(nll_score, 1e-8)) ** (1 / 3))
        settings.append(setting)
        metrics[env_name] = {
            "pr_auc": pr_auc,
            "balanced_accuracy": bal_acc,
            "log_loss": 1.0 - nll_score,
            "setting_score": setting,
        }
    combined = float(math.prod(settings) ** (1 / len(settings)))
    payload = json.dumps({"combined_score": combined, "environments": metrics}, indent=2)
    out = WORKSPACE / "results"
    out.mkdir(exist_ok=True)
    (out / "verifier_metrics.json").write_text(payload)
    logs_dir = Path("/logs/verifier")
    if logs_dir.exists():
        (logs_dir / "verifier_metrics.json").write_text(payload)
        (logs_dir / "reward.txt").write_text(f"{combined:.12f}\n")
    assert combined >= 0.45, metrics
