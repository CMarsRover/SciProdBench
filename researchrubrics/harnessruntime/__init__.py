"""Harness runtime contracts and task-bundle helpers."""

from .contracts import EvalIssue, EvalReport, GraphNode, Reference, TaskBundle, VisibleContext
from .task_bundle import build_visible_context, load_task_bundle, load_task_bundle_pair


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
    "build_visible_context",
    "load_task_bundle",
    "load_task_bundle_pair",
    "run_real_agent_flow",
]
