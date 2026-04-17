"""
fs_tools.py – 文件系统终端工具
================================
为 Agent Loop 提供类似 code agent 的文件系统操作能力：
  list_dir  : 列出目录内容（ls）
  read_file : 读取文件（cat / head / tail）
  grep      : 正则搜索文件内容（grep / rg）
  find      : 按名称模式查找文件（find / glob）
  head      : 读取文件前 N 行
  tail      : 读取文件后 N 行
  dispatch  : 统一调用入口（LLM tool-call 兼容）

所有方法返回 FsResult，content 字段即终端输出字符串，
lines 字段为按行解析后的列表，方便程序化处理。
"""
from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


# ── 结果类型 ──────────────────────────────────────────────────

@dataclass
class FsResult:
    """统一的工具调用返回值（对标终端 stdout + 元信息）。"""
    tool: str
    ok: bool
    content: str                              # 可直接注入 prompt 的文本
    lines: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def __str__(self) -> str:
        return self.content if self.ok else f"[ERROR] {self.error}"


# ── 主工具类 ──────────────────────────────────────────────────

class FileSystemTool:
    """文件系统终端工具集。

    所有路径支持字符串或 Path 对象，相对路径以 ``base_dir`` 为根。

    示例::

        fs = FileSystemTool(base_dir="ResearchFish/QaAgent/errorlogs")

        # 列出某 paper 的所有错误日志
        result = fs.list_dir("10.1101_2024.05.12.593797")

        # 搜索含 evidence 失败的日志文件名
        result = fs.find(".", "*_evid_*.md")

        # 在某目录下 grep RESOLVED 状态
        result = fs.grep("RESOLVED", "10.1101_2024.05.12.593797")

        # 读取单个日志（前 60 行）
        result = fs.head("10.1101_2024.05.12.593797/q_abc123_evid_mech.md", lines=60)

        # 统一调用入口（供 LLM tool-call）
        result = fs.dispatch("grep", pattern="evid", path=".", flags="i")
    """

    def __init__(self, base_dir: str | Path = "."):
        self.base_dir = Path(base_dir).expanduser()

    # ── 路径解析 ─────────────────────────────────────────────

    def _resolve(self, path: str | Path) -> Path:
        p = Path(path)
        if not p.is_absolute():
            p = self.base_dir / p
        return p.resolve()

    # ── list_dir ─────────────────────────────────────────────

    def list_dir(
        self,
        path: str | Path = ".",
        pattern: str = "*",
        sort_by: str = "name",   # "name" | "mtime" | "size"
        reverse: bool = False,
    ) -> FsResult:
        """列出目录内容，类似 ``ls -la``。

        Args:
            path:    目标目录（相对于 base_dir）
            pattern: glob 过滤，如 ``"*.md"``
            sort_by: 排序字段 name / mtime / size
            reverse: 倒序
        """
        target = self._resolve(path)
        if not target.exists():
            return FsResult("list_dir", False, "", error=f"路径不存在: {target}")
        if not target.is_dir():
            return FsResult("list_dir", False, "", error=f"不是目录: {target}")

        entries = sorted(
            target.glob(pattern),
            key=lambda p: (
                p.stat().st_mtime if sort_by == "mtime" else
                p.stat().st_size  if sort_by == "size"  else
                p.name.lower()
            ),
            reverse=reverse,
        )

        lines: list[str] = []
        for e in entries:
            stat = e.stat()
            kind = "D" if e.is_dir() else "F"
            size = stat.st_size
            import datetime as _dt
            mtime = _dt.datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
            lines.append(f"{kind}  {size:>10d}  {mtime}  {e.name}")

        content = f"# ls {target}\n" + "\n".join(lines) if lines else f"# ls {target}\n(空目录)"
        return FsResult(
            tool="list_dir",
            ok=True,
            content=content,
            lines=lines,
            metadata={"path": str(target), "count": len(entries)},
        )

    # ── read_file ─────────────────────────────────────────────

    def read_file(
        self,
        path: str | Path,
        offset: int = 0,
        limit: int | None = None,
    ) -> FsResult:
        """读取文件内容，支持行范围（类似 ``cat`` / ``sed -n``）。

        Args:
            path:   文件路径
            offset: 起始行（0-indexed，负值从末尾计）
            limit:  最多读取行数（None=全部）
        """
        target = self._resolve(path)
        if not target.exists():
            return FsResult("read_file", False, "", error=f"文件不存在: {target}")
        if not target.is_file():
            return FsResult("read_file", False, "", error=f"不是文件: {target}")

        all_lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        total = len(all_lines)

        # 支持负数 offset（tail 语义）
        start = offset if offset >= 0 else max(0, total + offset)
        sliced = all_lines[start:]
        if limit is not None:
            sliced = sliced[:limit]

        numbered = [f"{start + i + 1:>6}│{line}" for i, line in enumerate(sliced)]
        content = "\n".join(numbered)
        return FsResult(
            tool="read_file",
            ok=True,
            content=content,
            lines=sliced,
            metadata={
                "path": str(target),
                "total_lines": total,
                "shown_from": start + 1,
                "shown_to": start + len(sliced),
            },
        )

    # ── head / tail ───────────────────────────────────────────

    def head(self, path: str | Path, lines: int = 20) -> FsResult:
        """读取文件前 N 行（``head -n``）。"""
        r = self.read_file(path, offset=0, limit=lines)
        r.tool = "head"
        return r

    def tail(self, path: str | Path, lines: int = 20) -> FsResult:
        """读取文件后 N 行（``tail -n``）。"""
        r = self.read_file(path, offset=-lines, limit=lines)
        r.tool = "tail"
        return r

    # ── grep ─────────────────────────────────────────────────

    def grep(
        self,
        pattern: str,
        path: str | Path = ".",
        file_glob: str = "*.md",
        context_lines: int = 0,
        case_insensitive: bool = False,
        max_matches: int = 200,
    ) -> FsResult:
        """在文件/目录中搜索正则模式，类似 ``rg / grep``。

        Args:
            pattern:          正则表达式
            path:             目标文件或目录
            file_glob:        目录模式下的文件过滤（如 ``"*.md"``）
            context_lines:    匹配行前后各保留的行数（``-C``）
            case_insensitive: 是否大小写不敏感（``-i``）
            max_matches:      最大返回匹配数
        """
        target = self._resolve(path)
        flags = re.IGNORECASE if case_insensitive else 0
        try:
            rx = re.compile(pattern, flags)
        except re.error as exc:
            return FsResult("grep", False, "", error=f"无效正则: {exc}")

        if not target.exists():
            return FsResult("grep", False, "", error=f"路径不存在: {target}")

        files: list[Path] = (
            [target] if target.is_file()
            else sorted(target.rglob(file_glob))
        )

        output_blocks: list[str] = []
        match_meta: list[dict[str, Any]] = []
        total_matches = 0

        for fpath in files:
            try:
                file_lines = fpath.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue

            # 找到所有匹配行号
            hit_indices = [i for i, ln in enumerate(file_lines) if rx.search(ln)]
            if not hit_indices:
                continue

            # 合并上下文区间，避免重复输出
            regions: list[tuple[int, int]] = []
            for idx in hit_indices:
                lo = max(0, idx - context_lines)
                hi = min(len(file_lines) - 1, idx + context_lines)
                if regions and lo <= regions[-1][1] + 1:
                    regions[-1] = (regions[-1][0], max(regions[-1][1], hi))
                else:
                    regions.append((lo, hi))

            file_block_lines: list[str] = [f"==> {fpath.name} <=="]
            for lo, hi in regions:
                if lo > 0:
                    file_block_lines.append("  ---")
                for i in range(lo, hi + 1):
                    marker = ":" if rx.search(file_lines[i]) else "-"
                    file_block_lines.append(f"{i + 1:>5}{marker} {file_lines[i]}")

            output_blocks.append("\n".join(file_block_lines))
            match_meta.append({"file": str(fpath), "hits": len(hit_indices)})
            total_matches += len(hit_indices)

            if total_matches >= max_matches:
                output_blocks.append(f"[达到 max_matches={max_matches} 上限，后续结果已截断]")
                break

        content = "\n\n".join(output_blocks) if output_blocks else f"(无匹配: {pattern!r})"
        return FsResult(
            tool="grep",
            ok=True,
            content=content,
            lines=output_blocks,
            metadata={
                "pattern": pattern,
                "root": str(target),
                "total_matches": total_matches,
                "files_with_matches": len(match_meta),
                "file_details": match_meta,
            },
        )

    # ── find ─────────────────────────────────────────────────

    def find(
        self,
        root: str | Path = ".",
        name_pattern: str = "*",
        file_type: str = "f",       # "f"=文件 / "d"=目录 / "a"=全部
        sort_by: str = "mtime",     # "name" | "mtime" | "size"
        reverse: bool = True,
        max_results: int = 50,
    ) -> FsResult:
        """查找文件/目录，类似 ``find / glob``。

        Args:
            root:         搜索根目录
            name_pattern: 文件名 glob 模式（如 ``"*_evid_*.md"``）
            file_type:    "f"=只查文件 / "d"=只查目录 / "a"=全部
            sort_by:      排序字段
            reverse:      是否倒序（默认 True，最新的在前）
            max_results:  最大返回数量
        """
        target = self._resolve(root)
        if not target.exists():
            return FsResult("find", False, "", error=f"路径不存在: {target}")

        all_hits: list[Path] = []
        for p in target.rglob("*"):
            if not fnmatch.fnmatch(p.name, name_pattern):
                continue
            if file_type == "f" and not p.is_file():
                continue
            if file_type == "d" and not p.is_dir():
                continue
            all_hits.append(p)

        all_hits.sort(
            key=lambda p: (
                p.stat().st_mtime if sort_by == "mtime" else
                p.stat().st_size  if sort_by == "size"  else
                p.name.lower()
            ),
            reverse=reverse,
        )
        all_hits = all_hits[:max_results]

        lines = [str(p.relative_to(self.base_dir) if p.is_relative_to(self.base_dir) else p)
                 for p in all_hits]
        content = "\n".join(lines) if lines else f"(未找到: {name_pattern!r})"
        return FsResult(
            tool="find",
            ok=True,
            content=content,
            lines=lines,
            metadata={"root": str(target), "count": len(all_hits)},
        )

    # ── dispatch（LLM tool-call 统一入口）────────────────────

    _TOOL_ALIASES: dict[str, str] = {
        "ls":        "list_dir",
        "cat":       "read_file",
        "rg":        "grep",
        "glob":      "find",
    }

    def dispatch(self, tool_name: str, **kwargs: Any) -> FsResult:
        """统一调用入口，供 LLM 生成的 tool-call JSON 使用。

        支持的 tool_name::

            list_dir / ls
            read_file / cat
            head
            tail
            grep / rg
            find / glob

        示例::

            fs.dispatch("grep", pattern="evid", path=".", file_glob="*.md", context_lines=2)
            fs.dispatch("find", root=".", name_pattern="*_mech_*.md")
            fs.dispatch("head", path="paper_id/q_abc_evid.md", lines=40)
        """
        name = self._TOOL_ALIASES.get(tool_name, tool_name)
        method = getattr(self, name, None)
        if method is None:
            available = list(self._TOOL_ALIASES.keys()) + ["list_dir", "read_file", "head", "tail", "grep", "find"]
            return FsResult(
                tool_name,
                False,
                "",
                error=f"未知工具 {tool_name!r}，可用: {available}",
            )
        try:
            return method(**kwargs)
        except TypeError as exc:
            return FsResult(tool_name, False, "", error=f"参数错误: {exc}")
