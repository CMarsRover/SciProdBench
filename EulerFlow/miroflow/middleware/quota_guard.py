# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
QuotaGuardMiddleware — after_tool_call hook.

Search tools (jina / serper) signal an exhausted quota/balance by returning an
error string in the tool result rather than raising — so the agent just keeps
going and burns the rest of the batch. This middleware inspects every tool
result and, when it looks like a quota/balance exhaustion (not a transient
error or auth failure), raises ``QuotaExhaustedError``. That propagates out of
``agent.run`` (the middleware loop in iterative_agent_with_rollback has no
try/except around it) and is turned into a batch-level stop by run_eval_batch.

Model-side balance exhaustion is detected at the LLM client layer
(gpt5_openai.is_quota_error), since the hook timing can't reach exceptions
raised inside the LLM call itself.
"""

from __future__ import annotations

from omegaconf import DictConfig

from miroflow.llm.base import QuotaExhaustedError, is_quota_error
from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware


def _tool_source(call: dict) -> str:
    """Best-effort tool name for the QuotaExhaustedError source field."""
    server = (call or {}).get("server_name") or ""
    if "jina" in server.lower():
        return "jina"
    if "serper" in server.lower():
        return "serper"
    return server or "tool"


@register_middleware("QuotaGuardMiddleware")
class QuotaGuardMiddleware(BaseMiddleware):
    """Stop the run when a tool result indicates an exhausted quota/balance."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        # Allow disabling without removing from the chain (e.g. ablation runs).
        self.enabled: bool = bool(cfg.get("enabled", True))

    async def after_tool_call(
        self,
        call: dict,
        result: dict,
        session: dict,
    ) -> dict:
        if not self.enabled:
            return result
        text = result.get("result") if isinstance(result, dict) else None
        if isinstance(text, str) and is_quota_error(text):
            raise QuotaExhaustedError(_tool_source(call), text[:300])
        return result
