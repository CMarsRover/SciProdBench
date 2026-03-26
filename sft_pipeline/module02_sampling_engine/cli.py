"""CLI 入口：单篇 / 批量采样。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .config import SamplingConfig
from .engine import SamplingEngine

# sft 数据根目录（相对于项目根）
SFT_ROOT = Path(__file__).resolve().parent.parent / "sft"


def _find_enriched_bundles(sft_root: Path) -> list[Path]:
    """扫描 sft_root 下所有 enriched_bundle.json。"""
    return sorted(sft_root.glob("*/enriched_bundle.json"))


def _build_config_from_args(args: argparse.Namespace) -> SamplingConfig:
    """从 CLI 参数构建 SamplingConfig。"""
    kwargs: dict = {}
    if args.core_indegree_threshold is not None:
        kwargs["core_indegree_threshold"] = args.core_indegree_threshold
    if args.dedup_threshold is not None:
        kwargs["dedup_threshold"] = args.dedup_threshold
    if args.optional_include_threshold is not None:
        kwargs["optional_include_threshold"] = args.optional_include_threshold
    if args.low_confidence_threshold is not None:
        kwargs["low_confidence_threshold"] = args.low_confidence_threshold
    if args.low_weight_threshold is not None:
        kwargs["low_weight_threshold"] = args.low_weight_threshold
    if args.max_total_seeds is not None:
        # 特殊值 0 表示不限制
        kwargs["max_total_seeds"] = None if args.max_total_seeds == 0 else args.max_total_seeds
    if args.strategies is not None:
        kwargs["enabled_strategies"] = [s.strip()
                                        for s in args.strategies.split(",")]
    return SamplingConfig(**kwargs)


def _print_result(paper_id: str, plan: dict) -> None:
    """打印单篇处理结果。"""
    meta = plan.get("sampling_meta", {})
    stats = meta.get("stats", {})
    by_strategy = stats.get("seeds_by_strategy", {})

    print(f"[OK] {paper_id} → sample_plan.json")
    print(f"     Seeds: {stats.get('total_seeds', 0)} "
          f"(pre-dedup: {stats.get('pre_dedup_count', 0)})")

    parts = [f"{k}={v}" for k, v in by_strategy.items()]
    # 分行显示策略统计
    line = "     By strategy: "
    current = line
    for i, part in enumerate(parts):
        if i > 0:
            current += " "
        if len(current) + len(part) > 72:
            print(current)
            current = "                  " + part
        else:
            current += part
    if current.strip():
        print(current)

    # 粒度统计
    granularity_counts: dict[str, int] = {}
    for seed in plan.get("seeds", []):
        g = seed.get("granularity", "unknown")
        granularity_counts[g] = granularity_counts.get(g, 0) + 1
    g_parts = " ".join(f"{k}={v}" for k, v in granularity_counts.items())
    print(f"     Granularity: {g_parts}")


def main(argv: list[str] | None = None) -> int:
    """CLI 主函数。"""
    parser = argparse.ArgumentParser(
        description="Module 02 — 动态采样引擎",
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--paper_id",
        help="单篇论文 ID（对应 sft/{paper_id}/ 目录）",
    )
    group.add_argument(
        "--batch",
        action="store_true",
        help="批量处理 sft/ 下所有 enriched_bundle.json",
    )

    parser.add_argument("--core_indegree_threshold", type=int, default=None)
    parser.add_argument("--dedup_threshold", type=float, default=None)
    parser.add_argument("--optional_include_threshold",
                        type=float, default=None)
    parser.add_argument("--low_confidence_threshold", type=float, default=None)
    parser.add_argument("--low_weight_threshold", type=float, default=None)
    parser.add_argument(
        "--max_total_seeds",
        type=int,
        default=None,
        help="全局种子数上限（0=不限制，默认 10）",
    )
    parser.add_argument(
        "--strategies",
        type=str,
        default=None,
        help="逗号分隔的策略列表，如 core_node,argument_chain",
    )

    args = parser.parse_args(argv)
    config = _build_config_from_args(args)
    engine = SamplingEngine(config=config)

    # 收集待处理文件
    if args.batch:
        bundles = _find_enriched_bundles(SFT_ROOT)
        if not bundles:
            print(f"[WARN] 未在 {SFT_ROOT} 下找到 enriched_bundle.json")
            return 1
    else:
        path = SFT_ROOT / args.paper_id / "enriched_bundle.json"
        if not path.exists():
            print(f"[ERROR] 文件不存在: {path}")
            return 1
        bundles = [path]

    total = 0
    t0 = time.perf_counter()

    for bundle_path in bundles:
        paper_id = bundle_path.parent.name
        try:
            out_path = engine.sample_file(bundle_path)
            with open(out_path, "r", encoding="utf-8") as f:
                plan = json.load(f)
            _print_result(paper_id, plan)
            total += 1
        except Exception as exc:
            print(f"[ERROR] {paper_id}: {exc}")

    elapsed = time.perf_counter() - t0
    print("─" * 40)
    print(f"Total: {total} paper(s) sampled ({elapsed:.1f}s)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
