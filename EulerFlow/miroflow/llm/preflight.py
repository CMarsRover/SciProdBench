# SPDX-FileCopyrightText: 2025 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Fast local checks for LLM HTTP endpoints."""

from __future__ import annotations

from dataclasses import dataclass
import os
import socket
from typing import Any
from urllib.parse import urlparse


_TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class LLMEndpointCheck:
    base_url: str
    host: str
    port: int
    timeout_s: float


def _cfg_get(cfg: Any, key: str) -> Any:
    if cfg is None:
        return None
    try:
        if hasattr(cfg, "get"):
            return cfg.get(key)
    except Exception:
        pass
    return getattr(cfg, key, None)


def get_llm_base_url(llm_client: Any) -> str:
    """Return the configured HTTP base URL for an LLM client, if known."""
    cfg = getattr(llm_client, "cfg", None)
    for key in ("base_url", "openrouter_base_url"):
        value = _cfg_get(cfg, key)
        if value:
            return str(value)

    for attr in ("base_url", "openrouter_base_url"):
        value = getattr(llm_client, attr, None)
        if value:
            return str(value)

    return ""


def check_llm_endpoint(
    llm_client: Any, timeout_s: float | None = None
) -> LLMEndpointCheck | None:
    """Fail fast when an LLM endpoint host is not reachable.

    This intentionally opens only a TCP connection. It does not send API keys
    and does not require a successful HTTP response from the provider.
    """
    if os.environ.get("SKIP_LLM_PREFLIGHT", "").strip().lower() in _TRUE_VALUES:
        return None
    if os.environ.get("LLM_PREFLIGHT", "").strip().lower() not in _TRUE_VALUES:
        return None

    base_url = get_llm_base_url(llm_client)
    if not base_url:
        return None

    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    timeout = float(timeout_s or os.environ.get("LLM_PREFLIGHT_TIMEOUT", "5"))

    try:
        with socket.create_connection((parsed.hostname, port), timeout=timeout):
            pass
    except OSError as exc:
        raise RuntimeError(
            "[LLM preflight] Cannot connect to "
            f"{parsed.hostname}:{port} from base_url={base_url!r} "
            f"within {timeout:g}s: {exc}. "
            "Check OPENAI_BASE_URL/OPENROUTER_BASE_URL or set "
            "SKIP_LLM_PREFLIGHT=1 to bypass this check."
        ) from exc

    return LLMEndpointCheck(
        base_url=base_url,
        host=parsed.hostname,
        port=port,
        timeout_s=timeout,
    )
