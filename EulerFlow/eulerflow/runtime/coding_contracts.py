"""Versioned internal coding records. B owns the public HTTP representation."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from eulerflow.runtime.context import TaskIdentity

CodingIdentity = TaskIdentity
CODING_CONTRACT_VERSION = 1
CODING_EVENT_FIELDS = {
    "environment.updated": frozenset({"environment_id", "backend", "state"}),
    "execution.updated": frozenset(
        {
            "execution_id",
            "agent_run_id",
            "environment_id",
            "language",
            "state",
            "started_at",
            "finished_at",
            "exit_code",
        }
    ),
    "execution.chunk": frozenset(
        {"execution_id", "channel", "seq", "text", "truncated"}
    ),
    "artifact.candidate": frozenset(
        {
            "producer_id",
            "content_ref",
            "name",
            "mime_type",
            "size_bytes",
            "sha256",
            "state",
        }
    ),
    "coding.incomplete": frozenset({"code"}),
}


@dataclass(frozen=True, slots=True)
class CodingLimits:
    max_executions: int = 128
    code_bytes: int = 65536
    stdout_bytes: int = 262144
    stderr_bytes: int = 262144
    event_bytes: int = 8192
    max_artifacts: int = 32
    artifact_bytes: int = 20 * 1024 * 1024
    total_artifact_bytes: int = 100 * 1024 * 1024

    def __post_init__(self) -> None:
        maxima = (
            128,
            65536,
            262144,
            262144,
            8192,
            32,
            20 * 1024 * 1024,
            100 * 1024 * 1024,
        )
        if any(
            type(value) is not int or not 1 <= value <= maximum
            for value, maximum in zip(asdict(self).values(), maxima, strict=True)
        ):
            raise ValueError(
                "coding limits must be positive and within contract maxima"
            )


def opaque_id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", value
    ):
        raise ValueError("invalid coding logical identifier")
    if (
        value.startswith(("/", "\\"))
        or re.match(r"^[A-Za-z]:", value)
        or ".." in value
        or "\\" in value
    ):
        raise ValueError("coding identifier must not be a filesystem path")
    return value


def logical_name(value: object) -> str:
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 255
        or value in {".", ".."}
        or any(c in value for c in "/\\:\x00")
        or any(ord(c) < 32 for c in value)
    ):
        raise ValueError("artifact name must be a single logical filename")
    return value


def coding_event(identity: TaskIdentity, kind: str, payload: Mapping) -> dict:
    """Build a strict JSON envelope; never attach cleanup objects or host paths."""
    if not isinstance(identity, TaskIdentity):
        raise TypeError("canonical TaskIdentity required")
    event = {
        "schema_version": 1,
        "identity": asdict(identity),
        "kind": kind,
        "payload": dict(payload),
    }
    return validate_coding_event(event)


def validate_coding_event(event: Mapping) -> dict:
    if not isinstance(event, Mapping) or set(event) != {
        "schema_version",
        "identity",
        "kind",
        "payload",
    }:
        raise ValueError("unknown coding envelope fields")
    if type(event["schema_version"]) is not int or event["schema_version"] != 1:
        raise ValueError("unsupported coding contract version")
    identity = event["identity"]
    if not isinstance(identity, Mapping) or set(identity) != {
        "task_id",
        "run_id",
        "attempt_id",
        "retry_id",
    }:
        raise ValueError("invalid coding task identity")
    TaskIdentity(**identity)
    kind, data = event["kind"], event["payload"]
    if (
        not isinstance(kind, str)
        or kind not in CODING_EVENT_FIELDS
        or not isinstance(data, Mapping)
        or set(data) != CODING_EVENT_FIELDS[kind]
    ):
        raise ValueError("unknown coding record fields")
    raw = json.dumps(dict(event), ensure_ascii=False, allow_nan=False)
    if len(raw.encode("utf-8")) > 8192:
        raise ValueError("coding event exceeds 8 KiB")
    for key in (
        "environment_id",
        "execution_id",
        "agent_run_id",
        "producer_id",
        "content_ref",
        "code",
    ):
        if key in data:
            opaque_id(data[key])
    if kind == "environment.updated":
        if data["backend"] not in {"docker", "e2b", "fake"} or data["state"] not in {
            "starting",
            "ready",
            "stopping",
            "stopped",
            "residual",
            "failed",
        }:
            raise ValueError("invalid coding environment state")
    elif kind == "execution.updated":
        if data["language"] not in {"python", "shell"} or data["state"] not in {
            "queued",
            "running",
            "completed",
            "failed",
            "cancelled",
            "timed_out",
        }:
            raise ValueError("invalid coding execution state")
        for key in ("started_at", "finished_at"):
            if data[key] is not None and (
                not isinstance(data[key], str) or len(data[key]) > 40
            ):
                raise ValueError("invalid coding timestamp")
        if data["exit_code"] is not None and (
            type(data["exit_code"]) is not int
            or not -65536 <= data["exit_code"] <= 65536
        ):
            raise ValueError("invalid coding exit code")
    elif kind == "execution.chunk":
        if (
            data["channel"] not in {"code", "stdout", "stderr"}
            or type(data["seq"]) is not int
            or not 0 <= data["seq"] <= 1000000
        ):
            raise ValueError("invalid coding chunk channel/sequence")
        if not isinstance(data["text"], str) or type(data["truncated"]) is not bool:
            raise ValueError("invalid coding chunk body")
    elif kind == "artifact.candidate":
        logical_name(data["name"])
        if not isinstance(data["mime_type"], str) or not re.fullmatch(
            r"[\w.+-]+/[\w.+-]+", data["mime_type"]
        ):
            raise ValueError("invalid artifact MIME")
        if (
            type(data["size_bytes"]) is not int
            or not 0 <= data["size_bytes"] <= CodingLimits().artifact_bytes
        ):
            raise ValueError("invalid artifact size")
        if not isinstance(data["sha256"], str) or not re.fullmatch(
            r"[0-9a-f]{64}", data["sha256"]
        ):
            raise ValueError("invalid artifact digest")
        if data["state"] != "staged":
            raise ValueError("runtime may only propose staged artifacts")
    return json.loads(raw)
