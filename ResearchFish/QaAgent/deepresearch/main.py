"""
Trajectory Evolution Orchestrator
=================================
FastAPI service that iteratively improves scientific deep-research answers
by using SerpAPI for retrieval, OpenAI for synthesis, and a local EU-DAG
rubric evaluator for evolution decisions.

Pipeline:  Q → retrieve → synthesize → parse_DAG → score → decide → loop
Output:    (Q, A_bad, A_good, critique) trajectory tuples for CW-GRPO training
"""

import os
import re
import asyncio
import uuid
import json
import time
from enum import Enum
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field

# ─── Internal modules ────────────────────────────────────────────
from retriever import ScienceRetriever
from synthesizer import ResearchSynthesizer
from deep_researcher import DeepResearcher  # 新增：深度研究内循环
from eu_extractor import EUExtractor
from rubric_scorer import RubricScorer, RubricScores
from question_rewriter import QuestionRewriter
from trajectory_store import TrajectoryStore
from models import (
    Trajectory, EvolutionAction, Decision,
    EpistemicGraph, Citation, QualityTier,
)


# ═══════════════════════════════════════════════════════════════════
# Config
# ═══════════════════════════════════════════════════════════════════

class Config:
    # ─── 外循环配置（版本迭代） ──────────────────────────────────
    MAX_ITERS = 3               # 外循环最多3次版本迭代（内循环会做深度研究）
    EMIT_THRESHOLD = 0.80
    PLATEAU_WINDOW = 2
    SCORE_IMPROVEMENT_EPS = 0.02

    # ─── 内循环配置（深度研究） ──────────────────────────────────
    USE_DEEP_RESEARCH = True    # 是否启用深度研究内循环
    DEEP_RESEARCH_ITERATIONS = 3  # 内循环最大迭代次数

    # ─── API 配置 ────────────────────────────────────────────────
    SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
    SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
    EU_EXTRACTOR_MODEL = os.getenv("EU_MODEL", "gpt-4o")

    # ─── 检索配置 ────────────────────────────────────────────────
    SCHOLAR_ENGINES = ["google_scholar", "semantic_scholar"]
    MAX_SOURCES_PER_QUERY = 15

    STORE_PATH = os.getenv("STORE_PATH", "./trajectories")


app = FastAPI(
    title="Trajectory Evolution Orchestrator",
    description="Iteratively evolve deep-research answers via EU-DAG rubric feedback",
    version="0.1.0",
)

# ─── Singletons ──────────────────────────────────────────────────
retriever = ScienceRetriever(Config)
synthesizer = ResearchSynthesizer(Config)
deep_researcher = DeepResearcher(Config)  # 新增：深度研究器
extractor = EUExtractor(Config)
scorer = RubricScorer()
rewriter = QuestionRewriter(Config)
store = TrajectoryStore(Config.STORE_PATH)


# ═══════════════════════════════════════════════════════════════════
# API Models
# ═══════════════════════════════════════════════════════════════════

class RunRequest(BaseModel):
    question: str = Field(..., min_length=20, max_length=2000)
    max_iters: int = Field(default=5, ge=1, le=10)
    emit_threshold: float = Field(default=0.80, ge=0.0, le=1.0)
    seed_paper_context: Optional[str] = Field(
        default=None,
        description="Optional: seed paper abstract or key claims for premise auditing"
    )

class RunResponse(BaseModel):
    trajectory_id: str
    status: str           # "running" | "completed" | "aborted"

class TrajectoryStatus(BaseModel):
    trajectory_id: str
    current_iter: int
    action_history: list[dict]
    current_score: Optional[float]
    status: str
    best_answer: Optional[str]

class TrajectoryResult(BaseModel):
    trajectory_id: str
    quality_tier: str
    iterations: int
    final_score: float
    Q: str
    A_best: str
    A_history: list[str]
    critiques: list[dict]
    dag_summary: dict
    training_tuples: list[dict]   # (Q, A_bad, A_good, critique) for CW-GRPO


# ═══════════════════════════════════════════════════════════════════
# Core Evolution Engine
# ═══════════════════════════════════════════════════════════════════

