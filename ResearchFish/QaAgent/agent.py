"""
agent.py – Agent Loop 核心循环
================================
Agent Loop: 生成 → rubrics 评估 → 反向改写 → 再评估
不断迭代直到问题质量达标或达到最大轮次。

每一轮迭代:
  1. 采样子图 (sample)
  2. 生成问题 (generate)
  3. 规则过滤 (filter)
  4. Rubric 评估 (evaluate)
  5. 根据反馈改写 (rewrite)
  6. 再评估 (re-evaluate)
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .config import AgentConfig
from .context import ContextManager
from .error_logger import ErrorLogManager
from .hooks import HookManager
from .memory import Memory
from .phase_distribution import PhaseDistributionPlanner
from .planner import Plan, Planner
from .prompt import PromptBuilder
from .rubrics.base import RubricRegistry
from .rubrics.scorer import MultiDimensionScorer, SubgraphDynamicRubric
from .schemas import (
    GeneratedQuestion,
    KnowledgeGraph,
    RubricResult,
    SubgraphSlice,
)
from .tools import (
    GraphReader,
    QuestionGenerator,
    Rewriter,
    RuleFilter,
    SubgraphSampler,
)


@dataclass
class IterationResult:
    """一次迭代的结果。"""
    iteration: int
    strategy: str
    questions_generated: int
    questions_after_filter: int
    best_score: float
    passed_count: int
    total_count: int
    questions: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class AgentResult:
    """Agent 完整运行结果。"""
    paper_id: str
    total_iterations: int
    total_questions: int
    passed_questions: int
    best_overall_score: float
    iterations: list[IterationResult] = field(default_factory=list)
    final_questions: list[dict[str, Any]] = field(default_factory=list)
    elapsed_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class QaAgent:
    """科学问题生成 Agent。

    核心循环:
      采样 → 生成 → 过滤 → 评估 → 改写 → 再评估

    可通过 HookManager 扩展行为，
    通过 Memory 持久化跨会话信息，
    通过 ContextManager 控制上下文窗口。
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.hooks = HookManager()
        self.memory = Memory(config.memory_dir)
        self.error_logger = ErrorLogManager(config.error_log_dir)
        self.context = ContextManager(
            max_tokens=config.max_context_tokens,
            max_turns=config.max_iterations * 3,
        )
        self.prompt_builder = PromptBuilder(self.context)
        self.phase_planner = PhaseDistributionPlanner()
        self.planner = Planner(self.memory, phase_planner=self.phase_planner)

        rubric_llm = config.llm if config.llm.api_key else config.effective_generator_llm
        self.registry = RubricRegistry().build_default(
            pass_threshold=config.rubric.pass_threshold,
            llm_config=rubric_llm if rubric_llm.api_key else None,
        )
        self.registry.register_dynamic(SubgraphDynamicRubric())
        self.scorer = MultiDimensionScorer(self.registry, config.rubric)

        gen_llm = config.effective_generator_llm
        self.question_generator = QuestionGenerator(
            llm_config=gen_llm if gen_llm.api_key else None
        )
        self.rule_filter = RuleFilter()
        self._rewriter: Rewriter | None = None

    @property
    def rewriter(self) -> Rewriter:
        if self._rewriter is None:
            self._rewriter = Rewriter(self.config.effective_rewriter_llm)
        return self._rewriter

    @property
    def has_llm(self) -> bool:
        return bool(self.config.llm.api_key)

    def run(
        self,
        graph: KnowledgeGraph,
        target_questions: int = 10,
        strategies: list[str] | None = None,
        use_llm_rewrite: bool | None = None,
        use_llm_generation: bool | None = None,
    ) -> AgentResult:
        """运行完整的 Agent Loop（多智能体协作）。

        架构:
          主 Agent (orchestrator) 协调以下 sub-agent:
            - Generator sub-agent: 根据子图生成问题 (LLM / 模板)
            - Rewriter sub-agent:  根据 rubric 反馈改写问题 (LLM / 启发式)
          评估 (Rubric scorer) 和过滤 (RuleFilter) 为确定性组件。

        Args:
            graph: 输入的知识图谱
            target_questions: 目标问题数量
            strategies: 采样策略列表（默认自动选择）
            use_llm_rewrite: 是否用 LLM 改写 (None=有 key 就用)
            use_llm_generation: 是否用 LLM 生成 (None=有 key 就用)
        """
        if use_llm_generation is None:
            use_llm_generation = bool(self.config.effective_generator_llm.api_key)
        if use_llm_rewrite is None:
            use_llm_rewrite = bool(self.config.effective_rewriter_llm.api_key)
        start_time = time.monotonic()

        self.hooks.emit("on_loop_start", graph=graph)
        self.context.clear()

        plan = self.planner.create_plan(graph, target_questions, strategies)

        if plan.phase_distribution:
            self.context.add(
                "phase_distribution",
                f"阶段分布规划:\n{plan.phase_distribution.to_prompt_context()}",
                priority=0.8,
            )

        cited_ids = list(graph.cited_papers.keys())
        self.memory.save_paper_profile(
            paper_id=graph.paper_id,
            dimension_counts=plan.metadata.get("profile", {}).get("dimension_counts", {}),
            edge_count=len(graph.edges),
            global_entropy=1.0 - plan.metadata.get("profile", {}).get("avg_confidence", 0),
            cited_paper_ids=cited_ids,
        )

        sampler = SubgraphSampler(graph, seed=self.config.seed)

        all_results: list[IterationResult] = []
        all_passed_questions: list[dict[str, Any]] = []
        iteration = 0

        # 按计划的策略分组执行
        step_idx = 0
        while step_idx < len(plan.steps) and iteration < self.config.max_iterations:
            step = plan.steps[step_idx]

            if step.action != "sample":
                step_idx += 1
                continue

            strategy = step.params.get("strategy", "bfs")
            self.hooks.emit("on_iteration_start", iteration=iteration, strategy=strategy)
            self.context.advance_turn()

            # ── 1. 采样子图 ──
            subgraph = self._sample(sampler, strategy, step.params)
            plan.mark_complete(step.step_id, result="sampled")
            self.hooks.emit("on_subgraph_sampled", subgraph=subgraph)
            self.context.add(
                "sample",
                f"采样策略: {strategy}, 节点数: {len(subgraph.graph.nodes)}, "
                f"边数: {len(subgraph.graph.edges)}",
                priority=0.3,
            )

            # ── 2. 生成问题 (Generator sub-agent) ──
            gen_step = plan.steps[step_idx + 1] if step_idx + 1 < len(plan.steps) else None
            max_q = gen_step.params.get("max_questions", 5) if gen_step else 5
            phase_hints = (gen_step.params.get("phase_hints") if gen_step else None)
            if use_llm_generation:
                sys_prompt = self.prompt_builder.build_system_prompt(
                    tools_info=self.prompt_builder.get_tools_description(),
                    phase_distribution=plan.phase_distribution,
                )
                usr_prompt = self.prompt_builder.build_generation_prompt(
                    subgraph, max_questions=max_q, phase_hints=phase_hints,
                )
                questions = self.question_generator.generate_with_llm(
                    subgraph, graph, max_q,
                    system_prompt=sys_prompt,
                    user_prompt=usr_prompt,
                )
            else:
                questions = self.question_generator.generate(subgraph, graph, max_q)
            if gen_step:
                plan.mark_complete(gen_step.step_id)
            self.hooks.emit(
                "on_question_generated",
                questions=questions,
                count=len(questions),
            )

            # ── 3. 规则过滤 ──
            filtered = []
            for q in questions:
                result = self.rule_filter.filter(q, subgraph, graph)
                if result.passed:
                    filtered.append(q)
            filter_step = plan.steps[step_idx + 2] if step_idx + 2 < len(plan.steps) else None
            if filter_step:
                plan.mark_complete(filter_step.step_id)
            self.hooks.emit(
                "on_question_filtered",
                passed_count=len(filtered),
                total_count=len(questions),
            )

            # ── 4. Rubric 评估 ──
            rubric_results: list[tuple[GeneratedQuestion, RubricResult]] = []
            for q in filtered:
                rr = self.scorer.score(q, subgraph, graph)
                rubric_results.append((q, rr))
                self.hooks.emit("on_rubric_evaluated", question=q, result=rr)
            eval_step = plan.steps[step_idx + 3] if step_idx + 3 < len(plan.steps) else None
            if eval_step:
                plan.mark_complete(eval_step.step_id)

            # ── 5. 改写未通过的问题 ──
            rewrite_step = plan.steps[step_idx + 4] if step_idx + 4 < len(plan.steps) else None
            max_rewrites = rewrite_step.params.get("max_rewrites", 2) if rewrite_step else 2

            final_questions: list[dict[str, Any]] = []
            for q, rr in rubric_results:
                if rr.passed:
                    final_questions.append(self._question_to_dict(q, rr))
                    continue

                # ── 初次失败：写入 errorlog ──
                initial_rr = rr
                self.error_logger.write_failure(q, initial_rr, graph.paper_id)

                current_q = q
                current_rr = rr
                for rw_iter in range(max_rewrites):
                    prev_rr = current_rr
                    if use_llm_rewrite:
                        similar_logs = self.error_logger.find_similar_logs(
                            graph.paper_id, current_rr,
                            current_question_id=q.question_id,
                        )
                        current_q = self.rewriter.rewrite_with_feedback(
                            current_q, current_rr, similar_logs=similar_logs
                        )
                    else:
                        current_q = self._heuristic_rewrite(current_q, current_rr)

                    self.hooks.emit("on_question_rewritten", question=current_q, iteration=rw_iter)

                    current_rr = self.scorer.score(current_q, subgraph, graph)
                    self.hooks.emit("on_rubric_evaluated", question=current_q, result=current_rr)

                    self._save_rewrite_pattern(
                        graph.paper_id, q.question_id, rw_iter,
                        prev_rr, current_rr,
                        "llm" if use_llm_rewrite else "heuristic",
                    )

                    # ── 追加改写记录到 errorlog ──
                    self.error_logger.append_rewrite(
                        graph.paper_id, q.question_id, initial_rr,
                        rw_iter, current_q.text, current_rr,
                    )

                    if current_rr.passed:
                        # ── 改写成功：标记 RESOLVED ──
                        self.error_logger.mark_resolved(
                            graph.paper_id, q.question_id, initial_rr,
                            current_rr.overall_score, current_q.text,
                        )
                        break

                final_questions.append(self._question_to_dict(current_q, current_rr))

            if rewrite_step:
                plan.mark_complete(rewrite_step.step_id)

            # ── 记录 Rubric 失败模式 ──
            self._save_rubric_failure_stats(
                graph.paper_id, strategy, rubric_results,
            )

            # ── 记录结果 ──
            passed = [fq for fq in final_questions if fq["passed"]]
            all_passed_questions.extend(passed)

            best = max(
                (fq["overall_score"] for fq in final_questions),
                default=0.0,
            )

            iter_result = IterationResult(
                iteration=iteration,
                strategy=strategy,
                questions_generated=len(questions),
                questions_after_filter=len(filtered),
                best_score=best,
                passed_count=len(passed),
                total_count=len(final_questions),
                questions=final_questions,
            )
            all_results.append(iter_result)

            self.context.add(
                "evaluate",
                f"迭代 {iteration}: 生成 {len(questions)}, 过滤后 {len(filtered)}, "
                f"通过 {len(passed)}/{len(final_questions)}, 最佳 {best:.3f}",
                priority=0.7,
            )

            self.memory.save_strategy_stats(
                paper_id=graph.paper_id,
                strategy=strategy,
                avg_score=sum(fq["overall_score"] for fq in final_questions) / max(1, len(final_questions)),
                count=len(final_questions),
            )
            for fq in passed:
                self.memory.save_question(
                    question_id=fq["question_id"],
                    paper_id=graph.paper_id,
                    question_text=fq["text"],
                    score=fq["overall_score"],
                )

            self.hooks.emit(
                "on_iteration_end",
                iteration=iteration,
                result=iter_result,
            )

            iteration += 1
            step_idx += 5  # 跳到下一组策略

            if len(all_passed_questions) >= target_questions:
                break

        elapsed = time.monotonic() - start_time
        self.hooks.emit("on_loop_end", total_iterations=iteration)

        return AgentResult(
            paper_id=graph.paper_id,
            total_iterations=iteration,
            total_questions=sum(ir.total_count for ir in all_results),
            passed_questions=len(all_passed_questions),
            best_overall_score=max(
                (ir.best_score for ir in all_results), default=0.0
            ),
            iterations=all_results,
            final_questions=all_passed_questions[:target_questions],
            elapsed_seconds=round(elapsed, 2),
        )

    # 认知层级高层维度（适合作为复杂问题的种子节点）
    _HIGH_LEVEL_DIMS: frozenset[str] = frozenset({"claim", "formulation", "assumption"})
    _MID_LEVEL_DIMS:  frozenset[str] = frozenset({"mechanism", "boundary"})

    def _pick_seed(
        self,
        sampler: SubgraphSampler,
        prefer_high_level: bool = True,
    ) -> str:
        """挑选种子节点。prefer_high_level=True 时优先从 claim/assumption 层选取。"""
        node_ids = list(sampler.graph.nodes.keys())
        if not node_ids:
            return ""
        if prefer_high_level:
            high = [nid for nid in node_ids
                    if sampler.graph.nodes[nid].dimension.value in self._HIGH_LEVEL_DIMS]
            mid  = [nid for nid in node_ids
                    if sampler.graph.nodes[nid].dimension.value in self._MID_LEVEL_DIMS]
            candidates = high or mid or node_ids
        else:
            candidates = node_ids
        # 复用 sampler.rng，避免每次重置随机流导致反复选中同一 seed。
        return sampler.rng.choice(candidates)

    def _sample(
        self,
        sampler: SubgraphSampler,
        strategy: str,
        params: dict[str, Any],
    ) -> SubgraphSlice:
        """按策略采样子图。citation_aware 从 params 透传到各采样方法。"""
        ca: bool = bool(params.get("citation_aware", False))

        if strategy == "bfs":
            # 优先从高层节点出发，让 BFS 能穿越更多认知层级
            seed = self._pick_seed(sampler, prefer_high_level=True)
            return sampler.sample_bfs(
                seed,
                max_depth=params.get("max_depth", 3),
                max_nodes=params.get("max_nodes", 10),
                citation_aware=ca,
            )
        elif strategy == "dimension_cover":
            return sampler.sample_dimension_cover(
                required_dims=set(params.get("required_dims", ["claim", "evidence"])),
                max_nodes=params.get("max_nodes", 10),
                citation_aware=ca,
            )
        elif strategy == "path":
            # 路径采样也从高层出发，遍历更长的认知推理链
            start = self._pick_seed(sampler, prefer_high_level=True)
            return sampler.sample_path(
                start,
                max_length=params.get("max_length", 5),
                citation_aware=ca,
            )
        elif strategy == "entropy_driven":
            return sampler.sample_entropy_driven(
                max_nodes=params.get("max_nodes", 10),
                citation_aware=ca,
            )
        elif strategy == "top_down":
            return sampler.sample_top_down(
                max_depth=params.get("max_depth", 4),
                max_nodes=params.get("max_nodes", 12),
                citation_aware=ca,
            )
        elif strategy == "citation_anchored":
            return sampler.sample_citation_anchored(
                max_depth=params.get("max_depth", 3),
                max_nodes=params.get("max_nodes", 12),
            )
        else:
            raise ValueError(f"Unknown strategy: {strategy}")

    @staticmethod
    def _question_to_dict(
        question: GeneratedQuestion,
        rubric_result: RubricResult,
    ) -> dict[str, Any]:
        """将问题和评估结果转为字典，包含来源子图信息。"""
        result: dict[str, Any] = {
            "question_id": question.question_id,
            "text": question.text,
            "target_dimensions": question.target_dimensions,
            "expected_answer_elements": question.expected_answer_elements,
            "overall_score": rubric_result.overall_score,
            "passed": rubric_result.passed,
            "scores": {
                dim.value: {
                    "score": score.score,
                    "passed": score.passed,
                    "details": score.details,
                }
                for dim, score in rubric_result.scores.items()
            },
            "metadata": question.metadata,
        }

        sg = question.source_subgraph
        if sg is not None:
            result["source_subgraph"] = {
                "seed_node": sg.seed_node,
                "sampling_strategy": sg.sampling_strategy,
                "depth": sg.depth,
                "node_count": len(sg.graph.nodes),
                "edge_count": len(sg.graph.edges),
                "dimensions_present": sorted(sg.graph.dimensions_present),
                "nodes": {
                    nid: {
                        "dimension": n.dimension.value,
                        "text": n.text,
                        "confidence": n.confidence,
                    }
                    for nid, n in sg.graph.nodes.items()
                },
                "edges": [
                    {
                        "source": e.source,
                        "target": e.target,
                        "relation_type": e.relation_type,
                        "confidence": e.confidence,
                    }
                    for e in sg.graph.edges
                ],
            }

        return result

    @staticmethod
    def _heuristic_rewrite(
        question: GeneratedQuestion,
        rubric_result: RubricResult,
    ) -> GeneratedQuestion:
        """无 LLM 的启发式改写: 根据 rubric 反馈微调问题文本。"""
        text = question.text

        failed_dims = [
            dim for dim, score in rubric_result.scores.items()
            if not score.passed
        ]

        for dim in failed_dims:
            if dim.value == "boundary_alignment":
                if "limitation" not in text.lower() and "condition" not in text.lower():
                    text = text.rstrip("?") + ", considering potential limitations?"
            elif dim.value == "mechanism_alignment":
                if "mechanism" not in text.lower() and "how" not in text.lower():
                    text = "Through what mechanism does " + text[0].lower() + text[1:]
            elif dim.value == "counterfactual_robustness":
                if "if" not in text.lower() and "without" not in text.lower():
                    text = text.rstrip("?") + ", and what would change if key evidence were removed?"

        return GeneratedQuestion(
            question_id=question.question_id,
            text=text,
            source_subgraph=question.source_subgraph,
            target_dimensions=question.target_dimensions,
            expected_answer_elements=question.expected_answer_elements,
            metadata={
                **question.metadata,
                "original_text": question.metadata.get("original_text", question.text),
                "rewrite_count": question.metadata.get("rewrite_count", 0) + 1,
                "rewrite_type": "heuristic",
            },
        )

    def _save_rewrite_pattern(
        self,
        paper_id: str,
        question_id: str,
        rw_round: int,
        prev_rr: RubricResult,
        new_rr: RubricResult,
        rewrite_type: str,
    ) -> None:
        failed_dims = [
            dim.value for dim, s in prev_rr.scores.items() if not s.passed
        ]
        dim_deltas: dict[str, dict[str, float]] = {}
        for dim in prev_rr.scores:
            old_s = prev_rr.scores[dim].score
            new_s = new_rr.scores.get(dim, prev_rr.scores[dim]).score
            dim_deltas[dim.value] = {
                "before": round(old_s, 4),
                "after": round(new_s, 4),
                "delta": round(new_s - old_s, 4),
            }
        self.memory.save_rewrite_pattern(
            paper_id=paper_id,
            question_id=question_id,
            rewrite_round=rw_round,
            failed_dims=failed_dims,
            rewrite_type=rewrite_type,
            score_before=prev_rr.overall_score,
            score_after=new_rr.overall_score,
            dim_deltas=dim_deltas,
        )

    def _save_rubric_failure_stats(
        self,
        paper_id: str,
        strategy: str,
        rubric_results: list[tuple[GeneratedQuestion, RubricResult]],
    ) -> None:
        if not rubric_results:
            return
        from collections import Counter, defaultdict
        dim_fail_counts: Counter = Counter()
        dim_totals: Counter = Counter()
        dim_score_sums: dict[str, float] = defaultdict(float)
        for _, rr in rubric_results:
            for dim, s in rr.scores.items():
                dim_totals[dim.value] += 1
                dim_score_sums[dim.value] += s.score
                if not s.passed:
                    dim_fail_counts[dim.value] += 1
        dim_scores = {}
        for dim_val in dim_totals:
            total = dim_totals[dim_val]
            dim_scores[dim_val] = {
                "avg_score": round(dim_score_sums[dim_val] / total, 4),
                "fail_count": dim_fail_counts[dim_val],
                "total": total,
            }
        self.memory.save_rubric_failures(
            paper_id=paper_id,
            strategy=strategy,
            dim_scores=dim_scores,
            total_evaluated=len(rubric_results),
        )

    def run_from_file(
        self,
        path: str | Path,
        file_type: str = "auto",
        target_questions: int = 10,
        use_llm_rewrite: bool | None = None,
        use_llm_generation: bool | None = None,
    ) -> AgentResult:
        """从文件加载图谱并运行。

        Args:
            path: 图谱文件路径
            file_type: "auto" | "paper_graph" | "hierarchy" | "units"
            target_questions: 目标问题数量
            use_llm_rewrite: 是否用 LLM 改写 (None=自动)
            use_llm_generation: 是否用 LLM 生成 (None=自动)
        """
        p = Path(path)
        if file_type == "auto":
            name = p.name.lower()
            if "paper_graph" in name:
                file_type = "paper_graph"
            elif "hierarchy" in name:
                file_type = "hierarchy"
            else:
                file_type = "units"

        if file_type == "paper_graph":
            graph = GraphReader.load_from_paper_graph(p)
        elif file_type == "hierarchy":
            graph = GraphReader.load_from_hierarchy(p)
        else:
            graph = GraphReader.load_from_units(p)

        return self.run(
            graph, target_questions,
            use_llm_rewrite=use_llm_rewrite,
            use_llm_generation=use_llm_generation,
        )

    def save_result(self, result: AgentResult, output_path: str | Path) -> None:
        """保存运行结果到 JSON。"""
        Path(output_path).write_text(
            json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
