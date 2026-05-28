"""Load and resolve the harness tool-call contract."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


DEFAULT_TOOL_CALL_PATH = Path(__file__).with_name("tool_call.json")


def load_tool_call_config(path: str | Path = DEFAULT_TOOL_CALL_PATH) -> Dict[str, Any]:
    """Load the search/browse tool-call contract used by the agent prompt."""

    config_path = Path(path)
    return json.loads(config_path.read_text(encoding="utf-8"))


def resolve_tool(alias: str, path: str | Path = DEFAULT_TOOL_CALL_PATH) -> Dict[str, Any]:
    """Return the MCP server/tool mapping for a public tool alias."""

    config = load_tool_call_config(path)
    tools = config.get("tools", {})
    if alias not in tools:
        allowed = ", ".join(sorted(tools))
        raise KeyError(f"Unknown tool alias '{alias}'. Allowed aliases: {allowed}")
    return tools[alias]


def mcp_call_for(alias: str, arguments: Dict[str, Any], path: str | Path = DEFAULT_TOOL_CALL_PATH) -> Dict[str, Any]:
    """Build an executable MCP call dictionary from a public alias."""

    tool = resolve_tool(alias, path)
    return {
        "server_name": tool["mcp"]["server_name"],
        "tool_name": tool["mcp"]["tool_name"],
        "arguments": arguments,
    }
