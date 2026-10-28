import asyncio
import hashlib
import threading
from types import SimpleNamespace

import pytest

from eulerflow.runtime.coding_contracts import CodingIdentity, CodingLimits
from eulerflow.tool.coding_artifacts import CodingArtifactStore


@pytest.mark.asyncio
async def test_stage_copy_identity_digest_and_no_public_path(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    body = b"x,y\n1,2\n"
    (source / "in.csv").write_bytes(body)
    records = []
    identity = CodingIdentity("task", "run")
    store = CodingArtifactStore(identity, tmp_path / "stage", emit=records.append)
    result = await store.stage_file("exec-1", source, "in.csv")
    assert result["sha256"] == hashlib.sha256(body).hexdigest()
    assert result["mime_type"] == "text/csv"
    assert store.resolve(identity, result["content_ref"]).read_bytes() == body
    assert str(tmp_path) not in str(records)
    with pytest.raises(KeyError):
        store.resolve(CodingIdentity("task", "run", 2), result["content_ref"])
    (source / "in.csv").write_text("changed")
    assert store.resolve(identity, result["content_ref"]).read_bytes() == body
    assert (await store.aclose()).complete
    recovery = CodingArtifactStore(identity, store.staging_dir)
    loaded, path = await recovery.read_staged(result["content_ref"])
    assert loaded == result and path.read_bytes() == body
    with pytest.raises(ValueError, match="owner"):
        wrong = CodingArtifactStore(CodingIdentity("task", "run", 2), store.staging_dir)
        await wrong.read_staged(result["content_ref"])
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError):
        await recovery.read_staged(result["content_ref"])
    assert not (await recovery.aclose()).residuals
    assert not (await wrong.aclose()).residuals


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "relative", ["../secret", "/absolute", "C:/private", "x:stream"]
)
async def test_artifact_path_escape_rejected(tmp_path, relative):
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")
    with pytest.raises(ValueError):
        await store.stage_file("exec", tmp_path, relative, name="safe.txt")
    assert not (await store.aclose()).residuals


@pytest.mark.asyncio
@pytest.mark.parametrize("name,body", [("fake.png", b"not PNG"), ("fake.csv", b"\xff")])
async def test_artifact_type_rejected(tmp_path, name, body):
    (tmp_path / name).write_bytes(body)
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")
    with pytest.raises(ValueError):
        await store.stage_file("exec", tmp_path, name)
    assert not (await store.aclose()).residuals


@pytest.mark.asyncio
async def test_artifact_budget(tmp_path):
    (tmp_path / "data.txt").write_text("12345")
    store = CodingArtifactStore(
        CodingIdentity("task", "run"),
        tmp_path / "stage",
        limits=CodingLimits(artifact_bytes=4),
    )
    with pytest.raises(ValueError):
        await store.stage_file("exec", tmp_path, "data.txt")
    assert not (await store.aclose()).residuals


@pytest.mark.asyncio
async def test_cancelled_thread_copy_retains_proof_and_does_not_publish(tmp_path):
    entered, release = threading.Event(), threading.Event()
    records = []
    store = CodingArtifactStore(
        CodingIdentity("task", "run"), tmp_path / "stage", emit=records.append
    )
    original = store._copy
    (tmp_path / "data.txt").write_text("data")

    def held(*args):
        entered.set()
        release.wait(5)
        return original(*args)

    store._copy = held
    task = asyncio.create_task(store.stage_file("exec", tmp_path, "data.txt"))
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        report = await store.aclose()
        assert report.residuals and report.completion is store
        waiter = asyncio.create_task(store.wait())
        await asyncio.sleep(0)
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert store.snapshot().residuals
    finally:
        release.set()
        assert (await asyncio.wait_for(store.wait(), 3)).complete
    assert not records


@pytest.mark.asyncio
async def test_total_budget_and_concurrent_admission(tmp_path):
    (tmp_path / "data.txt").write_text("123")
    store = CodingArtifactStore(
        CodingIdentity("task", "run"),
        tmp_path / "stage",
        limits=CodingLimits(total_artifact_bytes=5),
    )
    outcomes = await asyncio.gather(
        *(store.stage_file("exec", tmp_path, "data.txt") for _ in range(2)),
        return_exceptions=True,
    )
    assert sum(isinstance(item, dict) for item in outcomes) == 1
    assert sum(isinstance(item, ValueError) for item in outcomes) == 1
    assert not (await store.aclose()).residuals
    assert (await store.aclose()) == store.snapshot()


@pytest.mark.asyncio
async def test_windows_reparse_point_rejected(tmp_path, monkeypatch):
    from pathlib import Path

    (tmp_path / "linked.txt").write_text("private")
    original = Path.lstat

    def reparse(path):
        info = original(path)
        if path.name == "linked.txt":
            return SimpleNamespace(st_mode=info.st_mode, st_file_attributes=0x400)
        return info

    monkeypatch.setattr(Path, "lstat", reparse)
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")
    with pytest.raises(ValueError, match="linked"):
        await store.stage_file("exec", tmp_path, "linked.txt")
    assert not (await store.aclose()).residuals


