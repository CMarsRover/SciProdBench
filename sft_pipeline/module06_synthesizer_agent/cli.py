"""
CLI 入口：支持单篇处理和批量处理。

用法示例：
    python -m sft_pipeline.module06_synthesizer_agent --input sft_pipeline/sft/10.1101_2020.05.04.075119
    # 单篇处理（Mock 模式，测试用）
    python -m sft_pipeline.module06_synthesizer_agent \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --mock

    # 单篇处理（真实 LLM）
    python -m sft_pipeline.module06_synthesizer_agent \\
        --input sft_pipeline/sft/10.1101_2020.05.04.075119 \\
        --base-url http://your-endpoint/v1/ \\
        --model gpt-4o \\
        --max-tokens 8000

    # 批量处理
    python -m sft_pipeline.module06_synthesizer_agent \\
        --batch sft_pipeline/sft \\
        --base-url http://your-endpoint/v1/ \\
        --skip-invalid
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import SynthesizerConfig
from .engine import SynthesizerEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="module06_synthesizer_agent",
        description=(
            "Module 06：严谨溯源合成智能体 — "
            "将 judged_results.json 转化为高质量 SFT 训练数据"
        ),
    )

    # 互斥：单篇 vs 批量
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--input",
        metavar="DIR",
        help="单篇输入目录（包含 judged_results.json）",
    )
    mode_group.add_argument(
        "--batch",
        metavar="ROOT_DIR",
        help="批量处理根目录（遍历所有子目录中的 judged_results.json）",
    )

    parser.add_argument(
        "--output",
        metavar="PATH",
        default=None,
        help="输出文件路径（仅单篇模式有效；默认写到 input 目录下的 sft_data.jsonl）",
    )
    parser.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="LLM 模型名称（默认使用 SynthesizerConfig 中的值）",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        metavar="URL",
        help="LLM API base URL（OpenAI 兼容；默认使用 SynthesizerConfig 中的值）",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        metavar="KEY",
        help="LLM API Key（优先级高于环境变量 LLM_API_KEY）",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        metavar="N",
        help="LLM 最大生成 token 数（默认使用 SynthesizerConfig 中的值）",
    )
    parser.add_argument(
        "--max-articles-per-round",
        type=int,
        default=8,
        metavar="N",
        help="每轮最多展示文章数（默认 8，避免超出 context window）",
    )
    parser.add_argument(
        "--skip-invalid",
        action="store_true",
        help="验证失败的条目跳过不写入（默认写入并标记 invalid）",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Mock 模式（使用 MockLLM，不调用真实 API）",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="详细日志",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # 配置日志
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger = logging.getLogger(__name__)

    # 构建配置：只在 CLI 显式传入时才覆盖 SynthesizerConfig 默认值
    config_kwargs: dict = {
        "max_articles_per_round": args.max_articles_per_round,
        "skip_invalid": args.skip_invalid,
        "mock": args.mock,
    }
    if args.model is not None:
        config_kwargs["llm_model"] = args.model
    if args.base_url is not None:
        config_kwargs["llm_base_url"] = args.base_url
    if args.api_key is not None:
        config_kwargs["llm_api_key"] = args.api_key
    if args.max_tokens is not None:
        config_kwargs["llm_max_tokens"] = args.max_tokens

    config = SynthesizerConfig(**config_kwargs)

    engine = SynthesizerEngine(config)

    if args.input:
        # 单篇模式
        input_dir = Path(args.input)
        output_path = Path(args.output) if args.output else None

        try:
            out = engine.synthesize_file(input_dir, output_path=output_path)
            logger.info("✅ 单篇处理完成：%s", out)
            return 0
        except FileNotFoundError as exc:
            logger.error("❌ 文件不存在：%s", exc)
            return 1
        except Exception as exc:
            logger.error("❌ 处理失败：%s", exc, exc_info=True)
            return 1

    else:
        # 批量模式
        root_dir = Path(args.batch)
        if not root_dir.exists():
            logger.error("❌ 批量根目录不存在：%s", root_dir)
            return 1

        judged_files = sorted(root_dir.rglob("judged_results.json"))
        if not judged_files:
            logger.warning("⚠️  未找到任何 judged_results.json：%s", root_dir)
            return 0

        logger.info("批量处理：找到 %d 个 judged_results.json", len(judged_files))

        success_count = 0
        fail_count = 0

        for jf in judged_files:
            paper_dir = jf.parent
            logger.info("处理：%s", paper_dir)
            try:
                out = engine.synthesize_file(paper_dir)
                logger.info("  ✅ 完成：%s", out)
                success_count += 1
            except Exception as exc:
                logger.error("  ❌ 失败：%s — %s", paper_dir,
                             exc, exc_info=args.verbose)
                fail_count += 1

        logger.info(
            "批量处理完成：%d 成功 / %d 失败",
            success_count, fail_count,
        )
        return 0 if fail_count == 0 else 1
