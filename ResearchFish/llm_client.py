"""共享 LLM 调用客户端 — 统一 Stage0/Stage1 的网络故障重试逻辑。"""


from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from llm_pricing import record_usage

_RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}
_NON_RETRYABLE_HTTP_CODES = {400, 401, 403, 404}


class ContentFilterError(RuntimeError):
    """LLM 端点因内容过滤拦截了响应（确定性失败，不重试）。"""

    def __init__(self, finish_reason: str = "content_filter"):
        super().__init__(f"LLM response blocked by content filter (finish_reason={finish_reason})")
        self.finish_reason = finish_reason


@dataclass
class LLMResult:
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    finish_reason: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    usage: dict[str, Any] | None = None
    cost_usd: float | None = None


def _auto_timeout(max_tokens: int, base: float) -> float:
    """按 max_tokens 缩放超时时间，避免大生成量硬超时。"""
    if max_tokens <= 4096:
        return max(base, 90.0)
    if max_tokens <= 8192:
        return max(base, 150.0)
    if max_tokens <= 12000:
        return max(base, 240.0)
    if max_tokens <= 20000:
        return max(base, 360.0)
    return max(base, 480.0)


def call_llm(
    *,
    api_key: str,
    api_base_url: str,
    model_name: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str | dict[str, Any] | None = None,
    response_format: dict[str, Any] | None = None,
    temperature: float = 0.2,
    max_tokens: int = 8192,
    retries: int = 5,
    timeout_seconds: float = 120.0,
) -> LLMResult:
    """调用 OpenAI 兼容端点，带硬 wall-clock 超时 + 指数退避重试。

    retries=5 表示最多 1 次初始请求 + 5 次重试。只对瞬时错误
    （超时、429、5xx、连接被重置）重试；400/401/403/404 立即抛出不重试。
    """
    import concurrent.futures as _cf

    effective_timeout = _auto_timeout(max_tokens, timeout_seconds)
    base_url = (api_base_url or "https://api.openai.com/v1").rstrip("/")
    url = f"{base_url}/chat/completions"

    payload: dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if tools is not None:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice
    if response_format is not None:
        payload["response_format"] = response_format

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    def _do_post() -> httpx.Response:
        return httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=httpx.Timeout(
                effective_timeout, connect=10, read=effective_timeout, write=30, pool=10
            ),
            trust_env=False,
        )

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:


            with _cf.ThreadPoolExecutor(max_workers=1) as pool:
                fut = pool.submit(_do_post)
                try:
                    response = fut.result(timeout=effective_timeout)
                except _cf.TimeoutError:
                    raise httpx.TimeoutException(f"wall-clock timeout after {effective_timeout}s")

            if response.status_code in _NON_RETRYABLE_HTTP_CODES:
                response.raise_for_status()
            response.raise_for_status()

            data = response.json()
            choice = data["choices"][0]
            message = choice.get("message", {})
            content = message.get("content") or ""
            finish_reason = choice.get("finish_reason")
            tool_calls = message.get("tool_calls")

            if finish_reason == "content_filter" and not content.strip() and not tool_calls:
                raise ContentFilterError(finish_reason="content_filter")

            usage = data.get("usage")
            try:
                cost_usd = record_usage(model_name, usage)
            except Exception:  # noqa: BLE001 — 计费统计绝不能打断真实调用
                cost_usd = None

            return LLMResult(
                content=content, tool_calls=tool_calls, finish_reason=finish_reason, raw=data,
                usage=usage, cost_usd=cost_usd,
            )
        except ContentFilterError:
            raise
        except httpx.HTTPStatusError as exc:
            last_error = exc
            if exc.response.status_code not in _RETRYABLE_HTTP_CODES:
                raise
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
            last_error = exc
        except Exception as exc:
            last_error = exc

        if attempt >= retries:
            break
        wait = min(2 ** (attempt + 1) + random.uniform(0, 1), 30.0)
        time.sleep(wait)

    raise last_error or RuntimeError("call_llm failed")


def call_anthropic_messages(
    *,
    api_key: str,
    payload: dict[str, Any],
    endpoint: str = "https://api.anthropic.com/v1/messages",
    retries: int = 5,
    timeout_seconds: float = 60.0,
) -> dict[str, Any]:
    """调用 Anthropic 原生 Messages API（/v1/messages，非 OpenAI 兼容形状）。

    同款硬 wall-clock 超时 + 指数退避重试骨架，供直接打 Anthropic 端点的
    调用点（如 citation_graph_builder_v2.py）复用，payload 形状（system 顶层字段、
    messages 不含 system role）由调用方自己拼好传入，本函数只负责传输层健壮性。
    """
    import concurrent.futures as _cf

    effective_timeout = _auto_timeout(payload.get("max_tokens", 4096), timeout_seconds)
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    def _do_post() -> httpx.Response:
        return httpx.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=httpx.Timeout(
                effective_timeout, connect=10, read=effective_timeout, write=30, pool=10
            ),
            trust_env=False,
        )

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with _cf.ThreadPoolExecutor(max_workers=1) as pool:
                fut = pool.submit(_do_post)
                try:
                    response = fut.result(timeout=effective_timeout)
                except _cf.TimeoutError:
                    raise httpx.TimeoutException(f"wall-clock timeout after {effective_timeout}s")

            if response.status_code in _NON_RETRYABLE_HTTP_CODES:
                response.raise_for_status()
            response.raise_for_status()
            data = response.json()
            try:
                record_usage(payload.get("model", "unknown"), data.get("usage"))
            except Exception:  # noqa: BLE001 — 计费统计绝不能打断真实调用
                pass
            return data
        except httpx.HTTPStatusError as exc:
            last_error = exc
            if exc.response.status_code not in _RETRYABLE_HTTP_CODES:
                raise
        except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
            last_error = exc
        except Exception as exc:  # noqa: BLE001
            last_error = exc

        if attempt >= retries:
            break
        wait = min(2 ** (attempt + 1) + random.uniform(0, 1), 30.0)
        time.sleep(wait)

    raise last_error or RuntimeError("call_anthropic_messages failed")
