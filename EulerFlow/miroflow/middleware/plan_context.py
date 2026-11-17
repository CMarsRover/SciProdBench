# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
PlanContextMiddleware — before_llm_call hook.

Reads the current plan state and appends it to system_prompt so the LLM
always sees an up-to-date research plan without spending a tool-call turn.
"""

from __future__ import annotations

from omegaconf import DictConfig

from miroflow.middleware import register_middleware
from miroflow.middleware.base import BaseMiddleware
from miroflow.plan.schema import plan_file_path, read_plan_snapshot


@register_middleware("PlanContextMiddleware")
class PlanContextMiddleware(BaseMiddleware):
    """Inject current plan state into system_prompt before each LLM call."""

    def __init__(self, cfg: DictConfig) -> None:
        super().__init__(cfg)
        self.plan_file = plan_file_path(cfg.get("plan_file", ""))
        self.section_header = str(cfg.get("section_header", "## Current Research Plan"))

    async def before_llm_call(
        self,
        system_prompt: str,
        message_history: list,
        session: dict,
    ) -> str:
        snapshot = read_plan_snapshot(self.plan_file)
        if not snapshot:
            return system_prompt
        return system_prompt + f"\n\n{self.section_header}\n{snapshot}"