class EvolutionEngine:
    """
    Deterministic state machine implementing the 11-rule decision policy.

    决策策略 (优先级从高到低):
      1. iter == 0                               → RUN
      2. A missing or DAG unparseable            → ABORT
      3. premise_uncheckable in failure_flags    → REFINE_Q
      3.5 纯检索失败 (C1/R2 + n_sources < 3)     → REFINE_RETRIEVAL (优先级2新增)
      4. score ≥ threshold AND no hard flags     → EMIT
      5. iter ≥ max_iters                        → EMIT (degraded)
      5.5 有推荐搜索且未执行深度搜索               → DEEP_SEARCH
      6. 连续2次 REVISE_A 无改善                  → RESCUE (如果无推荐搜索) 或 DEEP_SEARCH
      7. 有 hard failure flags                   → REVISE_A
      8. 上一轮 score 有改善                      → REVISE_A
      9. else                                    → RESCUE
    """

    HARD_FAILURE_FLAGS = {
        "E2_no_verdict",
        "S1_no_synthesis",
        "C1_ungrounded",
        "F2_premature_abstention",
        # Red lines from synthesizer prompt §0.2 — non-negotiable
        "R1_unsupported_entity",
        "R2_stale_consensus_claim",
    }

    # 纯检索失败的标志：这些失败主要是因为检索不足，而不是问题本身有问题
    RETRIEVAL_FAILURE_FLAGS = {
        "C1_ungrounded",
        "R2_year_inline_missing",
        "R2_year_ceiling_missing",
    }

    # 检索不足的阈值
    MIN_SOURCES_FOR_SYNTHESIS = 3

    def __init__(self, config: Config):
        self.config = config

    async def run_loop(self, tau: Trajectory) -> Trajectory:
        """Main evolution loop. Runs to completion."""
        
        while True:
            action, rule = self._decide(tau)
            
            decision = Decision(
                iter=tau.iter,
                action=action,
                rule_fired=rule,
                triggering_signals=list(tau.failure_flags) if tau.failure_flags else [],
                timestamp=datetime.utcnow().isoformat(),
            )
            
            if action == EvolutionAction.EMIT:
                tau.status = "completed"
                tau.decision_log.append(decision)
                store.save_checkpoint(tau)  # 保存最终状态
                return tau
            
            if action == EvolutionAction.ABORT:
                tau.status = "aborted"
                tau.decision_log.append(decision)
                return tau
            
            # Execute the action
            tau = await self._execute(tau, action)
            tau.decision_log.append(decision)
            tau.iter += 1
            
            # Persist intermediate state
            store.save_checkpoint(tau)
        
    def _decide(self, tau: Trajectory) -> tuple[EvolutionAction, int]:
        """Deterministic decision policy. Returns (action, rule_number)."""

        # Rule 1: First iteration → RUN
        if tau.iter == 0:
            return EvolutionAction.RUN, 1

        # Rule 2: Missing answer or unparseable DAG → ABORT
        if not tau.A or tau.dag_parse_failed:
            return EvolutionAction.ABORT, 2

        # Rule 3: Premise issues detected → REFINE_Q
        if tau.failure_flags and "premise_uncheckable" in tau.failure_flags:
            return EvolutionAction.REFINE_Q, 3

        has_hard_flags = bool(
            tau.failure_flags and
            self.HARD_FAILURE_FLAGS.intersection(tau.failure_flags)
        )

        # ─── Rule 3.5: 纯检索失败 → REFINE_RETRIEVAL (优先级2) ───────
        # 判断：如果失败主要是 C1_ungrounded / R2_year_inline_missing
        # 且 n_sources < 3，应该走检索优化分支，而不是 RESCUE
        if self._is_pure_retrieval_failure(tau) and tau.refine_retrieval_count < 2:
            return EvolutionAction.REFINE_RETRIEVAL, 35

        # Rule 4: Score good enough + no hard failures → EMIT
        if (tau.scores and
            tau.scores.overall >= self.config.EMIT_THRESHOLD and
            not has_hard_flags):
            return EvolutionAction.EMIT, 4

        # ─── 检查是否有推荐的二次搜索 ───────────────────────
        # 从当前答案中提取推荐搜索（如果还没提取过）
        if not tau.recommended_searches and tau.A:
            tau.recommended_searches = extract_recommended_searches(tau.A)

        # Rule 5.5: 有推荐搜索且未执行 → DEEP_SEARCH (优先于 max_iters 限制)
        # 即使超过 max_iters，如果有推荐搜索且未执行，仍然执行深度搜索
        if tau.recommended_searches and not tau.deep_search_executed:
            return EvolutionAction.DEEP_SEARCH, 55

        # Rule 5: Max iterations reached → EMIT (degraded)
        # 但如果刚执行完深度搜索，给一次 REVISE_A 机会
        if tau.iter >= self.config.MAX_ITERS:
            # 如果刚执行完深度搜索且有 hard failures，再给一次修订机会
            if tau.deep_search_executed and has_hard_flags and tau.iter == self.config.MAX_ITERS:
                return EvolutionAction.REVISE_A, 57
            return EvolutionAction.EMIT, 5

        # Rule 6: Two consecutive REVISE_A with no improvement
        if self._consecutive_revise_no_improve(tau):
            # 如果还有推荐搜索未执行，优先执行深度搜索
            if tau.recommended_searches and not tau.deep_search_executed:
                return EvolutionAction.DEEP_SEARCH, 65
            # 如果是纯检索失败且还没尝试过 REFINE_RETRIEVAL，优先尝试
            if self._is_pure_retrieval_failure(tau) and tau.refine_retrieval_count < 2:
                return EvolutionAction.REFINE_RETRIEVAL, 66
            return EvolutionAction.RESCUE, 6

        # Rule 7: Hard failure flags → REVISE_A
        if has_hard_flags:
            return EvolutionAction.REVISE_A, 7

        # Rule 8: Score improved last iteration → continue REVISE_A
        if self._score_improved_last_iter(tau):
            return EvolutionAction.REVISE_A, 8

        # Rule 9: Default → RESCUE
        return EvolutionAction.RESCUE, 9

    def _is_pure_retrieval_failure(self, tau: Trajectory) -> bool:
        """
        判断当前失败是否主要是检索不足导致的。

        条件：
        1. n_sources < MIN_SOURCES_FOR_SYNTHESIS
        2. 失败标志主要是检索相关的 (C1_ungrounded, R2_year_inline_missing)
        3. 没有 premise 相关的失败
        """
        n_sources = len(tau.last_sources or [])
        if n_sources >= self.MIN_SOURCES_FOR_SYNTHESIS:
            return False

        if not tau.failure_flags:
            return False

        # 检查是否有检索相关的失败
        retrieval_failures = tau.failure_flags.intersection(self.RETRIEVAL_FAILURE_FLAGS)
        if not retrieval_failures:
            return False

        # 检查是否有 premise 相关的失败（这种情况应该走 REFINE_Q）
        if "premise_uncheckable" in tau.failure_flags:
            return False

        # 计算检索失败占总失败的比例
        # 如果检索失败是主要失败原因，返回 True
        total_failures = len(tau.failure_flags)
        retrieval_failure_ratio = len(retrieval_failures) / total_failures
        return retrieval_failure_ratio >= 0.5

    async def _execute(self, tau: Trajectory, action: EvolutionAction) -> Trajectory:
        """Execute one evolution step."""

        if action == EvolutionAction.RUN:
            return await self._execute_run(tau)
        elif action == EvolutionAction.REFINE_Q:
            return await self._execute_refine_q(tau)
        elif action == EvolutionAction.REFINE_RETRIEVAL:
            return await self._execute_refine_retrieval(tau)
        elif action == EvolutionAction.REVISE_A:
            return await self._execute_revise_a(tau)
        elif action == EvolutionAction.RESCUE:
            return await self._execute_rescue(tau)
        elif action == EvolutionAction.DEEP_SEARCH:
            return await self._execute_deep_search(tau)
        else:
            raise ValueError(f"Unexpected action: {action}")

    # ─── Execute: Fresh research run ────────────────────────────
    async def _execute_run(self, tau: Trajectory, use_deep_research: bool = True) -> Trajectory:
        """
        Full pipeline: 深度研究内循环 → parse → score

        Args:
            tau: 当前轨迹状态
            use_deep_research: 是否使用深度研究内循环（多轮搜索-综合）
                              设为 False 则使用简单的单次搜索-综合
        """
        if use_deep_research and self.config.USE_DEEP_RESEARCH:
            # 使用深度研究器：多轮搜索-综合内循环
            try:
                answer, sources, citations_raw = await deep_researcher.research(
                    question=tau.Q,
                    seed_context=tau.seed_paper_context,
                    max_iterations=self.config.DEEP_RESEARCH_ITERATIONS,
                )
            except Exception as e:
                # 深度研究失败，回退到简单模式
                print(f"[!] Deep research failed, falling back to simple mode: {e}")
                use_deep_research = False

        if not use_deep_research or not self.config.USE_DEEP_RESEARCH:
            # 简单模式：单次搜索-综合
            sources = await retriever.search(
                query=tau.Q,
                engines=self.config.SCHOLAR_ENGINES,
                max_results=self.config.MAX_SOURCES_PER_QUERY,
                seed_context=tau.seed_paper_context,
            )

            answer, citations_raw = await synthesizer.generate(
                question=tau.Q,
                sources=sources,
                mode="fresh",
            )

        # Parse to EU-DAG
        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw
        tau.last_sources = sources

        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception as e:
            tau.dag_parse_failed = True
            tau.dag_parse_error = str(e)
            return tau

        # Score (with answer + sources for red-line / tier checks)
        tau.scores = scorer.score(tau.DAG, tau.Q, answer=tau.A, sources=sources)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)

        # 记录 Q 索引用于训练元组 (优先级3)
        q_idx = len(tau.Q_history) - 1 if tau.Q_history else 0
        tau.Q_index_for_A.append(q_idx)

        return tau

    # ─── Execute: Refine Retrieval (纯检索失败) ─────────────────
    async def _execute_refine_retrieval(self, tau: Trajectory) -> Trajectory:
        """
        处理纯检索失败：通过翻译/扩展 query 来改善检索结果。

        策略：
        1. 中文问题 → 翻译为英文并行搜索
        2. 提取关键术语 → 构建多个精准查询
        3. 扩大检索范围（增加 max_results）
        """
        tau.refine_retrieval_count += 1

        # 构建多个检索查询
        queries = self._build_refined_queries(tau)

        # 并行执行所有查询
        search_tasks = []
        for query in queries:
            search_tasks.append(
                retriever.search(
                    query=query,
                    engines=self.config.SCHOLAR_ENGINES,
                    max_results=8,
                    exclude_urls=[s.url for s in tau.last_sources],
                )
            )

        results_nested = await asyncio.gather(*search_tasks, return_exceptions=True)

        # 合并结果
        all_new_sources = []
        seen_titles = {s.title.lower().strip()[:80] for s in tau.last_sources}

        for result in results_nested:
            if isinstance(result, Exception):
                continue
            for src in result:
                title_key = src.title.lower().strip()[:80]
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    all_new_sources.append(src)

        # 按引用量排序
        all_new_sources.sort(key=lambda s: s.cited_by or 0, reverse=True)
        new_sources = all_new_sources[:self.config.MAX_SOURCES_PER_QUERY]

        # 合并新旧来源
        combined_sources = tau.last_sources + new_sources
        tau.last_sources = combined_sources

        # 如果仍然没有足够的来源，标记并继续
        if len(combined_sources) < self.MIN_SOURCES_FOR_SYNTHESIS:
            # 添加检索失败信息到 critique
            tau.critiques.append({
                "refine_retrieval_note": (
                    f"REFINE_RETRIEVAL executed with {len(queries)} queries. "
                    f"Found {len(new_sources)} new sources. "
                    f"Total sources: {len(combined_sources)} (still below threshold {self.MIN_SOURCES_FOR_SYNTHESIS})."
                ),
                "queries_tried": queries,
            })

        # 重新综合
        critique = self._build_critique(tau)
        critique["refine_retrieval_note"] = (
            f"Retrieval refined with {len(queries)} queries. "
            f"Found {len(new_sources)} new sources. "
            f"Total sources now: {len(combined_sources)}."
        )
        tau.critiques.append(critique)

        answer, citations_raw = await synthesizer.generate(
            question=tau.Q,
            sources=combined_sources,
            mode="revise" if tau.A else "fresh",
            prior_answer=tau.A,
            critique=critique if tau.A else None,
        )

        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw

        # 记录 Q 索引
        q_idx = len(tau.Q_history) - 1 if tau.Q_history else 0
        tau.Q_index_for_A.append(q_idx)

        # 重新提取推荐搜索
        tau.recommended_searches = extract_recommended_searches(answer)

        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception:
            tau.dag_parse_failed = True
            return tau

        tau.scores = scorer.score(tau.DAG, tau.Q, answer=tau.A, sources=combined_sources)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)

        return tau

    def _build_refined_queries(self, tau: Trajectory) -> list[str]:
        """
        根据原问题构建多个优化的检索查询。

        策略：
        1. 原问题（可能是中文）
        2. 提取关键术语的英文查询
        3. 从推荐搜索中提取查询（如果有）
        """
        queries = []

        # 原始问题
        queries.append(tau.Q)

        # 如果问题包含中文，尝试提取英文关键词
        if re.search(r'[\u4e00-\u9fff]', tau.Q):
            # 提取问题中已有的英文术语
            english_terms = re.findall(r'[A-Za-z][A-Za-z0-9\-]+', tau.Q)
            if english_terms:
                # 过滤掉太短的词
                terms = [t for t in english_terms if len(t) > 2]
                if terms:
                    queries.append(' '.join(terms[:5]) + ' mechanism experimental')
                    queries.append(' '.join(terms[:5]) + ' review primary literature')

        # 从推荐搜索中提取（如果有）
        if tau.recommended_searches:
            queries.extend(tau.recommended_searches[:3])

        # 去重
        seen = set()
        unique_queries = []
        for q in queries:
            q_key = q.lower().strip()[:100]
            if q_key not in seen:
                seen.add(q_key)
                unique_queries.append(q)

        return unique_queries[:5]  # 最多5个查询

    # ─── Execute: Revise answer (Q stays, critique goes to GPT) ──
    async def _execute_revise_a(self, tau: Trajectory) -> Trajectory:
        """Send structured critique to OpenAI for answer revision."""

        critique = self._build_critique(tau)
        tau.critiques.append(critique)

        # Re-retrieve if citation failures suggest missing sources
        sources = tau.last_sources
        if "C1_ungrounded" in (tau.failure_flags or set()):
            additional = await retriever.search(
                query=tau.Q,
                engines=self.config.SCHOLAR_ENGINES,
                max_results=5,
                exclude_urls=[s.url for s in tau.last_sources],
            )
            sources = tau.last_sources + additional

        # Synthesize with revision context
        answer, citations_raw = await synthesizer.generate(
            question=tau.Q,
            sources=sources,
            mode="revise",
            prior_answer=tau.A,
            critique=critique,
        )

        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw

        # 记录 Q 索引用于训练元组 (优先级3)
        q_idx = len(tau.Q_history) - 1 if tau.Q_history else 0
        tau.Q_index_for_A.append(q_idx)

        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception:
            tau.dag_parse_failed = True
            return tau

        # Persist the (possibly-augmented) source set used in this revise
        tau.last_sources = sources

        tau.scores = scorer.score(tau.DAG, tau.Q, answer=tau.A, sources=sources)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)

        return tau

    # ─── Execute: Refine question (premise issues) ──────────────
    async def _execute_refine_q(self, tau: Trajectory) -> Trajectory:
        """Rewrite Q based on premise audit feedback, then fresh run."""

        rewrite_result = await rewriter.rewrite_with_feedback(
            question=tau.Q,
            feedback={
                "type": "premise_issue",
                "details": [f for f in tau.failure_flags if "premise" in f],
                "prior_scores": tau.scores.to_dict() if tau.scores else {},
            }
        )

        # 处理泄漏检测 (优先级4)
        if rewrite_result.leaked_entities:
            tau.rewrite_leakage_detected = True
            tau.rewrite_leaked_entities.extend(rewrite_result.leaked_entities)

        # 标记已触发改写
        tau.rewrite_triggered = True

        if rewrite_result.success:
            tau.Q_history.append(tau.Q)
            tau.Q = rewrite_result.text
        else:
            # 改写失败（泄漏或 CANNOT_REWRITE），保持原问题
            tau.critiques.append({
                "rewrite_failed": True,
                "reason": "leakage_detected" if rewrite_result.leaked_entities else "cannot_rewrite",
                "leaked_entities": rewrite_result.leaked_entities,
            })

        # Now do a fresh run with the (possibly unchanged) Q
        return await self._execute_run(tau)

    # ─── Execute: Rescue (reframe Q + fresh run) ─────────────────
    async def _execute_rescue(self, tau: Trajectory) -> Trajectory:
        """Last resort: reframe the question entirely, then fresh run."""

        rewrite_result = await rewriter.rescue(
            original=tau.Q_history[0] if tau.Q_history else tau.Q,
            failed_candidate=tau.Q,
            failure_reason=self._summarize_plateau(tau),
        )

        # 处理泄漏检测 (优先级4)
        if rewrite_result.leaked_entities:
            tau.rewrite_leakage_detected = True
            tau.rewrite_leaked_entities.extend(rewrite_result.leaked_entities)

        # 标记已触发改写
        tau.rewrite_triggered = True

        if rewrite_result.success:
            tau.Q_history.append(tau.Q)
            tau.Q = rewrite_result.text
        else:
            # 改写失败，保持原问题
            tau.critiques.append({
                "rescue_failed": True,
                "reason": "leakage_detected" if rewrite_result.leaked_entities else "cannot_rewrite",
                "leaked_entities": rewrite_result.leaked_entities,
            })

        return await self._execute_run(tau)

    # ─── Execute: Deep Search (并行二次搜索) ─────────────────────
    async def _execute_deep_search(self, tau: Trajectory) -> Trajectory:
        """
        并行执行答案中推荐的所有二次搜索，合并结果后重新综合。

        这是提升答案质量的关键步骤 - 当初始搜索返回的来源不足时，
        利用 LLM 生成的推荐搜索词进行更精准的检索。
        """
        # 确保有推荐搜索词
        if not tau.recommended_searches:
            if tau.A:
                tau.recommended_searches = extract_recommended_searches(tau.A)
            if not tau.recommended_searches:
                # 如果仍然没有，回退到 RESCUE
                return await self._execute_rescue(tau)

        # 并行执行所有推荐搜索
        search_tasks = []
        for query in tau.recommended_searches:
            search_tasks.append(
                retriever.search(
                    query=query,
                    engines=self.config.SCHOLAR_ENGINES,
                    max_results=5,  # 每个查询取前5个结果
                    exclude_urls=[s.url for s in tau.last_sources],
                )
            )

        # 等待所有搜索完成
        results_nested = await asyncio.gather(*search_tasks, return_exceptions=True)

        # 合并所有搜索结果（去重）
        all_new_sources = []
        seen_titles = {s.title.lower().strip()[:80] for s in tau.last_sources}

        for result in results_nested:
            if isinstance(result, Exception):
                continue
            for src in result:
                title_key = src.title.lower().strip()[:80]
                if title_key not in seen_titles:
                    seen_titles.add(title_key)
                    all_new_sources.append(src)

        # 按引用量排序，取前 max_results 个
        all_new_sources.sort(key=lambda s: s.cited_by or 0, reverse=True)
        new_sources = all_new_sources[:self.config.MAX_SOURCES_PER_QUERY]

        # 合并新旧来源
        combined_sources = tau.last_sources + new_sources

        # 标记深度搜索已执行
        tau.deep_search_executed = True

        # 使用合并后的来源重新综合
        critique = self._build_critique(tau)
        critique["deep_search_note"] = (
            f"Deep search executed with {len(tau.recommended_searches)} queries. "
            f"Found {len(new_sources)} new sources. "
            f"Total sources now: {len(combined_sources)}."
        )
        tau.critiques.append(critique)

        # Synthesize with revision context
        answer, citations_raw = await synthesizer.generate(
            question=tau.Q,
            sources=combined_sources,
            mode="revise",
            prior_answer=tau.A,
            critique=critique,
        )

        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw
        tau.last_sources = combined_sources

        # 记录 Q 索引用于训练元组 (优先级3)
        q_idx = len(tau.Q_history) - 1 if tau.Q_history else 0
        tau.Q_index_for_A.append(q_idx)

        # 重新提取推荐搜索（可能有新的）
        tau.recommended_searches = extract_recommended_searches(answer)

        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception:
            tau.dag_parse_failed = True
            return tau

        tau.scores = scorer.score(tau.DAG, tau.Q, answer=tau.A, sources=combined_sources)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)

        return tau

    # ─── Helpers ─────────────────────────────────────────────────
    def _build_critique(self, tau: Trajectory) -> dict:
        """Build structured critique from rubric scores for GPT revision.

        Surfaces red-line diagnostics (RL1 unsupported entities, RL2
        missing years / stale consensus) in a dedicated ``red_lines``
        block so the synthesizer can act on the SPECIFIC offending
        strings, not just on flag names.
        """

        if not tau.scores:
            return {"message": "No scores available"}

        failed = []
        for cid, val in tau.scores.criterion_scores.items():
            if val < 1.0:
                failed.append({
                    "criterion_id": cid,
                    "score": val,
                    "expected_remedy": scorer.get_remedy_hint(cid),
                })

        preserve = [
            cid for cid, val in tau.scores.criterion_scores.items()
            if val >= 1.0
        ]

        # ─── Red-line block (NEW) ─────────────────────────────────
        diag = getattr(tau.scores, "red_line_diagnostics", {}) or {}
        red_lines_block: dict = {}
        flags_set = tau.failure_flags or set()

        if "R1_unsupported_entity" in flags_set or "R1_check_section_missing" in flags_set:
            red_lines_block["RL1_unrecognized_entity"] = {
                "violated": True,
                "unsupported_entities": diag.get("unsupported_entities", []),
                "instruction": (
                    "These named entities appear in the question but are NOT "
                    "covered by ANY provided source. You MUST: (a) name them in "
                    "an explicit '## Unrecognized-Entity Check' subsection inside "
                    "Premise Audit, (b) refuse mechanistic claims about them, "
                    "(c) recommend a more specific search term in Limitations."
                ),
            }

        if "R2_year_inline_missing" in flags_set:
            red_lines_block.setdefault("RL2_time_varying_consensus", {})
            red_lines_block["RL2_time_varying_consensus"].update({
                "violated": True,
                "missing_year_examples": diag.get("year_inline_misses", []),
                "instruction_year_inline": (
                    "Each of these 'current/recent/state-of-the-art' phrasings "
                    "lacks an inline 4-digit year. Rewrite each so the supporting "
                    "source's year appears in the same clause, e.g. "
                    "'a 2023 meta-analysis [4] concluded…'."
                ),
            })

        if "R2_year_ceiling_missing" in flags_set or "R2_stale_consensus_claim" in flags_set:
            red_lines_block.setdefault("RL2_time_varying_consensus", {})
            red_lines_block["RL2_time_varying_consensus"].update({
                "violated": True,
                "newest_source_year": diag.get("newest_source_year"),
                "instruction_year_ceiling": (
                    f"The newest cited source is from "
                    f"{diag.get('newest_source_year')}, more than 5 years old. "
                    f"Add a sentence in Limitations & Boundaries: "
                    f"'Most recent evidence available is from "
                    f"{diag.get('newest_source_year')}; post-"
                    f"{diag.get('newest_source_year')} developments may not be reflected.' "
                    f"Then either downgrade present-tense consensus claims to "
                    f"'as of YEAR…' phrasing, or trigger a re-retrieval."
                ),
            })

        return {
            "failed_dimensions": [
                dim for dim, s in tau.scores.dim_scores.items() if s < 0.7
            ],
            "specific_failures": failed,
            "preserve": preserve,
            "overall_score": tau.scores.overall,
            "hard_failures": list(
                self.HARD_FAILURE_FLAGS.intersection(flags_set)
            ),
            "red_lines": red_lines_block,  # NEW: empty {} when no RL violations
        }

    def _consecutive_revise_no_improve(self, tau: Trajectory) -> bool:
        """Check if last 2 actions were REVISE_A with no score improvement."""
        recent = tau.decision_log[-self.config.PLATEAU_WINDOW:]
        if len(recent) < self.config.PLATEAU_WINDOW:
            return False
        all_revise = all(d.action == EvolutionAction.REVISE_A for d in recent)
        if not all_revise:
            return False
        scores = tau.score_history[-self.config.PLATEAU_WINDOW - 1:]
        if len(scores) < self.config.PLATEAU_WINDOW + 1:
            return False
        delta = scores[-1] - scores[-self.config.PLATEAU_WINDOW - 1]
        return delta < self.config.SCORE_IMPROVEMENT_EPS

    def _score_improved_last_iter(self, tau: Trajectory) -> bool:
        if len(tau.score_history) < 2:
            return False
        return (tau.score_history[-1] - tau.score_history[-2]) >= self.config.SCORE_IMPROVEMENT_EPS

    def _summarize_plateau(self, tau: Trajectory) -> str:
        recent_flags = tau.failure_flags or set()
        return (
            f"Score plateaued at {tau.score_history[-1]:.3f} "
            f"after {tau.iter} iterations. "
            f"Persistent failures: {', '.join(recent_flags)}"
        )


