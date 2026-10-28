from __future__ import annotations
from typing import Any
from eulerflow.tool_protocol.base import (
    TOOL_PROTOCOL_CODEC_SESSION_KEY,
    ToolProtocolCodec,
    ValidationPolicy,
)
from eulerflow.tool_protocol.legacy_mcp_xml import LegacyMcpXmlCodec


def build_tool_protocol_codec(configured: Any = None) -> ToolProtocolCodec:
    normalized = "" if configured is None else str(configured).strip()
    if normalized in ("", "legacy_mcp_xml"):
        return LegacyMcpXmlCodec()
    raise ValueError(f"unknown tool_protocol: {normalized!r}")


__all__ = [
    "LegacyMcpXmlCodec",
    "TOOL_PROTOCOL_CODEC_SESSION_KEY",
    "ToolProtocolCodec",
    "ValidationPolicy",
    "build_tool_protocol_codec",
]
