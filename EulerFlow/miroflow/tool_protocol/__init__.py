from __future__ import annotations

from typing import Any

from miroflow.tool_protocol.base import (
    TOOL_PROTOCOL_CODEC_SESSION_KEY,
    ToolProtocolCodec,
    ValidationPolicy,
)
from miroflow.tool_protocol.eulerflow_json_v1 import (
    EulerFlowJsonV1Codec,
    EulerFlowJsonV1WithLegacyFallbackCodec,
)
from miroflow.tool_protocol.legacy_mcp_xml import LegacyMcpXmlCodec
from miroflow.tool_protocol.provider_native import ProviderNativeCodec


def build_tool_protocol_codec(configured: Any = None) -> ToolProtocolCodec:
    normalized = "" if configured is None else str(configured).strip()
    if normalized in ("", "legacy_mcp_xml"):
        return LegacyMcpXmlCodec()
    if normalized == "json_v1":
        return EulerFlowJsonV1Codec()
    if normalized == "json_v1_with_legacy_fallback":
        return EulerFlowJsonV1WithLegacyFallbackCodec()
    if normalized == "provider_native":
        return ProviderNativeCodec()
    raise ValueError(f"unknown tool_protocol: {normalized!r}")


__all__ = [
    "EulerFlowJsonV1Codec",
    "EulerFlowJsonV1WithLegacyFallbackCodec",
    "LegacyMcpXmlCodec",
    "ProviderNativeCodec",
    "TOOL_PROTOCOL_CODEC_SESSION_KEY",
    "ToolProtocolCodec",
    "ValidationPolicy",
    "build_tool_protocol_codec",
]
