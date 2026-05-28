"""Harness runtime contracts and task-bundle helpers."""

from .contracts import EvalIssue, EvalReport, GraphNode, Reference, TaskBundle, VisibleContext
from .task_bundle import build_visible_context, load_task_bundle, load_task_bundle_pair


def build_smoke_rubrics(*args, **kwargs):
    from .smoke_flow import build_smoke_rubrics as _build_smoke_rubrics

    return _build_smoke_rubrics(*args, **kwargs)


def run_smoke_flow(*args, **kwargs):
    from .smoke_flow import run_smoke_flow as _run_smoke_flow

    return _run_smoke_flow(*args, **kwargs)


def run_real_agent_flow(*args, **kwargs):
    from .llm_runtime import run_real_agent_flow as _run_real_agent_flow

    return _run_real_agent_flow(*args, **kwargs)

__all__ = [
    "EvalIssue",
    "EvalReport",
    "GraphNode",
    "Reference",
    "TaskBundle",
    "VisibleContext",
    "build_smoke_rubrics",
    "build_visible_context",
    "load_task_bundle",
    "load_task_bundle_pair",
    "run_real_agent_flow",
    "run_smoke_flow",
]
