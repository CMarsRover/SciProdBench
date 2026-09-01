from __future__ import annotations

from typing import Any

from miroflow.tool_protocol.base import ToolProtocolCodec, ValidationPolicy
from miroflow.utils.parsing_utils import parse_llm_response_for_tool_calls


MALFORMED_ARGUMENTS_CORRECTION = (
    "Tool call was not executed: <arguments> must contain a valid JSON object "
    'matching the tool schema. Escape embedded double quotes as \\". '
    "Re-emit the complete corrected tool-call batch, including valid sibling calls."
)
UNSUPPORTED_PROTOCOL_CORRECTION = (
    "Tool-call batch was not executed: <invoke> is unsupported. Re-emit the "
    "complete batch using supported native tool calls or <use_mcp_tool>, including "
    "valid sibling calls."
)


class LegacyMcpXmlCodec(ToolProtocolCodec):
    name = "legacy_mcp_xml"

    def parse_response(self, response_text: Any) -> tuple[list[dict], list[dict]]:
        return parse_llm_response_for_tool_calls(response_text)

    def extract_tool_calls(
        self,
        llm_client: Any,
        raw_response: Any,
        response_text: Any,
    ) -> tuple[list[dict], list[dict]]:
        # Preserve every provider client's existing native/stream parsing path.
        return llm_client.extract_tool_calls_info(raw_response, response_text)

    def validation_policy(
        self, bad_calls: list[dict], retry_index: int
    ) -> ValidationPolicy:
        del retry_index
        has_unsupported_protocol = any(
            isinstance(call, dict)
            and call.get("error_code") == "UNSUPPORTED_TOOL_PROTOCOL"
            for call in bad_calls
        )
        if has_unsupported_protocol:
            return ValidationPolicy(
                retry_reason="unsupported_tool_protocol_retry",
                failure_reason="unsupported_tool_protocol_exhausted",
                correction=UNSUPPORTED_PROTOCOL_CORRECTION,
            )
        return ValidationPolicy(
            retry_reason="malformed_tool_arguments_retry",
            failure_reason="malformed_tool_arguments_exhausted",
            correction=MALFORMED_ARGUMENTS_CORRECTION,
        )
