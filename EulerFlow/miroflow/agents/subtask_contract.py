# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Typed contract for delegating a subtask to a worker.

Without it, ``execute_subtask`` takes one free-text string and returns prose:
the plan item, the sandbox, the files to produce and the acceptance criteria
are all conventions inside that text, so the framework can check none of them.

With ``subtask_contract`` configured on the delegating agent:

  in   subtask        goal, background, operating boundaries (free text)
       plan_item_id   must exist in the current plan
       deliverables   required list (may be empty) of files the worker must
                      produce; validated and normalized before dispatch
       acceptance     criteria as strings; passed on verbatim and judged by the
                      reviewer — the framework does not evaluate them
       sandbox_id     never written by the model; SandboxAutofillMiddleware
                      (``worker_servers``) puts the run's sandbox into the call

  out  status         completed | reached_limit | failed | aborted | rejected
       missing        deliverables that do not exist (or are empty) afterwards

An invalid contract is rejected before any worker runs. After a worker finishes,
the framework checks the deliverables itself; if some are missing it sends the
list back to the *same* worker (same conversation) up to ``auto_resume`` times,
so a mechanical miss costs the coordinator neither a review nor a revision call.
What is still missing afterwards is reported to the coordinator as a fact.

Configuration (on the delegating agent):
  subtask_contract:
    workdir: /app                 # relative deliverable paths resolve against it
    roots: [/app, /workspace]     # deliverables must live under one of these
    check: harbor                 # harbor | local | none — how existence is checked
    auto_resume: 1                # times a worker is re-prompted about missing files
    require_sandbox: [compute-worker]   # workers that cannot run without a sandbox
