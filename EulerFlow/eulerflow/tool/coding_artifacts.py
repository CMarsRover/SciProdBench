"""Attempt-owned bounded staging; references never expose host filesystem paths."""

from __future__ import annotations

import asyncio
import codecs
import hashlib
import json
import os
import re
import stat
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

from eulerflow.runtime.coding_contracts import (
    CODING_EVENT_FIELDS,
    CodingIdentity,
    CodingLimits,
    coding_event,
    logical_name,
    opaque_id,
)
from eulerflow.runtime.contracts import CleanupReport


def _regular_source(root: Path, relative: str) -> Path:
    path = Path(relative)
    if (
        path.anchor
        or not path.parts
        or any(part in {"..", "."} or ":" in part for part in path.parts)
    ):
        raise ValueError("source must be relative to its authorized root")
    base = root.resolve(strict=True)
    current = base
    for part in path.parts:
        current = current / part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("linked artifacts are not allowed")
    if not current.resolve(strict=True).is_relative_to(base) or not stat.S_ISREG(
        current.stat().st_mode
    ):
        raise ValueError("artifact must be a regular file within authorized root")
    return current


def _mime(name: str, prefix: bytes) -> str:
    suffix = Path(name).suffix.lower()
    if suffix == ".png":
        if not prefix.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("PNG signature mismatch")
        return "image/png"
    if suffix in {".jpg", ".jpeg"}:
        if not prefix.startswith(b"\xff\xd8\xff"):
            raise ValueError("JPEG signature mismatch")
        return "image/jpeg"
    if suffix in {".csv", ".txt"}:
        return "text/csv" if suffix == ".csv" else "text/plain"
    return "application/octet-stream"


def _load_staged_artifact(
    identity: CodingIdentity, staging_dir: Path | str, content_ref: str
) -> tuple[dict, Path]:
    """Host-only recovery after child exit; recheck owner, manifest and bytes.

    The host must retain exclusive control of the staging root during import.
    B still validates user authorization, lease fencing and storage quotas.
    """
    if (
        not isinstance(identity, CodingIdentity)
        or not isinstance(content_ref, str)
        or not re.fullmatch(r"content-[0-9a-f]{32}", content_ref)
    ):
        raise ValueError("invalid staged content reference")

    def read() -> tuple[dict, Path]:
        root = Path(staging_dir)
        owner_path = _regular_source(root, "owner.json")
        if owner_path.stat().st_size > 4096 or json.loads(
            owner_path.read_text(encoding="utf-8")
        ) != {"scope_key": identity.scope_key}:
            raise ValueError("staged artifact owner mismatch")
        manifest = _regular_source(root, content_ref + ".json")
        if manifest.stat().st_size > 8192:
            raise ValueError("artifact manifest exceeds bound")
        candidate = json.loads(manifest.read_text(encoding="utf-8"))
        coding_event(identity, "artifact.candidate", candidate)
        if candidate["content_ref"] != content_ref:
            raise ValueError("artifact manifest reference mismatch")
        path = _regular_source(root, content_ref)
        size, digest = 0, hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(65536):
                size += len(chunk)
                if size > candidate["size_bytes"]:
                    raise ValueError("staged artifact size mismatch")
                digest.update(chunk)
        if size != candidate["size_bytes"] or digest.hexdigest() != candidate["sha256"]:
            raise ValueError("staged artifact integrity mismatch")
        return candidate, path

    return read()


