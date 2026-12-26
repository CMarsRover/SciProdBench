import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from web_app.api.routes.tasks import _resolve_task_log_target, sandbox_artifacts
from web_app.core import sandbox_prep
from web_app.core.snapshot_outputs import collect


def test_filter_foreign_log(tmp_path):
    other = tmp_path / "task_other.json"
    other.write_text(json.dumps({"task_meta": {"task_id": "other"}, "events": [1]}))
    assert _resolve_task_log_target(tmp_path, "current") is None


def test_live_and_saved_outputs(tmp_path, monkeypatch):
    root = tmp_path / "app"
    results = root / "results"
    results.mkdir(parents=True)
    (root / "data").mkdir()
    (root / "data/input.csv").write_text("input")
    (results / "link").symlink_to(root / "data/input.csv")
    (results / "测试.csv").write_text("output")
    (results / "big").write_bytes(b"x" * 100)
    monkeypatch.setenv("HARBOR_SANDBOX_CONTAINER", "fixture")
    monkeypatch.setattr(sandbox_prep, "_owner", tmp_path)
    monkeypatch.setattr(sandbox_prep.subprocess, "run", lambda *a, **kw: collect(root, kw["stdout"], 50))
    task = SimpleNamespace(status="running", log_path=str(tmp_path))
    manager = SimpleNamespace(get_task=lambda _: task)
    def read(**kwargs):
        return sandbox_artifacts("t", session_manager=manager, **kwargs)

    (tmp_path / "snapshot.live").touch()
    assert sandbox_prep.snapshot(tmp_path)
    listing = read()
    assert listing["state"] == "live" and listing["partial"]
    assert [item["name"] for item in listing["files"]] == ["results/测试.csv"]
    assert read(name="results/测试.csv", preview=True).body == b"output"
    with pytest.raises(HTTPException) as exc:
        read(name="../data/input.csv")
    assert exc.value.status_code == 404
    (results / "测试.csv").write_text("final")
    sandbox_prep.finish_run(tmp_path)
    (results / "测试.csv").write_text("different task")
    assert read()["state"] == "saved"
    assert read(name="results/测试.csv").body == b"final"
