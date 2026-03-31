"""
CLI 入口：支持单篇处理和批量处理。

用法示例：
    # 单篇处理（Mock 模式）
    python -m sft_pipeline.module04_search_skills \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --provider mock

    # 单篇处理（Serper）
    python -m sft_pipeline.module04_search_skills \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --provider serper --top-k 10
        
        python -m sft_pipeline.module04_search_skills --input sft_pipeline/sft/10.1101_2020.05.04.075119 --provider serper --top-k 10

    # 批量处理
    python -m sft_pipeline.module04_search_skills \\
        --batch sft_pipeline/sft \\
        --provider mock
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import SearchConfig
from .engine import SearchEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="module04_search_skills",
        description="Module 04：混合检索工具链 — 将 query_tasks.json 转化为 search_results.json",
    )

    # 互斥：单篇 vs 批量
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--input",
        metavar="DIR",
        help="单篇输入目录（包含 query_tasks.json）",
    )
    mode_group.add_argument(
        "--batch",
        metavar="ROOT_DIR",
        help="批量处理根目录（遍历所有子目录中的 query_tasks.json）",
    )

    parser.add_argument(
        "--output",
        metavar="PATH",
        default=None,
        help="输出文件路径（仅单篇模式有效；默认写到 input 目录下的 search_results.json）",
    )
    parser.add_argument(
        "--provider",
        choices=["serper", "tavily", "mock"],
        default="serper",
        help="搜索提供商（默认：serper）",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        metavar="N",
        help="每次搜索返回结果数（默认：10）",
    )
    parser.add_argument(
        "--interval-ms",
        type=int,
        default=200,
        metavar="MS",
        help="请求间隔毫秒数（默认：200）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        metavar="SEC",
        help="单次请求超时秒数（默认：10）",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细日志",
    )
    return parser


def run(argv: list[str] | None = None) -> int:
    """CLI 主函数，返回退出码。"""
    parser = build_parser()
    args = parser.parse_args(argv)

    # 配置日志
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    logger = logging.getLogger(__name__)

    # 构建配置
    config = SearchConfig(
        provider=args.provider,
        top_k=args.top_k,
        request_interval_ms=args.interval_ms,
        timeout_seconds=args.timeout,
    )
    engine = SearchEngine(config)

    if args.input:
        # 单篇模式
        input_dir = Path(args.input)
        output_path = Path(args.output) if args.output else None
        try:
            out = engine.search_file(input_dir, output_path)
            logger.info("✅ 完成：%s", out)
            return 0
        except Exception as exc:
            logger.error("❌ 处理失败：%s", exc)
            return 1

    else:
        # 批量模式
        root_dir = Path(args.batch)
        if not root_dir.is_dir():
            logger.error("批量根目录不存在：%s", root_dir)
            return 1

        # 查找所有 query_tasks.json
        task_files = sorted(root_dir.rglob("query_tasks.json"))
        if not task_files:
            logger.warning("未找到任何 query_tasks.json：%s", root_dir)
            return 0

        logger.info("发现 %d 个 query_tasks.json，开始批量处理...", len(task_files))
        success_count = 0
        fail_count = 0

        for task_file in task_files:
            paper_dir = task_file.parent
            try:
                out = engine.search_file(paper_dir)
                logger.info("  ✅ %s → %s", paper_dir.name, out.name)
                success_count += 1
            except Exception as exc:
                logger.error("  ❌ %s 失败：%s", paper_dir.name, exc)
                fail_count += 1

        logger.info(
            "批量处理完成：%d 成功，%d 失败（共 %d）",
            success_count, fail_count, len(task_files),
        )
        return 0 if fail_count == 0 else 1
