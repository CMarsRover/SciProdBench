from __future__ import annotations


class AgentRunFailure(RuntimeError):
    """Controlled, non-sensitive failure propagated through agent orchestration."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
