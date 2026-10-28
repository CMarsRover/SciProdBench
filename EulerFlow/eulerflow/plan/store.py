# SPDX-FileCopyrightText: 2026 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Task-bound, cancel-safe and recoverable plan persistence.

Durability boundary:

* a checksummed WAL record followed by ``fsync`` is the commit point;
* ``plan.json`` remains the legacy, metadata-free projection;
* version/key/dedup metadata lives in an atomic sidecar;
* a successful projection + sidecar replace safely compacts the WAL;
* a committed WAL whose projection failed is replayed by the next locked read.

On POSIX, file fsync plus best-effort parent-directory fsync is used for first
creation and atomic replacement (some filesystems reject directory fsync). On
Windows, file flush plus same-directory ``os.replace`` is the strongest
portable stdlib guarantee; directory handles are not fsynced.
"""

from __future__ import annotations

import asyncio
import copy
import functools
import hashlib
import json
import os
import re
import tempfile
import threading
import uuid
import weakref
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from eulerflow.runtime.context import PlanStore, TaskIdentity

try:
    from filelock import FileLock

    _FILELOCK_AVAILABLE = True
except ImportError:
    FileLock = None
    _FILELOCK_AVAILABLE = False


_FORMAT_VERSION = 3
_VALID_STATUSES = frozenset({"pending", "in_progress", "done", "cancelled"})
_DEDUP_LIMIT = 1024
_LOCKS: weakref.WeakValueDictionary[str, Any] = weakref.WeakValueDictionary()
_LOCKS_GUARD = threading.Lock()


class PlanStoreError(RuntimeError):
    """Base class for plan persistence failures."""


class PlanLockUnavailableError(PlanStoreError):
    """Raised instead of silently running a transaction without its lock."""


class PlanRecoveryError(PlanStoreError):
    """The durable state is corrupt or has no valid recovery candidate."""


class PlanStoreClosedError(PlanStoreError):
    """An operation was attempted after :meth:`PlanStore.aclose`."""


class PlanVersionConflict(PlanStoreError):
    """The caller's compare-and-swap version is stale."""

    def __init__(self, expected_version: int, actual_version: int) -> None:
        self.expected_version = expected_version
        self.actual_version = actual_version
        super().__init__(
            f"plan version conflict: expected {expected_version}, "
            f"found {actual_version}"
        )


class PlanMutationConflict(PlanStoreError):
    """A mutation ID was reused for a different normalized operation."""

    def __init__(
        self,
        mutation_id: str,
        expected_fingerprint: str,
        actual_fingerprint: str,
    ) -> None:
        self.mutation_id = mutation_id
        self.expected_fingerprint = expected_fingerprint
        self.actual_fingerprint = actual_fingerprint
        super().__init__(
            f"mutation ID {mutation_id!r} already identifies a different "
            "plan operation"
        )


class PlanOperationCancelled(asyncio.CancelledError):
    """Cancellation reported only after the underlying I/O has been drained."""

    def __init__(
        self,
        operation: str,
        *,
        committed: bool,
        outcome: Any = None,
        cause: BaseException | None = None,
    ) -> None:
        self.operation = operation
        self.committed = committed
        self.outcome = outcome
        self.cause = cause
        detail = "committed" if committed else "not committed"
        super().__init__(f"plan {operation} cancelled after drain ({detail})")


class PlanMaterializationError(PlanStoreError):
    """WAL commit succeeded but projection, metadata, or compaction failed."""

    committed = True

    def __init__(
        self,
        version: int,
        cause: OSError,
        *,
        mutation_id: str,
        outcome: PlanSnapshot,
    ) -> None:
        self.version = version
        self.cause = cause
        self.mutation_id = mutation_id
        self.outcome = outcome
        super().__init__(
            f"plan mutation {mutation_id!r} committed as version {version}, but "
            f"materialization did not finish: {cause}"
        )


@dataclass(frozen=True, slots=True)
class PlanKey:
    """Task-local key derived only from runtime identity, never artifact paths."""

    task_id: str
    run_id: str
    attempt_id: int = 1
    retry_id: int = 0

    def __post_init__(self) -> None:
        identity = TaskIdentity(
            task_id=self.task_id,
            run_id=self.run_id,
            attempt_id=self.attempt_id,
            retry_id=self.retry_id,
        )
        object.__setattr__(self, "task_id", identity.task_id)
        object.__setattr__(self, "run_id", identity.run_id)
        object.__setattr__(self, "attempt_id", identity.attempt_id)
        object.__setattr__(self, "retry_id", identity.retry_id)

    @classmethod
    def from_identity(cls, identity: TaskIdentity) -> PlanKey:
        return cls(
            task_id=identity.task_id,
            run_id=identity.run_id,
            attempt_id=identity.attempt_id,
            retry_id=identity.retry_id,
        )

    @property
    def canonical(self) -> str:
        return json.dumps(
            [self.task_id, self.run_id, self.attempt_id, self.retry_id],
            ensure_ascii=False,
            separators=(",", ":"),
        )

    @property
    def storage_name(self) -> str:
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", self.task_id).strip("-.")
        slug = (slug or "task")[:48]
        digest = hashlib.sha256(self.canonical.encode("utf-8")).hexdigest()[:16]
        return f"{slug}-{digest}"


