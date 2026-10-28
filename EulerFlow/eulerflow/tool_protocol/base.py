from __future__ import annotations

from dataclasses import dataclass
from typing import Any


TOOL_PROTOCOL_CODEC_SESSION_KEY = "tool_protocol_codec"


@dataclass(frozen=True)
class ValidationPolicy:
    retry_reason: str
    failure_reason: str
    correction: str


class ToolProtocolCodec:
    """Model-facing tool-call protocol boundary."""

    name = ""
    prompt_instructions = ""
    requires_native_tools = False

    def parse_response(self, response_text: Any) -> tuple[list[dict], list[dict]]:
        raise NotImplementedError

    def extract_tool_calls(
        self,
        llm_client: Any,
        raw_response: Any,
        response_text: Any,
    ) -> tuple[list[dict], list[dict]]:
        del llm_client, raw_response
        return self.parse_response(response_text)

    def validation_policy(
        self, bad_calls: list[dict], retry_index: int
    ) -> ValidationPolicy:
        raise NotImplementedError
