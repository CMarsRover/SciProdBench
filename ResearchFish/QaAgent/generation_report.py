"""
generation_report.py – 轨迹生成 & 报告展示
============================================

Pipeline 总览:
    Initial Question Q  (来自 e2e_passed_questions JSON)
    ↓
    [SerpAPI / Semantic Scholar] → Retrieval Sources
    ↓
    [OpenAI GPT-4o] → Longform Answer A₀ (synthesis)
    ↓
    [EUExtractor / OpenAI] → EU-DAG (nodes + edges + citations)
    ↓
    [RubricScorer] → Score₀ + Failure Flags
    ↓
    [EvolutionEngine] → 决策: EMIT / REVISE_A / REFINE_Q / RESCUE
    ↓
    ... 迭代直到 score 收敛或达到 max_iters ...
    ↓
    [TrajectoryStore] → 保存 .final.json
    ↓
    [ReportGenerator] → 生成 Markdown 报告

使用方式:
    export OPENAI_API_KEY=sk-...
    export SERPAPI_KEY=...           # 可选, 没有时退化为 Semantic Scholar
    python generation_report.py
"""

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import yaml

# ─── 把 deepresearch 加入 Python 路径 ──────────────────────────────
_DEEP_DIR = Path(__file__).parent / "deepresearch"
sys.path.insert(0, str(_DEEP_DIR))

# ─── 从 gpt.yaml 加载配置 ────────────────────────────────────────
_GPT_YAML = Path(__file__).parent.parent / "config" / "gpt.yaml"
_gpt_cfg: dict = {}
if _GPT_YAML.exists():
    with open(_GPT_YAML, encoding="utf-8") as _f:
        _gpt_cfg = yaml.safe_load(_f) or {}

from retriever import ScienceRetriever
from synthesizer import ResearchSynthesizer
from eu_extractor import EUExtractor
from rubric_scorer import RubricScorer
from question_rewriter import QuestionRewriter
from trajectory_store import TrajectoryStore
from models import (
    Trajectory, EvolutionAction, Decision,
    EpistemicGraph, Citation, QualityTier, RubricScores,
)


# ═══════════════════════════════════════════════════════════════════
# Config
# ═══════════════════════════════════════════════════════════════════

class Config:
    # 迭代控制
    MAX_ITERS = 3                       # 演示跑3轮即可，节省 API 费用
    EMIT_THRESHOLD = 0.75               # 达到此分数即 EMIT
    PLATEAU_WINDOW = 2
    SCORE_IMPROVEMENT_EPS = 0.02

    # ── API Keys & Endpoints (优先读 gpt.yaml, 再读环境变量) ────────
    SERPER_API_KEY: str = (
        os.getenv("SERPER_API_KEY")
        or _gpt_cfg.get("serper_api_key", "1ad52639b8a625855aae160ee81576a57e08ccb1")
    )
    SERPAPI_KEY: str = os.getenv("SERPAPI_KEY", "")  # 旧字段兼容

    OPENAI_API_KEY: str = (
        os.getenv("OPENAI_API_KEY")
        or _gpt_cfg.get("api_key", "")
    )
    OPENAI_BASE_URL: str = (
        os.getenv("OPENAI_BASE_URL")
        or _gpt_cfg.get("api_base_url", "")   # e.g. http://35.220.164.252:3888/v1
    )
    OPENAI_MODEL: str = (
        os.getenv("OPENAI_MODEL")
        or _gpt_cfg.get("model_name", "gpt-4o")
    )
    EU_MODEL: str = OPENAI_MODEL          # EU 抽取用同一个模型
    EU_EXTRACTOR_MODEL: str = OPENAI_MODEL

    # "google_scholar" → 走 Serper; "semantic_scholar" → 免费 API
    SCHOLAR_ENGINES = ["google_scholar", "semantic_scholar"]
    MAX_SOURCES_PER_QUERY = 10

    # 输出路径
    STORE_PATH = str(Path(__file__).parent / "trajectories")
    REPORT_DIR = Path(__file__).parent / "reports"

    # 数据源
    DATA_FILE = Path(__file__).parent / "e2e_passed_questions_20260415_191950.json"
    QUESTION_OFFSET = 2                 # 从第几条开始 (0-indexed)
    NUM_QUESTIONS = 2                   # 连续跑几条


