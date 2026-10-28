from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest

from eulerflow.plan import (
    PlanKey,
    PlanLockUnavailableError,
    PlanMaterializationError,
    PlanOperation,
    PlanRecoveryError,
    PlanStoreClosedError,
    PlanVersionConflict,
    TaskIdentity,
    TaskScopedFilePlanStore,
)


def _store(root: Path, task_id: str) -> TaskScopedFilePlanStore:
    identity = TaskIdentity(task_id=task_id, run_id="run-1", attempt_id=1, retry_id=0)
    return TaskScopedFilePlanStore(root, PlanKey.from_identity(identity))


@pytest.mark.asyncio
async def test_task_scoped_stores_are_isolated(tmp_path: Path) -> None:
    first = _store(tmp_path, "task-a")
    second = _store(tmp_path, "task-b")

    await first.apply([PlanOperation.init(["alpha"])])
    await second.apply([PlanOperation.init(["beta"])])

    assert [item["description"] for item in (await first.snapshot()).items] == ["alpha"]
    assert [item["description"] for item in (await second.snapshot()).items] == ["beta"]
    assert first.plan_file != second.plan_file


@pytest.mark.asyncio
async def test_sixty_four_concurrent_read_modify_write_calls_do_not_lose_updates(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "rmw")

    await asyncio.gather(
        *(store.apply([PlanOperation.add([f"item-{index}"])]) for index in range(64))
    )

    snapshot = await store.snapshot()
    assert snapshot.version == 64
    assert len(snapshot.items) == 64
    assert {item["id"] for item in snapshot.items} == {
        str(index) for index in range(64)
    }
    assert {item["description"] for item in snapshot.items} == {
        f"item-{index}" for index in range(64)
    }


@pytest.mark.asyncio
async def test_compare_and_swap_rejects_stale_version_without_writing(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "cas")
    initial = await store.apply([PlanOperation.init(["one"])])
    current = await store.compare_and_swap(
        initial.version, [PlanOperation.add(["two"])]
    )

    with pytest.raises(PlanVersionConflict) as conflict:
        await store.compare_and_swap(initial.version, [PlanOperation.add(["stale"])])

    assert conflict.value.expected_version == initial.version
    assert conflict.value.actual_version == current.version
    assert [item["description"] for item in (await store.snapshot()).items] == [
        "one",
        "two",
    ]


@pytest.mark.asyncio
async def test_batch_is_never_observed_in_an_intermediate_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path, "atomic-batch")
    await store.apply([PlanOperation.init(["a", "b", "c"])])
    old_statuses = ("pending", "pending", "pending")
    new_statuses = ("done", "done", "done")
    write_entered = asyncio.Event()
    release_write = asyncio.Event()
    original = store._materialize_locked

    loop = asyncio.get_running_loop()

    def delayed_write_with_loop(*args, **kwargs):
        loop.call_soon_threadsafe(write_entered.set)
        asyncio.run_coroutine_threadsafe(release_write.wait(), loop).result(timeout=5)
        return original(*args, **kwargs)

    monkeypatch.setattr(store, "_materialize_locked", delayed_write_with_loop)
    apply_task = asyncio.create_task(
        store.apply(
            [
                PlanOperation.update("0", status="done"),
                PlanOperation.update("1", status="done"),
                PlanOperation.update("2", status="done"),
            ]
        )
    )
    await asyncio.wait_for(write_entered.wait(), timeout=5)
    read_task = asyncio.create_task(store.snapshot())
    await asyncio.sleep(0.05)
    assert not read_task.done()

    release_write.set()
    observed = await read_task
    await apply_task

    statuses = tuple(item["status"] for item in observed.items)
    assert statuses in {old_statuses, new_statuses}
    assert statuses == new_statuses