_LEGACY_PLAN_KEY = PlanKey(task_id="legacy-plan", run_id="legacy")


@dataclass(frozen=True, slots=True)
class PlanOperation:
    """One mutation within an atomic plan transaction."""

    op: str
    descriptions: tuple[str, ...] = ()
    item_id: str = ""
    status: str = ""
    notes: str = ""
    reason: str = ""
    parent_id: str = ""

    def __post_init__(self) -> None:
        for field_name in (
            "op",
            "item_id",
            "status",
            "notes",
            "reason",
            "parent_id",
        ):
            if not isinstance(getattr(self, field_name), str):
                raise TypeError(f"{field_name} must be a string")
        if isinstance(self.descriptions, (str, bytes)):
            raise TypeError("descriptions must be an iterable of strings")
        try:
            descriptions = tuple(self.descriptions)
        except TypeError as exc:
            raise TypeError("descriptions must be an iterable of strings") from exc
        if not all(isinstance(description, str) for description in descriptions):
            raise TypeError("descriptions must contain only strings")
        object.__setattr__(self, "descriptions", descriptions)

    @classmethod
    def init(cls, items: Iterable[str]) -> PlanOperation:
        return cls("init", descriptions=tuple(items))

    @classmethod
    def add(
        cls,
        descriptions: Iterable[str],
        *,
        reason: str = "",
        parent_id: str = "",
    ) -> PlanOperation:
        return cls(
            "add",
            descriptions=tuple(descriptions),
            reason=reason,
            parent_id=parent_id,
        )

    @classmethod
    def update(
        cls, item_id: str, *, status: str = "", notes: str = ""
    ) -> PlanOperation:
        return cls("update", item_id=item_id, status=status, notes=notes)

    @classmethod
    def delete(cls, item_id: str) -> PlanOperation:
        return cls("delete", item_id=item_id)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> PlanOperation:
        op = value.get("op", "")
        if op == "init":
            return cls.init(value.get("items", ()))
        if op == "add":
            return cls.add(
                value.get("descriptions", ()),
                reason=value.get("reason", ""),
                parent_id=value.get("parent_id", ""),
            )
        if op == "update":
            return cls.update(
                value.get("id", ""),
                status=value.get("status", ""),
                notes=value.get("notes", ""),
            )
        if op == "delete":
            return cls.delete(value.get("id", ""))
        return cls(op)


