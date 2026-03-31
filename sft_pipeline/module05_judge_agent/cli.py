"""
CLI 入口：支持单篇处理和批量处理。

用法示例：
    # 单篇处理（Mock 模式）
    python -m sft_pipeline.module05_judge_agent \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --mock

    # 单篇处理（真实 API）
    python -m sft_pipeline.module05_judge_agent \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --extra-hits 3

    # 批量处理
    python -m sft_pipeline.module05_judge_agent \\
        --batch sft_pipeline/sft \\
        --extra-hits 3 --mock

    # 自定义 abstract 召回方法
    python -m sft_pipeline.module05_judge_agent \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --fetch-methods pubmed openalex
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import JudgeConfig
from .engine import JudgeEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="module05_judge_agent",
        description=(
            "Module 05：动态判定与守门智能体 — "
            "将 search_results.json + enriched_bundle.json 融合为 judged_results.json"
        ),
    )

    # 互斥：单篇 vs 批量
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--input",
        metavar="DIR",
        help="单篇输入目录（包含 search_results.json 和 enriched_bundle.json）",
    )
    mode_group.add_argument(
        "--batch",
        metavar="ROOT_DIR",
        help="批量处理根目录（遍历所有子目录中的 search_results.json）",
    )

    parser.add_argument(
        "--output",
        metavar="PATH",
        default=None,
        help="输出文件路径（仅单篇模式有效；默认写到 input 目录下的 judged_results.json）",
    )
    parser.add_argument(
        "--extra-hits",
        type=int,
        default=3,
        metavar="N",
        help="每个 subtask 额外收集的搜索结果数量（默认 3）",
    )
    parser.add_argument(
        "--title-sim",
        type=float,
        default=0.75,
        metavar="THRESHOLD",
        help="标题相似度命中阈值（默认 0.75）",
    )
    parser.add_argument(
        "--fetch-methods",
        nargs="+",
        default=["pubmed", "openalex", "crossref"],
        metavar="METHOD",
        choices=["pubmed", "openalex", "crossref"],
        help="abstract 召回方法（默认 pubmed openalex crossref）",
    )
    parser.add_argument(
        "--cache-dir",
        default=".abstract_cache",
        metavar="DIR",
        help="abstract 缓存目录（默认 .abstract_cache）",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="禁用磁盘缓存",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Mock 模式（不调用真实 API，用于测试）",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="详细日志",
    )

    return parser


def run(argv: list[str] | None = None) -> int:
    """CLI 主入口，返回退出码。"""
    parser = build_parser()
    args = parser.parse_args(argv)

    # 配置日志
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logger = logging.getLogger("module05_judge_agent")

    # 构建配置
    config = JudgeConfig(
        extra_hits_per_subtask=args.extra_hits,
        title_sim_threshold=args.title_sim,
        abstract_fetch_methods=args.fetch_methods,
        cache_dir=args.cache_dir,
        use_cache=not args.no_cache,
        mock=args.mock,
    )

    engine = JudgeEngine(config)

    if args.input:
        # 单篇模式
        input_dir = Path(args.input)
        output_path = Path(args.output) if args.output else None

        logger.info("单篇模式：%s", input_dir)
        try:
            out = engine.judge_file(input_dir, output_path)
            logger.info("完成：%s", out)
            return 0
        except FileNotFoundError as exc:
            logger.error("文件不存在：%s", exc)
            return 1
        except Exception as exc:
            logger.exception("处理失败：%s", exc)
            return 2

    else:
        # 批量模式
        root_dir = Path(args.batch)
        if not root_dir.exists():
            logger.error("批量根目录不存在：%s", root_dir)
            return 1

        # 查找所有包含 search_results.json 的子目录
        targets = sorted(
            p.parent
            for p in root_dir.rglob("search_results.json")
        )
        if not targets:
            logger.warning("未找到任何 search_results.json：%s", root_dir)
            return 0

        logger.info("批量模式：找到 %d 个目录", len(targets))
        success = 0
        failed = 0

        for input_dir in targets:
            enriched_path = input_dir / "enriched_bundle.json"
            if not enriched_path.exists():
                logger.warning("跳过（缺少 enriched_bundle.json）：%s", input_dir)
                continue

            logger.info("处理：%s", input_dir)
            try:
                out = engine.judge_file(input_dir)
                logger.info("  完成：%s", out)
                success += 1
            except Exception as exc:
                logger.error("  失败：%s — %s", input_dir, exc)
                failed += 1

        logger.info("批量完成：成功 %d，失败 %d", success, failed)
        return 0 if failed == 0 else 2