"""

from __future__ import annotations

import asyncio
import os
import posixpath
from dataclasses import dataclass, field
from typing import Any

from miroflow.plan.schema import load_plan


@dataclass
class ContractConfig:
    workdir: str = "/"
    roots: list[str] = field(default_factory=list)
    check: str = "none"
    auto_resume: int = 1
    require_sandbox: list[str] = field(default_factory=list)

    @classmethod
    def from_cfg(cls, cfg: Any) -> "ContractConfig | None":
        """None when the delegating agent has no ``subtask_contract`` block."""
        if cfg is None:
            return None
        return cls(
            workdir=posixpath.normpath(str(cfg.get("workdir", "/"))),
            roots=[posixpath.normpath(str(r)) for r in (cfg.get("roots", None) or [])],
            check=str(cfg.get("check", "none")),
            auto_resume=int(cfg.get("auto_resume", 1)),
            require_sandbox=[str(s) for s in (cfg.get("require_sandbox", None) or [])],
        )


@dataclass
class SubtaskContract:
    subtask: str
    plan_item_id: str
    deliverables: list[str]
    acceptance: list[str]
    sandbox_id: str = ""


def tool_definition(config: ContractConfig) -> dict:
    """The ``execute_subtask`` tool as the delegating model sees it."""
    where = f"absolute, or relative to {config.workdir}"
    if config.roots:
        where += f"; must be under {' or '.join(config.roots)}"
    return dict(
        name="execute_subtask",
        description=(
            "Delegate one subtask to this worker agent and get back its report. "
            "The worker starts with no knowledge of the conversation: `subtask` must "
            "carry the goal, the relevant background and the operating boundaries. "
            "The framework passes the sandbox to the worker and, when the worker "
            "finishes, checks every deliverable itself: a worker that leaves files "
            "missing is sent back to produce them before you see the report, and the "
            "report starts with a [subtask_result] block stating the outcome. "
            "\nArgs: "
            "\n\tsubtask: goal, background and boundaries of the work. "
            "\n\tplan_item_id: id of the top-level plan item this call serves. "
            f"\n\tdeliverables: files the worker must produce ({where}). Use the exact "
            "names the task requires. Pass [] when the result is the report itself. "
            "\n\tacceptance: criteria the result will be reviewed against, one per entry. "
            "\nReturns: \n\tthe outcome block followed by the worker's report. "
        ),
        schema={
            "type": "object",
            "properties": {
                "subtask": {"title": "Subtask", "type": "string"},
                "plan_item_id": {"title": "Plan Item Id", "type": "string"},
                "deliverables": {"title": "Deliverables", "type": "array", "items": {"type": "string"}},
                "acceptance": {"title": "Acceptance", "type": "array", "items": {"type": "string"}},
            },
            "required": ["subtask", "plan_item_id", "deliverables"],
            "title": "execute_subtaskArguments",
        },
    )


def _normalize_path(raw: Any, config: ContractConfig) -> tuple[str | None, str | None]:
    """Return (absolute normalized path, problem)."""
    if not isinstance(raw, str) or not raw.strip():
        return None, f"deliverable {raw!r} is not a file path"
    text = raw.strip()
    if text.endswith("/"):
        return None, f"deliverable '{text}' is a directory; name the file"
    path = posixpath.normpath(posixpath.join(config.workdir, text))
    if config.roots and not any(path == r or path.startswith(r.rstrip("/") + "/") for r in config.roots):
        return None, (
            f"deliverable '{text}' resolves to '{path}', outside {' / '.join(config.roots)} "
            f"(relative paths resolve against {config.workdir})"
        )
    return path, None


def parse(
    arguments: Any, config: ContractConfig, server_name: str, plan_file: str = ""
) -> tuple[SubtaskContract | None, list[str]]:
    """Validate ``execute_subtask`` arguments. Returns (contract, problems)."""
    if not isinstance(arguments, dict):
        return None, ["arguments must be an object with subtask, plan_item_id and deliverables"]
    problems: list[str] = []

    subtask = arguments.get("subtask")
    if not isinstance(subtask, str) or not subtask.strip():
        problems.append("`subtask` is required and must be non-empty text")

    plan_item_id = str(arguments.get("plan_item_id", "") or "").strip()
    if not plan_item_id:
        problems.append("`plan_item_id` is required")
    elif plan_file:
        known = [str(i.get("id")) for i in load_plan(plan_file).get("items", []) if not i.get("parent_id")]
        if plan_item_id not in known:
            problems.append(
                f"`plan_item_id` '{plan_item_id}' is not a top-level item of the current plan "
                f"(items: {', '.join(known) or 'none'})"
            )

    deliverables: list[str] = []
    raw_deliverables = arguments.get("deliverables")
    if not isinstance(raw_deliverables, list):
        problems.append("`deliverables` is required and must be a list of file paths (use [] for none)")
    else:
        for raw in raw_deliverables:
            path, problem = _normalize_path(raw, config)
            if problem:
                problems.append(problem)
            elif path not in deliverables:
                deliverables.append(path)

    acceptance = arguments.get("acceptance") or []
    if not isinstance(acceptance, list) or not all(isinstance(a, str) for a in acceptance):
        problems.append("`acceptance` must be a list of strings")
        acceptance = []

    sandbox_id = str(arguments.get("sandbox_id", "") or "").strip()
    if server_name in config.require_sandbox and not sandbox_id:
        problems.append(f"{server_name} needs a sandbox and none exists yet; create it first")

    if problems:
        return None, problems
    return SubtaskContract(subtask.strip(), plan_item_id, deliverables, list(acceptance), sandbox_id), []


def render_task(contract: SubtaskContract) -> str:
    """The task description the worker receives."""
    parts = [contract.subtask, f"Plan item ID: {contract.plan_item_id}"]
    if contract.sandbox_id:
        parts.append(f"sandbox_id={contract.sandbox_id}")
    if contract.deliverables:
        parts.append(
            "Deliverables — fixed paths, do not rename, merge or substitute them. The "
            "framework checks that each file exists and is non-empty when you finish:\n"
            + "\n".join(f"- {p}" for p in contract.deliverables)
        )
    if contract.acceptance:
        parts.append(
            "Acceptance criteria — your submission is reviewed against each one:\n"
            + "\n".join(f"- {a}" for a in contract.acceptance)
        )
    return "\n\n".join(parts)


def missing_followup(missing: list[str]) -> str:
    """What a worker is told when it finished without its deliverables."""
    return (
        "Automatic file check by the framework: your run ended, but these required "
        "deliverables are missing or empty:\n"
        + "\n".join(f"- {p}" for p in missing)
        + "\nProduce them now at exactly these paths, then give your final report "
        "again. If one truly cannot be produced, say so explicitly and why."
    )


def _missing_local(paths: list[str]) -> list[str]:
    return [p for p in paths if not (os.path.isfile(p) and os.path.getsize(p) > 0)]


def harbor_exec(argv: list[str]) -> tuple[int, str] | None:
    """Run ``argv`` inside the Harbor task container; None when it cannot be reached."""
    container_name = os.environ.get("HARBOR_SANDBOX_CONTAINER", "").strip()
    if not container_name:
        return None
    try:
        import docker

        container = docker.from_env().containers.get(container_name)
        result = container.exec_run(argv)
        return result.exit_code, result.output.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 — an unavailable check is reported, never fatal
        return None


def _missing_in_harbor(paths: list[str]) -> list[str] | None:
    script = 'for p in "$@"; do [ -s "$p" ] || echo "$p"; done'
    done = harbor_exec(["sh", "-c", script, "sh", *paths])
    if done is None or done[0] != 0:
        return None
    return [line for line in done[1].splitlines() if line]


async def missing_deliverables(paths: list[str], check: str) -> list[str] | None:
    """Deliverables that are absent or empty; None when it cannot be checked."""
    if not paths:
        return []
    if check == "local":
        return _missing_local(paths)
    if check == "harbor":
        return await asyncio.to_thread(_missing_in_harbor, paths)
    return None


def run_status(last_run_ctx: dict) -> str:
    if last_run_ctx.get("task_failed"):
        return "failed"
    if last_run_ctx.get("reached_limit"):
        return "reached_limit"
    return "completed"


def rejected(call: dict, problems: list[str]) -> dict:
    return {
        "server_name": call["server_name"],
        "tool_name": "execute_subtask",
        "result": (
            "[ERROR] Subtask rejected before dispatch — no worker was run and no "
            "budget was spent. Fix the call and issue it again:\n"
            + "\n".join(f"- {p}" for p in problems)
        ),
        "contract": {"status": "rejected"},
    }


def attach_outcome(
    result: dict, contract: SubtaskContract | None, status: str,
    missing: list[str] | None, resumes: int, review: Any = None,
) -> dict:
    """Prefix the report with the outcome block and expose it as ``result['contract']``."""
    if contract is None or not isinstance(result, dict):
        return result
    lines = ["[subtask_result]", f"status: {status}", f"plan_item_id: {contract.plan_item_id}"]
    total = len(contract.deliverables)
    if not total:
        lines.append("deliverables: none declared")
    elif missing is None:
        lines.append(f"deliverables: {total} declared, NOT verified (file check unavailable)")
    else:
        lines.append(f"deliverables: {total - len(missing)}/{total} present (checked by the framework)")
        lines += [f"missing: {p}" for p in missing]
    if resumes:
        lines.append(f"auto_resume: the worker was sent the missing list {resumes} time(s) and resumed")
    if review is not None:
        lines += review.summary_lines()
    lines.append("[/subtask_result]")
    result["contract"] = {
        "review": review.as_dict() if review is not None else None,
        "status": status,
        "plan_item_id": contract.plan_item_id,
        "deliverables": list(contract.deliverables),
        "missing": missing,
        "auto_resumes": resumes,
    }
    if isinstance(result.get("result"), str):
        result["result"] = "\n".join(lines) + "\n\n" + result["result"]
        if review is not None and review.notes_text():
            result["result"] += "\n\n" + review.notes_text()
    return result