engine = EvolutionEngine(Config)


# ═══════════════════════════════════════════════════════════════════
# Secondary Search Extraction Helper
# ═══════════════════════════════════════════════════════════════════

def extract_recommended_searches(answer: str) -> list[str]:
    """
    从答案文本中提取推荐的后续搜索词。

    支持的格式:
    - **Recommended secondary searches**:
    - 推荐后续检索词
    - Recommended follow-up search terms
    - 建议检索词

    支持的列表格式:
    - 带反引号: `"query1" "query2"...`
    - 带引号: "query string"
    - 带列表标记: - query string
    """
    searches = []

    # 匹配多种格式的推荐搜索段落
    patterns = [
        # 英文格式
        r'\*\*Recommended secondary search(?:es)?\*\*[:\s]*([^#]*?)(?=\n##|\n---|\Z)',
        r'Recommended secondary search(?:es)?[:\s]*\n([^#]*?)(?=\n##|\n---|\Z)',
        r'- \*\*Recommended secondary search(?:es)?\*\*[:\s]*\n(.*?)(?=\n##|\n---|\Z)',
        # 中文格式
        r'[*-]\s*\*?\*?推荐后续检索词\*?\*?[：:\s]*(?:\（[^）]*\）)?[:\s]*(.*?)(?=\n##|\n---|\n\n[*#-]|\Z)',
        r'推荐后续检索词[：:\s]*(?:\（[^）]*\）)?[:\s]*(.*?)(?=\n##|\n---|\n\n[*#-]|\Z)',
        r'建议检索词[：:\s]*(.*?)(?=\n##|\n---|\n\n[*#-]|\Z)',
        r'推荐检索[：:\s]*(.*?)(?=\n##|\n---|\n\n[*#-]|\Z)',
    ]

    text_block = None
    for pattern in patterns:
        match = re.search(pattern, answer, re.IGNORECASE | re.DOTALL)
        if match:
            text_block = match.group(1)
            break

    if not text_block:
        return searches

    # 提取列表项中的搜索词
    lines = text_block.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue

        # 跳过明显不是搜索词的行
        if line.startswith('#') or line.startswith('*注'):
            continue

        # 去掉列表编号和标记
        line = re.sub(r'^[\d]+[.、)]\s*', '', line)
        line = re.sub(r'^[-*]\s*', '', line)

        # 提取反引号内的内容
        backtick_match = re.search(r'`([^`]+)`', line)
        if backtick_match:
            query = backtick_match.group(1).strip()
            if query and len(query) > 5:
                searches.append(query)
            continue

        # 提取双引号内的内容（整个搜索词可能在引号内）
        quote_match = re.search(r'^"([^"]+)"$', line)
        if quote_match:
            query = quote_match.group(1).strip()
            if query and len(query) > 5:
                searches.append(query)
            continue

        # 直接使用整行（如果包含多个引号词组或足够长）
        if '"' in line:
            # 提取引号内的内容组合成搜索词
            quoted_terms = re.findall(r'"([^"]+)"', line)
            if quoted_terms:
                query = ' '.join(quoted_terms)
                if len(query) > 5:
                    searches.append(query)
                continue

        # 如果行足够长且看起来像搜索词
        cleaned = line.strip()
        if cleaned and len(cleaned) > 10 and len(cleaned.split()) >= 2:
            # 排除明显不是搜索词的内容
            if not any(skip in cleaned.lower() for skip in ['本答案', '检索集', '建议']):
                searches.append(cleaned)

    return searches


