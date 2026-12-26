import asyncio
import json
from types import SimpleNamespace
import zipfile
import subprocess
import sys
import time

import pytest

from web_app.core.checkpoint import Checkpoint
from web_app.core.config import AppConfig
from web_app.core.runtime import Runtime
from web_app.core.session_manager import SessionManager


# A real detached Python interpreter with a deterministic workload in place of
# inference. Keep launch and runner in separate interpreters, including in CI.
LAUNCH = """
import sys, subprocess
from pathlib import Path
from web_app.core.config import AppConfig
from web_app.core.runtime import Runtime
from web_app.core.session_manager import SessionManager
cfg = AppConfig(sessions_dir=Path(sys.argv[1]), logs_dir=Path(sys.argv[2]))
real = subprocess.Popen
def spawn(args, **kwargs):
    return real([args[0], '-c', sys.argv[3], *args[3:]], **kwargs)
subprocess.Popen = spawn
Runtime(cfg, SessionManager(cfg.sessions_dir)).launch("task_test", resume=sys.argv[4] == "resume")
"""

WORKLOAD = """
import asyncio, sys
from web_app.core.runner import main, TaskExecutor
from web_app.core.checkpoint import Checkpoint
async def execute(self, task_id, *args):
    path = self.config.logs_dir
    path.mkdir(exist_ok=True)
    checkpoint = Checkpoint(self.session_manager.sessions_dir / ".runtime" / task_id, path, False)
    checkpoint.prepare()
    history = []
    turn = checkpoint.restore([], {}, history)
    self.session_manager.update_task(task_id, {"status": "running", "log_path": str(path)})
    if turn:
        assert history == [{"role": "user", "content": "saved"}]
        self.session_manager.update_task(task_id, {"status": "completed", "final_answer": "resumed"})
        return
    checkpoint.save(1, [{"role": "user", "content": "saved"}], [], {})
    await asyncio.sleep(12)
TaskExecutor._run_task = execute
main(*sys.argv[1:])
"""


def test_runner_survives_launcher_and_resumes(tmp_path):
    config = AppConfig(sessions_dir=tmp_path / "sessions", logs_dir=tmp_path / "logs")
    sessions = SessionManager(config.sessions_dir)
    sessions.create_task("task_test", "example", "test.yaml")

    def launch(mode):
        subprocess.run([sys.executable, "-c", LAUNCH, str(config.sessions_dir),
                        str(config.logs_dir), WORKLOAD, mode], cwd=config.project_root,
                       check=True, timeout=8)

    def wait_for(status):
        for _ in range(100):
            current = sessions.get_task("task_test")
            if current.status == status and current.has_checkpoint:
                return current
            time.sleep(0.05)
        pytest.fail((config.sessions_dir / ".runtime/task_test/runner.log").read_text())

    launch("new")
    replacement = Runtime(config, sessions)
    assert replacement.reconcile(wait_for("running")).status == "running"
    with pytest.raises(RuntimeError):
        replacement.launch("task_test")
    assert replacement.request("task_test", "pause")
    wait_for("paused")
    assert sessions.list_tasks(status="paused")[0][0].has_checkpoint
    launch("resume")
    assert wait_for("completed").final_answer == "resumed"


def test_phase_and_plan_checkpoint(tmp_path):
    from miroflow.agents.subtask_contract import SubtaskContract
    from miroflow.middleware.phase_machine import Phase, PhaseMachineMiddleware
    from omegaconf import OmegaConf

    original = tmp_path / "old"
    restored = tmp_path / "new"
    original.mkdir()
    restored.mkdir()
    (original / "plan.json").write_text('{"items":[{"id":"0"}]}')
    mw = PhaseMachineMiddleware(OmegaConf.create({"workers": ["compute-worker"]}))
    session = {}
    mw._state(session).update(phase=Phase.REVIEW, workers_called={"compute-worker"})
    checkpoint = Checkpoint(tmp_path, original, False)
    contract = SubtaskContract("fit", "1", ["metrics.csv"], ["valid metrics"])
    agent = SimpleNamespace(_worker_sessions={"compute-worker#1": {
        "contract": contract, "message_history": [{"role": "user", "content": "fit"}],
    }}, _worker_session_counters={"compute-worker": 1})
    checkpoint.save(4, [{"role": "user", "content": "tool result"}], [mw], session, agent)
    new = Checkpoint(tmp_path, restored, False)
    new.prepare()
    history, session = [], {}
    resumed = SimpleNamespace()
    assert new.restore([mw], session, history, resumed) == 4
    assert resumed._worker_sessions == agent._worker_sessions
    assert resumed._worker_session_counters == agent._worker_session_counters
    assert mw._state(session)["phase"] is Phase.REVIEW
    assert mw._state(session)["workers_called"] == {"compute-worker"}
    assert history[0]["content"] == "tool result"
    assert (original / "plan.json").read_bytes() == (restored / "plan.json").read_bytes()


