"""Recover the verified SETI turn boundary from the pre-runner Web trace."""
import json
import os
import tempfile
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from omegaconf import OmegaConf

from miroflow.agents.subtask_contract import SubtaskContract
from miroflow.logging.task_tracer import project_events
from miroflow.middleware.phase_machine import PhaseMachineMiddleware, Phase
from miroflow.middleware.sandbox_autofill import SandboxAutofillMiddleware
from web_app.core.checkpoint import Checkpoint
from web_app.core.config import config
from web_app.core.session_manager import SessionManager


def main():
    sessions = SessionManager(config.sessions_dir)
    original = sessions.get_task("task_c64e85f7c295")
    root = Path(original.log_path)
    trace = json.loads((root / f"task_{original.id}_attempt_1_retry_0.json").read_text())
    events = trace["events"]
    assert events[-1]["seq"] == 1240 and trace["step_logs"][-1]["seq"] == 1243
    assert "phase dispatch → review (worker calls 2/4" in trace["step_logs"][-3]["msg"]
    assert "Turn 5: calling LLM" in trace["step_logs"][-2]["msg"]
    assert Path(original.file_info.absolute_file_path).is_file()
    histories = {k: v["state"]["message_history"] for k, v in project_events(events)["agent_states"].items()}
    history = histories["main_agent"][1:]
    results = {b["tool_use_id"]: b["content"] for b in history[-1]["content"]}
    workers = {}
    counters = {}
    sid = None
    for call in history[-2]["content"]:
        role = call["name"].split("__")[0]
        key = role + "#1"
        args = call["input"]
        result = results[call["id"]]
        assert key in result and "status: completed" in result
        if role == "compute-worker":
            assert args["plan_item_id"] == "0" and "independent_review: pass" in result
            sid = args["sandbox_id"]
        else:
            assert role == "agent-worker" and args["plan_item_id"] == "5"
        messages = histories[role]
        workers[key] = dict(server_name=role, subtask=args["subtask"],
                            system_prompt=messages[0]["content"][0]["text"],
                            message_history=messages[1:], contract=SubtaskContract(**args), unresolved=None)
        counters[role] = 1
    assert sid and len(workers) == 2
    agent = SimpleNamespace(_worker_sessions=workers, _worker_session_counters=counters)
    phase = PhaseMachineMiddleware(OmegaConf.create({"workers": list(counters), "revision_calls": 1}))
    sandbox = SandboxAutofillMiddleware(OmegaConf.create({"worker_servers": ["compute-worker"]}))
    session = {}
    sandbox._state(session)["sandbox_id"] = sid
    verdict = phase._framework_verdict({"review": {"status": "pass"}})
    phase._state(session).update(
        phase=Phase.REVIEW, workers_called=set(counters), worker_calls_used=2,
        transitions=["plan", "dispatch", "review"], under_review={"0", "5"},
        mechanical={"0": verdict}, verdicts={"0": verdict},
        calls_done={b["name"].replace("__", "::") for msg in history for b in msg["content"]
                    if isinstance(b, dict) and b["type"] == "tool_use"},
    )
    with ZipFile(root / "sandbox.zip") as z:
        assert len(z.namelist()) == 4 and not z.comment and z.testzip() is None
    task_id = "task_" + uuid.uuid4().hex[:12]
    target = config.sessions_dir / ".runtime" / task_id
    target.mkdir(parents=True, mode=0o700)
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        for name in ("sandbox.zip", "plan.json"):
            (out / name).write_bytes((root / name).read_bytes())
        cp = Checkpoint(target, out, True)
        with patch("web_app.core.sandbox_prep.snapshot", return_value=True):
            cp.save(4, history, [phase, sandbox], session, agent)
        with patch.dict(os.environ, HARBOR_SANDBOX_CONTAINER="offline"), patch("web_app.core.sandbox_prep._docker"):
            cp.prepare()
        restored, messages, obj = {}, [], SimpleNamespace()
        assert cp.restore([phase, sandbox], restored, messages, obj) == 4
        assert phase._state(restored)["phase"] is Phase.REVIEW
        assert sandbox._state(restored)["sandbox_id"] == sid
        assert messages == history and obj._worker_sessions == workers
    fork = original.model_dump(mode="json")
    fork.update(id=task_id, status="paused", log_path=None, previous_runs=[str(root)],
                current_turn=4, error_message=None, task_description="【SETI 评审续跑】" + original.task_description)
    sessions._write_session(task_id, fork)
    assert sessions.get_task(task_id).has_checkpoint
    print(task_id, "verified review checkpoint", len(messages), "messages,", len(workers), "workers")


if __name__ == "__main__":
    main()
