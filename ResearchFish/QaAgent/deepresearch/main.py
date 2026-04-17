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
    MAX_ITERS = 5
    EMIT_THRESHOLD = 0.80
    PLATEAU_WINDOW = 2
    SCORE_IMPROVEMENT_EPS = 0.02          # 小于此视为无改善
    
    SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")         # Serper (google.serper.dev)
    SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")               # 旧字段兼容
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")       # synthesis model
    EU_EXTRACTOR_MODEL = os.getenv("EU_MODEL", "gpt-4o")     # DAG extraction

    SCHOLAR_ENGINES = ["google_scholar", "semantic_scholar"]  # retrieval sources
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
    Deterministic state machine implementing the 9-rule decision policy.
    
    决策策略 (优先级从高到低):
      1. iter == 0                               → RUN
      2. A missing or DAG unparseable            → ABORT
      3. premise_uncheckable in failure_flags     → REFINE_Q
      4. score ≥ threshold AND no hard flags      → EMIT
      5. iter ≥ max_iters                        → EMIT (degraded)
      6. 连续2次 REVISE_A 无改善                   → RESCUE
      7. 有 hard failure flags                    → REVISE_A
      8. 上一轮 score 有改善                       → REVISE_A
      9. else                                    → RESCUE
    """

    HARD_FAILURE_FLAGS = {"E2_no_verdict", "S1_no_synthesis", "C1_ungrounded", "F2_premature_abstention"}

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
                tau.decision_log.append(decision)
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
        
        # Rule 4: Score good enough + no hard failures → EMIT
        if (tau.scores and 
            tau.scores.overall >= self.config.EMIT_THRESHOLD and 
            not has_hard_flags):
            return EvolutionAction.EMIT, 4
        
        # Rule 5: Max iterations reached → EMIT (degraded)
        if tau.iter >= self.config.MAX_ITERS:
            return EvolutionAction.EMIT, 5
        
        # Rule 6: Two consecutive REVISE_A with no improvement → RESCUE
        if self._consecutive_revise_no_improve(tau):
            return EvolutionAction.RESCUE, 6
        
        # Rule 7: Hard failure flags → REVISE_A
        if has_hard_flags:
            return EvolutionAction.REVISE_A, 7
        
        # Rule 8: Score improved last iteration → continue REVISE_A
        if self._score_improved_last_iter(tau):
            return EvolutionAction.REVISE_A, 8
        
        # Rule 9: Default → RESCUE
        return EvolutionAction.RESCUE, 9

    async def _execute(self, tau: Trajectory, action: EvolutionAction) -> Trajectory:
        """Execute one evolution step."""
        
        if action == EvolutionAction.RUN:
            return await self._execute_run(tau)
        elif action == EvolutionAction.REFINE_Q:
            return await self._execute_refine_q(tau)
        elif action == EvolutionAction.REVISE_A:
            return await self._execute_revise_a(tau)
        elif action == EvolutionAction.RESCUE:
            return await self._execute_rescue(tau)
        else:
            raise ValueError(f"Unexpected action: {action}")

    # ─── Execute: Fresh research run ────────────────────────────
    async def _execute_run(self, tau: Trajectory) -> Trajectory:
        """Full pipeline: retrieve → synthesize → parse → score."""
        
        # Step 1: Retrieve
        sources = await retriever.search(
            query=tau.Q,
            engines=self.config.SCHOLAR_ENGINES,
            max_results=self.config.MAX_SOURCES_PER_QUERY,
            seed_context=tau.seed_paper_context,
        )
        
        # Step 2: Synthesize (OpenAI API)
        answer, citations_raw = await synthesizer.generate(
            question=tau.Q,
            sources=sources,
            mode="fresh",
        )
        
        # Step 3: Parse to EU-DAG
        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw
        
        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception as e:
            tau.dag_parse_failed = True
            tau.dag_parse_error = str(e)
            return tau
        
        # Step 4: Score
        tau.scores = scorer.score(tau.DAG, tau.Q)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)
        
        return tau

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
        
        try:
            tau.DAG = await extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception:
            tau.dag_parse_failed = True
            return tau
        
        tau.scores = scorer.score(tau.DAG, tau.Q)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)
        
        return tau

    # ─── Execute: Refine question (premise issues) ──────────────
    async def _execute_refine_q(self, tau: Trajectory) -> Trajectory:
        """Rewrite Q based on premise audit feedback, then fresh run."""
        
        new_q = await rewriter.rewrite_with_feedback(
            question=tau.Q,
            feedback={
                "type": "premise_issue",
                "details": [f for f in tau.failure_flags if "premise" in f],
                "prior_scores": tau.scores.to_dict() if tau.scores else {},
            }
        )
        
        tau.Q_history.append(tau.Q)
        tau.Q = new_q
        
        # Now do a fresh run with the refined Q
        return await self._execute_run(tau)

    # ─── Execute: Rescue (reframe Q + fresh run) ─────────────────
    async def _execute_rescue(self, tau: Trajectory) -> Trajectory:
        """Last resort: reframe the question entirely, then fresh run."""
        
        new_q = await rewriter.rescue(
            original=tau.Q_history[0] if tau.Q_history else tau.Q,
            failed_candidate=tau.Q,
            failure_reason=self._summarize_plateau(tau),
        )
        
        tau.Q_history.append(tau.Q)
        tau.Q = new_q
        
        return await self._execute_run(tau)

    # ─── Helpers ─────────────────────────────────────────────────
    def _build_critique(self, tau: Trajectory) -> dict:
        """Build structured critique from rubric scores for GPT revision."""
        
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
        
        # Identify what to preserve (criteria that scored well)
        preserve = [
            cid for cid, val in tau.scores.criterion_scores.items() 
            if val >= 1.0
        ]
        
        return {
            "failed_dimensions": [
                dim for dim, s in tau.scores.dim_scores.items() if s < 0.7
            ],
            "specific_failures": failed,
            "preserve": preserve,
            "overall_score": tau.scores.overall,
            "hard_failures": list(
                self.HARD_FAILURE_FLAGS.intersection(tau.failure_flags or set())
            ),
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
# Training Tuple Extraction
# ═══════════════════════════════════════════════════════════════════

def extract_training_tuples(tau: Trajectory) -> list[dict]:
    """
    从 trajectory 中抽取 (Q, A_bad, A_good, critique) 三元组
    供 CW-GRPO / DPO 训练使用.
    
    策略: 相邻的 (A_i, A_{i+1}) 配对, 其中 score 更低的是 A_bad.
    """
    tuples = []
    
    for i in range(len(tau.A_history) - 1):
        s_curr = tau.score_history[i] if i < len(tau.score_history) else 0
        s_next = tau.score_history[i + 1] if i + 1 < len(tau.score_history) else 0
        
        # 只有 score 确实有改善的配对才有训练价值
        if abs(s_next - s_curr) < Config.SCORE_IMPROVEMENT_EPS:
            continue
        
        if s_next > s_curr:
            a_bad, a_good = tau.A_history[i], tau.A_history[i + 1]
        else:
            a_bad, a_good = tau.A_history[i + 1], tau.A_history[i]
        
        critique = tau.critiques[i] if i < len(tau.critiques) else {}
        
        tuples.append({
            "Q": tau.Q_history[0] if tau.Q_history else tau.Q,
            "A_bad": a_bad,
            "A_good": a_good,
            "critique": critique,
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
