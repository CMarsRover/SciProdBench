# SPDX-FileCopyrightText: 2026 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""Immutable, task-local runtime identity and artifact path contracts.

This module deliberately performs no I/O and never reads or mutates process
state.  Legacy process environment wiring is represented as data so a process
backend can decide when and where to apply it.
"""

from __future__ import annotations

import math
import ntpath
import os
import posixpath
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import Any, Final, Protocol, Sequence, TypeVar, runtime_checkable


_LEGACY_PATH_KEYS: Final[tuple[str, ...]] = (
    "PLAN_FILE_PATH",
    "EULER_TRACES_DIR",
    "EULER_SANDBOX_EXEC_JSONL",
    "EULER_CONSOLE_MD",
    "SANDBOX_ARCHIVE_DIR",
    "SANDBOX_TMPFILES_DIR",
)
_LEGACY_PATH_KEY_SET: Final = frozenset(_LEGACY_PATH_KEYS)
_WINDOWS_INVALID_SEGMENT_CHARACTERS: Final = frozenset('<>:"/\\|?*\0')
_WINDOWS_RESERVED_STEMS: Final = frozenset(
    {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
    | {f"COM{number}" for number in "¹²³"}
    | {f"LPT{number}" for number in "¹²³"}
)
_CANONICAL_ID_PATTERN: Final = re.compile(r"[a-z0-9][a-z0-9._-]*\Z", re.ASCII)
_IMMUTABLE_CONFIG_SCALAR_TYPES: Final = (
    type(None),
    bool,
    int,
    float,
    str,
    bytes,
)

_ValueT = TypeVar("_ValueT")


@dataclass(frozen=True, slots=True, eq=False)
class FrozenMapping(Mapping[str, _ValueT]):
    """Small tuple-backed immutable mapping that remains spawn-pickleable."""

    _items: tuple[tuple[str, _ValueT], ...] = ()
    __hash__ = None

    def __post_init__(self) -> None:
        items = tuple(self._items)
        keys: set[str] = set()
        active_container_ids: set[int] = set()
        frozen_containers: dict[int, object] = {}
        frozen_items: list[tuple[str, object]] = []
        for key, value in items:
            if not isinstance(key, str):
                raise TypeError("FrozenMapping keys must be strings")
            if key in keys:
                raise ValueError(f"FrozenMapping contains duplicate key: {key!r}")
            keys.add(key)
            frozen_items.append(
                (
                    key,
                    _deep_freeze_config(
                        value,
                        active_container_ids,
                        frozen_containers,
                    ),
                )
            )
        object.__setattr__(self, "_items", tuple(frozen_items))

    @classmethod
    def from_mapping(cls, value: Mapping[str, _ValueT]) -> FrozenMapping[_ValueT]:
        return cls(tuple(value.items()))

    @classmethod
    def _from_frozen_items(
        cls,
        items: tuple[tuple[str, _ValueT], ...],
    ) -> FrozenMapping[_ValueT]:
        """Build from internally validated, recursively frozen items."""

        instance = object.__new__(cls)
        object.__setattr__(instance, "_items", items)
        return instance

    def __getitem__(self, key: str) -> _ValueT:
        for item_key, item_value in self._items:
            if item_key == key:
                return item_value
        raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return (key for key, _value in self._items)

    def __len__(self) -> int:
        return len(self._items)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Mapping):
            return NotImplemented
        return dict(self.items()) == dict(other.items())


@runtime_checkable
class PlanStore(Protocol):
    """Canonical task-bound asynchronous plan persistence boundary."""

    async def snapshot(self) -> Any: ...

    async def apply(
        self,
        operations: Sequence[Any],
        *,
        expected_version: int | None = None,
        mutation_id: str | None = None,
    ) -> Any: ...

    async def compare_and_swap(
        self,
        expected_version: int,
        operations: Sequence[Any],
        *,
        mutation_id: str | None = None,
    ) -> Any: ...

    async def checkpoint(self) -> Any: ...

    async def restore(
        self,
        checkpoint: Any,
        *,
        mutation_id: str | None = None,
    ) -> Any: ...

    async def aclose(self) -> None: ...


@runtime_checkable
class TraceSink(Protocol):
    """Asynchronous task-event sink with backpressure and explicit lifecycle."""

    async def emit(self, event: Mapping[str, object], /) -> None: ...

    async def flush(self) -> None: ...

    async def aclose(self) -> None: ...


@runtime_checkable
class BillingScope(Protocol):
    """Minimum task-local usage accounting boundary."""

    def record_usage(self, usage: Mapping[str, object], /) -> None: ...


@runtime_checkable
class CancellationScope(Protocol):
    """Minimum cooperative task cancellation boundary."""

    def is_cancelled(self) -> bool: ...

    def raise_if_cancelled(self) -> None: ...


def _validate_path_segment(value: object, *, field_name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string")
    if not value or value != value.strip():
        raise ValueError(f"{field_name} must be a non-empty, trimmed string")
    if value in {".", ".."}:
        raise ValueError(f"{field_name} must be one safe path segment")
    if any(1 <= ord(character) <= 31 for character in value):
        raise ValueError(f"{field_name} contains a Windows control character")
    if len(value.encode("utf-8")) > 255:
        raise ValueError(f"{field_name} must not exceed 255 bytes")
    if value[-1] in {" ", "."}:
        raise ValueError(f"{field_name} must not end with a space or dot")
    if any(character in _WINDOWS_INVALID_SEGMENT_CHARACTERS for character in value):
        raise ValueError(f"{field_name} contains a Windows-invalid character")
    if value.split(".", maxsplit=1)[0].upper() in _WINDOWS_RESERVED_STEMS:
        raise ValueError(f"{field_name} uses a Windows reserved name")
    if _CANONICAL_ID_PATTERN.fullmatch(value) is None:
        raise ValueError(
            f"{field_name} must use canonical lowercase ASCII letters, digits, "
            "dot, underscore, or hyphen and must start with a letter or digit"
        )
    return value


def _validate_counter(value: object, *, field_name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{field_name} must be an integer")
    if value < minimum:
        raise ValueError(f"{field_name} must be >= {minimum}")
    return value


def _normalize_absolute_path(value: object, *, field_name: str) -> Path:
    try:
        path = Path(value)
    except TypeError as exc:
        raise TypeError(f"{field_name} must be path-like") from exc
    if not path.is_absolute():
        raise ValueError(f"{field_name} must be absolute")

    return Path(os.path.normpath(os.fspath(path)))


def _lexical_path_key(value: object, *, field_name: str) -> tuple[str, str]:
    try:
        raw_path = os.fspath(value)
    except TypeError as exc:
        raise TypeError(f"{field_name} must be path-like") from exc
    if isinstance(raw_path, bytes):
        raise TypeError(f"{field_name} must be text path-like")
    if not raw_path or "\0" in raw_path:
        raise ValueError(f"{field_name} must be a non-empty absolute path")

    drive, _tail = ntpath.splitdrive(raw_path)
    if drive or raw_path.startswith("\\\\"):
        if not ntpath.isabs(raw_path):
            raise ValueError(f"{field_name} must be absolute")
        return "windows", ntpath.normcase(ntpath.normpath(raw_path))
    if not posixpath.isabs(raw_path):
        raise ValueError(f"{field_name} must be absolute")
    return "posix", posixpath.normpath(raw_path)


def _deep_freeze_config(
    value: object,
    active_container_ids: set[int] | None = None,
    frozen_containers: dict[int, object] | None = None,
) -> object:
    if isinstance(value, FrozenMapping):
        return value
    if active_container_ids is None:
        active_container_ids = set()
    if frozen_containers is None:
        frozen_containers = {}

    is_mapping = type(value) is dict
    is_sequence = type(value) in {list, tuple}
    is_set = type(value) in {set, frozenset}
    if is_mapping or is_sequence or is_set:
        container_id = id(value)
        if container_id in frozen_containers:
            return frozen_containers[container_id]
        if container_id in active_container_ids:
            raise ValueError("immutable_config must not contain cyclic containers")
        active_container_ids.add(container_id)
        try:
            if is_mapping:
                frozen_items: list[tuple[str, object]] = []
                for key, item in value.items():
                    if not isinstance(key, str):
                        raise TypeError("immutable_config keys must be strings")
                    frozen_items.append(
                        (
                            key,
                            _deep_freeze_config(
                                item,
                                active_container_ids,
                                frozen_containers,
                            ),
                        )
                    )
                frozen: object = FrozenMapping._from_frozen_items(tuple(frozen_items))
            elif is_sequence:
                frozen = tuple(
                    _deep_freeze_config(
                        item,
                        active_container_ids,
                        frozen_containers,
                    )
                    for item in value
                )
            else:
                try:
                    frozen = frozenset(
                        _deep_freeze_config(
                            item,
                            active_container_ids,
                            frozen_containers,
                        )
                        for item in value
                    )
                except TypeError as exc:
                    raise TypeError(
                        "immutable_config set members must freeze to hashable values"
                    ) from exc
            frozen_containers[container_id] = frozen
            return frozen
        finally:
            active_container_ids.remove(container_id)
    if type(value) in _IMMUTABLE_CONFIG_SCALAR_TYPES or isinstance(value, PurePath):
        return value
    raise TypeError(
        "immutable_config contains an unsupported value of type "
        f"{type(value).__name__}"
    )


@dataclass(frozen=True, slots=True)
class TaskIdentity:
    """Stable identity for exactly one task attempt/retry execution scope."""

    task_id: str
    run_id: str
    attempt_id: int = 1
    retry_id: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "task_id",
            _validate_path_segment(self.task_id, field_name="task_id"),
        )
        object.__setattr__(
            self,
            "run_id",
            _validate_path_segment(self.run_id, field_name="run_id"),
        )
        object.__setattr__(
            self,
            "attempt_id",
            _validate_counter(self.attempt_id, field_name="attempt_id", minimum=1),
        )
        object.__setattr__(
            self,
            "retry_id",
            _validate_counter(self.retry_id, field_name="retry_id", minimum=0),
        )

    @property
    def scope_key(self) -> str:
        """Human-readable, collision-free key within the validated ID domain."""

        return (
            f"{self.task_id}/{self.run_id}/"
            f"attempt_{self.attempt_id}/retry_{self.retry_id}"
        )


@dataclass(frozen=True, slots=True)
class ArtifactLayout:
    """Pure resolver for one identity's standard and scoped artifact paths.

    The run-level properties intentionally match ``logging.RunLayout``.  The
    attempt/retry directories provide an isolated namespace for new consumers
    without silently changing any legacy path default.
    """

    root: Path
    identity: TaskIdentity

    def __post_init__(self) -> None:
        if not isinstance(self.identity, TaskIdentity):
            raise TypeError("identity must be a TaskIdentity")
        object.__setattr__(
            self,
            "root",
            _normalize_absolute_path(self.root, field_name="artifact root"),
        )

    @classmethod
    def create(
        cls,
        root: Path | str,
        identity: TaskIdentity,
    ) -> ArtifactLayout:
        return cls(root=Path(root), identity=identity)

    def _derive(self, *parts: str) -> Path:
        candidate = Path(os.path.normpath(os.fspath(self.root.joinpath(*parts))))
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("derived artifact path escapes artifact root") from exc
        return candidate

    @property
    def run_dir(self) -> Path:
        return self._derive(self.identity.task_id, self.identity.run_id)

    @property
    def workspace_dir(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "workspace",
        )

    @property
    def plan_file(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "workspace",
            "plan",
            "plan.json",
        )

    @property
    def plan_json(self) -> Path:
        """Compatibility alias matching :class:`logging.RunLayout`."""

        return self.plan_file

    @property
    def traces_dir(self) -> Path:
        return self._derive(self.identity.task_id, self.identity.run_id, "traces")

    @property
    def sandbox_exec_file(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "traces",
            "sandbox_exec.jsonl",
        )

    @property
    def sandbox_exec_jsonl(self) -> Path:
        """Compatibility alias matching :class:`logging.RunLayout`."""

        return self.sandbox_exec_file

    @property
    def console_file(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "workspace",
            "console",
            "console.md",
        )

    @property
    def console_log(self) -> Path:
        """Compatibility alias matching :class:`logging.RunLayout`."""

        return self.console_file

    @property
    def sandbox_archive_dir(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "sandbox_archives",
        )

    @property
    def sandbox_tmpfiles_dir(self) -> Path:
        return self._derive(self.identity.task_id, self.identity.run_id, "tmpfiles")

    @property
    def attempt_dir(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "attempts",
            f"attempt_{self.identity.attempt_id}",
        )

    @property
    def retry_dir(self) -> Path:
        return self._derive(
            self.identity.task_id,
            self.identity.run_id,
            "attempts",
            f"attempt_{self.identity.attempt_id}",
            f"retry_{self.identity.retry_id}",
        )


@dataclass(frozen=True, slots=True)
class TaskRuntimeContext:
    """Immutable task state passed explicitly or through a ``ContextVar``."""

    identity: TaskIdentity
    artifact_layout: ArtifactLayout
    plan_store: PlanStore | None = None
    trace_sink: TraceSink | None = None
    billing_scope: BillingScope | None = None
    cancellation_scope: CancellationScope | None = None
    immutable_config: Mapping[str, object] = field(default_factory=FrozenMapping)
    deadline: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.identity, TaskIdentity):
            raise TypeError("identity must be a TaskIdentity")
        if not isinstance(self.artifact_layout, ArtifactLayout):
            raise TypeError("artifact_layout must be an ArtifactLayout")
        if self.artifact_layout.identity != self.identity:
            raise ValueError("artifact layout identity must match context identity")
        if not isinstance(self.immutable_config, Mapping):
            raise TypeError("immutable_config must be a mapping")
        object.__setattr__(
            self,
            "immutable_config",
            _deep_freeze_config(self.immutable_config),
        )
        if self.deadline is not None:
            if isinstance(self.deadline, bool) or not isinstance(self.deadline, float):
                raise TypeError("deadline must be a monotonic float or None")
            if not math.isfinite(self.deadline):
                raise ValueError("deadline must be finite")

    @classmethod
    def create(
        cls,
        root: Path | str,
        identity: TaskIdentity,
    ) -> TaskRuntimeContext:
        return cls(
            identity=identity,
            artifact_layout=ArtifactLayout.create(root, identity),
        )

    @property
    def layout(self) -> ArtifactLayout:
        return self.artifact_layout


_CURRENT_TASK_CONTEXT: ContextVar[TaskRuntimeContext | None] = ContextVar(
    "eulerflow_task_runtime_context",
    default=None,
)


def set_current_task_context(
    context: TaskRuntimeContext,
) -> Token[TaskRuntimeContext | None]:
    """Bind ``context`` to the current execution context and return its token."""

    if not isinstance(context, TaskRuntimeContext):
        raise TypeError("context must be a TaskRuntimeContext")
    return _CURRENT_TASK_CONTEXT.set(context)


def reset_current_task_context(token: Token[TaskRuntimeContext | None]) -> None:
    """Restore a binding created by :func:`set_current_task_context`."""

    _CURRENT_TASK_CONTEXT.reset(token)


def get_current_task_context() -> TaskRuntimeContext:
    """Return the current task context, failing closed when none is bound."""

    context = _CURRENT_TASK_CONTEXT.get()
    if context is None:
        raise LookupError("no task runtime context is bound")
    return context


@contextmanager
def bind_task_context(context: TaskRuntimeContext) -> Iterator[TaskRuntimeContext]:
    """Temporarily bind a context with correct nesting and exception cleanup."""

    token = set_current_task_context(context)
    try:
        yield context
    finally:
        reset_current_task_context(token)


@dataclass(frozen=True, slots=True)
class LegacyContextEnvelope:
    """Read-only legacy environment/path data for a process backend to apply."""

    env: Mapping[str, str]
    paths: Mapping[str, Path]

    def __post_init__(self) -> None:
        try:
            env = dict(self.env)
            raw_paths = dict(self.paths)
        except (TypeError, ValueError) as exc:
            raise TypeError("env and paths must be mappings") from exc

        if env.keys() != raw_paths.keys():
            raise ValueError("env and paths must contain the same keys")
        unknown_keys = env.keys() - _LEGACY_PATH_KEY_SET
        if unknown_keys:
            unknown = ", ".join(sorted(str(key) for key in unknown_keys))
            raise ValueError(f"unknown legacy key: {unknown}")

        paths: dict[str, Path] = {}
        for key, raw_path in raw_paths.items():
            if not isinstance(key, str) or not key:
                raise ValueError("legacy mapping keys must be non-empty strings")
            if not isinstance(env[key], str) or not env[key]:
                raise ValueError("legacy environment values must be non-empty strings")
            env_key = _lexical_path_key(env[key], field_name=f"env[{key!r}]")
            path_key = _lexical_path_key(raw_path, field_name=f"paths[{key!r}]")
            if env_key != path_key:
                raise ValueError(f"env and paths must describe the same path for {key}")
            paths[key] = Path(raw_path)

        object.__setattr__(self, "env", FrozenMapping.from_mapping(env))
        object.__setattr__(self, "paths", FrozenMapping.from_mapping(paths))

    @classmethod
    def from_context(cls, context: TaskRuntimeContext) -> LegacyContextEnvelope:
        if not isinstance(context, TaskRuntimeContext):
            raise TypeError("context must be a TaskRuntimeContext")
        return cls.from_layout(context.artifact_layout)

    @classmethod
    def from_layout(cls, layout: ArtifactLayout) -> LegacyContextEnvelope:
        if not isinstance(layout, ArtifactLayout):
            raise TypeError("layout must be an ArtifactLayout")
        paths = {
            "PLAN_FILE_PATH": layout.plan_file,
            "EULER_TRACES_DIR": layout.traces_dir,
            "EULER_SANDBOX_EXEC_JSONL": layout.sandbox_exec_file,
            "EULER_CONSOLE_MD": layout.console_file,
            "SANDBOX_ARCHIVE_DIR": layout.sandbox_archive_dir,
            "SANDBOX_TMPFILES_DIR": layout.sandbox_tmpfiles_dir,
        }
        return cls(
            env={key: str(paths[key]) for key in _LEGACY_PATH_KEYS},
            paths={key: paths[key] for key in _LEGACY_PATH_KEYS},
        )

    @property
    def environment(self) -> Mapping[str, str]:
        return self.env

    @property
    def path_mapping(self) -> Mapping[str, Path]:
        return self.paths


__all__ = [
    "ArtifactLayout",
    "BillingScope",
    "CancellationScope",
    "FrozenMapping",
    "LegacyContextEnvelope",
    "PlanStore",
    "TaskIdentity",
    "TaskRuntimeContext",
    "TraceSink",
    "bind_task_context",
    "get_current_task_context",
    "reset_current_task_context",
    "set_current_task_context",
]