# ═══════════════════════════════════════════════════════════════════
# Training Tuple Extraction
# ═══════════════════════════════════════════════════════════════════

def extract_training_tuples(
    tau: Trajectory,
    strategy: str = "consistent_q"
) -> list[dict]:
    """
    从 trajectory 中抽取 (Q, A_bad, A_good, critique) 三元组
    供 CW-GRPO / DPO 训练使用.

    策略:
      - "consistent_q" (推荐): 使用产生该 A 时实际用的 Q (优先级3方案A)
      - "original_only": 只用原始 Q，一旦触发改写就跳过该配对 (优先级3方案B)

    每对 (A_i, A_{i+1}) 中 score 更低的是 A_bad.
    """
    tuples = []

    # 方案 B: 如果触发过改写，整个 trajectory 不产生训练元组
    if strategy == "original_only" and tau.rewrite_triggered:
        return []

    # 检查是否有泄漏（优先级4），有泄漏时不产生训练元组
    if tau.rewrite_leakage_detected:
        return []

    for i in range(len(tau.A_history) - 1):
        s_curr = tau.score_history[i] if i < len(tau.score_history) else 0
        s_next = tau.score_history[i + 1] if i + 1 < len(tau.score_history) else 0

        # 只有 score 确实有改善的配对才有训练价值
        if abs(s_next - s_curr) < Config.SCORE_IMPROVEMENT_EPS:
            continue

        # 获取对应的 Q (优先级3方案A: 使用产生该 A 时的 Q)
        if strategy == "consistent_q":
            # 使用 Q_index_for_A 追踪
            q_idx_curr = tau.Q_index_for_A[i] if i < len(tau.Q_index_for_A) else 0
            q_idx_next = tau.Q_index_for_A[i + 1] if i + 1 < len(tau.Q_index_for_A) else 0

            # 只有当两个 A 使用相同的 Q 时才生成训练元组
            # 这确保了 (Q, A_bad, A_good) 的一致性
            if q_idx_curr != q_idx_next:
                continue

            q_for_pair = tau.Q_history[q_idx_curr] if q_idx_curr < len(tau.Q_history) else tau.Q
        else:
            # 默认使用原始 Q
            q_for_pair = tau.Q_history[0] if tau.Q_history else tau.Q

        if s_next > s_curr:
            a_bad, a_good = tau.A_history[i], tau.A_history[i + 1]
            bad_idx, good_idx = i, i + 1
        else:
            a_bad, a_good = tau.A_history[i + 1], tau.A_history[i]
            bad_idx, good_idx = i + 1, i

        critique = tau.critiques[i] if i < len(tau.critiques) else {}

        tuples.append({
            "Q": q_for_pair,
            "Q_index": q_idx_curr if strategy == "consistent_q" else 0,
            "A_bad": a_bad,
            "A_good": a_good,
            "A_bad_index": bad_idx,
            "A_good_index": good_idx,
            "critique": critique,
            "score_bad": min(s_curr, s_next),
            "score_good": max(s_curr, s_next),
            "score_delta": abs(s_next - s_curr),
            "iter_pair": (i, i + 1),
        })

    # Sort by score_delta descending — bigger improvements = more useful
    tuples.sort(key=lambda x: x["score_delta"], reverse=True)
    return tuples


