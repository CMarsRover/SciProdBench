"""CLI 入口 — 单篇 / 批量处理。"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .config import LLMConfig, PlannerConfig
from .engine import PlannerEngine
from .llm_interface import MockLLM

logger = logging.getLogger(__name__)

SFT_DIR = Path(__file__).resolve().parent.parent / "sft"


def _find_paper_dirs(base: Path) -> list[Path]:
    """扫描 sft/ 下所有包含 sample_plan.json 的目录。"""
    dirs: list[Path] = []
    if not base.exists():
        return dirs
    for d in sorted(base.iterdir()):
        if d.is_dir() and (d / "sample_plan.json").exists():
            dirs.append(d)
    return dirs


def _print_summary(result: dict, paper_id: str) -> None:
    stats = result.get("generation_meta", {}).get("stats", {})
    trees = stats.get("total_query_trees", 0)
    subtasks = stats.get("total_subtasks", 0)
    l1 = stats.get("l1_subtasks", 0)
    l2 = stats.get("l2_subtasks", 0)
    queries = stats.get("total_queries", 0)
    llm_calls = stats.get("llm_calls", 0)
    avg = stats.get("avg_queries_per_seed", 0)

    print(f"[OK] {paper_id} → query_tasks.json")
    print(f"     Trees: {trees} | Subtasks: {subtasks} (L1={l1}, L2={l2})")
    print(
        f"     Queries: {queries} | LLM calls: {llm_calls} | Avg queries/seed: {avg}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Module 03 — Planner & Query Agent"
    )
    parser.add_argument("--paper_id", type=str, default=None)
    parser.add_argument("--batch", action="store_true")
    parser.add_argument("--mock_llm", action="store_true",
                        help="使用 Mock LLM（测试模式）")
    parser.add_argument("--max_depth", type=int, default=None)
    parser.add_argument("--distance_threshold", type=float, default=None)
    parser.add_argument("--certainty_threshold", type=float, default=None)
    parser.add_argument("--llm_model", type=str, default=None)
    parser.add_argument("--sft_dir", type=str, default=None)
    parser.add_argument("-v", "--verbose", action="store_true")

    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if not args.paper_id and not args.batch:
        parser.error("请指定 --paper_id 或 --batch")

    # 构建配置
    config = PlannerConfig()
    if args.max_depth is not None:
        config.max_depth = args.max_depth
    if args.distance_threshold is not None:
        config.distance_threshold = args.distance_threshold
    if args.certainty_threshold is not None:
        config.certainty_threshold = args.certainty_threshold
    if args.llm_model:
        config.llm_config.model = args.llm_model

    # 构建 LLM
    llm = MockLLM() if args.mock_llm else None

    engine = PlannerEngine(config=config, llm=llm)

    base_dir = Path(args.sft_dir) if args.sft_dir else SFT_DIR

    if args.batch:
        dirs = _find_paper_dirs(base_dir)
        if not dirs:
            print(f"[WARN] 未找到可处理的论文目录: {base_dir}")
            return
    else:
        paper_dir = base_dir / args.paper_id
        if not paper_dir.exists():
            print(f"[ERROR] 目录不存在: {paper_dir}")
            sys.exit(1)
        dirs = [paper_dir]

    total = 0
    for paper_dir in dirs:
        paper_id = paper_dir.name
        try:
            out_path = engine.plan_file(paper_dir)
            with open(out_path, "r", encoding="utf-8") as f:
                result = json.load(f)
            _print_summary(result, paper_id)
            total += 1
        except Exception as exc:
            print(f"[ERROR] {paper_id}: {exc}")
            logger.exception("处理失败: %s", paper_id)

    print("─" * 40)
    print(f"Total: {total} paper(s) planned")


if __name__ == "__main__":
    main()