@pytest.mark.asyncio
async def test_late_copy_failure_is_history_after_actual_stop(tmp_path):
    release, entered = threading.Event(), threading.Event()
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")

    def held(*args):
        entered.set()
        release.wait(5)
        raise OSError("private host path")

    store._copy = held
    task = asyncio.create_task(store.stage_file("exec", tmp_path, "data.txt"))
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert (await store.aclose()).residuals
    finally:
        release.set()
        report = await asyncio.wait_for(store.wait(), 3)
    assert not report.residuals and report.errors == ("ArtifactCopyFailed",)
    assert "private" not in str(report)


@pytest.mark.asyncio
async def test_cancelled_recovery_read_retains_thread_proof(tmp_path, monkeypatch):
    from eulerflow.tool import coding_artifacts

    entered, release = threading.Event(), threading.Event()

    def read(*args):
        entered.set()
        release.wait(5)
        return {}, tmp_path

    monkeypatch.setattr(coding_artifacts, "_load_staged_artifact", read)
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")
    task = asyncio.create_task(store.read_staged("content-ref"))
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert (await store.aclose()).residuals
    finally:
        release.set()
        assert (await asyncio.wait_for(store.wait(), 3)).complete


@pytest.mark.asyncio
async def test_execution_body_recovery_is_bounded_scoped_and_idempotent(tmp_path):
    identity = CodingIdentity("task", "run")
    store = CodingArtifactStore(
        identity, tmp_path / "stage", limits=CodingLimits(max_executions=1)
    )
    record = {
        "execution_id": "execution-1",
        "agent_run_id": "main/compute-worker",
        "environment_id": "env-1",
        "language": "python",
        "state": "completed",
        "started_at": None,
        "finished_at": None,
        "exit_code": 0,
        "code": "print(2+3)",
        "stdout": "5\n",
        "stderr": "",
    }
    await store.write_execution(record)
    await store.write_execution(record)
    await store.write_execution(dict(reversed(list(record.items()))))
    with pytest.raises(ValueError, match="count"):
        await store.write_execution(dict(record, execution_id="execution-2"))
    with pytest.raises(ValueError):
        await store.write_execution(dict(record, stdout="different"))
    with pytest.raises(ValueError):
        await store.write_execution(dict(record, code="x" * 65537))
    for channel in ("stdout", "stderr"):
        with pytest.raises(ValueError):
            await store.write_execution(dict(record, **{channel: "x" * 262145}))
    with pytest.raises(ValueError):
        await store.write_execution(dict(record, private_path="private"))
    assert not (await store.aclose()).residuals
    recovery = CodingArtifactStore(identity, store.staging_dir)
    assert await recovery.read_execution("execution-1") == record
    wrong = CodingArtifactStore(
        CodingIdentity("task", "run", retry_id=1), store.staging_dir
    )
    with pytest.raises(ValueError, match="owner"):
        await wrong.read_execution("execution-1")
    assert not (await recovery.aclose()).residuals
    assert not (await wrong.aclose()).residuals


@pytest.mark.asyncio
async def test_content_handoff_returns_verified_bytes_not_host_path(tmp_path):
    identity = CodingIdentity("task", "run")
    body = b"x,y\n1,2\n"
    (tmp_path / "result.csv").write_bytes(body)
    store = CodingArtifactStore(identity, tmp_path / "stage")
    candidate = await store.stage_file("execution-1", tmp_path, "result.csv")
    assert (await store.aclose()).complete
    reader = CodingArtifactStore(identity, store.staging_dir)
    metadata, content = await reader.read_content(candidate["content_ref"])
    assert metadata == candidate and content == body
    assert str(tmp_path) not in str(metadata)
    limited = CodingArtifactStore(
        identity, store.staging_dir, limits=CodingLimits(artifact_bytes=1)
    )
    with pytest.raises(ValueError, match="handoff budget"):
        await limited.read_content(candidate["content_ref"])
    wrong = CodingArtifactStore(CodingIdentity("peer", "run"), store.staging_dir)
    with pytest.raises(ValueError, match="owner"):
        await wrong.read_content(candidate["content_ref"])
    store.resolve(identity, candidate["content_ref"]).write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        await reader.read_content(candidate["content_ref"])
    for scope in (reader, limited, wrong):
        assert not (await scope.aclose()).residuals


@pytest.mark.asyncio
async def test_cancelled_content_handoff_keeps_stop_proof(tmp_path, monkeypatch):
    from eulerflow.tool import coding_artifacts

    entered, release = threading.Event(), threading.Event()
    body = b"data"
    path = tmp_path / "data.txt"
    path.write_bytes(body)

    def read(*args):
        entered.set()
        release.wait(5)
        return {"size_bytes": 4, "sha256": hashlib.sha256(body).hexdigest()}, path

    monkeypatch.setattr(coding_artifacts, "_load_staged_artifact", read)
    store = CodingArtifactStore(CodingIdentity("task", "run"), tmp_path / "stage")
    task = asyncio.create_task(store.read_content("opaque-ref"))
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        report = await store.aclose()
        assert report.residuals and report.completion is store
        waiter = asyncio.create_task(report.completion.wait())
        await asyncio.sleep(0)
        waiter.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiter
        assert store.snapshot().residuals
    finally:
        release.set()
        assert (await asyncio.wait_for(store.wait(), 3)).complete
