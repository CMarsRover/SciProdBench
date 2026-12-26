"""
cli.py – 命令行入口
====================
QaAgent 的命令行接口（多智能体架构）。

用法:
  # 纯模板模式（无需 API）
  python -m ResearchFish.QaAgent.cli \
    --input output/xxx/vlm/xxx_hierarchy.json \
    --output qa_output.json

  # 单模型模式（一个模型同时用于生成和改写）
  python -m ResearchFish.QaAgent.cli \
    --input output/xxx/vlm/xxx_hierarchy.json \
    --config config/gpt.yaml \
    --output qa_output.json

  # 多智能体模式（三个模型各司其职）
  python -m ResearchFish.QaAgent.cli \
    --input output/xxx/vlm/xxx_hierarchy.json \
    --config config/gpt.yaml \
    --generator-config config/Claude.yaml \
    --rewriter-config config/gemini.yaml \
    --output qa_output.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agent import QaAgent
from .config import AgentConfig
from .hooks import LoggingHook, MetricsHook


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="QaAgent: 基于图采样的科学问题生成",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "--input", "-i",
        required=True,
        type=Path,
        help="输入图谱文件 (hierarchy.json / paper_graph.json / epistemic_units.json)",
    )
    ap.add_argument(
        "--output", "-o",
        default="qa_output.json",
        type=Path,
        help="输出结果文件 (default: qa_output.json)",
    )
    ap.add_argument(
        "--config",
        type=Path,
        default=None,
        help="主 Agent (orchestrator) 的 LLM 配置文件，也作为 sub-agent 的默认配置",
    )
    ap.add_argument(
        "--generator-config",
        type=Path,
        default=None,
        help="Question Generation sub-agent 的 LLM 配置 (默认与 --config 相同)",
    )
    ap.add_argument(
        "--rewriter-config",
        type=Path,
        default=None,
        help="Rewrite sub-agent 的 LLM 配置 (默认与 --config 相同)",
    )
    ap.add_argument(
        "--file-type",
        choices=["auto", "paper_graph", "hierarchy", "units"],
        default="auto",
        help="输入文件类型 (default: auto)",
    )
    ap.add_argument(
        "--target", "-t",
        type=int,
        default=10,
        help="目标问题数量 (default: 10)",
    )
    ap.add_argument(
        "--strategies",
        nargs="+",
        default=None,
        choices=["bfs", "dimension_cover", "path", "entropy_driven"],
        help="指定采样策略 (默认自动选择)",
    )
    ap.add_argument(
        "--no-llm",
        action="store_true",
        help="禁用模型调用，使用模板生成问题，不执行改写",
    )
    ap.add_argument(
        "--max-iterations",
        type=int,
        default=5,
        help="最大迭代轮次 (default: 5)",
    )
    ap.add_argument(
        "--pass-threshold",
        type=float,
        default=0.6,
        help="Rubric 通过阈值 (default: 0.6)",
    )
    ap.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子 (default: 42)",
    )
    ap.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出",
    )
    ap.add_argument(
        "--report",
        action="store_true",
        help="生成详细评分报告",
    )
    ap.add_argument("--memory-dir", type=Path, default=None, help="Runtime memory directory (default: alongside output)")
    ap.add_argument("--error-log-dir", type=Path, default=None, help="Failure details directory (default: alongside output)")
    return ap.parse_args()


def main() -> None:
    args = parse_args()

    if not args.input.exists():
        print(f"[ERROR] 输入文件不存在: {args.input}", file=sys.stderr)
        sys.exit(1)


    if args.config:
        agent_config = AgentConfig.from_multi_yaml(
            orchestrator_path=args.config,
            generator_path=args.generator_config,
            rewriter_path=args.rewriter_config,
        )
    else:
        agent_config = AgentConfig()

    agent_config.max_iterations = args.max_iterations
    agent_config.rubric.pass_threshold = args.pass_threshold
    agent_config.seed = args.seed
    runtime_root = args.output.resolve().parent
    agent_config.memory_dir = str(args.memory_dir or runtime_root / ".qa_memory")
    agent_config.error_log_dir = str(args.error_log_dir or runtime_root / "errors")
    agent_config.skill_dir = str(Path(__file__).resolve().parent / "skills")

    if args.no_llm:
        agent_config.llm.api_key = ""
        if agent_config.generator_llm is not None:
            agent_config.generator_llm.api_key = ""
        if agent_config.rewriter_llm is not None:
            agent_config.rewriter_llm.api_key = ""
    use_llm = not args.no_llm and bool(agent_config.llm.api_key)


    agent = QaAgent(agent_config)


    if args.verbose:
        logging_hook = LoggingHook(verbose=True)
        logging_hook.register_all(agent.hooks)

    metrics_hook = MetricsHook()
    metrics_hook.register(agent.hooks)


    gen_model = agent_config.effective_generator_llm.model_name if use_llm else "模板"
    rw_model = agent_config.effective_rewriter_llm.model_name if use_llm else "未启用"
    print(f"[INFO] 输入: {args.input}")
    print(f"[INFO] 目标问题数: {args.target}")
    print(f"[INFO] 策略: {args.strategies or '自动选择'}")
    print(f"[INFO] 多智能体模式: {'是' if use_llm else '否'}")
    if use_llm:
        print(f"[INFO]   Orchestrator: {agent_config.llm.model_name}")
        print(f"[INFO]   Generator:    {gen_model}")
        print(f"[INFO]   Rewriter:     {rw_model}")
    print()

    result = agent.run_from_file(
        path=args.input,
        file_type=args.file_type,
        target_questions=args.target,
        use_llm_rewrite=use_llm,
        use_llm_generation=use_llm,
    )


    agent.save_result(result, args.output)


    print()
    print("=" * 60)
    print(f"  论文:         {result.paper_id}")
    print(f"  总迭代:       {result.total_iterations}")
    print(f"  总问题:       {result.total_questions}")
    print(f"  通过问题:     {result.passed_questions}")
    print(f"  最佳得分:     {result.best_overall_score:.3f}")
    print(f"  耗时:         {result.elapsed_seconds:.1f}s")
    print(f"  输出:         {args.output}")
    print("=" * 60)

    if args.report and result.final_questions:
        print()
        print("--- 通过的问题 ---")
        for i, q in enumerate(result.final_questions, 1):
            print(f"\n  [{i}] (score: {q['overall_score']:.3f})")
            print(f"      {q['text'][:150]}")
            print(f"      维度: {q['target_dimensions']}")

    metrics = metrics_hook.summary()
    print()
    print("--- 指标汇总 ---")
    print(f"  平均得分: {metrics['avg_score']:.3f}")
    print(f"  最佳得分: {metrics['best_score']:.3f}")
    print(f"  平均过滤通过率: {metrics['avg_filter_pass_rate']:.1%}")


if __name__ == "__main__":
    main()