# ═══════════════════════════════════════════════════════════════════
# API Endpoints
# ═══════════════════════════════════════════════════════════════════

@app.post("/evolve", response_model=RunResponse)
async def start_evolution(req: RunRequest, bg: BackgroundTasks):
    """启动一个 trajectory 进化任务 (异步后台执行)."""
    
    tid = str(uuid.uuid4())
    
    tau = Trajectory(
        id=tid,
        Q=req.question,
        Q_history=[req.question],
        seed_paper_context=req.seed_paper_context,
        max_iters=req.max_iters,
        emit_threshold=req.emit_threshold,
        status="running",
    )
    
    store.save_checkpoint(tau)
    bg.add_task(_run_evolution_background, tau)
    
    return RunResponse(trajectory_id=tid, status="running")


async def _run_evolution_background(tau: Trajectory):
    """Background task: run the full evolution loop."""
    try:
        tau = await engine.run_loop(tau)
        
        # Determine quality tier
        if tau.status == "aborted":
            tier = QualityTier.REJECTED
        elif (tau.scores and 
              tau.scores.overall >= 0.85 and 
              not engine.HARD_FAILURE_FLAGS.intersection(tau.failure_flags or set())):
            tier = QualityTier.GOLD
        elif tau.scores and tau.scores.overall >= 0.65:
            tier = QualityTier.SILVER
        else:
            tier = QualityTier.REJECTED
        
        tau.quality_tier = tier
        tau.training_tuples = extract_training_tuples(tau)
        tau.status = "completed"
        store.save_final(tau)
        
    except Exception as e:
        tau.status = "error"
        tau.error = str(e)
        store.save_checkpoint(tau)


