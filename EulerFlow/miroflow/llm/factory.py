# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""
LLM client factory module - builds LLM client instances from configuration
"""

import importlib
from pathlib import Path
from typing import Optional

from omegaconf import DictConfig, OmegaConf

from miroflow.llm.base import LLMClientBase

# Lazy-load only the provider module that is needed. Eagerly importing every
# provider (see llm/__init__.py history) can hang startup when optional deps
# such as anthropic block on import in some environments.
_PROVIDER_MODULE: dict[str, str] = {
    "GPT5OpenAIClient": "miroflow.llm.gpt5_openai",
    "GPTOpenAIClient": "miroflow.llm.gpt_openai",
    "UnifiedOpenAIClient": "miroflow.llm.openai_client",
    "OpenRouterClient": "miroflow.llm.openrouter",
    "MiroThinkerSGLangClient": "miroflow.llm.mirothinker_sglang",
    "MiniMaxClient": "miroflow.llm.minimax_client",
    "ClaudeAnthropicClient": "miroflow.llm.claude_anthropic",
    "ClaudeOpenRouterClient": "miroflow.llm.claude_openrouter",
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
    # Fallback: scan llm submodules without importing the full package __init__
    package_dir = Path(__file__).resolve().parent
    for module_info in sorted(package_dir.glob("*.py")):
        stem = module_info.stem
        if stem in {"__init__", "base", "factory", "util"}:
            continue
        module = importlib.import_module(f"miroflow.llm.{stem}")
        if hasattr(module, provider_class):
            return getattr(module, provider_class)
    raise ImportError(f"Could not find provider class '{provider_class}' in miroflow.llm")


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

    provider_class = cfg.provider_class
    # Create compatible config structure
    config = OmegaConf.create(cfg)
    config = OmegaConf.merge(config, kwargs)

    assert isinstance(config, DictConfig), "expect a dict config"

    # Dynamically import the provider class from the .providers module

    # Validate provider_class is a string and a valid identifier
    if not isinstance(provider_class, str) or not provider_class.isidentifier():
        raise ValueError(f"Invalid provider_class: {provider_class}")

    try:
        ProviderClass = _import_provider_class(provider_class)
    except (ModuleNotFoundError, AttributeError) as e:
        raise ImportError(
            f"Could not import class '{provider_class}' from miroflow.llm providers: {e}"
        )

    # Instantiate the client using the imported class
    try:
        client_instance = ProviderClass(cfg=config)
    except Exception as e:
        raise RuntimeError(
            f"Failed to instantiate {provider_class}: {e}, llm config: {config} \n"
        )

    return client_instance