# ═══════════════════════════════════════════════════════════════════
# Evolution Engine (独立，不依赖 FastAPI)
# ═══════════════════════════════════════════════════════════════════

class EvolutionEngine:
    """
    9-rule 决策状态机 (与 deepresearch/main.py 保持一致).
    直接调用组件, 无需 HTTP.
    """

    HARD_FAILURE_FLAGS = {"E2_no_verdict", "S1_no_synthesis", "C1_ungrounded", "F2_premature_abstention"}

    def __init__(
        self,
        config: Config,
        retriever: ScienceRetriever,
        synthesizer: ResearchSynthesizer,
        extractor: EUExtractor,
        scorer: RubricScorer,
        rewriter: QuestionRewriter,
        store: TrajectoryStore,
    ):
        self.config = config
        self.retriever = retriever
        self.synthesizer = synthesizer
        self.extractor = extractor
        self.scorer = scorer
        self.rewriter = rewriter
        self.store = store

    # ─── Main loop ────────────────────────────────────────────────
    async def run_loop(self, tau: Trajectory, progress_cb=None) -> Trajectory:
        while True:
            action, rule = self._decide(tau)

            decision = Decision(
                iter=tau.iter,
                action=action,
                rule_fired=rule,
                triggering_signals=list(tau.failure_flags) if tau.failure_flags else [],
                timestamp=datetime.utcnow().isoformat(),
            )

            if progress_cb:
                progress_cb(tau, action, rule)

            if action in (EvolutionAction.EMIT, EvolutionAction.ABORT):
                tau.decision_log.append(decision)
                if action == EvolutionAction.ABORT:
                    tau.status = "aborted"
                return tau

            tau = await self._execute(tau, action)
            tau.decision_log.append(decision)
            tau.iter += 1
            self.store.save_checkpoint(tau)

    # ─── Decision policy ──────────────────────────────────────────
    def _decide(self, tau: Trajectory) -> tuple[EvolutionAction, int]:
        if tau.iter == 0:
            return EvolutionAction.RUN, 1
        if not tau.A or tau.dag_parse_failed:
            return EvolutionAction.ABORT, 2
        if tau.failure_flags and "premise_uncheckable" in tau.failure_flags:
            return EvolutionAction.REFINE_Q, 3

        has_hard = bool(tau.failure_flags and self.HARD_FAILURE_FLAGS.intersection(tau.failure_flags))

        if tau.scores and tau.scores.overall >= self.config.EMIT_THRESHOLD and not has_hard:
            return EvolutionAction.EMIT, 4
        if tau.iter >= self.config.MAX_ITERS:
            return EvolutionAction.EMIT, 5
        if self._consecutive_revise_no_improve(tau):
            return EvolutionAction.RESCUE, 6
        if has_hard:
            return EvolutionAction.REVISE_A, 7
        if self._score_improved_last_iter(tau):
            return EvolutionAction.REVISE_A, 8
        return EvolutionAction.RESCUE, 9

    # ─── Execute steps ────────────────────────────────────────────
    async def _execute(self, tau: Trajectory, action: EvolutionAction) -> Trajectory:
        handlers = {
            EvolutionAction.RUN: self._execute_run,
            EvolutionAction.REFINE_Q: self._execute_refine_q,
            EvolutionAction.REVISE_A: self._execute_revise_a,
            EvolutionAction.RESCUE: self._execute_rescue,
        }
        return await handlers[action](tau)

    async def _execute_run(self, tau: Trajectory) -> Trajectory:
        print(f"    [RUN] 检索文献...")
        sources = await self.retriever.search(
            query=tau.Q,
            engines=self.config.SCHOLAR_ENGINES,
            max_results=self.config.MAX_SOURCES_PER_QUERY,
            seed_context=tau.seed_paper_context,
        )
        tau.last_sources = sources
        print(f"    [RUN] 检索到 {len(sources)} 篇文献, 开始 synthesis...")

        answer, citations_raw = await self.synthesizer.generate(
            question=tau.Q,
            sources=sources,
            mode="fresh",
        )

        tau.A = answer
        tau.A_history.append(answer)
        tau.citations = citations_raw

        try:
            print(f"    [RUN] 解析 EU-DAG...")
            tau.DAG = await self.extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception as e:
            tau.dag_parse_failed = True
            tau.dag_parse_error = str(e)
            print(f"    [RUN] DAG 解析失败: {e}")
            return tau

        tau.scores = self.scorer.score(tau.DAG, tau.Q)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)
        print(f"    [RUN] Score = {tau.scores.overall:.3f}, flags = {tau.failure_flags}")
        return tau

    async def _execute_revise_a(self, tau: Trajectory) -> Trajectory:
        critique = self._build_critique(tau)
        tau.critiques.append(critique)

        sources = tau.last_sources
        if "C1_ungrounded" in (tau.failure_flags or set()):
            additional = await self.retriever.search(
                query=tau.Q,
                engines=self.config.SCHOLAR_ENGINES,
                max_results=5,
                exclude_urls=[s.url for s in tau.last_sources],
            )
            sources = tau.last_sources + additional

        print(f"    [REVISE_A] 发送 critique 给 GPT 进行修订...")
        answer, citations_raw = await self.synthesizer.generate(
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
            tau.DAG = await self.extractor.parse(answer, citations_raw)
            tau.dag_parse_failed = False
        except Exception:
            tau.dag_parse_failed = True
            return tau

        tau.scores = self.scorer.score(tau.DAG, tau.Q)
        tau.failure_flags = set(tau.scores.failure_flags)
        tau.score_history.append(tau.scores.overall)
        print(f"    [REVISE_A] Score = {tau.scores.overall:.3f}, flags = {tau.failure_flags}")
        return tau

    async def _execute_refine_q(self, tau: Trajectory) -> Trajectory:
        print(f"    [REFINE_Q] 精炼问题...")
        new_q = await self.rewriter.rewrite_with_feedback(
            question=tau.Q,
            feedback={
                "type": "premise_issue",
                "details": [f for f in tau.failure_flags if "premise" in f],
                "prior_scores": tau.scores.to_dict() if tau.scores else {},
            },
        )
        tau.Q_history.append(tau.Q)
        tau.Q = new_q
        return await self._execute_run(tau)

    async def _execute_rescue(self, tau: Trajectory) -> Trajectory:
        print(f"    [RESCUE] 重构问题...")
        new_q = await self.rewriter.rescue(
            original=tau.Q_history[0] if tau.Q_history else tau.Q,
            failed_candidate=tau.Q,
            failure_reason=self._summarize_plateau(tau),
        )
        tau.Q_history.append(tau.Q)
        tau.Q = new_q
        return await self._execute_run(tau)

    # ─── Helpers ──────────────────────────────────────────────────
    def _build_critique(self, tau: Trajectory) -> dict:
        if not tau.scores:
            return {"message": "No scores available"}
        failed = [
            {
                "criterion_id": cid,
                "score": val,
                "expected_remedy": self.scorer.get_remedy_hint(cid),
            }
            for cid, val in tau.scores.criterion_scores.items()
            if val < 1.0
        ]
        preserve = [cid for cid, val in tau.scores.criterion_scores.items() if val >= 1.0]
        return {
            "failed_dimensions": [d for d, s in tau.scores.dim_scores.items() if s < 0.7],
            "specific_failures": failed,
            "preserve": preserve,
            "overall_score": tau.scores.overall,
            "hard_failures": list(self.HARD_FAILURE_FLAGS.intersection(tau.failure_flags or set())),
        }

    def _consecutive_revise_no_improve(self, tau: Trajectory) -> bool:
        recent = tau.decision_log[-self.config.PLATEAU_WINDOW:]
        if len(recent) < self.config.PLATEAU_WINDOW:
            return False
        if not all(d.action == EvolutionAction.REVISE_A for d in recent):
            return False
        scores = tau.score_history[-self.config.PLATEAU_WINDOW - 1:]
        if len(scores) < self.config.PLATEAU_WINDOW + 1:
            return False
        return (scores[-1] - scores[-self.config.PLATEAU_WINDOW - 1]) < self.config.SCORE_IMPROVEMENT_EPS

    def _score_improved_last_iter(self, tau: Trajectory) -> bool:
        if len(tau.score_history) < 2:
            return False
        return (tau.score_history[-1] - tau.score_history[-2]) >= self.config.SCORE_IMPROVEMENT_EPS

    def _summarize_plateau(self, tau: Trajectory) -> str:
        return (
            f"Score plateaued at {tau.score_history[-1]:.3f} "
            f"after {tau.iter} iterations. "
            f"Persistent failures: {', '.join(tau.failure_flags or set())}"
        )


# ═══════════════════════════════════════════════════════════════════
# Training Tuple Extraction
# ═══════════════════════════════════════════════════════════════════

def extract_training_tuples(tau: Trajectory, eps: float = Config.SCORE_IMPROVEMENT_EPS) -> list[dict]:
    """
    从 trajectory 中抽取 (Q, A_bad, A_good, critique) 三元组
    供 CW-GRPO / DPO 训练使用.
    """
    tuples = []
    for i in range(len(tau.A_history) - 1):
        s_curr = tau.score_history[i] if i < len(tau.score_history) else 0
        s_next = tau.score_history[i + 1] if i + 1 < len(tau.score_history) else 0
        if abs(s_next - s_curr) < eps:
            continue
        if s_next > s_curr:
            a_bad, a_good = tau.A_history[i], tau.A_history[i + 1]
        else:
            a_bad, a_good = tau.A_history[i + 1], tau.A_history[i]
        tuples.append({
            "Q": tau.Q_history[0] if tau.Q_history else tau.Q,
            "A_bad": a_bad,
            "A_good": a_good,
            "critique": tau.critiques[i] if i < len(tau.critiques) else {},
            "score_delta": abs(s_next - s_curr),
            "iter_pair": [i, i + 1],
        })
    tuples.sort(key=lambda x: x["score_delta"], reverse=True)
    return tuples


# ═══════════════════════════════════════════════════════════════════
# Quality Tier
# ═══════════════════════════════════════════════════════════════════

def assign_quality_tier(tau: Trajectory) -> QualityTier:
    hard_flags = EvolutionEngine.HARD_FAILURE_FLAGS
    if tau.status == "aborted":
        return QualityTier.REJECTED
    if tau.scores and tau.scores.overall >= 0.85 and not hard_flags.intersection(tau.failure_flags or set()):
        return QualityTier.GOLD
    if tau.scores and tau.scores.overall >= 0.65:
        return QualityTier.SILVER
    return QualityTier.REJECTED


# ═══════════════════════════════════════════════════════════════════
# Markdown Report Generator
# ═══════════════════════════════════════════════════════════════════

def generate_markdown_report(tau: Trajectory, q_meta: dict) -> str:
    """生成单个 trajectory 的 Markdown 报告."""

    tier = tau.quality_tier.value.upper() if tau.quality_tier else "N/A"
    final_score = tau.scores.overall if tau.scores else 0.0
    dag_summary = tau.DAG.summary() if tau.DAG else {}

    lines = [
        f"# Trajectory Report — {tau.id[:8]}",
        f"",
        f"> **Generated**: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ",
        f"> **Paper**: {q_meta.get('paper_id', 'N/A')}  ",
        f"> **Question ID**: {q_meta.get('question_id', 'N/A')}",
        f"",
        f"---",
        f"",
        f"## 1. Question",
        f"",
        f"**Original (from e2e data)**:",
        f"> {q_meta.get('original_question', tau.Q)}",
        f"",
    ]

    if len(tau.Q_history) > 1:
        lines += [
            f"**Question Evolution** ({len(tau.Q_history)} versions):",
            f"",
        ]
        for i, q in enumerate(tau.Q_history):
            lines.append(f"- `v{i}`: {q}")
        lines += [
            f"- `final`: {tau.Q}",
            f"",
        ]

    lines += [
        f"---",
        f"",
        f"## 2. Quality Summary",
        f"",
        f"| 维度 | 值 |",
        f"|------|-----|",
        f"| Quality Tier | **{tier}** |",
        f"| Final Score | **{final_score:.4f}** |",
        f"| Iterations | {tau.iter} |",
        f"| Status | {tau.status} |",
        f"| Score History | {' → '.join(f'{s:.3f}' for s in tau.score_history)} |",
        f"",
    ]

    # Dim scores table
    if tau.scores:
        lines += [
            f"### Dimension Scores",
            f"",
            f"| Dimension | Score | Weight |",
            f"|-----------|-------|--------|",
        ]
        dim_weights = {
            "explicit": 0.20, "implicit": 0.20, "synthesis": 0.20,
            "citations": 0.15, "communication": 0.10, "instruction_following": 0.15,
        }
        for dim, score in tau.scores.dim_scores.items():
            w = dim_weights.get(dim, 0)
            bar = "🟢" if score >= 0.7 else ("🟡" if score >= 0.4 else "🔴")
            lines.append(f"| {dim} | {bar} {score:.3f} | {w:.0%} |")
        lines.append(f"")

        if tau.scores.failure_flags:
            lines += [
                f"### Failure Flags",
                f"",
            ]
            for flag in tau.scores.failure_flags:
                lines.append(f"- `{flag}`")
            lines.append(f"")

    lines += [
        f"---",
        f"",
        f"## 3. Decision Log",
        f"",
        f"| Iter | Action | Rule | Triggered By |",
        f"|------|--------|------|--------------|",
    ]
    for d in tau.decision_log:
        signals = ", ".join(d.triggering_signals[:3]) if d.triggering_signals else "—"
        lines.append(f"| {d.iter} | `{d.action.value}` | Rule {d.rule_fired} | {signals} |")
    lines.append(f"")

    # EU-DAG summary
    if dag_summary:
        lines += [
            f"---",
            f"",
            f"## 4. EU-DAG Summary",
            f"",
            f"| 指标 | 值 |",
            f"|------|-----|",
            f"| Total Nodes | {dag_summary.get('total_nodes', 0)} |",
            f"| Total Edges | {dag_summary.get('total_edges', 0)} |",
            f"| Has Verdict | {'✅' if dag_summary.get('has_verdict') else '❌'} |",
            f"| Has PremiseCheck | {'✅' if dag_summary.get('has_premise_check') else '❌'} |",
            f"| Citation Coverage | {dag_summary.get('citation_coverage', 0):.1%} |",
            f"| Synthesis Edges | {dag_summary.get('synthesis_edges', 0)} |",
            f"",
            f"**Node Type Distribution**:",
            f"",
        ]
        for node_type, count in sorted(dag_summary.get("node_types", {}).items()):
            lines.append(f"- `{node_type}`: {count}")
        lines.append(f"")

    # Training tuples
    tuples = tau.training_tuples or []
    lines += [
        f"---",
        f"",
        f"## 5. Training Tuples (CW-GRPO)",
        f"",
        f"共生成 **{len(tuples)}** 个训练三元组 (Q, A_bad, A_good, critique).",
        f"",
    ]
    for i, t in enumerate(tuples[:3]):  # 只展示前3个
        lines += [
            f"### Tuple {i + 1}  (score_delta = {t['score_delta']:.3f})",
            f"",
            f"**Iter pair**: {t['iter_pair'][0]} → {t['iter_pair'][1]}",
            f"",
            f"**A_bad** (score 较低, {len(t['A_bad'])} chars):",
            f"",
            f"```",
            t["A_bad"][:600] + ("..." if len(t["A_bad"]) > 600 else ""),
            f"```",
            f"",
            f"**A_good** (score 较高, {len(t['A_good'])} chars):",
            f"",
            f"```",
            t["A_good"][:600] + ("..." if len(t["A_good"]) > 600 else ""),
            f"```",
            f"",
        ]
        if t["critique"]:
            failed_dims = t["critique"].get("failed_dimensions", [])
            if failed_dims:
                lines.append(f"**Critique failed dims**: {', '.join(failed_dims)}")
                lines.append(f"")

    # Best answer
    if tau.A:
        lines += [
            f"---",
            f"",
            f"## 6. Best Answer (iter {tau.iter})",
            f"",
            tau.A,
            f"",
        ]

    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════
# Main Runner
# ═══════════════════════════════════════════════════════════════════

async def run_question(
    q_meta: dict,
    engine: EvolutionEngine,
    store: TrajectoryStore,
    paper_id: str,
) -> Trajectory:
    """运行单个问题的完整 trajectory 进化."""

    tid = str(uuid.uuid4())
    question = q_meta["text"]

    # 从 source_subgraph 构造 seed_paper_context
    subgraph = q_meta.get("source_subgraph", {})
    seed_ctx_parts = [f"Paper: {paper_id}"]
    for node_id, node_data in subgraph.get("nodes", {}).items():
        seed_ctx_parts.append(f"[{node_data['dimension']}] {node_data['text']}")
    for cp_id, cp_data in subgraph.get("cited_papers", {}).items():
        seed_ctx_parts.append(f"Cited: {cp_data['title']}")
    seed_paper_context = " | ".join(seed_ctx_parts)

    tau = Trajectory(
        id=tid,
        Q=question,
        Q_history=[question],
        seed_paper_context=seed_paper_context,
        max_iters=Config.MAX_ITERS,
        emit_threshold=Config.EMIT_THRESHOLD,
        status="running",
    )

    store.save_checkpoint(tau)

    print(f"\n{'='*60}")
    print(f"  Question: {question[:80]}...")
    print(f"  Trajectory ID: {tid[:8]}")
    print(f"{'='*60}")

    def progress_cb(t: Trajectory, action: EvolutionAction, rule: int):
        score_str = f"{t.scores.overall:.3f}" if t.scores else "—"
        print(f"  iter={t.iter:02d}  action={action.value:<10}  rule={rule}  score={score_str}")

    tau = await engine.run_loop(tau, progress_cb=progress_cb)

    # 后处理
    tau.quality_tier = assign_quality_tier(tau)
    tau.training_tuples = extract_training_tuples(tau)
    tau.status = "completed" if tau.status != "aborted" else "aborted"
    store.save_final(tau)

    return tau


async def main():
    # ─── 检查 API key ────────────────────────────────────────────
    if not Config.OPENAI_API_KEY:
        print("❌ 请设置环境变量 OPENAI_API_KEY")
        print("   export OPENAI_API_KEY=sk-...")
        sys.exit(1)

    if not Config.SERPAPI_KEY:
        print("⚠️  SERPAPI_KEY 未设置, 将仅使用 Semantic Scholar (免费 API)")

    # ─── 加载数据 ────────────────────────────────────────────────
    print(f"\n📂 加载数据: {Config.DATA_FILE.name}")
    with open(Config.DATA_FILE, encoding="utf-8") as f:
        data = json.load(f)

    paper_id = data.get("paper_id", "unknown")
    questions = data["passed_questions"][Config.QUESTION_OFFSET : Config.QUESTION_OFFSET + Config.NUM_QUESTIONS]
    print(f"   Paper ID: {paper_id}")
    print(f"   选取前 {len(questions)} 条问题进行轨迹生成")

    # ─── 初始化组件 ──────────────────────────────────────────────
    print("\n🔧 初始化组件...")
    retriever = ScienceRetriever(Config)
    synthesizer = ResearchSynthesizer(Config)
    extractor = EUExtractor(Config)
    scorer = RubricScorer()
    rewriter = QuestionRewriter(Config)
    store = TrajectoryStore(Config.STORE_PATH)

    engine = EvolutionEngine(
        config=Config,
        retriever=retriever,
        synthesizer=synthesizer,
        extractor=extractor,
        scorer=scorer,
        rewriter=rewriter,
        store=store,
    )

    # ─── 输出目录 ────────────────────────────────────────────────
    Config.REPORT_DIR.mkdir(parents=True, exist_ok=True)

    # ─── 逐题运行 ────────────────────────────────────────────────
    all_results = []
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    for idx, q_meta in enumerate(questions):
        print(f"\n[{idx+1}/{len(questions)}] 开始处理: {q_meta['question_id']}")
        try:
            tau = await run_question(q_meta, engine, store, paper_id)
            all_results.append((q_meta, tau))

            # 生成单题 Markdown 报告
            report_md = generate_markdown_report(tau, {**q_meta, "paper_id": paper_id, "original_question": q_meta["text"]})
            report_path = Config.REPORT_DIR / f"trajectory_{q_meta['question_id']}_{timestamp}.md"
            report_path.write_text(report_md, encoding="utf-8")
            print(f"\n  ✅ 报告已保存: {report_path.name}")

        except Exception as e:
            print(f"\n  ❌ 问题 {q_meta['question_id']} 处理失败: {e}")
            import traceback
            traceback.print_exc()

    # ─── 生成汇总报告 ────────────────────────────────────────────
    if all_results:
        _write_summary_report(all_results, paper_id, timestamp)

    print(f"\n🎉 完成! 共处理 {len(all_results)} 条问题")
    print(f"   轨迹存储: {Config.STORE_PATH}/")
    print(f"   报告目录: {Config.REPORT_DIR}/")


def _write_summary_report(results: list[tuple], paper_id: str, timestamp: str):
    """生成所有问题的汇总对比报告."""

    summary_lines = [
        f"# Trajectory Generation Summary",
        f"",
        f"> **Paper**: {paper_id}  ",
        f"> **Timestamp**: {timestamp}  ",
        f"> **Questions Processed**: {len(results)}",
        f"",
        f"---",
        f"",
        f"## Overview Table",
        f"",
        f"| # | Question ID | Quality | Score | Iters | Status | Training Tuples |",
        f"|---|-------------|---------|-------|-------|--------|----------------|",
    ]

    for i, (q_meta, tau) in enumerate(results):
        tier = tau.quality_tier.value if tau.quality_tier else "N/A"
        score = f"{tau.scores.overall:.4f}" if tau.scores else "—"
        tuples = len(tau.training_tuples or [])
        summary_lines.append(
            f"| {i+1} | `{q_meta['question_id']}` | **{tier}** | {score} | "
            f"{tau.iter} | {tau.status} | {tuples} |"
        )

    summary_lines += [
        f"",
        f"---",
        f"",
        f"## Per-Question Details",
        f"",
    ]

    for i, (q_meta, tau) in enumerate(results):
        score_hist = " → ".join(f"{s:.3f}" for s in tau.score_history)
        flags = ", ".join(f"`{f}`" for f in (tau.failure_flags or set()))
        summary_lines += [
            f"### Q{i+1}: {q_meta['question_id']}",
            f"",
            f"> {q_meta['text'][:150]}...",
            f"",
            f"- **Score progression**: {score_hist or '(no scores)'}",
            f"- **Final failure flags**: {flags or 'none'}",
            f"- **Training tuples**: {len(tau.training_tuples or [])}",
            f"- **Trajectory file**: `trajectories/{tau.id}.final.json`",
            f"",
        ]

    summary_path = Config.REPORT_DIR / f"summary_{timestamp}.md"
    summary_path.write_text("\n".join(summary_lines), encoding="utf-8")
    print(f"\n  📊 汇总报告: {summary_path.name}")


if __name__ == "__main__":
    asyncio.run(main())
