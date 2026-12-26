# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
LLM client factory module - builds LLM client instances from configuration
"""

from pathlib import Path
from typing import Optional

from omegaconf import DictConfig, OmegaConf

from miroflow.llm.base import LLMClientBase

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _resolve_config_path(path: str) -> str:
    candidate = Path(path)
    if candidate.is_file():
        return str(candidate)
    rooted = _PROJECT_ROOT / path
    if rooted.is_file():
        return str(rooted)
    raise FileNotFoundError(
        f"LLM config not found: {path!r} (cwd={Path.cwd()}, project_root={_PROJECT_ROOT})"
    )


def build_llm_client(
    cfg: Optional[DictConfig | dict | str],
    **kwargs,
) -> LLMClientBase:
    """
    Create LLMClientProvider from hydra configuration.
    Can accept either:
    - cfg: Traditional config with cfg.llm structure
    - llm_config: Direct LLM configuration
    """
    # assert cfg is not None, "cfg is required"

    if cfg is None:
        return None

    # Direct LLM config provided
    if isinstance(cfg, dict):
        cfg = OmegaConf.create(cfg)

    if "_base_" in cfg:
        import os

        # ACTIVE_LLM_CONFIG retargets every agent of a run to one model. An agent
        # that must keep its own model regardless (e.g. an independent reviewer
        # on a different model than the workers it reviews) sets `pin_base: true`.
        pinned = bool(cfg.get("pin_base", False))
        base_path = cfg["_base_"] if pinned else (os.environ.get("ACTIVE_LLM_CONFIG") or cfg["_base_"])
        base_config = OmegaConf.load(_resolve_config_path(base_path))
        cfg = OmegaConf.merge(base_config, cfg)
        for key in ("_base_", "pin_base"):
            if key in cfg:
                del cfg[key]

    from miroflow.llm.gpt5_openai import GPT5OpenAIClient

    config = OmegaConf.merge(cfg, kwargs)
    if config.provider_class != "GPT5OpenAIClient":
        raise ValueError("EulerFlow requires GPT5OpenAIClient and an OpenAI-compatible endpoint.")
    if config.get("use_tool_calls", True) is not True:
        raise ValueError("OpenAI function tools require use_tool_calls: true.")
    return GPT5OpenAIClient(cfg=config)
