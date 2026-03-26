"""统一 LLM 抽象层。

支持 OpenAI 兼容 API 的第三方服务，以及测试用 Mock 实现。
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from abc import ABC, abstractmethod

from .config import LLMConfig

logger = logging.getLogger(__name__)


class LLMInterface(ABC):
    """统一 LLM 调用接口。"""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """发送 prompt 到 LLM，返回生成的文本。"""

    @abstractmethod
    def generate_json(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        """发送 prompt 到 LLM，返回结构化 JSON。内部处理解析和重试。"""


# ── 预留接口 ─────────────────────────────────────────────


class EmbeddingReranker(ABC):
    """Embedding 重排序接口（预留）。"""

    @abstractmethod
    def encode(self, texts: list[str]) -> list[list[float]]:
        """将文本列表编码为 embedding 向量。"""

    @abstractmethod
    def rerank(
        self, query: str, documents: list[str], top_k: int = 10
    ) -> list[tuple[int, float]]:
        """对文档列表按与 query 的相关性重排序。"""


class NoopReranker(EmbeddingReranker):
    """空实现，不做重排序。"""

    def encode(self, texts: list[str]) -> list[list[float]]:
        return [[0.0]] * len(texts)

    def rerank(
        self, query: str, documents: list[str], top_k: int = 10
    ) -> list[tuple[int, float]]:
        return [(i, 1.0) for i in range(min(top_k, len(documents)))]


class GraphRanker(ABC):
    """图排序接口（预留）。"""

    @abstractmethod
    def rank(
        self,
        adjacency: dict[str, list[str]],
        weights: dict[str, float] | None = None,
    ) -> dict[str, float]:
        """对图中节点进行排序，返回 {node_id: rank_score}。"""


class NoopRanker(GraphRanker):
    """空实现，返回均匀分数。"""

    def rank(
        self,
        adjacency: dict[str, list[str]],
        weights: dict[str, float] | None = None,
    ) -> dict[str, float]:
        n = len(adjacency)
        return {node: 1.0 / n for node in adjacency} if n > 0 else {}


# ── OpenAI 兼容实现 ──────────────────────────────────────


def _extract_json(text: str) -> dict:
    """从 LLM 响应文本中提取 JSON 对象。

    支持直接 JSON、```json 代码块、以及混合文本中的 JSON。
    """
    # 尝试直接解析
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试提取 ```json ... ``` 代码块
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass

    # 尝试找到第一个 { ... } 块
    depth = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                try:
                    return json.loads(text[start: i + 1])
                except json.JSONDecodeError:
                    start = -1

    raise ValueError(f"无法从 LLM 响应中提取 JSON:\n{text[:500]}")


class OpenAICompatibleLLM(LLMInterface):
    """OpenAI 兼容 API 实现。

    支持任何兼容 ``/v1/chat/completions`` 的第三方服务。
    使用 ``openai`` Python SDK 的 ``base_url`` 参数指向目标端点。
    """

    def __init__(
        self,
        config: LLMConfig | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        cfg = config or LLMConfig()
        self.model = model or cfg.model
        self.default_temperature = cfg.temperature
        self.default_max_tokens = cfg.max_tokens
        self.retry_count = cfg.retry_count

        resolved_base_url = base_url or cfg.base_url or os.getenv(
            "LLM_BASE_URL", "")
        # 优先使用直接配置的 api_key，再回退到环境变量
        resolved_api_key = (
            api_key
            or getattr(cfg, "api_key", "")
            or os.getenv(cfg.api_key_env, "")
        )

        if not resolved_base_url:
            raise ValueError(
                "LLM base_url 未配置。请在 LLMConfig.base_url 中指定或设置环境变量 LLM_BASE_URL。"
            )
        if not resolved_api_key:
            raise ValueError(
                f"LLM API key 未配置。请在 LLMConfig.api_key 中直接填写，或设置环境变量 {cfg.api_key_env}。"
            )

        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError(
                "需要 openai 库。请运行: pip install openai"
            )

        self._client = OpenAI(base_url=resolved_base_url,
                              api_key=resolved_api_key)

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature if temperature is not None else self.default_temperature,
            max_tokens=max_tokens or self.default_max_tokens,
        )
        return response.choices[0].message.content or ""

    def generate_json(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        temp = temperature if temperature is not None else 0.1

        for attempt in range(self.retry_count):
            try:
                raw = self.generate(
                    prompt, system_prompt=system_prompt,
                    temperature=temp, max_tokens=max_tokens,
                )
                return _extract_json(raw)
            except (ValueError, json.JSONDecodeError) as exc:
                logger.warning(
                    "JSON 解析失败 (attempt %d/%d): %s",
                    attempt + 1, self.retry_count, exc,
                )
                if attempt < self.retry_count - 1:
                    time.sleep(1)

        raise ValueError(
            f"LLM JSON 生成失败，已重试 {self.retry_count} 次。"
        )


# ── Mock 实现 ────────────────────────────────────────────


class MockLLM(LLMInterface):
    """测试用 Mock 实现，返回预定义响应。"""

    def __init__(self, responses: dict[str, str] | None = None):
        """
        Parameters
        ----------
        responses : dict, optional
            {关键词: 返回内容} 映射。
            当 prompt 中包含某个关键词时返回对应内容。
            若无匹配则返回默认 JSON。
        """
        self._responses = responses or {}
        self._call_log: list[dict] = []

    @property
    def call_log(self) -> list[dict]:
        """返回所有调用记录。"""
        return self._call_log

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        self._call_log.append({
            "method": "generate",
            "prompt": prompt,
            "system_prompt": system_prompt,
        })

        for keyword, response in self._responses.items():
            if keyword in prompt:
                return response

        # 默认返回一个主查询
        return "What are the key mechanisms and limitations of this approach?"

    def generate_json(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        self._call_log.append({
            "method": "generate_json",
            "prompt": prompt,
            "system_prompt": system_prompt,
        })

        for keyword, response in self._responses.items():
            if keyword in prompt:
                if isinstance(response, dict):
                    return response
                return _extract_json(response)

        # 默认返回空 subtasks 结构
        return {"subtasks": []}