def test_worker_retries_only_transient_errors(tmp_path, monkeypatch):
    from miroflow.agents.worker_retry import retry_request
    path = tmp_path / "retry.jsonl"
    monkeypatch.setenv("EULERFLOW_RETRY_LOG", str(path))
    attempts = []

    async def request():
        attempts.append(1)
        if len(attempts) == 1:
            raise TimeoutError()
        return "ok"

    async def quota():
        error = RuntimeError("payment required")
        error.status_code = 402
        raise error

    assert asyncio.run(retry_request(request, "worker", 1)) == "ok"
    with pytest.raises(RuntimeError):
        asyncio.run(retry_request(quota, "worker", 1))
    assert json.loads(path.read_text())["retry"] == 1


def test_model_cancellation_does_not_retry():
    from miroflow.llm.gpt5_openai import GPT5OpenAIClient
    from unittest.mock import AsyncMock
    completion = AsyncMock(side_effect=asyncio.CancelledError())
    client = SimpleNamespace(
        async_client=True, disable_cache_control=True, temperature=0, top_k=-1,
        min_p=0, repetition_penalty=1, model_name="offline", max_tokens=10,
        top_p=1, reasoning_effort=None, _remove_tool_result_from_messages=lambda m, _: m,
        _create_completion_with_service_tier_fallback=completion,
    )
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(GPT5OpenAIClient._create_message(
            client, "system", [{"role": "user", "content": "test"}], []
        ))
    assert completion.await_count == 1


def test_standard_request_does_not_duplicate_on_failure():
    from miroflow.llm.gpt5_openai import GPT5OpenAIClient
    from unittest.mock import AsyncMock
    create = AsyncMock(side_effect=TimeoutError())
    client = SimpleNamespace(client=SimpleNamespace(chat=SimpleNamespace(
        completions=SimpleNamespace(create=create))))
    with pytest.raises(TimeoutError):
        asyncio.run(GPT5OpenAIClient._create_completion_with_service_tier_fallback(client, {}, True))
    assert create.await_count == 1


def test_durable_cursor_and_archives(tmp_path):
    from web_app.api.routes.tasks import stream_task_events, sandbox_artifacts

    cfg = AppConfig(sessions_dir=tmp_path / "sessions", logs_dir=tmp_path)
    sessions = SessionManager(cfg.sessions_dir)
    sessions.create_task("task_test", "test", "example")
    previous = tmp_path / "previous"
    previous.mkdir()
    sessions.update_task("task_test", {"status": "completed", "log_path": str(tmp_path),
                                      "previous_runs": [str(previous)]})
    for directory in (previous, tmp_path):
        with zipfile.ZipFile(directory / "sandbox.zip", "w") as archive:
            archive.writestr("results/data.txt", directory.name)
    assert sandbox_artifacts("task_test", "results/data.txt", attempt=0,
                             session_manager=sessions).body == b"previous"
    (tmp_path / "task_task_test_attempt_1.json").write_text(json.dumps({
        "task_meta": {"task_id": "task_test"},
        "events": [{"kind": "message", "seq": i, "payload": {}} for i in (1, 2)],
    }))

    async def replay():
        response = await stream_task_events("task_test", 1, sessions, Runtime(cfg, sessions))
        return [frame async for frame in response.body_iterator]

    frames = asyncio.run(replay())
    assert "artifacts" in frames[0] and "plan" in frames[0]
    events = [frame for frame in frames if frame.startswith("event: event")]
    assert len(events) == 1 and '"seq": 2' in events[0]
    assert frames[-1].startswith("event: done")


def test_checkpoint_keeps_last_good_sandbox(tmp_path, monkeypatch):
    from web_app.core import sandbox_prep
    output = tmp_path / "run"
    output.mkdir()
    checkpoint = Checkpoint(tmp_path, output, True)
    monkeypatch.setattr(sandbox_prep, "snapshot", lambda directory: True)
    with zipfile.ZipFile(output / "sandbox.zip", "w") as archive:
        archive.writestr("coding/script.py", "print(1)")
        archive.writestr("results/table.csv", "a,b")
    checkpoint.save(1, [], [], {})
    with zipfile.ZipFile(output / "sandbox.zip", "w") as archive:
        archive.comment = b"limited"
    checkpoint.save(2, [], [], {})
    assert (output / "checkpoint.failed").exists()
    restored = {}

    def docker(*args):
        if args[0] == "cp":
            from pathlib import Path
            for name in ("coding/script.py", "results/table.csv"):
                restored[name] = (Path(args[1]) / name).read_text()

    monkeypatch.setenv("HARBOR_SANDBOX_CONTAINER", "fixture")
    monkeypatch.setattr(sandbox_prep, "_docker", docker)
    checkpoint.prepare()
    assert checkpoint.restore([], {}, []) == 1
    assert restored == {"coding/script.py": "print(1)", "results/table.csv": "a,b"}
