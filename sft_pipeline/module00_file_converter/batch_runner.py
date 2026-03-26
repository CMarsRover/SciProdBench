"""
batch_runner.py – CLI 入口：单篇或批量转换。

用法：
    # 单篇
    python -m sft_pipeline.module00_file_converter.batch_runner \
        --paper_id 10.1101_2020.05.04.075119

    # 批量（扫描 output_align/ 所有子目录）
    python -m sft_pipeline.module00_file_converter.batch_runner --batch

    # 指定基础目录 / 输出目录
    python -m sft_pipeline.module00_file_converter.batch_runner \
        --batch --base_dir /data/project --out_dir sft_pipeline/sft
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from sft_pipeline.module00_file_converter.converter import FileConverter

logger = logging.getLogger("module00")


def _setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )


def main(argv: list | None = None):
    parser = argparse.ArgumentParser(
        description="Module 00 – File Converter: 将源文件合并为统一 AnchorBundle",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--paper_id",
        type=str,
        help="转换单篇论文（指定 paper_id）",
    )
    group.add_argument(
        "--batch",
        action="store_true",
        help="批量转换（扫描 output_align/ 所有子目录）",
    )
    parser.add_argument(
        "--base_dir",
        type=str,
        default=".",
        help="项目根目录（包含 output_align/ 和 output_graphs/），默认当前目录",
    )
    parser.add_argument(
        "--out_dir",
        type=str,
        default="sft_pipeline/sft",
        help="输出目录，默认 sft_pipeline/sft",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="打印 DEBUG 日志",
    )

    args = parser.parse_args(argv)
    _setup_logging(args.verbose)

    base_dir = Path(args.base_dir).resolve()
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = base_dir / out_dir

    converter = FileConverter(base_dir)

    if args.paper_id:
        _run_single(converter, args.paper_id, out_dir)
    else:
        _run_batch(converter, out_dir)


def _run_single(converter: FileConverter, paper_id: str, out_dir: Path):
    status, report = converter.run(paper_id, out_dir)
    _print_result(paper_id, status, report)


def _run_batch(converter: FileConverter, out_dir: Path):
    paper_ids = converter.discover_paper_ids()
    if not paper_ids:
        logger.error("No paper directories found under %s", converter.align_root)
        sys.exit(1)

    logger.info("Found %d paper(s) to convert", len(paper_ids))

    counts = {"OK": 0, "WARNING": 0, "SKIPPED": 0, "ERROR": 0}

    for pid in paper_ids:
        status, report = converter.run(pid, out_dir)
        _print_result(pid, status, report)
        counts[status] = counts.get(status, 0) + 1

    # 摘要
    print("─" * 60)
    parts = []
    for s in ("OK", "WARNING", "SKIPPED", "ERROR"):
        if counts[s]:
            parts.append(f"{counts[s]} {s}")
    print(f"Total: {' | '.join(parts)}  (of {len(paper_ids)})")


def _print_result(paper_id: str, status: str, report):
    """格式化打印单条转换结果。"""
    tag = {
        "OK": "\033[92m[OK]\033[0m",
        "WARNING": "\033[93m[WARNING]\033[0m",
        "SKIPPED": "\033[90m[SKIPPED]\033[0m",
        "ERROR": "\033[91m[ERROR]\033[0m",
    }.get(status, f"[{status}]")

    msg = f"  {tag:20s} {paper_id}"

    if report.warnings:
        msg += f"  ({'; '.join(report.warnings)})"
    if report.errors:
        msg += f"  !! {'; '.join(report.errors)}"

    print(msg)


if __name__ == "__main__":
    main()
