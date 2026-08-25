"""Opt-in reliability boundary for existing LLM client implementations."""

from __future__ import annotations

import os
from functools import wraps
from typing import Any

from miroflow.reliability.executor import RetryPolicy, StepExecutor

_INSTALLED_ATTR = "_miroflow_reliable_llm_boundary_installed"


def _default_llm_policy() -> RetryPolicy:
    """Avoid multiplying provider-internal retries unless explicitly requested."""

    return RetryPolicy(
        max_attempts=int(
            os.environ.get("HARNESS_RELIABILITY_LLM_MAX_ATTEMPTS", "1")
        ),
        base_delay_s=float(
            os.environ.get("HARNESS_RELIABILITY_BASE_DELAY", "0.5")
        ),
        max_delay_s=float(
            os.environ.get("HARNESS_RELIABILITY_MAX_DELAY", "10")
        ),
    )


def _resource_name(client: Any) -> str:
    direct = getattr(client, "model_name", None)
    if direct:
        return str(direct)
    cfg = getattr(client, "cfg", None)
    configured = getattr(cfg, "model_name", None) if cfg is not None else None
    return str(configured or type(client).__name__)


def install_reliable_llm_boundary(
    client: Any,
    *,
    policy: RetryPolicy | None = None,
) -> Any:
    """Instrument ``create_message`` in place while preserving client identity."""

    if getattr(client, _INSTALLED_ATTR, False):
        return client

    original_create_message = client.create_message
    executor: StepExecutor[Any] = StepExecutor(policy=policy or _default_llm_policy())
    resource = _resource_name(client)

    @wraps(original_create_message)
    async def reliable_create_message(*args: Any, **kwargs: Any) -> Any:
        return await executor.execute(
            "llm.create_message",
            lambda: original_create_message(*args, **kwargs),
            resource=resource,
        )

    client.create_message = reliable_create_message
    setattr(client, _INSTALLED_ATTR, True)
    return client