class CodingArtifactStore:
    """Host supplies an exclusive trusted staging directory per attempt.

    Cancellation does not discard an in-flight copy's stop proof. Staged files
    remain for B to import; this class neither publishes nor deletes B's data.
    The source root must be host-controlled, not writable concurrently by a
    sandbox: the sandbox owner exports files there before calling stage_file.
    """

    def __init__(
        self,
        identity: CodingIdentity,
        staging_dir: Path | str,
        *,
        limits: CodingLimits = CodingLimits(),
        emit: Callable[[dict], object] | None = None,
    ):
        if not isinstance(identity, CodingIdentity):
            raise TypeError("canonical identity required")
        self.identity, self.staging_dir = identity, Path(staging_dir)
        self.limits, self.emit = limits, emit
        self._lock = threading.Lock()
        self._records: dict[str, dict] = {}
        self._execution_ids: set[str] = set()
        self._jobs: set[asyncio.Task] = set()
        self._errors: set[str] = set()
        self._bytes = 0
        self._closed = False
        self._initialized = False

    def _initialize(self) -> None:
        if self._initialized:
            return
        self.staging_dir.mkdir(parents=True, exist_ok=False)
        (self.staging_dir / "owner.json").write_text(
            json.dumps({"scope_key": self.identity.scope_key}), encoding="utf-8"
        )
        self._initialized = True

    def _copy(
        self, producer_id: str, source_root: Path, relative: str, name: str
    ) -> dict:
        with self._lock:
            self._initialize()
            if len(self._records) >= self.limits.max_artifacts:
                raise ValueError("artifact count exhausted")
            source = _regular_source(source_root, relative)
            before = source.stat()
            if before.st_size > min(
                self.limits.artifact_bytes,
                self.limits.total_artifact_bytes - self._bytes,
            ):
                raise ValueError("artifact bytes exhausted")
            content_ref = "content-" + uuid.uuid4().hex
            target = self.staging_dir / content_ref
            size, digest, prefix = 0, hashlib.sha256(), b""
            decoder = (
                codecs.getincrementaldecoder("utf-8")()
                if Path(name).suffix.lower() in {".csv", ".txt"}
                else None
            )
            try:
                with source.open("rb") as src, target.open("xb") as dst:
                    if (
                        os.fstat(src.fileno()).st_dev,
                        os.fstat(src.fileno()).st_ino,
                    ) != (before.st_dev, before.st_ino):
                        raise ValueError("source changed before export")
                    while chunk := src.read(65536):
                        size += len(chunk)
                        if size > min(
                            self.limits.artifact_bytes,
                            self.limits.total_artifact_bytes - self._bytes,
                        ):
                            raise ValueError("artifact grew beyond budget")
                        prefix = (prefix + chunk)[:512]
                        if decoder is not None:
                            decoder.decode(chunk)
                        digest.update(chunk)
                        dst.write(chunk)
                    after = os.fstat(src.fileno())
                    if decoder is not None:
                        decoder.decode(b"", final=True)
                    if (before.st_size, before.st_mtime_ns) != (
                        after.st_size,
                        after.st_mtime_ns,
                    ):
                        raise ValueError("source changed during export")
                record = {
                    "producer_id": producer_id,
                    "content_ref": content_ref,
                    "name": name,
                    "mime_type": _mime(name, prefix),
                    "size_bytes": size,
                    "sha256": digest.hexdigest(),
                    "state": "staged",
                }
                coding_event(self.identity, "artifact.candidate", record)
                manifest = self.staging_dir / (content_ref + ".json")
                manifest.write_text(json.dumps(record), encoding="utf-8")
                self._records[content_ref] = record
                self._bytes += size
                return dict(record)
            except BaseException:
                target.unlink(missing_ok=True)
                raise

    async def stage_file(
        self,
        producer_id: str,
        source_root: Path | str,
        relative_path: str,
        *,
        name: str | None = None,
    ) -> dict:
        if self._closed:
            raise RuntimeError("artifact admission closed")
        if len(self._records) + len(self._jobs) >= self.limits.max_artifacts:
            raise RuntimeError("artifact staging admission exhausted")
        opaque_id(producer_id)
        name = logical_name(name if name is not None else Path(relative_path).name)
        task = asyncio.create_task(
            asyncio.to_thread(
                self._copy, producer_id, Path(source_root), relative_path, name
            )
        )
        self._jobs.add(task)
        task.add_done_callback(self._done)
        record = await asyncio.shield(task)
        if not self._closed and self.emit is not None:
            self.emit(coding_event(self.identity, "artifact.candidate", record))
        return record

    def _done(self, task: asyncio.Task) -> None:
        if task.cancelled():
            self._errors.add("ArtifactCopyStopUnknown")
            return
        if task.exception() is not None:
            self._errors.add("ArtifactCopyFailed")
        self._jobs.discard(task)

    def resolve(self, identity: CodingIdentity, content_ref: str) -> Path:
        """Host-only lookup; the caller still performs B's authorization/fencing."""
        if identity != self.identity or content_ref not in self._records:
            raise KeyError("unknown artifact reference for attempt")
        return self.staging_dir / content_ref

    async def read_staged(self, content_ref: str) -> tuple[dict, Path]:
        """Recover a child-staged candidate with an owned, cancel-safe read job."""
        if self._closed or len(self._jobs) >= self.limits.max_artifacts:
            raise RuntimeError("artifact read admission closed or exhausted")
        task = asyncio.create_task(
            asyncio.to_thread(
                _load_staged_artifact, self.identity, self.staging_dir, content_ref
            )
        )
        self._jobs.add(task)
        task.add_done_callback(self._done)
        return await asyncio.shield(task)

    async def read_content(self, content_ref: str) -> tuple[dict, bytes]:
        """Bounded host-to-B content handoff without returning a filesystem path.

        B authorizes the reference before calling and fences publication after
        completion. The read remains in this store's cleanup proof on cancellation.
        """
        if self._closed or len(self._jobs) >= self.limits.max_artifacts:
            raise RuntimeError("artifact read admission closed or exhausted")

        def read() -> tuple[dict, bytes]:
            candidate, path = _load_staged_artifact(
                self.identity, self.staging_dir, content_ref
            )
            if candidate["size_bytes"] > self.limits.artifact_bytes:
                raise ValueError("artifact exceeds content handoff budget")
            with path.open("rb") as stream:
                content = stream.read(candidate["size_bytes"] + 1)
            if (
                len(content) != candidate["size_bytes"]
                or hashlib.sha256(content).hexdigest() != candidate["sha256"]
            ):
                raise ValueError("artifact changed during content handoff")
            return candidate, content

        task = asyncio.create_task(asyncio.to_thread(read))
        self._jobs.add(task)
        task.add_done_callback(self._done)
        return await asyncio.shield(task)

    def _execution_record(self, record: dict) -> dict:
        fields = CODING_EVENT_FIELDS["execution.updated"]
        if (
            not isinstance(record, dict)
            or not fields <= record.keys()
            or set(record) - fields - {"code", "stdout", "stderr"}
        ):
            raise ValueError("invalid persisted execution fields")
        coding_event(
            self.identity, "execution.updated", {key: record[key] for key in fields}
        )
        for channel, budget in (
            ("code", self.limits.code_bytes),
            ("stdout", self.limits.stdout_bytes),
            ("stderr", self.limits.stderr_bytes),
        ):
            if channel in record and (
                not isinstance(record[channel], str)
                or len(record[channel].encode("utf-8")) > budget
            ):
                raise ValueError("persisted execution text exceeds budget")
        return json.loads(json.dumps(record, ensure_ascii=False, allow_nan=False))

    def _write_execution(self, record: dict) -> None:
        with self._lock:
            self._initialize()
            key = record["execution_id"]
            if (
                key not in self._execution_ids
                and len(self._execution_ids) >= self.limits.max_executions
            ):
                raise ValueError("persisted execution count exhausted")
            path = self.staging_dir / (
                "execution-" + hashlib.sha256(key.encode()).hexdigest() + ".json"
            )
            encoded = json.dumps(
                record, ensure_ascii=False, allow_nan=False, sort_keys=True
            )
            if path.exists():
                if json.loads(path.read_text(encoding="utf-8")) != record:
                    raise ValueError("execution identity already persisted differently")
                return
            temporary = self.staging_dir / (".execution-" + uuid.uuid4().hex)
            try:
                temporary.write_text(encoded, encoding="utf-8")
                temporary.replace(path)
                self._execution_ids.add(key)
            finally:
                temporary.unlink(missing_ok=True)

    async def write_execution(self, record: dict) -> None:
        """Inject as gateway.record_sink; bounded projected bodies survive IPC loss."""
        if self._closed or len(self._jobs) >= self.limits.max_executions:
            raise RuntimeError("execution persistence admission exhausted")
        prepared = self._execution_record(record)
        task = asyncio.create_task(asyncio.to_thread(self._write_execution, prepared))
        self._jobs.add(task)
        task.add_done_callback(self._done)
        await asyncio.shield(task)

    async def read_execution(self, execution_id: str) -> dict:
        """Host-only detail recovery; identity is checked from the staged owner."""
        opaque_id(execution_id)
        if self._closed or len(self._jobs) >= self.limits.max_executions:
            raise RuntimeError("execution read admission exhausted")

        def read() -> dict:
            owner_path = _regular_source(self.staging_dir, "owner.json")
            if owner_path.stat().st_size > 4096 or json.loads(
                owner_path.read_text(encoding="utf-8")
            ) != {"scope_key": self.identity.scope_key}:
                raise ValueError("execution owner mismatch")
            name = (
                "execution-"
                + hashlib.sha256(execution_id.encode()).hexdigest()
                + ".json"
            )
            path = _regular_source(self.staging_dir, name)
            if (
                path.stat().st_size
                > 6
                * (
                    self.limits.code_bytes
                    + self.limits.stdout_bytes
                    + self.limits.stderr_bytes
                )
                + 8192
            ):
                raise ValueError("execution resource exceeds bound")
            record = self._execution_record(
                json.loads(path.read_text(encoding="utf-8"))
            )
            if record["execution_id"] != execution_id:
                raise ValueError("execution reference mismatch")
            return record

        task = asyncio.create_task(asyncio.to_thread(read))
        self._jobs.add(task)
        task.add_done_callback(self._done)
        return await asyncio.shield(task)

    def snapshot(self) -> CleanupReport:
        for job in tuple(self._jobs):
            if job.done():
                self._done(job)
        residuals = tuple(
            f"artifact-copy-{index}" for index, _ in enumerate(self._jobs)
        )
        return CleanupReport(
            tuple(sorted(self._errors)),
            residuals,
            self if any(not job.done() for job in self._jobs) else None,
        )

    async def wait(self) -> CleanupReport:
        if not self._closed:
            raise RuntimeError("artifact admission must close before waiting")
        pending = {job for job in self._jobs if not job.done()}
        if pending:
            await asyncio.wait(pending)
        return self.snapshot()

    async def aclose(self) -> CleanupReport:
        self._closed = True
        return self.snapshot()