@dataclass(frozen=True, slots=True)
class PlanSnapshot:
    """Versioned result with explicit commit/materialization outcome."""

    key: PlanKey
    version: int
    _encoded_plan: bytes
    recovered: bool = False
    applied: tuple[str, ...] = ()
    committed: bool = False
    duplicate: bool = False
    materialized: bool = True
    mutation_id: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.key, PlanKey):
            raise TypeError("key must be a PlanKey")
        if isinstance(self.version, bool) or not isinstance(self.version, int):
            raise TypeError("version must be an integer")
        if self.version < 0:
            raise ValueError("version must be non-negative")

        encoded = self._encoded_plan
        if not isinstance(encoded, (bytes, bytearray, memoryview)):
            raise TypeError("_encoded_plan must be bytes-like")
        immutable = bytes(encoded)
        try:
            decoded = json.loads(immutable)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("_encoded_plan must contain valid UTF-8 JSON") from exc
        if not isinstance(decoded, dict):
            raise ValueError("_encoded_plan root must be an object")
        try:
            plan = _copy_plan(decoded)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"_encoded_plan must contain a valid plan: {exc}") from exc
        object.__setattr__(
            self,
            "_encoded_plan",
            json.dumps(
                plan,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
        )

        if isinstance(self.applied, (str, bytes)):
            raise TypeError("applied must be an iterable of strings")
        try:
            applied = tuple(self.applied)
        except TypeError as exc:
            raise TypeError("applied must be an iterable of strings") from exc
        if not all(isinstance(outcome, str) for outcome in applied):
            raise TypeError("applied must contain only strings")
        object.__setattr__(self, "applied", applied)

        for field_name in ("recovered", "committed", "duplicate", "materialized"):
            if not isinstance(getattr(self, field_name), bool):
                raise TypeError(f"{field_name} must be a boolean")
        if self.mutation_id is not None and not isinstance(self.mutation_id, str):
            raise TypeError("mutation_id must be a string or None")
        if self.mutation_id == "":
            raise ValueError("mutation_id must not be empty")

    @property
    def items(self) -> tuple[dict[str, Any], ...]:
        return tuple(self.as_dict().get("items", []))

    def as_dict(self) -> dict[str, Any]:
        value = json.loads(self._encoded_plan)
        if not isinstance(value, dict):
            raise TypeError("encoded plan root must be an object")
        return value


@dataclass(frozen=True, slots=True)
class CheckpointRef:
    """Stable JSON-serializable reference to an immutable plan checkpoint."""

    key: str
    version: int
    checksum: str
    recovery_position: str

    def __post_init__(self) -> None:
        if not isinstance(self.key, str):
            raise TypeError("checkpoint key must be a string")
        if not self.key:
            raise ValueError("checkpoint key must be non-empty")
        if isinstance(self.version, bool) or not isinstance(self.version, int):
            raise TypeError("checkpoint version must be an integer")
        if self.version < 0:
            raise ValueError("checkpoint version must be non-negative")
        if not isinstance(self.checksum, str):
            raise TypeError("checkpoint checksum must be a string")
        if not re.fullmatch(r"[0-9a-f]{64}", self.checksum):
            raise ValueError("checkpoint checksum must be a SHA-256 hex digest")
        if not isinstance(self.recovery_position, str):
            raise TypeError("checkpoint recovery_position must be a string")
        if not self.recovery_position:
            raise ValueError("checkpoint recovery_position must be non-empty")

    def to_dict(self) -> dict[str, str | int]:
        return {
            "key": self.key,
            "version": self.version,
            "checksum": self.checksum,
            "recovery_position": self.recovery_position,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> CheckpointRef:
        try:
            key = value["key"]
            version = value["version"]
            checksum = value["checksum"]
            recovery_position = value["recovery_position"]
        except KeyError as exc:
            raise ValueError(f"missing checkpoint field: {exc.args[0]}") from exc
        return cls(key, version, checksum, recovery_position)


@dataclass(slots=True)
class _State:
    version: int
    data: dict[str, Any]
    applied_mutations: tuple[tuple[str, str], ...] = ()
    recovered: bool = False


def _checksum(value: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _plan_checksum(version: int, data: Mapping[str, Any]) -> str:
    return _checksum({"version": version, "plan": data})


def _operation_fingerprint(
    kind: str,
    payload: Any,
    *,
    expected_version: int | None = None,
) -> str:
    return _checksum(
        {
            "kind": kind,
            "payload": payload,
            "expected_version": expected_version,
        }
    )


def _normalized_operations(operations: Sequence[PlanOperation]) -> list[dict[str, Any]]:
    return [
        {
            "op": operation.op,
            "descriptions": list(operation.descriptions),
            "id": operation.item_id,
            "status": operation.status,
            "notes": operation.notes,
            "reason": operation.reason,
            "parent_id": operation.parent_id,
        }
        for operation in operations
    ]


def _serialized_mutations(
    mutations: Sequence[tuple[str, str]],
) -> list[dict[str, str]]:
    return [
        {"id": mutation_id, "fingerprint": fingerprint}
        for mutation_id, fingerprint in mutations
    ]


def _validate_unique_item_ids(data: Mapping[str, Any]) -> None:
    ids: list[str] = []
    for item in data.get("items", []):
        if "id" not in item:
            raise ValueError("every plan item must have an id")
        item_id = str(item["id"])
        if not item_id:
            raise ValueError("plan item ids must not be empty")
        ids.append(item_id)
    if len(ids) != len(set(ids)):
        raise ValueError("plan item ids must be globally unique")


def _copy_plan(data: Mapping[str, Any]) -> dict[str, Any]:
    copied = copy.deepcopy(dict(data))
    copied.pop("_plan_store", None)
    items = copied.get("items", [])
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("plan.items must be a list of objects")
    copied["items"] = items
    _validate_unique_item_ids(copied)
    return copied


def _get_file_lock(lock_path: Path):
    if not _FILELOCK_AVAILABLE or FileLock is None:
        raise PlanLockUnavailableError(
            "filelock is required for plan concurrency; refusing to degrade "
            "to an unlocked no-op"
        )
    resolved = os.path.normcase(os.path.abspath(os.fspath(lock_path)))
    with _LOCKS_GUARD:
        lock = _LOCKS.get(resolved)
        if lock is None:
            lock = FileLock(resolved, timeout=30)
            _LOCKS[resolved] = lock
        return lock


@contextmanager
def plan_file_lock(plan_file: str | Path):
    """Acquire the cross-thread/process lock shared by every plan operation."""

    path = Path(plan_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = _get_file_lock(Path(f"{path}.lock"))
    with lock:
        yield


def _is_incomplete_json_fragment(raw: bytes) -> bool:
    """Return true only for a syntactically truncated final JSON fragment."""

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        if exc.reason != "unexpected end of data" or exc.end != len(raw):
            return False
        text = raw[: exc.start].decode("utf-8")
    stripped = text.rstrip()
    if not stripped.lstrip().startswith("{"):
        return False
    try:
        json.loads(text)
    except json.JSONDecodeError as exc:
        return exc.msg.startswith("Unterminated string") or exc.pos >= len(stripped)
    return False


class TaskScopedFilePlanStore:
    """WAL-backed file store bound to exactly one :class:`PlanKey`."""

    def __init__(self, root: str | Path, key: PlanKey) -> None:
        self.root = Path(root)
        self.key = key
        self.plan_file = self.root / key.storage_name / "plan.json"
        self._initialize_paths()

    def _initialize_paths(self) -> None:
        self.metadata_file = Path(f"{self.plan_file}.meta")
        self.journal_file = Path(f"{self.plan_file}.journal")
        self.checkpoint_dir = Path(f"{self.plan_file}.checkpoints")
        self._closed = False
        self._state_guard = threading.Lock()
        self._inflight: set[asyncio.Task[Any]] = set()

    @classmethod
    def for_legacy_path(cls, plan_file: str | Path) -> TaskScopedFilePlanStore:
        path = Path(plan_file)
        instance = cls.__new__(cls)
        instance.root = path.parent
        instance.key = _LEGACY_PLAN_KEY
        instance.plan_file = path
        instance._initialize_paths()
        return instance

    async def _run_io(
        self, operation: str, function: Any, /, *args: Any, **kwargs: Any
    ):
        with self._state_guard:
            if self._closed:
                raise PlanStoreClosedError("plan store is closed")
            worker = asyncio.create_task(
                asyncio.to_thread(functools.partial(function, *args, **kwargs))
            )
            self._inflight.add(worker)

        def discard(completed: asyncio.Task[Any]) -> None:
            with self._state_guard:
                self._inflight.discard(completed)

        worker.add_done_callback(discard)
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError as cancellation:
            outcome, cause, _ = await self._drain_worker(worker)
            committed = bool(
                getattr(outcome, "committed", False)
                or getattr(cause, "committed", False)
            )
            raise PlanOperationCancelled(
                operation,
                committed=committed,
                outcome=outcome,
                cause=cause,
            ) from cancellation

    @staticmethod
    async def _drain_worker(
        worker: asyncio.Task[Any],
    ) -> tuple[Any, BaseException | None, bool]:
        cancellation_requested = False
        while True:
            try:
                return await asyncio.shield(worker), None, cancellation_requested
            except asyncio.CancelledError:
                cancellation_requested = True
                if worker.cancelled():
                    return None, asyncio.CancelledError(), True
                continue
            except BaseException as exc:
                return None, exc, cancellation_requested

    async def snapshot(self) -> PlanSnapshot:
        return await self._run_io("snapshot", self._snapshot_sync)

    async def apply(
        self,
        operations: Sequence[PlanOperation | Mapping[str, Any]],
        *,
        expected_version: int | None = None,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        normalized = tuple(
            self._coerce_operation(operation) for operation in operations
        )
        return await self._run_io(
            "apply",
            self._apply_sync,
            normalized,
            expected_version=expected_version,
            mutation_id=mutation_id,
        )

    async def compare_and_swap(
        self,
        expected_version: int,
        operations: Sequence[PlanOperation | Mapping[str, Any]],
        *,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        return await self.apply(
            operations,
            expected_version=expected_version,
            mutation_id=mutation_id,
        )

    async def cas(
        self,
        expected_version: int,
        operations: Sequence[PlanOperation | Mapping[str, Any]],
        *,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        return await self.compare_and_swap(
            expected_version, operations, mutation_id=mutation_id
        )

    async def checkpoint(self) -> CheckpointRef:
        return await self._run_io("checkpoint", self._checkpoint_sync)

    async def restore(
        self, checkpoint: CheckpointRef, *, mutation_id: str | None = None
    ) -> PlanSnapshot:
        return await self._run_io(
            "restore", self._restore_sync, checkpoint, mutation_id=mutation_id
        )

    async def aclose(self) -> None:
        with self._state_guard:
            self._closed = True
            workers = tuple(self._inflight)
        cancellation_requested = False
        outcomes: list[Any] = []
        causes: list[BaseException] = []
        for worker in workers:
            outcome, cause, was_cancelled = await self._drain_worker(worker)
            cancellation_requested = cancellation_requested or was_cancelled
            if outcome is not None:
                outcomes.append(outcome)
            if cause is not None:
                causes.append(cause)
        if cancellation_requested:
            committed = any(getattr(value, "committed", False) for value in outcomes)
            committed = committed or any(
                getattr(value, "committed", False) for value in causes
            )
            raise PlanOperationCancelled(
                "aclose", committed=committed, cause=causes[0] if causes else None
            )

    @staticmethod
    def _coerce_operation(
        operation: PlanOperation | Mapping[str, Any],
    ) -> PlanOperation:
        if isinstance(operation, PlanOperation):
            return operation
        if isinstance(operation, Mapping):
            return PlanOperation.from_mapping(operation)
        raise TypeError("plan operations must be PlanOperation or mappings")

    def _snapshot_sync(self) -> PlanSnapshot:
        with plan_file_lock(self.plan_file):
            state = self._load_locked()
            return self._make_snapshot(state)

    def _apply_sync(
        self,
        operations: Sequence[PlanOperation],
        *,
        expected_version: int | None = None,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        transaction_id = self._normalize_mutation_id(mutation_id)
        fingerprint = _operation_fingerprint(
            "apply",
            _normalized_operations(operations),
            expected_version=expected_version,
        )
        with plan_file_lock(self.plan_file):
            state = self._load_locked()
            if self._is_duplicate_mutation(state, transaction_id, fingerprint):
                return self._make_snapshot(
                    state,
                    committed=True,
                    duplicate=True,
                    mutation_id=transaction_id,
                )

            updated = copy.deepcopy(state.data)
            outcomes: list[str] = []
            changed = False
            for operation in operations:
                updated, operation_changed, outcome = self._apply_operation(
                    updated, operation
                )
                _validate_unique_item_ids(updated)
                changed = changed or operation_changed
                if outcome:
                    outcomes.append(outcome)

            if expected_version is not None and expected_version != state.version:
                raise PlanVersionConflict(expected_version, state.version)
            if not changed:
                return self._make_snapshot(state, applied=tuple(outcomes))

            next_state = _State(
                version=state.version + 1,
                data=updated,
                applied_mutations=self._remember_mutation(
                    state.applied_mutations, transaction_id, fingerprint
                ),
            )
            return self._commit_locked(
                next_state, transaction_id, applied=tuple(outcomes)
            )

    def _replace_sync(
        self,
        data: Mapping[str, Any],
        *,
        expected_version: int | None = None,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        replacement = _copy_plan(data)
        transaction_id = self._normalize_mutation_id(mutation_id)
        fingerprint = _operation_fingerprint(
            "replace", replacement, expected_version=expected_version
        )
        with plan_file_lock(self.plan_file):
            state = self._load_locked()
            if self._is_duplicate_mutation(state, transaction_id, fingerprint):
                return self._make_snapshot(
                    state,
                    committed=True,
                    duplicate=True,
                    mutation_id=transaction_id,
                )
            if expected_version is not None and expected_version != state.version:
                raise PlanVersionConflict(expected_version, state.version)
            next_state = _State(
                version=state.version + 1,
                data=replacement,
                applied_mutations=self._remember_mutation(
                    state.applied_mutations, transaction_id, fingerprint
                ),
            )
            return self._commit_locked(next_state, transaction_id)

    def _commit_locked(
        self,
        state: _State,
        mutation_id: str,
        *,
        applied: tuple[str, ...] = (),
    ) -> PlanSnapshot:
        self._append_journal_locked(state, mutation_id)
        outcome = self._make_snapshot(
            state,
            applied=applied,
            committed=True,
            materialized=False,
            mutation_id=mutation_id,
        )
        try:
            self._materialize_locked(state)
        except OSError as exc:
            raise PlanMaterializationError(
                state.version,
                exc,
                mutation_id=mutation_id,
                outcome=outcome,
            ) from exc
        return self._make_snapshot(
            state,
            applied=applied,
            committed=True,
            mutation_id=mutation_id,
        )

    def _checkpoint_sync(self) -> CheckpointRef:
        with plan_file_lock(self.plan_file):
            state = self._load_locked()
            checksum = _plan_checksum(state.version, state.data)
            filename = f"v{state.version}-{checksum}.json"
            recovery_position = f"{self.checkpoint_dir.name}/{filename}"
            document = {
                "format": _FORMAT_VERSION,
                "key": self.key.canonical,
                "version": state.version,
                "checksum": checksum,
                "plan": state.data,
            }
            self._atomic_write_json(self.checkpoint_dir / filename, document)
            return CheckpointRef(
                key=self.key.canonical,
                version=state.version,
                checksum=checksum,
                recovery_position=recovery_position,
            )

    def _restore_sync(
        self, checkpoint: CheckpointRef, *, mutation_id: str | None = None
    ) -> PlanSnapshot:
        if not isinstance(checkpoint, CheckpointRef):
            raise TypeError("checkpoint must be a CheckpointRef")
        transaction_id = self._normalize_mutation_id(mutation_id)
        fingerprint = _operation_fingerprint("restore", checkpoint.to_dict())
        with plan_file_lock(self.plan_file):
            state = self._load_locked()
            if self._is_duplicate_mutation(state, transaction_id, fingerprint):
                return self._make_snapshot(
                    state,
                    committed=True,
                    duplicate=True,
                    mutation_id=transaction_id,
                )
            checkpoint_plan = self._read_checkpoint_locked(checkpoint)
            next_state = _State(
                version=state.version + 1,
                data=checkpoint_plan,
                applied_mutations=self._remember_mutation(
                    state.applied_mutations, transaction_id, fingerprint
                ),
            )
            return self._commit_locked(
                next_state,
                transaction_id,
                applied=(f"restore({checkpoint.version})",),
            )

    def _read_checkpoint_locked(self, checkpoint: CheckpointRef) -> dict[str, Any]:
        if checkpoint.key != self.key.canonical:
            raise PlanRecoveryError("checkpoint belongs to a different PlanKey")
        relative = Path(checkpoint.recovery_position)
        if relative.is_absolute() or ".." in relative.parts:
            raise PlanRecoveryError("checkpoint recovery_position is unsafe")
        target = self.plan_file.parent / relative
        if target.parent.resolve() != self.checkpoint_dir.resolve():
            raise PlanRecoveryError("checkpoint recovery_position is outside its store")
        try:
            document = json.loads(target.read_text(encoding="utf-8"))
            if not isinstance(document, dict):
                raise ValueError("checkpoint root must be an object")
            if document.get("format") != _FORMAT_VERSION:
                raise ValueError("checkpoint format mismatch")
            if document.get("key") != checkpoint.key:
                raise ValueError("checkpoint key mismatch")
            if document.get("version") != checkpoint.version:
                raise ValueError("checkpoint version mismatch")
            data = _copy_plan(document["plan"])
            checksum = _plan_checksum(checkpoint.version, data)
            if document.get("checksum") != checksum or checkpoint.checksum != checksum:
                raise ValueError("checkpoint checksum mismatch")
            return data
        except (OSError, UnicodeError, ValueError, TypeError, KeyError) as exc:
            raise PlanRecoveryError(f"cannot restore checkpoint: {exc}") from exc

    def _load_locked(self) -> _State:
        snapshot, snapshot_corrupt = self._read_snapshot_locked()
        journal_states, journal_present, crash_tail = self._read_journal_locked()

        candidates = list(journal_states)
        if snapshot is not None:
            candidates.append(snapshot)
        if not candidates:
            if snapshot_corrupt or journal_present:
                raise PlanRecoveryError(
                    "plan has durable bytes but no valid recovery candidate"
                )
            return _State(0, {"items": []})

        state = max(candidates, key=lambda candidate: candidate.version)
        same_versions = [
            candidate for candidate in candidates if candidate.version == state.version
        ]
        if any(
            candidate.data != state.data
            or candidate.applied_mutations != state.applied_mutations
            for candidate in same_versions[1:]
        ):
            raise PlanRecoveryError("conflicting plan states share the same version")

        snapshot_version = snapshot.version if snapshot is not None else -1
        recovered = (
            snapshot_corrupt
            or crash_tail
            or journal_present
            or state.version > snapshot_version
        )
        if recovered:
            repaired = _State(
                state.version,
                copy.deepcopy(state.data),
                state.applied_mutations,
                recovered=True,
            )
            self._materialize_locked(repaired)
            return repaired
        return _State(
            state.version,
            copy.deepcopy(state.data),
            state.applied_mutations,
        )

    def _read_snapshot_locked(self) -> tuple[_State | None, bool]:
        plan_exists = self.plan_file.exists()
        metadata_exists = self.metadata_file.exists()
        if not plan_exists and not metadata_exists:
            return None, False
        if not plan_exists:
            return None, True
        try:
            document = json.loads(self.plan_file.read_text(encoding="utf-8"))
            if not isinstance(document, dict):
                raise ValueError("plan root must be an object")
            data = _copy_plan(document)
            if not metadata_exists:
                return _State(0, data), False
            metadata = json.loads(self.metadata_file.read_text(encoding="utf-8"))
            if not isinstance(metadata, dict):
                raise ValueError("metadata root must be an object")
            if metadata.get("format") != _FORMAT_VERSION:
                raise ValueError("metadata format mismatch")
            if metadata.get("key") != self.key.canonical:
                raise ValueError("metadata PlanKey mismatch")
            version = self._valid_version(metadata.get("version"), allow_zero=True)
            checksum = _plan_checksum(version, data)
            if metadata.get("checksum") != checksum:
                raise ValueError("metadata checksum mismatch")
            mutations = self._valid_mutation_list(metadata.get("applied_mutations", []))
            return _State(version, data, mutations), False
        except (OSError, UnicodeError, ValueError, TypeError, KeyError) as exc:
            del exc
            return None, True

    def _read_journal_locked(self) -> tuple[list[_State], bool, bool]:
        if not self.journal_file.exists():
            return [], False, False
        try:
            raw = self.journal_file.read_bytes()
        except OSError as exc:
            raise PlanRecoveryError(f"cannot read journal: {exc}") from exc
        if not raw:
            return [], False, False

        lines = raw.splitlines(keepends=True)
        states: list[_State] = []
        crash_tail = False
        previous_version = -1
        for index, line in enumerate(lines):
            terminated = line.endswith(b"\n")
            content = line[:-1].removesuffix(b"\r") if terminated else line
            is_last = index == len(lines) - 1
            if not content.strip():
                raise PlanRecoveryError("journal contains an empty record")
            try:
                record = json.loads(content.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                if is_last and not terminated and _is_incomplete_json_fragment(content):
                    crash_tail = True
                    break
                raise PlanRecoveryError(
                    f"invalid complete journal JSON: {exc}"
                ) from exc
            try:
                state = self._state_from_journal_record(record)
            except (ValueError, TypeError, KeyError) as exc:
                raise PlanRecoveryError(f"invalid journal record: {exc}") from exc
            if state.version <= previous_version:
                raise PlanRecoveryError("journal versions must be strictly increasing")
            previous_version = state.version
            states.append(state)

        if not states:
            raise PlanRecoveryError("non-empty journal has no valid recovery record")
        return states, True, crash_tail

    def _state_from_journal_record(self, record: Any) -> _State:
        if not isinstance(record, dict):
            raise ValueError("record root must be an object")
        if record.get("format") != _FORMAT_VERSION:
            raise ValueError("record format mismatch")
        if record.get("key") != self.key.canonical:
            raise ValueError("record PlanKey mismatch")
        version = self._valid_version(record.get("version"), allow_zero=False)
        data = _copy_plan(record["plan"])
        mutation_id = record.get("mutation_id")
        if not isinstance(mutation_id, str) or not mutation_id:
            raise ValueError("record mutation_id must be non-empty")
        mutations = self._valid_mutation_list(record.get("applied_mutations"))
        if mutation_id not in dict(mutations):
            raise ValueError("record mutation_id missing from dedup set")
        payload = {
            "version": version,
            "plan": data,
            "mutation_id": mutation_id,
            "applied_mutations": _serialized_mutations(mutations),
        }
        if record.get("checksum") != _checksum(payload):
            raise ValueError("record checksum mismatch")
        return _State(version, data, mutations)

    def _append_journal_locked(self, state: _State, mutation_id: str) -> None:
        self.journal_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": state.version,
            "plan": _copy_plan(state.data),
            "mutation_id": mutation_id,
            "applied_mutations": _serialized_mutations(state.applied_mutations),
        }
        record = {
            "format": _FORMAT_VERSION,
            "key": self.key.canonical,
            **payload,
            "checksum": _checksum(payload),
        }
        encoded = (
            json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
        ).encode("utf-8")
        first_creation = not self.journal_file.exists()
        with self.journal_file.open("ab") as journal:
            journal.write(encoded)
            journal.flush()
            os.fsync(journal.fileno())
        if first_creation:
            self._fsync_directory(self.journal_file.parent)

    def _materialize_locked(self, state: _State) -> None:
        self._atomic_write_json(self.plan_file, _copy_plan(state.data), indent=2)
        metadata = {
            "format": _FORMAT_VERSION,
            "key": self.key.canonical,
            "version": state.version,
            "checksum": _plan_checksum(state.version, state.data),
            "applied_mutations": _serialized_mutations(state.applied_mutations),
        }
        self._atomic_write_json(self.metadata_file, metadata)
        self._atomic_write_bytes(self.journal_file, b"")

    def _atomic_write_json(
        self,
        destination: Path,
        document: Mapping[str, Any],
        *,
        indent: int | None = None,
    ) -> None:
        encoded = (
            json.dumps(document, ensure_ascii=False, indent=indent, separators=None)
            + "\n"
        ).encode("utf-8")
        self._atomic_write_bytes(destination, encoded)

    def _atomic_write_bytes(self, destination: Path, encoded: bytes) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            self._replace_file(temporary, destination)
            self._fsync_directory(destination.parent)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    @staticmethod
    def _replace_file(source: Path, destination: Path) -> None:
        os.replace(source, destination)

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        if os.name == "nt":
            return
        descriptor: int | None = None
        try:
            descriptor = os.open(directory, os.O_RDONLY)
            os.fsync(descriptor)
        except OSError:
            pass
        finally:
            if descriptor is not None:
                os.close(descriptor)

    @staticmethod
    def _normalize_mutation_id(mutation_id: str | None) -> str:
        if mutation_id is None:
            return uuid.uuid4().hex
        if not isinstance(mutation_id, str) or not mutation_id.strip():
            raise ValueError("mutation_id must be a non-empty string")
        if len(mutation_id) > 256:
            raise ValueError("mutation_id must be at most 256 characters")
        return mutation_id

    @staticmethod
    def _remember_mutation(
        existing: tuple[tuple[str, str], ...],
        mutation_id: str,
        fingerprint: str,
    ) -> tuple[tuple[str, str], ...]:
        return (*existing, (mutation_id, fingerprint))[-_DEDUP_LIMIT:]

    @staticmethod
    def _is_duplicate_mutation(
        state: _State, mutation_id: str, fingerprint: str
    ) -> bool:
        existing = dict(state.applied_mutations).get(mutation_id)
        if existing is None:
            return False
        if existing != fingerprint:
            raise PlanMutationConflict(mutation_id, existing, fingerprint)
        return True

    @staticmethod
    def _valid_mutation_list(value: Any) -> tuple[tuple[str, str], ...]:
        if not isinstance(value, list):
            raise ValueError("applied_mutations must be a list")
        mutations: list[tuple[str, str]] = []
        for item in value:
            if not isinstance(item, dict) or set(item) != {"id", "fingerprint"}:
                raise ValueError(
                    "applied mutation records must contain id and fingerprint"
                )
            mutation_id = item["id"]
            fingerprint = item["fingerprint"]
            if not isinstance(mutation_id, str) or not mutation_id:
                raise ValueError("applied mutation id must be a non-empty string")
            if not isinstance(fingerprint, str) or not re.fullmatch(
                r"[0-9a-f]{64}", fingerprint
            ):
                raise ValueError(
                    "applied mutation fingerprint must be a SHA-256 digest"
                )
            mutations.append((mutation_id, fingerprint))
        ids = [mutation_id for mutation_id, _ in mutations]
        if len(mutations) > _DEDUP_LIMIT or len(ids) != len(set(ids)):
            raise ValueError("applied_mutations is oversized or contains duplicates")
        return tuple(mutations)

    @staticmethod
    def _valid_version(value: Any, *, allow_zero: bool) -> int:
        minimum = 0 if allow_zero else 1
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError(f"version must be an integer >= {minimum}")
        return value

    def _make_snapshot(
        self,
        state: _State,
        *,
        applied: tuple[str, ...] = (),
        committed: bool = False,
        duplicate: bool = False,
        materialized: bool = True,
        mutation_id: str | None = None,
    ) -> PlanSnapshot:
        return PlanSnapshot(
            key=self.key,
            version=state.version,
            _encoded_plan=json.dumps(
                _copy_plan(state.data),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8"),
            recovered=state.recovered,
            applied=applied,
            committed=committed,
            duplicate=duplicate,
            materialized=materialized,
            mutation_id=mutation_id,
        )

    @staticmethod
    def _apply_operation(
        data: dict[str, Any], operation: PlanOperation
    ) -> tuple[dict[str, Any], bool, str]:
        items = data.setdefault("items", [])
        if operation.op == "init":
            initialized = {
                "items": [
                    {
                        "id": str(index),
                        "description": description,
                        "status": "pending",
                        "notes": "",
                    }
                    for index, description in enumerate(operation.descriptions)
                ]
            }
            return initialized, True, f"init({len(operation.descriptions)})"

        if operation.op == "add":
            used_ids = {str(item["id"]) for item in items}
            if operation.parent_id:
                pattern = re.compile(rf"^{re.escape(operation.parent_id)}\.(\d+)$")
                suffixes = [
                    int(match.group(1))
                    for item_id in used_ids
                    if (match := pattern.fullmatch(item_id)) is not None
                ]
                next_index = max(suffixes, default=-1) + 1
                additions = []
                for description in operation.descriptions:
                    while f"{operation.parent_id}.{next_index}" in used_ids:
                        next_index += 1
                    item_id = f"{operation.parent_id}.{next_index}"
                    used_ids.add(item_id)
                    additions.append(
                        {
                            "id": item_id,
                            "parent_id": operation.parent_id,
                            "description": description,
                            "status": "pending",
                            "notes": f"Added: {operation.reason}"
                            if operation.reason
                            else "",
                        }
                    )
                    next_index += 1
                outcome = (
                    f"add({len(operation.descriptions)} under "
                    f"{operation.parent_id})"
                )
            else:
                top_ids = [
                    int(item_id)
                    for item_id in used_ids
                    if re.fullmatch(r"\d+", item_id)
                ]
                next_index = max(top_ids, default=-1) + 1
                additions = []
                for description in operation.descriptions:
                    while str(next_index) in used_ids:
                        next_index += 1
                    item_id = str(next_index)
                    used_ids.add(item_id)
                    additions.append(
                        {
                            "id": item_id,
                            "description": description,
                            "status": "pending",
                            "notes": f"Added: {operation.reason}"
                            if operation.reason
                            else "",
                        }
                    )
                    next_index += 1
                outcome = f"add({len(operation.descriptions)} top-level)"
            items.extend(additions)
            return data, bool(additions), outcome

        if operation.op == "update":
            if operation.status and operation.status not in _VALID_STATUSES:
                raise ValueError(f"invalid plan status: {operation.status}")
            for item in items:
                if str(item.get("id", "")) == operation.item_id:
                    changed = False
                    if operation.status and item.get("status") != operation.status:
                        item["status"] = operation.status
                        changed = True
                    if operation.notes and item.get("notes") != operation.notes:
                        item["notes"] = operation.notes
                        changed = True
                    return (
                        data,
                        changed,
                        f"update({operation.item_id}→{operation.status})",
                    )
            return data, False, f"update({operation.item_id}: not found)"

        if operation.op == "delete":
            before = len(items)
            data["items"] = [
                item for item in items if str(item.get("id", "")) != operation.item_id
            ]
            deleted = before - len(data["items"])
            return (
                data,
                bool(deleted),
                f"delete({operation.item_id}: {deleted} removed)",
            )

        return data, False, ""


__all__ = [
    "CheckpointRef",
    "PlanKey",
    "PlanLockUnavailableError",
    "PlanMaterializationError",
    "PlanMutationConflict",
    "PlanOperation",
    "PlanOperationCancelled",
    "PlanRecoveryError",
    "PlanSnapshot",
    "PlanStore",
    "PlanStoreClosedError",
    "PlanStoreError",
    "PlanVersionConflict",
    "TaskIdentity",
    "TaskScopedFilePlanStore",
    "plan_file_lock",
]
