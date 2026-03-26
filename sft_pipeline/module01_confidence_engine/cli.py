"""CLI 入口 — 单篇或批量处理 anchor_bundle.json → enriched_bundle.json。

用法:
    # 单篇处理
    python -m sft_pipeline.module01_confidence_engine.cli \
        --paper_id 10.1101_2020.05.04.075119

    # 批量处理
    python -m sft_pipeline.module01_confidence_engine.cli --batch

    # 自定义阈值
    python -m sft_pipeline.module01_confidence_engine.cli \
        --paper_id 10.1101_2020.05.04.075119 \
        --core_threshold 0.5 --w_citation_type 0.4
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import EngineConfig
from .engine import ConfidenceEngine


# 默认 SFT 数据目录（相对于项目根目录）
DEFAULT_SFT_DIR = Path("sft_pipeline/sft")


def _find_bundles(sft_dir: Path) -> list[tuple[str, Path]]:
    """扫描 sft_dir 下所有 anchor_bundle.json，返回 (paper_id, path) 列表。"""
    results: list[tuple[str, Path]] = []
    if not sft_dir.exists():
        return results
    for paper_dir in sorted(sft_dir.iterdir()):
        if not paper_dir.is_dir():
            continue
        bundle_path = paper_dir / "anchor_bundle.json"
        if bundle_path.exists():
            results.append((paper_dir.name, bundle_path))
    return results


def _process_one(
    paper_id: str,
    bundle_path: Path,
    engine: ConfidenceEngine,
) -> bool:
    """处理单篇，返回是否成功。"""
    try:
        output_path = engine.enrich_file(bundle_path)

        # 读取统计信息用于打印
        import json
        with open(output_path, "r", encoding="utf-8") as f:
            enriched = json.load(f)

        meta = enriched.get("enrichment_meta", {})
        stats = meta.get("stats", {})
        core = stats.get("core_must_find_count", "?")
        optional = stats.get("optional_enhance_count", "?")
        assoc = stats.get("eu_associations_count", "?")

        print(
            f"[OK] {paper_id} → {output_path.name}\n"
            f"     Core_Must_Find: {core} | "
            f"Optional_Enhance: {optional} | "
            f"EU Associations: {assoc}"
        )
        return True

    except Exception as exc:
        print(f"[ERROR] {paper_id}: {exc}", file=sys.stderr)
        return False


def main(argv: list[str] | None = None) -> int:
    """CLI 主函数。"""
    parser = argparse.ArgumentParser(
        description="Module 01 — 图谱分析与置信度引擎",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--paper_id",
        help="处理单篇论文",
    )
    group.add_argument(
        "--batch",
        action="store_true",
        help="批量处理 sft_pipeline/sft/ 下所有 anchor_bundle.json",
    )

    # 可选配置覆盖
    parser.add_argument("--sft_dir", type=Path, default=DEFAULT_SFT_DIR)
    parser.add_argument("--core_threshold", type=float, default=None)
    parser.add_argument("--w_indegree", type=float, default=None)
    parser.add_argument("--w_cooccurrence", type=float, default=None)
    parser.add_argument("--w_citation_type", type=float, default=None)
    parser.add_argument("--w_eu_confidence", type=float, default=None)
    parser.add_argument("--w_authority", type=float, default=None)

    args = parser.parse_args(argv)

    # 构建配置
    config = EngineConfig()
    if args.core_threshold is not None:
        config.core_threshold = args.core_threshold
    if args.w_indegree is not None:
        config.w_indegree = args.w_indegree
    if args.w_cooccurrence is not None:
        config.w_cooccurrence = args.w_cooccurrence
    if args.w_citation_type is not None:
        config.w_citation_type = args.w_citation_type
    if args.w_eu_confidence is not None:
        config.w_eu_confidence = args.w_eu_confidence
    if args.w_authority is not None:
        config.w_authority = args.w_authority

    engine = ConfidenceEngine(config=config)

    # 收集待处理文件
    if args.batch:
        bundles = _find_bundles(args.sft_dir)
        if not bundles:
            print(f"未找到任何 anchor_bundle.json（目录: {args.sft_dir}）")
            return 1
    else:
        bundle_path = args.sft_dir / args.paper_id / "anchor_bundle.json"
        if not bundle_path.exists():
            print(f"文件不存在: {bundle_path}", file=sys.stderr)
            return 1
        bundles = [(args.paper_id, bundle_path)]

    # 逐篇处理
    ok_count = 0
    err_count = 0
    for paper_id, path in bundles:
        if _process_one(paper_id, path, engine):
            ok_count += 1
        else:
            err_count += 1

    # 打印汇总
    print("─" * 40)
    print(f"Total: {ok_count} OK | {err_count} ERROR")

    return 0 if err_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
