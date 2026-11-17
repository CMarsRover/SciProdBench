# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
Tool factory module - creates MCP server parameters from configuration

Note: Tools are dynamically discovered through the MCP protocol, not the registry
"""

import re
import os
import sys
from typing import List, Dict, Any, Optional

from mcp import StdioServerParameters
from omegaconf import DictConfig, OmegaConf


_ENV_INTERPOLATION_RE = re.compile(r"\$\{oc\.env:([^,}]+)")


def _env_to_plain_mapping(env_cfg: Any, config_path: str) -> dict[str, str]:
    """Resolve an OmegaConf env block into a plain dict for Pydantic/MCP."""
    if env_cfg is None:
        return {}

    try:
        resolved_env = OmegaConf.to_container(env_cfg, resolve=True)
    except Exception as e:
        missing_vars: list[str] = []
        if isinstance(env_cfg, DictConfig):
            unresolved_env = OmegaConf.to_container(env_cfg, resolve=False)
            for value in unresolved_env.values():
                if isinstance(value, str):
                    missing_vars.extend(_ENV_INTERPOLATION_RE.findall(value))
        missing_hint = (
            f" Missing environment variable(s): {', '.join(sorted(set(missing_vars)))}."
            if missing_vars
            else ""
        )
        raise RuntimeError(
            f"Failed to resolve env for MCP tool {config_path}.{missing_hint} "
            "Export the variable(s) in the shell that starts EulerFlow, not only in a YAML file."
        ) from e

    if not isinstance(resolved_env, dict):
        raise TypeError(f"env in {config_path} must resolve to a mapping")

    return {
        str(key): "" if value is None else str(value)
        for key, value in resolved_env.items()
    }


def _build_child_env(env_cfg: Any, config_path: str) -> dict[str, str]:
    """Build the environment for an MCP server subprocess.

    Tool YAML entries are overrides, not the whole environment. Inheriting the
    parent process keeps Docker socket settings, proxy variables, PATH, HOME,
    and user-exported API settings visible to stdio MCP servers.
    """
    env = {str(key): str(value) for key, value in os.environ.items()}
    env.update(_env_to_plain_mapping(env_cfg, config_path))
    return env


def get_mcp_server_configs_from_tool_cfg_paths(
    cfg_paths: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Create MCP server configurations from a list of tool config paths.

    Args:
        cfg_paths: List of tool configuration file paths. Returns empty list if None.

    Returns:
        List of MCP server configurations, each containing name and params.
    """
    if cfg_paths is None:
        return []

    configs = []

    # TODO: add support for SSE endpoint
    for config_path in cfg_paths:
        try:
            tool_cfg = OmegaConf.load(config_path)
            env = _build_child_env(tool_cfg.get("env", {}), config_path)
            description_override = tool_cfg.get("description_override", {})
            configs.append(
                {
                    "name": tool_cfg.get("name"),
                    "params": StdioServerParameters(
                        command=sys.executable
                        if tool_cfg["tool_command"] == "python"
                        else tool_cfg["tool_command"],
                        args=tool_cfg.get("args", []),
                        env=env,
                    ),
                    "description_override": (
                        dict(description_override) if description_override else {}
                    ),
                }
            )
        except Exception as e:
            raise RuntimeError(
                f"Error creating MCP server parameters for tool {config_path}: {e}"
            )

    return configs