@app.get("/trajectory/{tid}", response_model=TrajectoryStatus)
async def get_status(tid: str):
    """查询 trajectory 进化进度."""
    tau = store.load(tid)
    if not tau:
        raise HTTPException(404, f"Trajectory {tid} not found")
    
    return TrajectoryStatus(
        trajectory_id=tid,
        current_iter=tau.iter,
        action_history=[d.to_dict() for d in tau.decision_log],
        current_score=tau.scores.overall if tau.scores else None,
        status=tau.status,
        best_answer=tau.A,
    )


@app.get("/trajectory/{tid}/result", response_model=TrajectoryResult)
async def get_result(tid: str):
    """获取完成的 trajectory 结果及训练三元组."""
    tau = store.load(tid)
    if not tau:
        raise HTTPException(404, f"Trajectory {tid} not found")
    if tau.status not in ("completed", "aborted"):
        raise HTTPException(409, f"Trajectory still {tau.status}")
    
    return TrajectoryResult(
        trajectory_id=tid,
        quality_tier=tau.quality_tier.value if tau.quality_tier else "rejected",
        iterations=tau.iter,
        final_score=tau.scores.overall if tau.scores else 0.0,
        Q=tau.Q,
        A_best=tau.A or "",
        A_history=tau.A_history,
        critiques=tau.critiques,
        dag_summary=tau.DAG.summary() if tau.DAG else {},
        training_tuples=tau.training_tuples or [],
    )


@app.get("/trajectories", response_model=list[dict])
async def list_trajectories(
    quality: Optional[str] = None,
    limit: int = 50,
):
    """列出所有已完成的 trajectories, 可按质量过滤."""
    return store.list_completed(quality_filter=quality, limit=limit)


@app.post("/batch_evolve")
async def batch_evolve(questions: list[str], bg: BackgroundTasks):
    """批量启动多个 trajectory 进化任务."""
    ids = []
    for q in questions:
        tid = str(uuid.uuid4())
        tau = Trajectory(
            id=tid, Q=q, Q_history=[q],
            status="running",
        )
        store.save_checkpoint(tau)
        bg.add_task(_run_evolution_background, tau)
        ids.append(tid)
    return {"trajectory_ids": ids, "count": len(ids)}


# ═══════════════════════════════════════════════════════════════════
# Health check
# ═══════════════════════════════════════════════════════════════════

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "serper_configured": bool(Config.SERPER_API_KEY),
        "openai_configured": bool(Config.OPENAI_API_KEY),
        "openai_base_url": Config.OPENAI_BASE_URL or "default (api.openai.com)",
        "store_path": Config.STORE_PATH,
    }
