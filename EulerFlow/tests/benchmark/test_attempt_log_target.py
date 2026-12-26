# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Check how task_runner selects a flat file or a trace directory."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from miroflow.benchmark.task_runner import _attempt_log_target


def _cfg(output_dir):
    return SimpleNamespace(output_dir=str(output_dir))


def test_flat_default_when_no_env(tmp_path, monkeypatch):
    monkeypatch.delenv("EULER_TRACES_DIR", raising=False)
    log_path, traces_dir = _attempt_log_target(_cfg(tmp_path), "t1", 1, 0)
    assert traces_dir is None
    assert log_path == tmp_path / "task_t1_attempt_1_retry_0.json"


def test_directory_when_traces_dir_env_set(tmp_path, monkeypatch):
    traces = tmp_path / "runs" / "t1" / "20260101" / "traces"
    monkeypatch.setenv("EULER_TRACES_DIR", str(traces))
    log_path, traces_dir = _attempt_log_target(_cfg(tmp_path), "t1", 1, 0)
    assert traces_dir == traces
    # consumer-facing log_path is the run dir (load_task_log/update_meta accept a dir)
    assert log_path == traces.parent
