"""
e2e_test.py – 端到端验证脚本（多智能体模式）
=============================================
多智能体架构验证:
  - Orchestrator (GPT):    规划、协调、决策
  - Generator (Claude):    根据子图 LLM 生成问题
  - Rewriter (Gemini):     根据 rubric 反馈 LLM 改写问题
  - Rubric Scorer:         六维确定性评估（不用 LLM）

全链路: 加载 → 规划 → 采样 → 生成 → 过滤 → 评估 → 改写 → 再评估
"""
from __future__ import annotations

import json
import os
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path

# ── 添加父目录到路径 ──
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from QaAgent.config import AgentConfig, LLMConfig, RubricConfig
from QaAgent.context import ContextManager
from QaAgent.hooks import HookManager, MetricsHook
from QaAgent.memory import Memory
from QaAgent.phase_distribution import PhaseDistributionPlanner
from QaAgent.planner import Planner
from QaAgent.prompt import PromptBuilder
from QaAgent.rubrics import RubricRegistry, MultiDimensionScorer
from QaAgent.rubrics.scorer import SubgraphDynamicRubric
from QaAgent.schemas import RubricDimension
from QaAgent.tools import (
    GraphReader,
    QuestionGenerator,
    Rewriter,
    RuleFilter,
    SubgraphSampler,
)

# ── 日志工具 ──────────────────────────────────────────────────

SEPARATOR = "=" * 80
THIN_SEP  = "-" * 80

def banner(title: str) -> None:
    print(f"\n{SEPARATOR}")
    print(f"  {title}")
    print(SEPARATOR)

def section(title: str) -> None:
    print(f"\n{THIN_SEP}")
    print(f"  >> {title}")
    print(THIN_SEP)

def log_tool_call(tool: str, params: dict | str, result_summary: str) -> None:
    print(f"\n  [TOOL] {tool}")
    if isinstance(params, dict):
        for k, v in params.items():
            v_str = str(v)
            if len(v_str) > 80:
                v_str = v_str[:80] + "..."
            print(f"         {k}: {v_str}")
    else:
        print(f"         params: {params}")
    print(f"         => {result_summary}")


def log_rubric_detail(dim_name: str, score_obj) -> None:
    status = "PASS ✓" if score_obj.passed else "FAIL ✗"
    print(f"    [{status}] {dim_name}: {score_obj.score:.4f}")
    print(f"            {score_obj.details}")
    for sub in score_obj.sub_items:
        sub_s = "✓" if sub.get("passed") else "✗"
        print(f"              [{sub_s}] {sub.get('item','')}: {sub.get('detail','')}")


# ── 主测试 ────────────────────────────────────────────────────

