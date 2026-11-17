# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from omegaconf import DictConfig, OmegaConf

from miroflow.middleware.base import BaseMiddleware, AfterModelResult

_REGISTRY: dict[str, type[BaseMiddleware]] = {}


def register_middleware(name: str):
    """Decorator to register a middleware class by name."""
    def decorator(cls: type[BaseMiddleware]) -> type[BaseMiddleware]:
        _REGISTRY[name] = cls
        return cls
    return decorator


def build_middleware_chain(cfg_list: list | None) -> list[BaseMiddleware]:
    """
    Build an ordered list of middleware instances from config.

    Config format (yaml):
        middleware:
          - type: PlanContextMiddleware
            plan_file: "..."
          - type: RollbackMiddleware
            max_consecutive: 3
    """
    # Lazy-import to trigger registration decorators
    import miroflow.middleware.plan_context          # noqa: F401
    import miroflow.middleware.rollback              # noqa: F401
    import miroflow.middleware.duplicate_detection   # noqa: F401
    import miroflow.middleware.result_truncation     # noqa: F401
    import miroflow.middleware.metrics               # noqa: F401
    import miroflow.middleware.parallel_worker       # noqa: F401
    import miroflow.middleware.stall_guard           # noqa: F401
    import miroflow.middleware.quota_guard           # noqa: F401
    import miroflow.middleware.sandbox_autofill      # noqa: F401
    import miroflow.middleware.phase_machine         # noqa: F401
    import miroflow.middleware.turn_clock            # noqa: F401

    if not cfg_list:
        return []

    chain: list[BaseMiddleware] = []
    for item in cfg_list:
        if isinstance(item, dict):
            item = OmegaConf.create(item)
        mw_type = item.get("type", "")
        cls = _REGISTRY.get(mw_type)
        if cls is None:
            raise ValueError(
                f"Unknown middleware type '{mw_type}'. "
                f"Registered: {list(_REGISTRY.keys())}"
            )
        chain.append(cls(cfg=item))
    return chain


__all__ = [
    "BaseMiddleware",
    "AfterModelResult",
    "build_middleware_chain",
    "register_middleware",
]
