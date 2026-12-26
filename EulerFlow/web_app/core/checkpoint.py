"""Atomic coordinator-turn checkpoints. Never deserialize executable objects."""

import json
import logging
import os
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path

from . import sandbox_prep

logger = logging.getLogger(__name__)


class Checkpoint:
    def __init__(self, root, output, sandbox):
        self.path = root / "checkpoint.zip"
        self.output = output
        self.sandbox = sandbox
        self.state = None

    def prepare(self):
        if not self.path.exists():
            return
        with zipfile.ZipFile(self.path) as archive:
            state = json.loads(archive.read("state.json"))
            if state["sandbox"] != self.sandbox:
                raise RuntimeError("恢复需要与原任务相同的沙箱配置")
            if "plan.json" in archive.namelist():
                (self.output / "plan.json").write_bytes(archive.read("plan.json"))
            if self.sandbox:
                container = os.environ["HARBOR_SANDBOX_CONTAINER"]
                user = os.environ.get("HARBOR_SANDBOX_USER", "user")
                with tempfile.TemporaryDirectory() as tmp:
                    for name in archive.namelist():
                        if name == "report.md" or name.startswith(("coding/", "results/")):
                            if ".." in Path(name).parts:
                                raise ValueError("Invalid checkpoint path")
                            archive.extract(name, tmp)
                    sandbox_prep._docker("cp", f"{tmp}/.", f"{container}:/app/")
                    sandbox_prep._docker("exec", "--user", "root", container, "chown", "-R", user, "/app")
            self.state = state

    def restore(self, middleware, session, history, agent=None):
        if self.state is None:
            return 0
        phase = self.state["phase"]
        for mw in middleware:
            if type(mw).__name__ == "SandboxAutofillMiddleware" and self.state.get("sandbox_id"):
                mw._state(session)["sandbox_id"] = self.state["sandbox_id"]
            if type(mw).__name__ == "PhaseMachineMiddleware" and phase is not None:
                target = mw._state(session)
                for key, value in phase.items():
                    if key == "phase":
                        value = type(target[key])(value)
                    elif isinstance(target.get(key), set):
                        value = set(value)
                    target[key] = value
        history[:] = self.state["history"]
        if agent is not None:
            from miroflow.agents.subtask_contract import SubtaskContract
            agent._worker_sessions = self.state.get("workers", {})
            agent._worker_session_counters = self.state.get("counters", {})
            for worker in agent._worker_sessions.values():
                if isinstance(worker.get("contract"), dict):
                    worker["contract"] = SubtaskContract(**worker["contract"])
        return self.state["turn"]

    def save(self, turn, history, middleware, session, agent=None):
        pending = self.path.with_suffix(".tmp")
        try:
            phase = next((mw._state(session) for mw in middleware
                          if type(mw).__name__ == "PhaseMachineMiddleware"), None)
            if phase is not None:
                phase = {k: sorted(v) if isinstance(v, set) else v for k, v in phase.items()}
            workers = {}
            for key, worker in getattr(agent, "_worker_sessions", {}).items():
                workers[key] = dict(worker)
                if worker.get("contract") is not None:
                    workers[key]["contract"] = asdict(worker["contract"])
            sandbox_id = next((mw._state(session).get("sandbox_id") for mw in middleware
                               if type(mw).__name__ == "SandboxAutofillMiddleware"), None)
            state = json.dumps(dict(turn=turn, history=history, phase=phase, sandbox=self.sandbox,
                                    sandbox_id=sandbox_id,
                                    workers=workers, counters=getattr(agent, "_worker_session_counters", {})),
                               ensure_ascii=False)
            with zipfile.ZipFile(pending, "w") as archive:
                archive.writestr("state.json", state)
                plan = self.output / "plan.json"
                if plan.exists():
                    archive.write(plan, "plan.json")
                if self.sandbox:
                    if not sandbox_prep.snapshot(self.output):
                        raise RuntimeError("Lost sandbox ownership")
                    with zipfile.ZipFile(self.output / "sandbox.zip") as outputs:
                        if outputs.comment:
                            raise RuntimeError("Incomplete sandbox snapshot")
                        for name in outputs.namelist():
                            archive.writestr(name, outputs.read(name))
            pending.replace(self.path)
            (self.output / "checkpoint.failed").unlink(missing_ok=True)
        except Exception:
            logger.exception("Keeping previous complete checkpoint")
            (self.output / "checkpoint.failed").touch()
        finally:
            pending.unlink(missing_ok=True)
