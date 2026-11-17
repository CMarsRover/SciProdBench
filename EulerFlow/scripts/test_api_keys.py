#!/usr/bin/env python3
"""Quick connectivity test for EulerFlow API keys.

Reads env vars (and optional .env in EulerFlow root), then probes:
  - OPENAI_API_KEY + OPENAI_BASE_URL (+ OPENAI_MODEL_NAME)
  - SERPER_API_KEY
  - JINA_API_KEY

Usage:
  cd env/EulerMind/EulerFlow
  python scripts/test_api_keys.py
  python scripts/test_api_keys.py --only llm
  python scripts/test_api_keys.py --api-key sk-xxx --base-url http://host/v1
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def expand_env(value: str) -> str:
    prev = None
    cur = value
    while prev != cur:
        prev = cur
        cur = os.path.expandvars(cur)
    return cur


def mask_secret(value: str, visible: int = 4) -> str:
    if not value:
        return "(empty)"
    if len(value) <= visible * 2:
        return "*" * len(value)
    return f"{value[:visible]}...{value[-visible:]}"


def http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict | None = None,
    timeout: float = 30.0,
) -> tuple[int, dict | str]:
    body = None
    req_headers = dict(headers or {})
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url=url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, raw
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(detail)
        except json.JSONDecodeError:
            parsed = detail
        return exc.code, parsed


def ok(name: str, detail: str) -> None:
    print(f"[OK]   {name}: {detail}")


def fail(name: str, detail: str) -> None:
    print(f"[FAIL] {name}: {detail}")


def test_llm(*, api_key: str, base_url: str, model: str, timeout: float) -> bool:
    print("\n== LLM (OpenAI-compatible) ==")
    print(f"  base_url : {base_url}")
    print(f"  model    : {model}")
    print(f"  api_key  : {mask_secret(api_key)}")

    if not api_key:
        fail("LLM", "OPENAI_API_KEY is empty")
        return False
    if not base_url:
        fail("LLM", "OPENAI_BASE_URL is empty")
        return False

    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "Reply with exactly: pong"}],
        "max_tokens": 64,
        "temperature": 0,
    }
    status, body = http_json(
        url,
        method="POST",
        headers={"Authorization": f"Bearer {api_key}"},
        payload=payload,
        timeout=timeout,
    )
    if status != 200:
        fail("LLM", f"HTTP {status} -> {body}")
        return False

    try:
        content = body["choices"][0]["message"]["content"]
        usage = body.get("usage", {})
    except (KeyError, IndexError, TypeError):
        fail("LLM", f"unexpected response: {body}")
        return False

    ok("LLM", f'reply={content!r}, usage={usage}')
    return True


def test_serper(*, api_key: str, base_url: str, timeout: float) -> bool:
    print("\n== Serper (Google search) ==")
    print(f"  base_url : {base_url}")
    print(f"  api_key  : {mask_secret(api_key)}")

    if not api_key:
        fail("Serper", "SERPER_API_KEY is empty")
        return False

    url = base_url.rstrip("/") + "/search"
    status, body = http_json(
        url,
        method="POST",
        headers={"X-API-KEY": api_key},
        payload={"q": "test", "num": 1},
        timeout=timeout,
    )
    if status != 200:
        fail("Serper", f"HTTP {status} -> {body}")
        return False

    organic = body.get("organic", []) if isinstance(body, dict) else []
    ok("Serper", f"returned {len(organic)} organic result(s)")
    return True


def test_jina(*, api_key: str, base_url: str, timeout: float) -> bool:
    print("\n== Jina (reader) ==")
    print(f"  base_url : {base_url}")
    print(f"  api_key  : {mask_secret(api_key)}")

    if not api_key:
        fail("Jina", "JINA_API_KEY is empty")
        return False

    url = base_url.rstrip("/") + "/https://example.com"
    status, body = http_json(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "EulerFlow/1.0 (api-key-test)",
        },
        timeout=timeout,
    )
    if status != 200:
        fail("Jina", f"HTTP {status} -> {body}")
        return False

    if isinstance(body, dict):
        title = body.get("title") or body.get("data", {}).get("title")
        ok("Jina", f"title={title!r}")
    else:
        preview = str(body)[:120].replace("\n", " ")
        ok("Jina", f"response preview={preview!r}")
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test EulerFlow API keys.")
    parser.add_argument(
        "--env-file",
        default=str(ROOT / ".env"),
        help="Path to .env file (default: EulerFlow/.env)",
    )
    parser.add_argument(
        "--only",
        choices=("all", "llm", "serper", "jina"),
        default="all",
        help="Which service(s) to test",
    )
    parser.add_argument("--api-key", default="", help="Override OPENAI_API_KEY")
    parser.add_argument("--base-url", default="", help="Override OPENAI_BASE_URL")
    parser.add_argument("--model", default="", help="Override OPENAI_MODEL_NAME")
    parser.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout seconds")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv(Path(args.env_file))

    api_key = args.api_key or expand_env(os.environ.get("OPENAI_API_KEY", ""))
    base_url = args.base_url or expand_env(os.environ.get("OPENAI_BASE_URL", ""))
    model = args.model or expand_env(os.environ.get("OPENAI_MODEL_NAME", "gpt-5.4"))
    serper_key = expand_env(os.environ.get("SERPER_API_KEY", ""))
    serper_url = expand_env(os.environ.get("SERPER_BASE_URL", "https://google.serper.dev"))
    jina_key = expand_env(os.environ.get("JINA_API_KEY", ""))
    jina_url = expand_env(os.environ.get("JINA_BASE_URL", "https://r.jina.ai"))

    print(f"Loaded env from: {args.env_file}")
    results: list[bool] = []

    if args.only in ("all", "llm"):
        results.append(
            test_llm(api_key=api_key, base_url=base_url, model=model, timeout=args.timeout)
        )
    if args.only in ("all", "serper"):
        results.append(test_serper(api_key=serper_key, base_url=serper_url, timeout=args.timeout))
    if args.only in ("all", "jina"):
        results.append(test_jina(api_key=jina_key, base_url=jina_url, timeout=args.timeout))

    print("\n== Summary ==")
    if not results:
        print("No tests selected.")
        return 1
    if all(results):
        print("All selected checks passed.")
        return 0
    print("Some checks failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
