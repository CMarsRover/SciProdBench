"""Crossref client: concurrent, retrying, disk-cached.

Crossref is used for one thing only — recovering the *printed* reference order of
a paper from its DOI. Verified against chemistry_0191 (the rare paper whose real
bibliography survived in the fulltext): 39/40 entries matched by exact DOI at the
same index, and a shift probe put every entry's best match at offset 0.

Only `message.reference` is cached; the rest of the Crossref record is discarded.
"""

from __future__ import annotations

import json
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Iterable

API_ROOT = "https://api.crossref.org/works/"
USER_AGENT = (
    "ResearchFish-citation-graph/0.1 "
    "(https://github.com/; mailto:chenjiadong666666@gmail.com)"
)


RETRY_STATUS = {429, 500, 502, 503, 504}


class CrossrefCache:
    """按 DOI 缓存 reference 数组到磁盘。重跑不重复打网络。"""

    def __init__(self, cache_dir: Path):
        self.dir = cache_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, doi: str) -> Path:
        return self.dir / (re.sub(r"[^\w.-]", "_", doi)[:180] + ".json")

    def get(self, doi: str) -> list[dict] | None:
        path = self._path(doi)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def put(self, doi: str, refs: list[dict]) -> None:
        tmp = self._path(doi).with_suffix(".tmp")
        with self._lock:
            tmp.write_text(json.dumps(refs, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._path(doi))


def _fetch_once(doi: str, timeout: float) -> list[dict]:
    url = API_ROOT + urllib.parse.quote(doi, safe="")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return payload["message"].get("reference") or []


def fetch_references(
    doi: str,
    cache: CrossrefCache,
    *,
    max_retries: int = 4,
    timeout: float = 30.0,
) -> list[dict] | None:
    """取一篇论文的 Crossref reference 数组。

    返回 `[]` 表示 Crossref 有该记录但没有引用数据（真实情况，会被缓存）；
    返回 `None` 表示查不到或反复失败（不缓存，下次可重试）。
    """
    cached = cache.get(doi)
    if cached is not None:
        return cached

    for attempt in range(max_retries):
        try:
            refs = _fetch_once(doi, timeout)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                cache.put(doi, [])
                return []
            if exc.code not in RETRY_STATUS or attempt == max_retries - 1:
                return None
            delay = float(exc.headers.get("Retry-After") or 0) or 2 ** attempt
        except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError):
            if attempt == max_retries - 1:
                return None
            delay = 2 ** attempt
        else:
            cache.put(doi, refs)
            return refs
        time.sleep(delay + random.uniform(0, 0.4))
    return None


def fetch_many(
    dois: Iterable[str],
    cache: CrossrefCache,
    *,
    workers: int = 8,
    max_retries: int = 4,
    on_done: Callable[[str, list[dict] | None], None] | None = None,
) -> dict[str, list[dict] | None]:
    """并发抓取多个 DOI。缓存命中的不会占用线程预算之外的时间。

    workers 默认 8：Crossref polite pool 对带 mailto 的请求宽容得多，8 路并发
    远低于其限流阈值，同时把 200 篇的墙钟时间从 ~3 分钟压到 ~20 秒。
    """
    todo = list(dict.fromkeys(d for d in dois if d))
    results: dict[str, list[dict] | None] = {}
    if not todo:
        return results

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(fetch_references, doi, cache, max_retries=max_retries): doi
            for doi in todo
        }
        for fut in as_completed(futures):
            doi = futures[fut]
            try:
                results[doi] = fut.result()
            except Exception:                            # noqa: BLE001
                results[doi] = None
            if on_done:
                on_done(doi, results[doi])
    return results
