# SPDX-FileCopyrightText: 2026 MiromindAI
# SPDX-License-Identifier: Apache-2.0
"""Check sandbox isolation across tasks without model calls or API keys.

Validates:
* Per-task ``SANDBOX_REGISTRY_DIR`` → separate registry.json files.
* ``EULER_TASK_ID`` Docker label + adopt filter.
* Cleanup collects only sandbox ids mentioned in task console log.

Usage:
    uv run python scripts/smoke_test_sandbox_isolation.py
"""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


def _ok(msg: str) -> None:
    print(f"  [PASS] {msg}")


def _fail(msg: str) -> None:
    print(f"  [FAIL] {msg}")
    sys.exit(1)


async def _task_create_and_write(task_id: str, root: Path) -> tuple[str, Path]:
    reg_dir = root / "sandboxes" / task_id
    reg_dir.mkdir(parents=True, exist_ok=True)
    os.environ["SANDBOX_REGISTRY_DIR"] = str(reg_dir)
    os.environ["EULER_TASK_ID"] = task_id

    sb = importlib.import_module("miroflow.tool.mcp_servers.code_sandbox_docker")
    importlib.reload(sb)

    result = await sb.create_sandbox(timeout=300)
    if not result.startswith("Sandbox created with sandbox_id: "):
        _fail(f"{task_id} create_sandbox: {result}")
    sid = result.split("sandbox_id: ", 1)[1].strip()

    write = await sb.run_command(
        f"mkdir -p /home/user/workspace/results && "
        f"echo '{task_id}' > /home/user/workspace/results/marker.txt",
        sid,
    )
    if "exit_code=0" not in write:
        _fail(f"{task_id} run_command: {write}")

    reg_path = reg_dir / "registry.json"
    if not reg_path.exists():
        _fail(f"{task_id} registry missing at {reg_path}")
    payload = json.loads(reg_path.read_text(encoding="utf-8"))
    if sid not in payload:
        _fail(f"{task_id} registry does not list {sid}")

    console = root / f"console_{task_id}.log"
    console.write_text(f"Sandbox created with sandbox_id: {sid}\n", encoding="utf-8")
    return sid, console


async def main() -> None:
    try:
        import docker
    except ImportError:
        print("[SKIP] docker Python package not installed")
        sys.exit(0)

    root = Path(tempfile.mkdtemp(prefix="miroflow_iso_"))
    print(f"Work dir: {root}")
    created: list[str] = []

    try:
        print("\n=== 1. Two tasks, two registry dirs (Docker) ===")
        sid_a, console_a = await _task_create_and_write("q_iso_a", root)
        sid_b, console_b = await _task_create_and_write("q_iso_b", root)
        created.extend([sid_a, sid_b])

        reg_a = root / "sandboxes" / "q_iso_a" / "registry.json"
        reg_b = root / "sandboxes" / "q_iso_b" / "registry.json"
        keys_a = set(json.loads(reg_a.read_text()).keys())
        keys_b = set(json.loads(reg_b.read_text()).keys())
        if keys_a & keys_b:
            _fail(f"registry overlap: {keys_a & keys_b}")
        if sid_a not in keys_a or sid_b not in keys_b:
            _fail("sandbox id not in owning task registry")
        _ok(f"registries disjoint ({sid_a} vs {sid_b})")

        print("\n=== 2. Docker labels carry miroflow.task_id ===")
        client = docker.from_env()
        for task_id, sid in (("q_iso_a", sid_a), ("q_iso_b", sid_b)):
            c = client.containers.get(sid)
            label = c.labels.get("miroflow.task_id", "")
            if label != task_id:
                _fail(f"{sid} task_id label={label!r}, want {task_id!r}")
        _ok("task_id labels on both containers")

        print("\n=== 3. Cleanup task A: log-first, must not destroy B ===")
        from miroflow.utils.sandbox_cleanup import cleanup_task_sandboxes

        artifact_ws = root / "artifacts" / "q_iso_a" / "workspace"
        artifact_ws.mkdir(parents=True, exist_ok=True)

        summary_a = cleanup_task_sandboxes(
            plan_file=root / "plan_a.json",
            output_dir=root / "out_a",
            report_path=None,
            registry_path=reg_a,
            pre_run_ids=set(),
            sid_source_files=[console_a],
            artifact_workspace=artifact_ws,
            sandbox_archive_dir=str(root / "archives"),
        )
        if sid_a not in (summary_a.get("destroyed") or []):
            _fail(f"task A sandbox not destroyed: {summary_a}")
        if sid_b in (summary_a.get("destroyed") or []):
            _fail("task B sandbox wrongly destroyed by task A cleanup")

        if not (artifact_ws / "results" / "marker.txt").exists():
            _fail("task A marker.txt not copied to artifacts")
        if (artifact_ws / "results" / "marker.txt").read_text().strip() != "q_iso_a":
            _fail("task A marker content wrong")
        _ok("task A cleanup copied only its sandbox artifacts")

        # B still alive?
        client.containers.get(sid_b).reload()
        if client.containers.get(sid_b).status != "running":
            _fail("task B container should still be running after A cleanup")
        _ok("task B container still running after A cleanup")

        print("\n=== 4. Cleanup task B ===")
        artifact_ws_b = root / "artifacts" / "q_iso_b" / "workspace"
        artifact_ws_b.mkdir(parents=True, exist_ok=True)
        summary_b = cleanup_task_sandboxes(
            plan_file=root / "plan_b.json",
            output_dir=root / "out_b",
            report_path=None,
            registry_path=reg_b,
            pre_run_ids=set(),
            sid_source_files=[console_b],
            artifact_workspace=artifact_ws_b,
            sandbox_archive_dir=str(root / "archives"),
        )
        if sid_b not in (summary_b.get("destroyed") or []):
            _fail(f"task B sandbox not destroyed: {summary_b}")
        _ok("task B cleanup OK")
        created.clear()

        print("\nALL ISOLATION SMOKE TESTS PASSED ✓")
    except docker.errors.DockerException as exc:
        print(f"\n[SKIP] Docker not available: {exc}")
        print("Run unit tests instead: uv run pytest tests/utils/test_sandbox_task_isolation.py -q")
        sys.exit(0)
    finally:
        if created:
            sb = importlib.import_module("miroflow.tool.mcp_servers.code_sandbox_docker")
            for sid in created:
                with asyncio.Runner() as runner:
                    runner.run(sb._destroy_sandbox(sid, reason="isolation_smoke_finally"))
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
