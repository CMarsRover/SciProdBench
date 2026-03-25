# llm_client.py
"""
统一API调用层：缓存 + 重试 + 批处理
"""

import json
import time
import hashlib
import logging
from pathlib import Path
from typing import Optional
from openai import OpenAI

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────
# 配置
# ─────────────────────────────────────────

API_CONFIG = {
    "model":       "claude-sonnet-4-20250514",
    "api_base":    "http://35.220.164.252:3888/v1",
    "api_key":     "sk-MrzXpVXZzWoqXZ1976S2ZcgZXoLFQxqS2M3Uk9O8ph1WdDmH",
    "max_retries": 3,
    "retry_delay": 2.0,      # 秒，指数退避基数
    "temperature": 0.3,
    "max_tokens":  4096,
}

CACHE_DIR = Path("llm_cache")
CACHE_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────
# 核心调用函数
# ─────────────────────────────────────────

def _cache_key(system: str, user: str, model: str) -> str:
    content = f"{model}||{system}||{user}"
    return hashlib.md5(content.encode()).hexdigest()


def _load_cache(key: str) -> Optional[str]:
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data.get("response")
        except Exception:
            return None
    return None


def _save_cache(key: str, response: str) -> None:
    path = CACHE_DIR / f"{key}.json"
    path.write_text(
        json.dumps({"response": response}, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def call_llm(
    system_prompt: str,
    user_prompt: str,
    model: str = None,
    temperature: float = None,
    max_tokens: int = None,
    use_cache: bool = True,
    parse_json: bool = False,
) -> str:
    """
    核心LLM调用函数。
    
    Args:
        system_prompt: 系统提示
        user_prompt: 用户提示
        model: 模型名称，默认使用API_CONFIG中的配置
        temperature: 温度，默认使用API_CONFIG中的配置
        max_tokens: 最大token数
        use_cache: 是否使用缓存
        parse_json: 是否尝试解析JSON并在失败时重试
    
    Returns:
        模型响应文本
    """
    model = model or API_CONFIG["model"]
    temperature = temperature if temperature is not None else API_CONFIG["temperature"]
    max_tokens = max_tokens or API_CONFIG["max_tokens"]

    # 检查缓存
    if use_cache:
        cache_key = _cache_key(system_prompt, user_prompt, model)
        cached = _load_cache(cache_key)
        if cached is not None:
            logger.debug(f"Cache hit: {cache_key[:8]}...")
            return cached

    client = OpenAI(
        api_key=API_CONFIG["api_key"],
        base_url=API_CONFIG["api_base"],
    )

    last_error = None
    for attempt in range(API_CONFIG["max_retries"]):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            result = response.choices[0].message.content.strip()

            # JSON验证（如果需要）
            if parse_json:
                try:
                    # 清理可能的markdown代码块
                    cleaned = result
                    if cleaned.startswith("```"):
                        lines = cleaned.split("\n")
                        cleaned = "\n".join(lines[1:-1])
                    json.loads(cleaned)
                    result = cleaned
                except json.JSONDecodeError as e:
                    logger.warning(f"JSON parse failed on attempt {attempt+1}: {e}")
                    if attempt < API_CONFIG["max_retries"] - 1:
                        time.sleep(API_CONFIG["retry_delay"] * (attempt + 1))
                        continue
                    # 最后一次尝试，返回原始结果
                    logger.error("JSON parse failed after all retries, returning raw")

            # 缓存结果
            if use_cache:
                _save_cache(cache_key, result)

            return result

        except Exception as e:
            last_error = e
            logger.warning(
                f"LLM call failed (attempt {attempt+1}/{API_CONFIG['max_retries']}): {e}"
            )
            if attempt < API_CONFIG["max_retries"] - 1:
                wait = API_CONFIG["retry_delay"] * (2 ** attempt)
                logger.info(f"Retrying in {wait:.1f}s...")
                time.sleep(wait)

    raise RuntimeError(
        f"LLM call failed after {API_CONFIG['max_retries']} retries: {last_error}"
    )


def call_llm_json(
    system_prompt: str,
    user_prompt: str,
    default: dict = None,
    **kwargs
) -> dict:
    """
    调用LLM并解析JSON响应。
    失败时返回default（如果提供）或抛出异常。
    """
    try:
        raw = call_llm(
            system_prompt, user_prompt,
            parse_json=True, **kwargs
        )
        # 再次清理并解析
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1]).strip()
        return json.loads(cleaned)
    except Exception as e:
        logger.error(f"call_llm_json failed: {e}")
        if default is not None:
            return default
        raise