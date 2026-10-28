"""原子写 JSON：先写同目录下的 .tmp 文件，再 os.replace 落位。

避免进程被硬杀（崩溃/taskkill /F/断电）时，直接 write_text()/json.dump()
留下截断的半成品文件——那种文件 exists() 和 size>10 都能通过，
resume 逻辑（_file_ok）会把它误判为"已完成"而跳过。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def atomic_write_json(path: Path, data: Any, *, indent: int = 2) -> None:
    path = Path(path)
    tmp_path = path.with_name(path.name + ".tmp")
    tmp_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=indent), encoding="utf-8"
    )
    os.replace(tmp_path, path)
