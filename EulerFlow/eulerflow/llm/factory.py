# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

"""
LLM client factory module - builds LLM client instances from configuration
"""

import importlib
from pathlib import Path
from typing import Optional

from omegaconf import DictConfig, OmegaConf

from eulerflow.llm.base import LLMClientBase
from eulerflow.reliability import (
    install_reliable_llm_boundary,
    is_reliability_enabled,
)


_PROVIDER_MODULE: dict[str, str] = {
    "GPT5OpenAIClient": "eulerflow.llm.gpt5_openai",
    "GPTOpenAIClient": "eulerflow.llm.gpt_openai",
}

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


def _import_provider_class(provider_class: str):
    module_path = _PROVIDER_MODULE.get(provider_class)
    if module_path:
        module = importlib.import_module(module_path)
        return getattr(module, provider_class)
    raise ImportError(f"Unsupported provider class: {provider_class}")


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

    if cfg is None:
        return None

    if isinstance(cfg, dict):
        cfg = OmegaConf.create(cfg)

    if "_base_" in cfg:
        import os

        base_path = os.environ.get("ACTIVE_LLM_CONFIG") or cfg["_base_"]
        base_config = OmegaConf.load(_resolve_config_path(base_path))
        cfg = OmegaConf.merge(base_config, cfg)
        if "_base_" in cfg:
            del cfg["_base_"]

    provider_class = cfg.provider_class

    config = OmegaConf.create(cfg)
    config = OmegaConf.merge(config, kwargs)

    assert isinstance(config, DictConfig), "expect a dict config"

    if not isinstance(provider_class, str) or not provider_class.isidentifier():
        raise ValueError(f"Invalid provider_class: {provider_class}")

    try:
        ProviderClass = _import_provider_class(provider_class)
    except (ModuleNotFoundError, AttributeError) as e:
        raise ImportError(
            f"Could not import class '{provider_class}' from eulerflow.llm providers: {e}"
        )

    try:
        client_instance = ProviderClass(cfg=config)
    except Exception as e:
        raise RuntimeError(
            f"Failed to instantiate {provider_class}: {type(e).__name__}"
        )

    if is_reliability_enabled():
        install_reliable_llm_boundary(client_instance)

    return client_instance