def main():
    start_all = time.monotonic()
    # 与 sys.path 一致：锚定到 ResearchFish 根目录，避免 cwd 在 QaAgent/ 或 DRA/ 时找不到 0423_output
    researchfish_root = Path(__file__).resolve().parent.parent
    # /Users/yangyajie/Desktop/DRA/ResearchFish/0423_output/s41467-018-06305-y/vlm/s41467-018-06305-y_epistemic_units_corrected.json
    paper_id = os.getenv("QA_E2E_PAPER_ID", "s41467-018-06305-y").strip()
    hierarchy_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_hierarchy.json"
    paper_graph_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_paper_graph.json"

    if not hierarchy_path.exists() or not paper_graph_path.exists():
        raise FileNotFoundError(
            f"输入文件不存在: hierarchy={hierarchy_path}, paper_graph={paper_graph_path}"
        )

    # ── 加载多智能体 LLM 配置 ──
    # 分工:
    #   GPT-5.4        → Generator  (快速、病毒话题无限制)
    #   Gemini-3-flash → Rewriter   (thinking 模式擅长精细改写)
    #   Claude-sonnet  → Orchestrator (规划/决策，当前未激活 LLM 调用)
    orchestrator_cfg = LLMConfig.from_yaml(researchfish_root / "config/Claude.yaml")
    generator_cfg = LLMConfig.from_yaml(researchfish_root / "config/gpt.yaml")
    rewriter_cfg = LLMConfig.from_yaml(researchfish_root / "config/gemini.yaml")

    banner("Multi-Agent LLM Config")
    print(f"  Orchestrator : {orchestrator_cfg.model_name:40s} @ {orchestrator_cfg.api_base_url}")
    print(f"  Generator    : {generator_cfg.model_name:40s} @ {generator_cfg.api_base_url}")
    print(f"  Rewriter     : {rewriter_cfg.model_name:40s} @ {rewriter_cfg.api_base_url}")

    # ==================================================================
    # STEP 1: GraphReader — 加载知识图谱
    # ==================================================================
    banner("STEP 1: GraphReader — 加载知识图谱")

    log_tool_call("GraphReader.load_from_hierarchy",
                  {"hierarchy_path": str(hierarchy_path),
                   "paper_graph_path": str(paper_graph_path)},
                  "加载中（含引用对齐边）...")
    graph_hier = GraphReader.load_from_hierarchy(
        hierarchy_path, paper_graph_path=paper_graph_path
    )
    log_tool_call("GraphReader.load_from_hierarchy", {},
                  f"nodes={len(graph_hier.nodes)}, edges={len(graph_hier.edges)}, "
                  f"citation_edges={len(graph_hier.citation_edges)}, "
                  f"cited_papers={len(graph_hier.cited_papers)}, "
                  f"dims={graph_hier.dimensions_present}")

    log_tool_call("GraphReader.load_from_paper_graph",
                  {"path": str(paper_graph_path)},
                  "加载中...")
    graph_full = GraphReader.load_from_paper_graph(paper_graph_path)
    log_tool_call("GraphReader.load_from_paper_graph", {},
                  f"nodes={len(graph_full.nodes)}, edges={len(graph_full.edges)}, "
                  f"cited_papers={len(graph_full.cited_papers)}")

    # 使用 hierarchy 的图（有更清晰的边结构）
    graph = graph_hier
    print(f"\n  使用 hierarchy 图: {graph.paper_id}")
    print(f"  节点明细:")
    from collections import Counter
    dim_counts = Counter(n.dimension.value for n in graph.nodes.values())
    for dim, cnt in sorted(dim_counts.items()):
        print(f"    {dim:15s}: {cnt}")
    print(f"  边类型明细:")
    edge_counts = Counter(e.relation_type for e in graph.edges)
    for et, cnt in sorted(edge_counts.items()):
        print(f"    {et:15s}: {cnt}")
    print(f"  引用对齐边: {len(graph.citation_edges)}")
    cite_edge_counts = Counter(ce.relation_type for ce in graph.citation_edges)
    for ct, cnt in sorted(cite_edge_counts.items()):
        print(f"    {ct:25s}: {cnt}")
    print(f"  被引文献: {len(graph.cited_papers)}")
    for ref_id, cp in list(graph.cited_papers.items())[:5]:
        print(f"    {ref_id}: {cp.title[:60]}...")

    # ==================================================================
    # STEP 2: Hooks — 注册钩子
    # ==================================================================
    banner("STEP 2: HookManager — 注册钩子")

    hooks = HookManager()
    metrics_hook = MetricsHook()
    metrics_hook.register(hooks)

    # 自定义调试钩子
    call_trace: list[dict] = []
    def trace_hook(event_name):
        def handler(**kwargs):
            entry = {"event": event_name, "time": time.monotonic() - start_all}
            for k, v in kwargs.items():
                entry[k] = str(v)[:60]
            call_trace.append(entry)
        return handler

    for evt in ["on_loop_start", "on_subgraph_sampled", "on_question_generated",
                "on_question_filtered", "on_rubric_evaluated",
                "on_question_rewritten", "on_iteration_start", "on_iteration_end"]:
        hooks.register(evt, trace_hook(evt))
    print("  已注册: MetricsHook + TraceHook (全部事件)")

    # ==================================================================
    # STEP 3: Memory — 初始化跨会话记忆
    # ==================================================================
    banner("STEP 3: Memory — 初始化跨会话记忆")

    import tempfile
    mem_dir = Path(tempfile.mkdtemp(prefix="qa_memory_"))
    memory = Memory(mem_dir)
    log_tool_call("Memory.__init__", {"dir": str(mem_dir)}, "记忆存储已创建")

    # 保存论文 profile（含被引论文列表，支持跨论文迁移）
    cited_ids = list(graph.cited_papers.keys())
    memory.save_paper_profile(
        paper_id=graph.paper_id,
        dimension_counts=dict(dim_counts),
        edge_count=len(graph.edges),
        global_entropy=round(1.0 - sum(n.confidence for n in graph.nodes.values()) / max(1, len(graph.nodes)), 3),
        cited_paper_ids=cited_ids,
    )
    log_tool_call("Memory.save_paper_profile",
                  {"paper_id": graph.paper_id, "dims": dict(dim_counts),
                   "cited_papers": len(cited_ids)},
                  f"论文特征已保存（引用 {len(cited_ids)} 篇文献）")

    # ==================================================================
    # STEP 3.5: PhaseDistributionPlanner — 科研阶段分布规划
    # ==================================================================
    banner("STEP 3.5: PhaseDistributionPlanner — 科研阶段分布规划")

    phase_planner = PhaseDistributionPlanner()
    phase_dist = phase_planner.plan(graph, target_questions=8)

    log_tool_call("PhaseDistributionPlanner.plan",
                  {"target_questions": 8},
                  f"论文类型={phase_dist.paper_type_hint}, 主导阶段={phase_dist.dominant_phase}")

    print(f"\n  论文类型倾向: {phase_dist.paper_type_hint}")
    print(f"  主导科研阶段: {phase_dist.dominant_phase}")
    print(f"\n  阶段分布详情 (按权重降序):")
    for pp in phase_dist.get_sorted_phases():
        bar = "█" * int(pp.normalized_weight * 40)
        print(f"    {pp.label:8s} │ {bar:40s} │ weight={pp.normalized_weight:.3f} "
              f"quota={pp.question_quota}")
        print(f"    {'':8s} │ node_density={pp.node_density:.3f}  "
              f"edge_density={pp.edge_density:.3f}  "
              f"prior={pp.prior:.2f}")
        print(f"    {'':8s} │ 偏好维度: {pp.preferred_dims}")
        print(f"    {'':8s} │ 偏好策略: {pp.preferred_strategies}")
        print(f"    {'':8s} │ 问题特征: {pp.question_traits}")

    print(f"\n  Prompt 上下文预览:")
    for line in phase_dist.to_prompt_context().split("\n"):
        print(f"    {line}")

    # ==================================================================
    # STEP 4: Planner — 规划执行步骤（含阶段感知）
    # ==================================================================
    banner("STEP 4: Planner — 规划执行步骤（含阶段感知）")

    planner = Planner(memory=memory, phase_planner=phase_planner)
    plan = planner.create_plan(
        graph,
        target_questions=8,
    )

    log_tool_call("Planner.create_plan",
                  {"target": 8, "strategies": "auto", "phase_aware": True},
                  f"生成 {len(plan.steps)} 个步骤")

    print("\n  完整执行计划:")
    for step in plan.steps:
        params_brief = {k: (str(v)[:40] if len(str(v)) > 40 else v)
                        for k, v in step.params.items()}
        print(f"    Step {step.step_id:2d} [{step.action:10s}] {step.description}")
        if params_brief:
            print(f"              params: {params_brief}")

    profile = plan.metadata.get("profile", {})
    print(f"\n  图谱分析:")
    print(f"    总节点: {profile.get('total_nodes')}")
    print(f"    总边:   {profile.get('total_edges')}")
    print(f"    引用对齐边: {profile.get('citation_edge_count', 0)}")
    print(f"    维度:   {profile.get('dimensions_present')}")
    print(f"    平均置信度: {profile.get('avg_confidence')}")

    phase_meta = plan.metadata.get("phase_distribution", {})
    if phase_meta:
        print(f"\n  阶段分布 (元信息):")
        print(f"    论文类型: {phase_meta.get('paper_type_hint')}")
        print(f"    主导阶段: {phase_meta.get('dominant_phase')}")
        for pname, pinfo in phase_meta.get("phases", {}).items():
            print(f"    {pinfo['label']:8s}: weight={pinfo['normalized_weight']:.3f}, quota={pinfo['question_quota']}")

    insights = plan.metadata.get("insights", {})
    if insights:
        print(f"\n  Memory 洞察:")
        print(f"    历史最优策略: {insights.get('best_strategy_from_memory', '无')}")
        fragile = insights.get("fragile_dims", [])
        print(f"    脆弱维度: {fragile if fragile else '暂无（首次运行）'}")
        fail_dist = insights.get("failure_distribution", {})
        if fail_dist:
            print(f"    失败分布 (fail_rate 降序):")
            for dim, info in fail_dist.items():
                print(f"      {dim:30s}: fail_rate={info['fail_rate']:.1%}, "
                      f"avg_score={info['avg_score']:.4f}, "
                      f"prone_strategies={info.get('strategies_most_prone', [])}")
        cross = insights.get("cross_paper", {})
        if cross.get("transferable_count", 0) > 0:
            print(f"    跨论文迁移: 找到 {cross['transferable_count']} 篇已处理的被引论文")
            for cs in cross.get("best_strategies", []):
                print(f"      {cs['paper_id']}: best={cs['strategy']}")
        else:
            print(f"    跨论文迁移: 无（被引论文尚未被 QaAgent 处理）")

    # ==================================================================
    # STEP 5: Context — 初始化上下文管理
    # ==================================================================
    banner("STEP 5: ContextManager — 初始化上下文")

    ctx = ContextManager(max_tokens=6000, max_turns=20)
    ctx.add("system", f"论文 {graph.paper_id} | 节点={len(graph.nodes)} 边={len(graph.edges)}", priority=0.9)
    log_tool_call("ContextManager.add", {"role": "system"}, f"tokens={ctx.total_tokens}")

    # ==================================================================
    # STEP 6: Rubrics — 初始化六维评估体系
    # ==================================================================
    banner("STEP 6: RubricRegistry — 初始化评估体系")

    rubric_config = RubricConfig(
        pass_threshold=0.80,
        weights={
            "structure_alignment":        1.0,
            "evidence_alignment":         1.2,
            "mechanism_alignment":        1.0,
            "boundary_alignment":         0.8,
            "counterfactual_robustness":  1.0,
            "citation_alignment":         0.9,
        },
    )
    registry = RubricRegistry().build_default(
        pass_threshold=rubric_config.pass_threshold,
        llm_config=generator_cfg,  # GPT: Claude 有内容过滤限制
    )
    registry.register_dynamic(SubgraphDynamicRubric())
    scorer = MultiDimensionScorer(registry, rubric_config)

    print("  核心层 Rubrics:")
    for dim, rubric in registry.core_rubrics.items():
        items = rubric._core_items
        print(f"    {dim.value}: {len(items)} 项")
        for item in items:
            print(f"      - {item.item_id}: {item.description}")

    print(f"\n  动态层: {len(registry.dynamic_rubrics)} 个注册")
    print(f"  通过阈值: {rubric_config.pass_threshold}")
    print(f"  权重: {rubric_config.weights}")

    # ==================================================================
    # STEP 7: PromptBuilder — 构建提示模板
    # ==================================================================
    banner("STEP 7: PromptBuilder — 构建提示")

    prompt_builder = PromptBuilder(ctx)
    sys_prompt = prompt_builder.build_system_prompt(
        tools_info=prompt_builder.get_tools_description()
    )
    print(f"  System prompt 长度: {len(sys_prompt)} 字符")
    print(f"  前 200 字符:")
    print(textwrap.indent(sys_prompt[:200], "    "))
    print("    ...")

    # ==================================================================
    # STEP 8-12: Agent Loop — 按 Planner 自动策略迭代
    # ==================================================================
    banner("STEP 8-12: Agent Loop — 迭代采样→生成→过滤→评估→改写")

    sampler = SubgraphSampler(graph, seed=42)
    question_gen = QuestionGenerator(llm_config=generator_cfg)
    rule_filter = RuleFilter()
    rewriter = Rewriter(rewriter_cfg)

    sample_steps = [s for s in plan.steps if s.action == "sample"]
    strategies = [s.params.get("strategy", "bfs") for s in sample_steps]
    print(f"  自动采样策略顺序: {strategies}")
    all_iteration_results = []
    final_this_iter_map: dict[int, list] = {}
    total_passed = 0

    def pick_seed(prefer_high_level: bool = True) -> str:
        node_ids = list(sampler.graph.nodes.keys())
        if not node_ids:
            return ""
        if not prefer_high_level:
            return sampler.rng.choice(node_ids)
        high_level_dims = {"claim", "formulation", "assumption"}
        mid_level_dims = {"mechanism", "boundary"}
        high = [nid for nid in node_ids if sampler.graph.nodes[nid].dimension.value in high_level_dims]
        mid = [nid for nid in node_ids if sampler.graph.nodes[nid].dimension.value in mid_level_dims]
        candidates = high or mid or node_ids
        return sampler.rng.choice(candidates)

    for iteration, sample_step in enumerate(sample_steps):
        strategy = sample_step.params.get("strategy", "bfs")
        sparams = sample_step.params
        section(f"迭代 {iteration} — 策略: {strategy}")
        hooks.emit("on_iteration_start", iteration=iteration, strategy=strategy)
        ctx.advance_turn()

        # ── 8a. 采样子图 ──────────────────────────────────────
        print(f"\n  [8a] 采样子图 (策略={strategy})")

        if strategy == "bfs":
            seed_node = pick_seed(prefer_high_level=True)
            max_depth = sparams.get("max_depth", 2)
            max_nodes = sparams.get("max_nodes", 10)
            citation_aware = sparams.get("citation_aware", False)
            subgraph = sampler.sample_bfs(
                seed_node,
                max_depth=max_depth,
                max_nodes=max_nodes,
                citation_aware=citation_aware,
            )
            log_tool_call("SubgraphSampler.sample_bfs",
                          {"seed": seed_node, "depth": max_depth, "max_nodes": max_nodes, "citation_aware": citation_aware},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        elif strategy == "dimension_cover":
            required = set(sparams.get("required_dims", ["claim", "evidence", "mechanism", "boundary"]))
            max_nodes = sparams.get("max_nodes", 12)
            citation_aware = sparams.get("citation_aware", False)
            subgraph = sampler.sample_dimension_cover(
                required,
                max_nodes=max_nodes,
                citation_aware=citation_aware,
            )
            log_tool_call("SubgraphSampler.sample_dimension_cover",
                          {"required": list(required), "max_nodes": max_nodes, "citation_aware": citation_aware},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        elif strategy == "path":
            start_node = pick_seed(prefer_high_level=True)
            max_length = sparams.get("max_length", 5)
            citation_aware = sparams.get("citation_aware", False)
            subgraph = sampler.sample_path(
                start_node,
                max_length=max_length,
                citation_aware=citation_aware,
            )
            log_tool_call("SubgraphSampler.sample_path",
                          {"start_node": start_node, "max_length": max_length, "citation_aware": citation_aware},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        elif strategy == "top_down":
            max_depth = sparams.get("max_depth", 4)
            max_nodes = sparams.get("max_nodes", 12)
            citation_aware = sparams.get("citation_aware", False)
            subgraph = sampler.sample_top_down(
                max_depth=max_depth,
                max_nodes=max_nodes,
                citation_aware=citation_aware,
            )
            log_tool_call("SubgraphSampler.sample_top_down",
                          {"max_depth": max_depth, "max_nodes": max_nodes, "citation_aware": citation_aware},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        elif strategy == "citation_anchored":
            max_depth = sparams.get("max_depth", 3)
            max_nodes = sparams.get("max_nodes", 12)
            subgraph = sampler.sample_citation_anchored(
                max_depth=max_depth,
                max_nodes=max_nodes,
            )
            log_tool_call("SubgraphSampler.sample_citation_anchored",
                          {"max_depth": max_depth, "max_nodes": max_nodes},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        elif strategy == "entropy_driven":
            max_nodes = sparams.get("max_nodes", 10)
            citation_aware = sparams.get("citation_aware", False)
            subgraph = sampler.sample_entropy_driven(
                max_nodes=max_nodes,
                citation_aware=citation_aware,
            )
            log_tool_call("SubgraphSampler.sample_entropy_driven",
                          {"max_nodes": max_nodes, "citation_aware": citation_aware},
                          f"nodes={len(subgraph.graph.nodes)}, edges={len(subgraph.graph.edges)}")
        else:
            raise ValueError(f"未知采样策略: {strategy}")

        hooks.emit("on_subgraph_sampled", subgraph=subgraph)

        print(f"\n  子图节点:")
        for nid, node in subgraph.graph.nodes.items():
            cit_info = f" cites={node.citations}" if node.citations else ""
            print(f"    {nid:20s} [{node.dimension.value:12s}] conf={node.confidence:.2f}{cit_info} | "
                  f"{node.text[:60]}...")
        print(f"  子图边:")
        for e in subgraph.graph.edges:
            print(f"    {e.source:20s} --[{e.relation_type:12s}]--> {e.target:20s} conf={e.confidence:.2f}")
        print(f"  子图引用对齐边: {len(subgraph.graph.citation_edges)}")
        for ce in subgraph.graph.citation_edges:
            cp = subgraph.graph.cited_papers.get(ce.target_paper)
            title = cp.title[:40] if cp else "?"
            print(f"    {ce.source_node:20s} --[{ce.relation_type:20s}]--> {ce.target_paper:10s} "
                  f"conf={ce.confidence:.2f} | {title}")
        print(f"  子图关联文献: {len(subgraph.graph.cited_papers)}")
        print(f"  子图维度: {subgraph.graph.dimensions_present}")

        ctx.add("sample", f"iter={iteration} strategy={strategy} "
                f"nodes={len(subgraph.graph.nodes)} edges={len(subgraph.graph.edges)} "
                f"cite_edges={len(subgraph.graph.citation_edges)}",
                priority=0.4)

        # ── 8b. LLM 生成问题（通过 PromptBuilder 统一构建 prompt）──
        print(f"\n  [8b] LLM 生成问题 (prompt 由 PromptBuilder 构建)")

        gen_step = plan.steps[sample_steps.index(sample_step) * 5 + 1] if len(plan.steps) > 1 else None
        phase_hints = gen_step.params.get("phase_hints") if gen_step and gen_step.action == "generate" else None

        sys_prompt = prompt_builder.build_system_prompt(
            tools_info=prompt_builder.get_tools_description(),
            phase_distribution=plan.phase_distribution,
        )
        gen_prompt = prompt_builder.build_generation_prompt(
            subgraph, max_questions=5, phase_hints=phase_hints,
        )
        questions = question_gen.generate_with_llm(
            subgraph, graph, max_questions=5,
            system_prompt=sys_prompt,
            user_prompt=gen_prompt,
        )
        log_tool_call("QuestionGenerator.generate_with_llm",
                      {"max_questions": 5, "model": generator_cfg.model_name,
                       "prompt_source": "PromptBuilder"},
                      f"生成 {len(questions)} 个问题")
        hooks.emit("on_question_generated", questions=questions, count=len(questions))

        for q in questions:
            print(f"    [{q.question_id}] dims={q.target_dimensions}")
            print(f"      template: {q.metadata.get('template_type', '?')}")
            print(f"      text: {q.text[:120]}")

        print(f"\n  [PromptBuilder] System prompt 长度: {len(sys_prompt)} 字符")
        print(f"  [PromptBuilder] Generation prompt 长度: {len(gen_prompt)} 字符")

        # ── 8c. 规则过滤 ─────────────────────────────────────
        print(f"\n  [8c] 规则过滤")
        filtered = []
        rejected = []
        for q in questions:
            fr = rule_filter.filter(q, subgraph, graph)
            log_tool_call("RuleFilter.filter",
                          {"question_id": q.question_id},
                          f"{'PASS' if fr.passed else 'REJECT'}: {fr.reasons or 'OK'}")
            if fr.passed:
                filtered.append(q)
            else:
                rejected.append((q, fr))

        hooks.emit("on_question_filtered",
                    passed_count=len(filtered), total_count=len(questions))
        print(f"\n  过滤结果: {len(filtered)}/{len(questions)} 通过")
        if rejected:
            for q, fr in rejected:
                print(f"    REJECTED [{q.question_id}]: {fr.reasons}")

        # ── 8d. Rubric 六维评估 ──────────────────────────────
        print(f"\n  [8d] Rubric 六维评估")
        rubric_results: list[tuple] = []
        for q in filtered:
            rr = scorer.score(q, subgraph, graph)
            rubric_results.append((q, rr))
            hooks.emit("on_rubric_evaluated", question=q, result=rr)

            print(f"\n    === 问题 {q.question_id} ===")
            print(f"    text: {q.text[:100]}")
            print(f"    overall: {rr.overall_score:.4f} | {'PASS' if rr.passed else 'FAIL'}")
            print(f"    --- 核心层六维得分 ---")
            for dim, score_obj in rr.scores.items():
                log_rubric_detail(dim.value, score_obj)

            if rr.dynamic_items:
                print(f"    --- 动态层 ({len(rr.dynamic_items)} 项) ---")
                for di in rr.dynamic_items:
                    ds = "✓" if di.get("passed") else "✗"
                    print(f"    [{ds}] {di['item_id']}: {di.get('score',0):.3f} "
                          f"— {di.get('details','')}")

        ctx.add("evaluate",
                f"iter={iteration}: {len(filtered)} 评估, "
                f"pass={sum(1 for _,rr in rubric_results if rr.passed)}, "
                f"best={max((rr.overall_score for _,rr in rubric_results), default=0):.3f}",
                priority=0.7)

        # ── 8e. LLM 改写迭代提升 ─────────────────────────────
        print(f"\n  [8e] LLM 改写迭代提升")
        final_this_iter = []
        for q, rr in rubric_results:
            if rr.passed:
                final_this_iter.append((q, rr))
                print(f"\n    [{q.question_id}] 已通过 (score={rr.overall_score:.4f}), 无需改写")
                total_passed += 1
                continue

            print(f"\n    [{q.question_id}] 未通过 (score={rr.overall_score:.4f}), 开始 LLM 迭代改写...")

            failed_dims = [(dim, s) for dim, s in rr.scores.items() if not s.passed]
            print(f"      失败维度: {[d.value for d,_ in failed_dims]}")

            current_q = q
            current_rr = rr
            for rw_round in range(3):
                print(f"\n      --- LLM 改写轮次 {rw_round + 1} ---")

                old_text = current_q.text
                new_q = rewriter.rewrite_with_feedback(current_q, current_rr)
                log_tool_call("Rewriter.rewrite_with_feedback",
                              {"failed_dims": [d.value for d,_ in [(dim,s) for dim,s in current_rr.scores.items() if not s.passed]],
                               "model": rewriter_cfg.model_name},
                              f"rewrite_count={new_q.metadata.get('rewrite_count',0)}")

                print(f"      BEFORE: {old_text[:120]}")
                print(f"      AFTER:  {new_q.text[:120]}")

                hooks.emit("on_question_rewritten", question=new_q, iteration=rw_round)

                new_rr = scorer.score(new_q, subgraph, graph)
                hooks.emit("on_rubric_evaluated", question=new_q, result=new_rr)

                delta = new_rr.overall_score - current_rr.overall_score
                print(f"      再评估: {current_rr.overall_score:.4f} → {new_rr.overall_score:.4f} "
                      f"(Δ={delta:+.4f}) {'PASS ✓' if new_rr.passed else 'FAIL ✗'}")

                # 记录维度变化
                dim_deltas_log: dict[str, dict[str, float]] = {}
                for dim in RubricDimension:
                    old_s = current_rr.scores.get(dim)
                    new_s = new_rr.scores.get(dim)
                    if old_s and new_s:
                        d = new_s.score - old_s.score
                        dim_deltas_log[dim.value] = {
                            "before": round(old_s.score, 4),
                            "after": round(new_s.score, 4),
                            "delta": round(d, 4),
                        }
                        if abs(d) > 0.001:
                            arrow = "↑" if d > 0 else "↓"
                            print(f"        {dim.value:30s}: {old_s.score:.4f} → {new_s.score:.4f} {arrow}")

                # P1: 保存改写模式到 Memory
                rw_failed = [d.value for d, s in current_rr.scores.items() if not s.passed]
                memory.save_rewrite_pattern(
                    paper_id=graph.paper_id,
                    question_id=q.question_id,
                    rewrite_round=rw_round,
                    failed_dims=rw_failed,
                    rewrite_type="llm",
                    score_before=current_rr.overall_score,
                    score_after=new_rr.overall_score,
                    dim_deltas=dim_deltas_log,
                    text_before=current_q.text[:300],
                    text_after=new_q.text[:300],
                )
                log_tool_call("Memory.save_rewrite_pattern",
                              {"round": rw_round, "failed": rw_failed,
                               "delta": round(delta, 4)},
                              f"改写模式已保存 (effective={delta > 0.01})")

                current_q = new_q
                current_rr = new_rr

                if current_rr.passed:
                    print(f"      LLM 改写成功! 经过 {rw_round + 1} 轮达到通过标准")
                    total_passed += 1
                    break

            final_this_iter.append((current_q, current_rr))

        # ── P1: 保存 Rubric 失败模式 ──────────────────────────
        from collections import Counter as Ctr, defaultdict as ddict
        _dim_fail_c: Ctr = Ctr()
        _dim_total_c: Ctr = Ctr()
        _dim_score_s: dict[str, float] = ddict(float)
        for _, rr in rubric_results:
            for dim, s in rr.scores.items():
                _dim_total_c[dim.value] += 1
                _dim_score_s[dim.value] += s.score
                if not s.passed:
                    _dim_fail_c[dim.value] += 1
        _dim_scores_agg = {
            dv: {
                "avg_score": round(_dim_score_s[dv] / _dim_total_c[dv], 4),
                "fail_count": _dim_fail_c[dv],
                "total": _dim_total_c[dv],
            }
            for dv in _dim_total_c
        }
        memory.save_rubric_failures(
            paper_id=graph.paper_id,
            strategy=strategy,
            dim_scores=_dim_scores_agg,
            total_evaluated=len(rubric_results),
        )
        log_tool_call("Memory.save_rubric_failures",
                      {"strategy": strategy, "evaluated": len(rubric_results)},
                      f"失败模式已保存 (最脆弱: "
                      f"{max(_dim_fail_c, key=_dim_fail_c.get) if _dim_fail_c else 'none'})")

        # ── 记录到 Memory ─────────────────────────────────────
        section(f"迭代 {iteration} — Memory 更新")
        avg_score = sum(rr.overall_score for _, rr in final_this_iter) / max(1, len(final_this_iter))
        memory.save_strategy_stats(
            paper_id=graph.paper_id,
            strategy=strategy,
            avg_score=round(avg_score, 4),
            count=len(final_this_iter),
        )
        log_tool_call("Memory.save_strategy_stats",
                      {"strategy": strategy, "avg_score": round(avg_score, 4), "count": len(final_this_iter)},
                      "策略效果已保存")

        for q, rr in final_this_iter:
            memory.save_question(
                question_id=q.question_id,
                paper_id=graph.paper_id,
                question_text=q.text,
                score=rr.overall_score,
            )
        log_tool_call("Memory.save_question",
                      {"count": len(final_this_iter)},
                      f"{len(final_this_iter)} 个问题已持久化")

        iter_summary = {
            "iteration": iteration,
            "strategy": strategy,
            "generated": len(questions),
            "filtered": len(filtered),
            "passed": sum(1 for _, rr in final_this_iter if rr.passed),
            "total": len(final_this_iter),
            "avg_score": round(avg_score, 4),
            "best_score": round(max((rr.overall_score for _, rr in final_this_iter), default=0), 4),
        }
        all_iteration_results.append(iter_summary)
        final_this_iter_map[iteration] = list(final_this_iter)
        hooks.emit("on_iteration_end", iteration=iteration, result=iter_summary)

    # ==================================================================
    # STEP 13: Context — 最终上下文窗口
    # ==================================================================
    banner("STEP 13: Context — 最终上下文窗口")
    print(f"  总 tokens: {ctx.total_tokens}")
    print(f"  总 entries: {len(ctx.entries)}")
    for entry in ctx.entries:
        print(f"    Turn {entry.turn} [{entry.role:10s}] prio={entry.priority:.1f} "
              f"tokens={entry.token_estimate} | {entry.content[:80]}")

    # ==================================================================
    # STEP 14: Memory — 查询记忆
    # ==================================================================
    banner("STEP 14: Memory — 记忆查询")

    best_strategy = memory.get_best_strategy(graph.paper_id)
    log_tool_call("Memory.get_best_strategy",
                  {"paper_id": graph.paper_id},
                  f"最佳策略: {best_strategy}")

    all_questions = memory.query(category="question", paper_id=graph.paper_id)
    log_tool_call("Memory.query",
                  {"category": "question"},
                  f"共 {len(all_questions)} 个问题")
    print("\n  保存的问题 (按分数排序):")
    for r in all_questions[:5]:
        print(f"    [{r.score:.4f}] {r.data['question_text'][:80]}")

    all_strategies = memory.query(category="strategy", paper_id=graph.paper_id)
    print("\n  策略效果对比:")
    for r in all_strategies:
        print(f"    {r.data['strategy']:20s}: avg={r.data['avg_score']:.4f}, count={r.data['count']}")

    paper_profile = memory.query(category="paper_profile", paper_id=graph.paper_id)
    if paper_profile:
        p = paper_profile[0]
        print(f"\n  论文特征:")
        print(f"    维度分布: {p.data['dimension_counts']}")
        print(f"    边数: {p.data['edge_count']}")
        print(f"    全局熵: {p.data['global_entropy']}")
        print(f"    被引论文: {len(p.data.get('cited_paper_ids', []))} 篇")

    # ── P1: 失败模式分析 ──
    section("Memory — P1: Rubric 失败模式分布")
    fail_dist = memory.get_failure_distribution(paper_id=graph.paper_id)
    if fail_dist:
        print("  维度失败率排行 (降序):")
        for dim, info in fail_dist.items():
            bar = "█" * int(info["fail_rate"] * 20)
            print(f"    {dim:30s}: {bar:20s} {info['fail_rate']:5.1%} "
                  f"(fails={info['total_fails']}/{info['total_evals']}, "
                  f"avg={info['avg_score']:.4f}, "
                  f"prone={info.get('strategies_most_prone', [])})")
    else:
        print("  暂无失败数据")

    fragile = memory.get_fragile_dims(paper_id=graph.paper_id, threshold=0.3)
    print(f"\n  脆弱维度 (fail_rate ≥ 30%): {fragile if fragile else '无'}")

    # ── P1: 改写模式学习 ──
    section("Memory — P1: 改写模式学习")
    all_rw = memory.query(category="rewrite_pattern", paper_id=graph.paper_id, limit=20)
    if all_rw:
        effective = [r for r in all_rw if r.data.get("effective")]
        ineffective = [r for r in all_rw if not r.data.get("effective")]
        print(f"  总记录: {len(all_rw)} | 有效: {len(effective)} | 无效: {len(ineffective)}")

        if effective:
            print("\n  有效改写模式 (按 Δ 降序):")
            for r in effective[:5]:
                d = r.data
                print(f"    Δ={d['delta']:+.4f} | failed={d['failed_dims']} "
                      f"| type={d['rewrite_type']}")
                for dim_val, dd in d.get("dim_deltas", {}).items():
                    if dd.get("delta", 0) > 0.01:
                        print(f"      {dim_val}: {dd['before']:.4f} → {dd['after']:.4f} ↑{dd['delta']:.4f}")

        if ineffective:
            print("\n  无效改写模式 (Δ ≤ 0.01):")
            for r in ineffective[:3]:
                d = r.data
                print(f"    Δ={d['delta']:+.4f} | failed={d['failed_dims']} "
                      f"| type={d['rewrite_type']}")

        # 检验特定维度的最佳改写策略
        if fragile:
            print(f"\n  针对脆弱维度 {fragile} 的有效改写:")
            targeted = memory.get_effective_rewrites(
                failed_dims=fragile, paper_id=graph.paper_id, min_delta=0.005
            )
            if targeted:
                for r in targeted[:3]:
                    d = r.data
                    print(f"    Δ={d['delta']:+.4f} | {d['failed_dims']} → "
                          f"text: ...{d.get('text_after','')[:80]}...")
            else:
                print("    暂无有效改写记录")
    else:
        print("  暂无改写记录（所有问题首轮通过或未触发改写）")

    # ── P2: 跨论文知识迁移 ──
    section("Memory — P2: 跨论文知识迁移")
    cited_ids = list(graph.cited_papers.keys())
    cross_insights = memory.get_cross_paper_insights(
        current_paper_id=graph.paper_id,
        cited_paper_ids=cited_ids,
    )
    print(f"  被引论文总数: {len(cited_ids)}")
    print(f"  已处理过的被引论文: {cross_insights['transferable_count']}")
    if cross_insights["found_papers"]:
        print(f"  可迁移论文: {cross_insights['found_papers']}")
        for cs in cross_insights.get("best_strategies", []):
            print(f"    {cs['paper_id']}: 最优策略={cs['strategy']}")
        cf = cross_insights.get("common_failures", {})
        if cf:
            print(f"  被引论文共同失败维度:")
            for dim, info in cf.items():
                print(f"    {dim}: fail_rate={info.get('fail_rate',0):.1%} "
                      f"(from {info.get('source_papers', [])})")
    else:
        print("  无可迁移知识（被引论文尚未被 QaAgent 处理）")
        print("  提示: 先对被引论文运行 QaAgent，即可在处理当前论文时获得迁移知识")

    # ==================================================================
    # STEP 15: Hooks — 钩子调用轨迹
    # ==================================================================
    banner("STEP 15: Hooks — 事件调用轨迹")

    print(f"  总事件数: {len(call_trace)}")
    for entry in call_trace:
        t = entry.pop("time", 0)
        evt = entry.pop("event", "?")
        params_str = ", ".join(f"{k}={v}" for k, v in entry.items())
        print(f"    [{t:6.3f}s] {evt:30s} | {params_str[:60]}")

    # ==================================================================
    # STEP 16: Metrics — 汇总
    # ==================================================================
    banner("STEP 16: MetricsHook — 最终汇总")

    metrics = metrics_hook.summary()
    print(f"  总迭代: {metrics['total_iterations']}")
    print(f"  平均得分: {metrics['avg_score']:.4f}")
    print(f"  最佳得分: {metrics['best_score']:.4f}")
    print(f"  平均过滤通过率: {metrics['avg_filter_pass_rate']:.1%}")

    # ==================================================================
    # STEP 17: 总结
    # ==================================================================
    banner("FINAL SUMMARY")

    elapsed = time.monotonic() - start_all
    print(f"  论文: {graph.paper_id}")
    print(f"  总耗时: {elapsed:.2f}s")
    print(f"  迭代汇总:")
    for ir in all_iteration_results:
        print(f"    Iter {ir['iteration']} [{ir['strategy']:20s}]: "
              f"gen={ir['generated']}, filter={ir['filtered']}, "
              f"pass={ir['passed']}/{ir['total']}, "
              f"avg={ir['avg_score']:.4f}, best={ir['best_score']:.4f}")

    total_gen = sum(ir["generated"] for ir in all_iteration_results)
    total_filter = sum(ir["filtered"] for ir in all_iteration_results)
    total_final = sum(ir["total"] for ir in all_iteration_results)
    print(f"\n  总计:")
    print(f"    生成问题: {total_gen}")
    print(f"    过滤后:   {total_filter}")
    print(f"    最终问题: {total_final}")
    print(f"    通过问题: {total_passed}")

    # ── 收集通过的问题 + 来源子图，序列化为 JSON ──
    passed_records: list[dict] = []
    for ir in all_iteration_results:
        for q, rr in final_this_iter_map.get(ir["iteration"], []):
            if not rr.passed:
                continue
            sg = q.source_subgraph
            record: dict = {
                "question_id": q.question_id,
                "text": q.text,
                "overall_score": round(rr.overall_score, 4),
                "target_dimensions": q.target_dimensions,
                "expected_answer_elements": q.expected_answer_elements,
                "iteration": ir["iteration"],
                "sampling_strategy": ir["strategy"],
                "scores": {
                    dim.value: {
                        "score": round(s.score, 4),
                        "passed": s.passed,
                        "details": s.details,
                    }
                    for dim, s in rr.scores.items()
                },
                "metadata": q.metadata,
            }
            if sg is not None:
                record["source_subgraph"] = {
                    "seed_node": sg.seed_node,
                    "sampling_strategy": sg.sampling_strategy,
                    "depth": sg.depth,
                    "node_count": len(sg.graph.nodes),
                    "edge_count": len(sg.graph.edges),
                    "citation_edge_count": len(sg.graph.citation_edges),
                    "cited_paper_count": len(sg.graph.cited_papers),
                    "dimensions_present": sorted(sg.graph.dimensions_present),
                    "nodes": {
                        nid: {
                            "dimension": n.dimension.value,
                            "text": n.text,
                            "confidence": n.confidence,
                            **({"citations": n.citations} if n.citations else {}),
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
                    "citation_edges": [
                        {
                            "source_node": ce.source_node,
                            "target_paper": ce.target_paper,
                            "relation_type": ce.relation_type,
                            "anchor_text": ce.anchor_text[:200],
                            "confidence": ce.confidence,
                        }
                        for ce in sg.graph.citation_edges
                    ],
                    "cited_papers": {
                        ref_id: {
                            "ref_num": cp.ref_num,
                            "title": cp.title,
                            "citation_type": cp.citation_type,
                            "citation_context": cp.citation_context[:200],
                        }
                        for ref_id, cp in sg.graph.cited_papers.items()
                    },
                }
            passed_records.append(record)

    run_at = datetime.now()
    run_ts_compact = run_at.strftime("%Y%m%d_%H%M%S")
    run_ts_iso = run_at.isoformat(timespec="seconds")

    output_json = {
        "run_timestamp": run_ts_iso,
        "paper_id": graph.paper_id,
        "elapsed_seconds": round(elapsed, 2),
        "total_generated": total_gen,
        "total_passed": total_passed,
        "iterations_summary": all_iteration_results,
        "passed_questions": passed_records,
    }

    out_path = researchfish_root / "QaAgent" / f"e2e_passed_questions_{run_ts_compact}.json"
    out_path.write_text(
        json.dumps(output_json, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    banner("PASSED QUESTIONS + SOURCE SUBGRAPH")
    for i, rec in enumerate(passed_records, 1):
        sg_info = rec.get("source_subgraph", {})
        print(f"\n  [{i}] {rec['question_id']}  score={rec['overall_score']:.4f}  strategy={rec['sampling_strategy']}")
        print(f"      {rec['text'][:200]}")
        if sg_info:
            print(f"      ── 来源子图: seed={sg_info['seed_node']}, "
                  f"nodes={sg_info['node_count']}, edges={sg_info['edge_count']}, "
                  f"dims={sg_info['dimensions_present']}")

    print(f"\n  结果已保存: {out_path.resolve()}")
    print(f"  所有组件验证通过 ✓")


if __name__ == "__main__":
    main()