@pytest.mark.asyncio
async def test_recovery_uses_last_valid_journal_record_after_snapshot_and_tail_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path, "recover")
    expected = await store.apply([PlanOperation.init(["recover me"])])
    await store.apply([PlanOperation.update("0", status="done", notes="safe")])
    original = store._replace_file
    failed = False

    def fail_once(source: Path, destination: Path) -> None:
        nonlocal failed
        if destination == store.plan_file and not failed:
            failed = True
            raise PermissionError("leave valid committed journal")
        original(source, destination)

    monkeypatch.setattr(store, "_replace_file", fail_once)
    with pytest.raises(PlanMaterializationError) as materialization:
        await store.apply(
            [PlanOperation.add(["journal state"])], mutation_id="recovery-seed"
        )
    expected = materialization.value.outcome
    monkeypatch.undo()

    store.plan_file.write_text('{"items": [', encoding="utf-8")
    with store.journal_file.open("ab") as journal:
        journal.write(b'{"version":999,"partial"')
        journal.flush()
        os.fsync(journal.fileno())

    recovered = await store.snapshot()

    assert recovered.version == expected.version
    assert recovered.recovered is True
    assert recovered.items == expected.items
    assert store.journal_file.read_bytes() == b""
    assert json.loads(store.plan_file.read_text(encoding="utf-8"))["items"] == list(
        expected.items
    )
    advanced = await store.apply([PlanOperation.add(["after recovery"])])
    assert advanced.version == expected.version + 1
    assert [item["description"] for item in advanced.items] == [
        "recover me",
        "journal state",
        "after recovery",
    ]


@pytest.mark.asyncio
async def test_invalid_operation_rolls_back_the_entire_batch(tmp_path: Path) -> None:
    store = _store(tmp_path, "rollback")
    before = await store.apply([PlanOperation.init(["unchanged"])])

    with pytest.raises(ValueError, match="invalid plan status"):
        await store.apply(
            [
                PlanOperation.update("0", notes="must not leak"),
                PlanOperation.update("0", status="invalid"),
            ]
        )

    after = await store.snapshot()
    assert after.version == before.version
    assert after.items == before.items


@pytest.mark.asyncio
async def test_unrecoverable_corrupt_snapshot_fails_explicitly(tmp_path: Path) -> None:
    store = _store(tmp_path, "unrecoverable")
    store.plan_file.parent.mkdir(parents=True, exist_ok=True)
    store.plan_file.write_text("not-json", encoding="utf-8")

    with pytest.raises(PlanRecoveryError):
        await store.snapshot()


@pytest.mark.asyncio
async def test_checkpoint_preserves_snapshot_reference(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "checkpoint")
    await store.apply([PlanOperation.init(["first"])])
    before = await store.apply([PlanOperation.add(["second"])])

    checkpoint = await store.checkpoint()

    assert checkpoint.version == before.version
    assert checkpoint.key == store.key.canonical
    assert checkpoint.checksum
    assert store.journal_file.read_bytes() == b""
    reopened = _store(tmp_path, "checkpoint")
    assert (await reopened.snapshot()).items == before.items


@pytest.mark.asyncio
async def test_atomic_replace_keeps_complete_old_snapshot_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _store(tmp_path, "replace")
    before = await store.apply([PlanOperation.init(["old"])])

    def fail_replace(_source: Path, _destination: Path) -> None:
        raise PermissionError("simulated Windows/POSIX replace failure")

    monkeypatch.setattr(store, "_replace_file", fail_replace)
    with pytest.raises(PlanMaterializationError) as error:
        await store.apply([PlanOperation.add(["new"])])
    assert error.value.committed is True

    persisted = json.loads(store.plan_file.read_text(encoding="utf-8"))
    assert persisted["items"] == list(before.items)
    assert not list(store.plan_file.parent.glob(f".{store.plan_file.name}.*.tmp"))

    monkeypatch.undo()
    recovered = await store.snapshot()
    assert [item["description"] for item in recovered.items] == ["old", "new"]


@pytest.mark.asyncio
async def test_missing_file_lock_dependency_never_degrades_to_noop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import eulerflow.plan.store as store_module

    monkeypatch.setattr(store_module, "_FILELOCK_AVAILABLE", False)
    with pytest.raises(PlanLockUnavailableError):
        await _store(tmp_path, "no-lock").snapshot()


@pytest.mark.asyncio
async def test_aclose_is_idempotent_and_rejects_later_operations(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path, "closed")

    await store.aclose()
    await store.aclose()

    with pytest.raises(PlanStoreClosedError):
        await store.snapshot()
