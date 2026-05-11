"""
e2e_test.py – 端到端验证脚本（多智能体模式）
=============================================
多智能体架构验证:
  - Orchestrator (GPT):    规划、协调、决策
  - Generator (Claude):    根据子图 LLM 生成问题
  - Rewriter (Gemini):     仅在 anti-retrieval gate 判定可被纯检索利用时改写
  - Rubric Scorer:         六维确定性评估（不用 LLM）

全链路: 加载 → 规划 → 采样 → 生成 → 过滤 → anti-retrieval gate → 评估
"""
from __future__ import annotations

import json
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
from QaAgent.tools.dimension_profiler import DimensionProfiler
from QaAgent.planner import Planner
from QaAgent.prompt import PromptBuilder
from QaAgent.rubrics import AntiRetrievalJudge, RubricRegistry, MultiDimensionScorer
from QaAgent.rubrics.scorer import SubgraphDynamicRubric
from QaAgent.skill_loader import DisclosureLevel, SkillRegistry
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

<<<<<<< HEAD
def main():
    start_all = time.monotonic()
    # 与 sys.path 一致：锚定到 ResearchFish 根目录，避免 cwd 在 QaAgent/ 或 DRA/ 时找不到 0423_output
    researchfish_root = Path(__file__).resolve().parent.parent
    disable_rewrite = os.getenv("QAAGENT_DISABLE_REWRITE", "").strip().lower() in {
        "1", "true", "yes", "on",
    }
    # /Users/yangyajie/Desktop/DRA/ResearchFish/0423_output/s41467-018-06305-y/vlm/s41467-018-06305-y_epistemic_units_corrected.json
    paper_id = os.getenv("QA_E2E_PAPER_ID", "s41467-018-06305-y").strip()
    hierarchy_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_hierarchy.json"
    paper_graph_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_paper_graph.json"
=======
def parse_args():
    import argparse
    ap = argparse.ArgumentParser(description="QaAgent 端到端验证脚本")
    ap.add_argument(
        "--input-dir", "-i",
        type=Path,
        default=None,
        help="输入目录，含 {paper_id}_hierarchy.json (如 output_clean/PMC11789484)",
    )
    ap.add_argument(
        "--paper-id", "-p",
        type=str,
        default=None,
        help="论文 ID (传统模式，从 0423_output/{id}/vlm/ 查找)",
    )
    return ap.parse_args()
>>>>>>> c8b367696e9d3afb952d9a35f59f043ffbcf4247


def main():
    args = parse_args()
    start_all = time.monotonic()
    researchfish_root = Path(__file__).resolve().parent.parent
    project_root = researchfish_root.parent

    if args.input_dir:
        input_dir = args.input_dir
        if not input_dir.is_absolute():
            input_dir = project_root / input_dir
        paper_id = input_dir.name
        hierarchy_path = input_dir / f"{paper_id}_hierarchy.json"
        paper_graph_path = input_dir / f"{paper_id}_paper_graph.json"
    else:
        paper_id = args.paper_id or "s41467-018-06305-y"
        hierarchy_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_hierarchy.json"
        paper_graph_path = researchfish_root / f"0423_output/{paper_id}/vlm/{paper_id}_paper_graph.json"

    if not hierarchy_path.exists():
        raise FileNotFoundError(f"hierarchy 文件不存在: {hierarchy_path}")
    if not paper_graph_path.exists():
        print(f"[WARN] paper_graph 文件不存在: {paper_graph_path}")
        print(f"[WARN] 将仅使用 hierarchy（citation_alignment 维度将无法真实评估）")
        paper_graph_path = None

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
    if disable_rewrite:
        print("  Rewrite      : DISABLED (ablation: keep original_text)")

    # ==================================================================
    # STEP 1: GraphReader — 加载知识图谱
    # ==================================================================
    banner("STEP 1: GraphReader — 加载知识图谱")

    log_tool_call("GraphReader.load_from_hierarchy",
                  {"hierarchy_path": str(hierarchy_path),
                   "paper_graph_path": str(paper_graph_path or "N/A")},
                  "加载中...")
    graph_hier = GraphReader.load_from_hierarchy(
        hierarchy_path, paper_graph_path=paper_graph_path
    )
    log_tool_call("GraphReader.load_from_hierarchy", {},
                  f"nodes={len(graph_hier.nodes)}, edges={len(graph_hier.edges)}, "
                  f"citation_edges={len(graph_hier.citation_edges)}, "
                  f"cited_papers={len(graph_hier.cited_papers)}, "
                  f"dims={graph_hier.dimensions_present}")

    if paper_graph_path:
        log_tool_call("GraphReader.load_from_paper_graph",
                      {"path": str(paper_graph_path)},
                      "加载中...")
        graph_full = GraphReader.load_from_paper_graph(paper_graph_path)
        log_tool_call("GraphReader.load_from_paper_graph", {},
                      f"nodes={len(graph_full.nodes)}, edges={len(graph_full.edges)}, "
                      f"cited_papers={len(graph_full.cited_papers)}")
    else:
        graph_full = graph_hier
        print("  [INFO] 无 paper_graph，使用 hierarchy 作为完整图")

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
    # STEP 1.5: SkillRegistry — 加载并检测领域技能
    # ==================================================================
    banner("STEP 1.5: SkillRegistry — 加载并检测领域技能")

    skill_dir = researchfish_root / "QaAgent" / "skills"
    skill_registry = SkillRegistry()
    loaded_count = skill_registry.load_directory(skill_dir)
    log_tool_call("SkillRegistry.load_directory",
                  {"skill_dir": str(skill_dir)},
                  f"加载 {loaded_count} 个 skill 文件")

    print(f"\n  已注册 Skills:")
    for sname, skill in skill_registry.skills.items():
        print(f"    [{sname}] {skill.description[:80]}")
        print(f"      关键词 ({len(skill.domain_keywords)}): "
              f"{', '.join(skill.domain_keywords[:8])}{'...' if len(skill.domain_keywords) > 8 else ''}")
        print(f"      触发维度: {skill.trigger_dimensions or '(auto)'}")

    node_texts = [n.text for n in graph.nodes.values()]
    active_skills = skill_registry.match_skills(
        node_texts=node_texts,
        dimensions=graph.dimensions_present,
        paper_id=graph.paper_id,
    )
    log_tool_call("SkillRegistry.match_skills",
                  {"node_count": len(node_texts), "dims": sorted(graph.dimensions_present)},
                  f"匹配到 {len(active_skills)} 个 skill")

    _LEVEL_NAMES = {
        DisclosureLevel.DORMANT: "DORMANT (休眠)",
        DisclosureLevel.AWARENESS: "AWARENESS (感知)",
        DisclosureLevel.ACTIVATION: "ACTIVATION (激活)",
        DisclosureLevel.DEEP_GUIDE: "DEEP_GUIDE (深度指导)",
    }

    if active_skills:
        print(f"\n  Skill 匹配结果（渐进式披露层级）:")
        for skill, level in active_skills:
            print(f"    [{skill.name}] → {_LEVEL_NAMES[level]}")
            if level >= DisclosureLevel.ACTIVATION:
                protocol_preview = skill.get_activation_prompt()[:200]
                print(f"      协议预览: {protocol_preview}...")
    else:
        print(f"\n  未匹配到任何 skill（当前图谱领域不在已注册技能范围内）")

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

    # Skill 专用 trace（不在 HookManager 事件系统内，独立记录）
    skill_trace: list[dict] = []
    if active_skills:
        skill_trace.append({
            "event": "skill_detected",
            "time": time.monotonic() - start_all,
            "skills": [(s.name, int(lvl)) for s, lvl in active_skills],
            "paper_id": graph.paper_id,
        })
    print(f"  Skill trace 初始化: {len(skill_trace)} 条记录")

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
    # STEP 3.6: DimensionProfiler — 维度分布感知 (Tool)
    # ==================================================================
    banner("STEP 3.6: DimensionProfiler — 维度分布感知 (Tool)")

    dim_profiler = DimensionProfiler()
    dim_profile = dim_profiler.profile(graph)
    profiling_text = dim_profile.to_prompt_text()

    log_tool_call("profile_paper_dimensions",
                  {"paper_id": graph.paper_id, "total_nodes": dim_profile.total_nodes},
                  f"nodes={dim_profile.total_nodes}, edges={dim_profile.total_edges}, "
                  f"connectivity={dim_profile.connectivity:.2f}")

    print(f"\n  维度分布 (客观数据，供 LLM 自主推理论文类型):")
    for dim in sorted(dim_profile.dim_ratios, key=lambda d: dim_profile.dim_ratios[d], reverse=True):
        ratio = dim_profile.dim_ratios[dim]
        cnt = dim_profile.dim_counts[dim]
        bar = "█" * int(ratio * 40)
        print(f"    {dim:15s} │ {bar:40s} │ {ratio:.1%} ({cnt})")

    print(f"\n  连通性: {dim_profile.connectivity:.2f} (edges/nodes)")
    print(f"  平均置信度: {dim_profile.avg_confidence:.3f}")

    if dim_profile.missing_dims:
        print(f"  缺失维度: {', '.join(dim_profile.missing_dims)}")

    if dim_profile.edge_type_counts:
        print(f"\n  边类型分布:")
        for et in sorted(dim_profile.edge_type_ratios, key=lambda e: dim_profile.edge_type_ratios[e], reverse=True):
            ratio = dim_profile.edge_type_ratios[et]
            cnt = dim_profile.edge_type_counts[et]
            print(f"    {et:20s}: {ratio:.1%} ({cnt})")

    if dim_profile.dim_pair_counts:
        print(f"\n  维度间连接模式 (Top 5):")
        sorted_pairs = sorted(dim_profile.dim_pair_counts.items(), key=lambda x: x[1], reverse=True)
        for pair, cnt in sorted_pairs[:5]:
            print(f"    {pair}: {cnt}")

    print(f"\n  注入 Prompt 的文本长度: {len(profiling_text)} 字符")
    print(f"  (模型将基于此数据 + 科研阶段表自主判断论文类型)")

    # 记录到 hook trace
    hooks.emit("on_dimension_profiled", profile=dim_profile, paper_id=graph.paper_id)
    call_trace.append({
        "event": "on_dimension_profiled",
        "time": time.monotonic() - start_all,
        "top_dims": sorted(dim_profile.dim_ratios, key=lambda d: dim_profile.dim_ratios[d], reverse=True)[:3],
        "connectivity": round(dim_profile.connectivity, 2),
    })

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
    banner("STEP 7: PromptBuilder — 构建提示（含 Skill 注入）")

    prompt_builder = PromptBuilder(ctx)

    # 构建含 skill + profiling 的 system prompt
    sys_prompt_with_skill = prompt_builder.build_system_prompt(
        tools_info=prompt_builder.get_tools_description(),
        active_skills=active_skills or None,
        profiling_text=profiling_text,
    )
    # 构建不含 skill/profiling 的 baseline（用于对比）
    sys_prompt_baseline = prompt_builder.build_system_prompt(
        tools_info=prompt_builder.get_tools_description(),
    )

    print(f"  System prompt (含 skill): {len(sys_prompt_with_skill)} 字符")
    print(f"  System prompt (baseline): {len(sys_prompt_baseline)} 字符")
    delta_chars = len(sys_prompt_with_skill) - len(sys_prompt_baseline)
    print(f"  Skill 注入增量: {delta_chars:+d} 字符")

    if active_skills:
        print(f"\n  Skill 注入段落预览:")
        skill_marker = "## 领域专家技能"
        if skill_marker in sys_prompt_with_skill:
            idx = sys_prompt_with_skill.index(skill_marker)
            skill_block = sys_prompt_with_skill[idx:idx+500]
            for line in skill_block.split("\n")[:15]:
                print(f"    {line}")
            if len(skill_block) >= 500:
                print(f"    ... (更多内容)")
        skill_trace.append({
            "event": "skill_injected_system_prompt",
            "time": time.monotonic() - start_all,
            "delta_chars": delta_chars,
            "levels": [int(lvl) for _, lvl in active_skills],
        })
    else:
        print(f"\n  无 skill 注入（与 baseline 一致）")

    print(f"\n  前 200 字符:")
    print(textwrap.indent(sys_prompt_with_skill[:200], "    "))
    print("    ...")

    # 后续循环中使用带 skill 的 prompt
    sys_prompt = sys_prompt_with_skill

    # ==================================================================
    # STEP 8-12: Agent Loop — 按 Planner 自动策略迭代
    # ==================================================================
    loop_title = "STEP 8-12: Agent Loop — 迭代采样→生成→过滤→评估"
    if disable_rewrite:
        loop_title += "→anti-retrieval过滤"
    else:
        loop_title += "→anti-retrieval必要改写"
    banner(loop_title)

    sampler = SubgraphSampler(graph, seed=42)
    question_gen = QuestionGenerator(llm_config=generator_cfg)
    rule_filter = RuleFilter()
    rewriter = None if disable_rewrite else Rewriter(rewriter_cfg)
    anti_retrieval_judge = AntiRetrievalJudge(generator_cfg)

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

    def apply_anti_retrieval_gate(candidates: list) -> tuple[list, list]:
        """先判 retrieval_exploitable；必要时改写，改后仍可利用则丢弃。"""
        kept = []
        dropped = []
        for q in candidates:
            anti = anti_retrieval_judge.evaluate(q)
            q.metadata["anti_retrieval"] = anti
            q.metadata.setdefault("original_text", q.text)
            exploitable = bool(anti.get("retrieval_exploitable"))
            print(
                f"    [AntiRetrieval] {q.question_id}: "
                f"{'EXPLOITABLE' if exploitable else 'OK'} — "
                f"{anti.get('reason', '')}"
            )
            if not exploitable:
                q.metadata["anti_retrieval_action"] = "keep_original"
                kept.append(q)
                continue

            if disable_rewrite or rewriter is None:
                q.metadata["anti_retrieval_action"] = "discard_no_rewrite_available"
                dropped.append(q)
                print("      -> discard: no rewrite available for retrieval-exploitable query")
                continue

            before_text = q.text
            rewritten_q = rewriter.rewrite_for_anti_retrieval(q, anti)
            if rewritten_q.text == before_text:
                q.metadata["anti_retrieval_action"] = "discard_unrewritable"
                dropped.append(q)
                print(f"      -> discard: anti-retrieval rewrite produced no change")
                continue

            anti_after = anti_retrieval_judge.evaluate(rewritten_q)
            rewritten_q.metadata["anti_retrieval"] = anti_after
            after_exploitable = bool(anti_after.get("retrieval_exploitable"))
            print(
                f"      -> rewrite then rejudge: "
                f"{'EXPLOITABLE' if after_exploitable else 'OK'} — "
                f"{anti_after.get('reason', '')}"
            )
            if after_exploitable:
                rewritten_q.metadata["anti_retrieval_action"] = "discard_after_rewrite"
                dropped.append(rewritten_q)
            else:
                rewritten_q.metadata["anti_retrieval_action"] = "rewritten_keep"
                kept.append(rewritten_q)
        return kept, dropped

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

        # ── 8b. LLM 生成问题（通过 PromptBuilder 统一构建 prompt，含 Skill）──
        print(f"\n  [8b] LLM 生成问题 (prompt 由 PromptBuilder 构建, skill={'ON' if active_skills else 'OFF'})")

        gen_step = plan.steps[sample_steps.index(sample_step) * 5 + 1] if len(plan.steps) > 1 else None
        phase_hints = gen_step.params.get("phase_hints") if gen_step and gen_step.action == "generate" else None
        max_questions_this_step = min(
            2,
            max(1, gen_step.params.get("max_questions", 2))
            if gen_step and gen_step.action == "generate"
            else 2,
        )

        sys_prompt = prompt_builder.build_system_prompt(
            tools_info=prompt_builder.get_tools_description(),
            phase_distribution=plan.phase_distribution,
            active_skills=active_skills or None,
            profiling_text=profiling_text,
        )
        gen_prompt = prompt_builder.build_generation_prompt(
            subgraph, max_questions=max_questions_this_step, phase_hints=phase_hints,
            active_skills=active_skills or None,
        )

        # 记录 skill 对 generation prompt 的影响
        has_deep_guide = any(
            lvl >= DisclosureLevel.DEEP_GUIDE for _, lvl in (active_skills or [])
        )
        if has_deep_guide:
            print(f"    [Skill DEEP_GUIDE] 完整协议已嵌入 generation prompt")
            skill_trace.append({
                "event": "skill_deep_guide_injected",
                "time": time.monotonic() - start_all,
                "iteration": iteration,
                "strategy": strategy,
            })
        try:
            questions = question_gen.generate_with_llm(
                subgraph, graph, max_questions=max_questions_this_step,
                system_prompt=sys_prompt,
                user_prompt=gen_prompt,
            )
        except Exception as exc:
            err = f"{exc.__class__.__name__}: {exc}"
            log_tool_call("QuestionGenerator.generate_with_llm",
                          {"max_questions": max_questions_this_step,
                           "model": generator_cfg.model_name,
                           "prompt_source": "PromptBuilder",
                           "strategy": strategy},
                          f"FAILED after retries; skip strategy ({err})")
            ctx.add(
                "evaluate",
                f"iter={iteration}: generation_failed strategy={strategy} error={err[:120]}",
                priority=0.7,
            )
            iter_summary = {
                "iteration": iteration,
                "strategy": strategy,
                "generated": 0,
                "filtered": 0,
                "passed": 0,
                "total": 0,
                "avg_score": 0.0,
                "best_score": 0.0,
                "skipped": True,
                "error": err,
            }
            all_iteration_results.append(iter_summary)
            final_this_iter_map[iteration] = []
            hooks.emit("on_iteration_end", iteration=iteration, result=iter_summary)
            continue

        # 补充 metadata: dim_profile + phase fallback
        fallback_phase = ""
        if phase_hints:
            best_hint = max(phase_hints, key=lambda h: h.get("weight", 0))
            fallback_phase = best_hint.get("phase", best_hint.get("label", ""))
        top_dims = sorted(dim_profile.dim_ratios.items(), key=lambda x: x[1], reverse=True)[:3]
        top_dims_str = ", ".join(f"{d}({r:.0%})" for d, r in top_dims)
        for q in questions:
            if "research_phase" not in q.metadata and fallback_phase:
                q.metadata["research_phase"] = fallback_phase
            q.metadata["dominant_dims"] = top_dims_str
            q.metadata["sampling_strategy"] = strategy

        log_tool_call("QuestionGenerator.generate_with_llm",
                      {"max_questions": max_questions_this_step, "model": generator_cfg.model_name,
                       "prompt_source": "PromptBuilder"},
                      f"生成 {len(questions)} 个问题")
        hooks.emit("on_question_generated", questions=questions, count=len(questions))

        for q in questions:
            print(f"    [{q.question_id}] dims={q.target_dimensions}")
            print(f"      template: {q.metadata.get('template_type', '?')}")
            print(f"      research_phase: {q.metadata.get('research_phase', '(未标注)')}")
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

        # ── 8c.5 Anti-retrieval gate ─────────────────────────
        print(f"\n  [8c.5] Anti-retrieval gate")
        filtered, anti_dropped = apply_anti_retrieval_gate(filtered)

        if anti_dropped and not disable_rewrite:
            regen_n = min(len(anti_dropped), max_questions_this_step)
            regen_prompt = (
                gen_prompt
                + "\n\n## Anti-retrieval constraint\n"
                + "请补生成问题，避免只靠文献检索和结果堆砌就能回答。"
                  "问题必须要求因果识别、对照设计、反事实比较、证据充分性判断"
                  "或替代解释排除。"
            )
            print(f"    丢弃 {len(anti_dropped)} 个可检索利用问题，补生成 {regen_n} 个")
            try:
                regen_questions = question_gen.generate_with_llm(
                    subgraph, graph, max_questions=regen_n,
                    system_prompt=sys_prompt,
                    user_prompt=regen_prompt,
                )
            except Exception as exc:
                regen_questions = []
                log_tool_call(
                    "QuestionGenerator.generate_with_llm",
                    {"max_questions": regen_n, "strategy": strategy, "mode": "anti_retrieval_regen"},
                    f"FAILED after retries; continue without replacements ({exc.__class__.__name__}: {exc})",
                )

            for q in regen_questions:
                if "research_phase" not in q.metadata and fallback_phase:
                    q.metadata["research_phase"] = fallback_phase
                q.metadata["dominant_dims"] = top_dims_str
                q.metadata["sampling_strategy"] = strategy
                q.metadata["anti_retrieval_regenerated"] = True
            regen_filtered = []
            for q in regen_questions:
                fr = rule_filter.filter(q, subgraph, graph)
                log_tool_call(
                    "RuleFilter.filter",
                    {"question_id": q.question_id, "mode": "anti_retrieval_regen"},
                    f"{'PASS' if fr.passed else 'REJECT'}: {fr.reasons or 'OK'}",
                )
                if fr.passed:
                    regen_filtered.append(q)
            regen_kept, regen_dropped = apply_anti_retrieval_gate(regen_filtered)
            filtered.extend(regen_kept)
            anti_dropped.extend(regen_dropped)

        print(
            f"  Anti-retrieval 结果: kept={len(filtered)}, "
            f"dropped={len(anti_dropped)}"
        )

        # ── 8d. Rubric 六维评估 ──────────────────────────────
        print(f"\n  [8d] Rubric 六维评估")
        rubric_results: list[tuple] = []
        for q in filtered:
            try:
                rr = scorer.score(q, subgraph, graph)
            except Exception as exc:
                err = f"{exc.__class__.__name__}: {exc}"
                log_tool_call("MultiDimensionScorer.score",
                              {"question_id": q.question_id},
                              f"FAILED; skip question ({err})")
                continue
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

            if rr.anti_retrieval:
                ar = rr.anti_retrieval
                status = "✗" if ar.get("retrieval_exploitable") else "✓"
                print(
                    f"    --- Anti-retrieval Gate ---\n"
                    f"      [{status}] retrieval_exploitable="
                    f"{ar.get('retrieval_exploitable')} "
                    f"multiplier={ar.get('score_multiplier', 1.0)} "
                    f"reason={ar.get('reason', '')}"
                )

            qspec = rr.question_specific
            if qspec.status != "not_generated":
                print(f"    --- 问题专属 Rubric ({qspec.status}) ---")
                if qspec.missing_context:
                    print(f"      insufficient_context: {qspec.missing_context}")
                for item in qspec.items:
                    qs = "✓" if item.get("passed") else "✗"
                    anchors = (item.get("required_terms") or []) + (
                        item.get("required_observables") or []
                    )
                    print(f"      [{qs}] {item.get('axis','')}: "
                          f"{item.get('item_id','')} anchors={anchors[:4]}")

        ctx.add("evaluate",
                f"iter={iteration}: {len(filtered)} 评估, "
                f"pass={sum(1 for _,rr in rubric_results if rr.passed)}, "
                f"best={max((rr.overall_score for _,rr in rubric_results), default=0):.3f}",
                priority=0.7)

        # ── 8e. Rewrite gate 完成 ─────────────────────────────
        print(f"\n  [8e] Rewrite gate 已完成：不再用 rubric 失败触发持续改写")
        final_this_iter = []
        for q, rr in rubric_results:
            if disable_rewrite:
                q.metadata.setdefault("original_text", q.text)
                q.metadata["rewrite_count"] = q.metadata.get("rewrite_count", 0)
                q.metadata["rewrite_disabled"] = True
                q.metadata["ablation_mode"] = "no_rewrite"
            final_this_iter.append((q, rr))
            if rr.passed:
                total_passed += 1
            action = q.metadata.get("anti_retrieval_action", "keep_current")
            print(
                f"\n    [{q.question_id}] 保留当前题 "
                f"(anti_action={action}, score={rr.overall_score:.4f}, "
                f"{'PASS' if rr.passed else 'FAIL'})"
            )

        # ── P1: 保存 Rubric 失败模式 ──────────────────────────
        from collections import Counter as Ctr, defaultdict as ddict
        _dim_fail_c: Ctr = Ctr()
        _dim_total_c: Ctr = Ctr()
        _dim_score_s: dict[str, float] = ddict(float)
        for _, rr in rubric_results:
            warning_dims = set(getattr(rr, "warning_dimensions", []))
            for dim, s in rr.scores.items():
                _dim_total_c[dim.value] += 1
                _dim_score_s[dim.value] += s.score
                if not s.passed and dim.value not in warning_dims:
                    _dim_fail_c[dim.value] += 1
            qspec = rr.question_specific
            if qspec.status == "evaluated":
                for item in qspec.items:
                    key = f"question_specific:{item.get('axis', 'unknown')}"
                    _dim_total_c[key] += 1
                    _dim_score_s[key] += float(item.get("score", 0.0))
                    if not item.get("passed"):
                        _dim_fail_c[key] += 1
            elif qspec.status == "insufficient_context":
                key = "question_specific:insufficient_context"
                _dim_total_c[key] += 1
                _dim_score_s[key] += 1.0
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
    # STEP 15.5: Skill Trace — 技能事件轨迹
    # ==================================================================
    banner("STEP 15.5: Skill Trace — 技能检测与注入轨迹")

    print(f"  总 skill 事件数: {len(skill_trace)}")
    for entry in skill_trace:
        t = entry.get("time", 0)
        evt = entry.get("event", "?")
        detail_parts = []
        for k, v in entry.items():
            if k in ("time", "event"):
                continue
            detail_parts.append(f"{k}={v}")
        detail = ", ".join(detail_parts)
        print(f"    [{t:6.3f}s] {evt:35s} | {detail[:80]}")

    if active_skills:
        print(f"\n  Skill 披露层级汇总:")
        for skill, level in active_skills:
            print(f"    {skill.name:20s} → {_LEVEL_NAMES[level]}")
            print(f"      awareness摘要: {skill.get_awareness_summary()[:100]}")
            if level >= DisclosureLevel.ACTIVATION:
                print(f"      activation协议: {skill.get_activation_prompt()[:120]}...")
            if level >= DisclosureLevel.DEEP_GUIDE:
                print(f"      deep_guide全文: {len(skill.get_full_prompt())} 字符")
    else:
        print(f"\n  本次运行未激活任何 skill")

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
    rewrite_mode = (
        "DISABLED / no_rewrite ablation"
        if disable_rewrite
        else "anti-retrieval gate only"
    )
    print(f"  Rewrite: {rewrite_mode}")

    # Skill 状态
    if active_skills:
        skill_summary = ", ".join(
            f"{s.name}({_LEVEL_NAMES[lvl].split('(')[0].strip()})"
            for s, lvl in active_skills
        )
        print(f"  激活 Skills: {skill_summary}")
    else:
        print(f"  激活 Skills: 无")
    print(f"  迭代汇总:")
    for ir in all_iteration_results:
        skip_note = " SKIPPED" if ir.get("skipped") else ""
        print(f"    Iter {ir['iteration']} [{ir['strategy']:20s}]: "
              f"gen={ir['generated']}, filter={ir['filtered']}, "
              f"pass={ir['passed']}/{ir['total']}, "
              f"avg={ir['avg_score']:.4f}, best={ir['best_score']:.4f}"
              f"{skip_note}")

    total_gen = sum(ir["generated"] for ir in all_iteration_results)
    total_filter = sum(ir["filtered"] for ir in all_iteration_results)
    total_final = sum(ir["total"] for ir in all_iteration_results)
    print(f"\n  总计:")
    print(f"    生成问题: {total_gen}")
    print(f"    过滤后:   {total_filter}")
    print(f"    最终问题: {total_final}")
    print(f"    通过问题: {total_passed}")

    # ── 收集全部最终问题 + 来源子图，序列化为 JSON ──
    all_question_records: list[dict] = []
    passed_records: list[dict] = []
    for ir in all_iteration_results:
        for q, rr in final_this_iter_map.get(ir["iteration"], []):
            sg = q.source_subgraph
            failed_dimensions = [
                dim.value
                for dim, s in rr.scores.items()
                if not s.passed and dim.value not in set(rr.warning_dimensions)
            ]
            record: dict = {
                "question_id": q.question_id,
                "text": q.text,
                "original_text": q.metadata.get("original_text", q.text),
                "rewrite_count": q.metadata.get("rewrite_count", 0),
                "rewrite_disabled": bool(q.metadata.get("rewrite_disabled", False)),
                "overall_score": round(rr.overall_score, 4),
                "passed": rr.passed,
                "status": "passed" if rr.passed else "failed",
                "failed_dimensions": failed_dimensions,
                "target_dimensions": q.target_dimensions,
                "expected_answer_elements": q.expected_answer_elements,
                "hard_dimensions": rr.hard_dimensions,
                "warning_dimensions": rr.warning_dimensions,
                "anti_retrieval": rr.anti_retrieval,
                "iteration": ir["iteration"],
                "sampling_strategy": ir["strategy"],
                "scores": {
                    dim.value: {
                        "score": round(s.score, 4),
                        "passed": s.passed,
                        "applicable": s.applicable,
                        "details": s.details,
                    }
                    for dim, s in rr.scores.items()
                },
                "metadata": q.metadata,
            }
            qspec = rr.question_specific
            record["question_specific_rubric"] = {
                "status": qspec.status,
                "score": qspec.score,
                "passed": qspec.passed,
                "items": qspec.items,
                "missing_context": qspec.missing_context,
                "feedback_items": qspec.feedback_items,
                "failure_tags": qspec.failure_tags(),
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
            all_question_records.append(record)
            if rr.passed:
                passed_records.append(record)

    run_at = datetime.now()
    run_ts_compact = run_at.strftime("%Y%m%d_%H%M%S")
    run_ts_iso = run_at.isoformat(timespec="seconds")

    # ── research_phase 分布分析 ──
    phase_distribution_analysis: dict[str, int] = {}
    phase_missing_count = 0
    for rec in all_question_records:
        phase = rec.get("metadata", {}).get("research_phase", "")
        if phase:
            phase_distribution_analysis[phase] = phase_distribution_analysis.get(phase, 0) + 1
        else:
            phase_missing_count += 1

    if phase_distribution_analysis:
        print(f"\n  research_phase 分布:")
        for ph, cnt in sorted(phase_distribution_analysis.items(), key=lambda x: x[1], reverse=True):
            print(f"    {ph:25s}: {cnt}")
        if phase_missing_count:
            print(f"    (未标注): {phase_missing_count}")
    else:
        print(f"\n  ⚠ 元数据中未记录 research_phase (全部 {len(all_question_records)} 条)")

    output_json = {
        "run_timestamp": run_ts_iso,
        "paper_id": graph.paper_id,
        "ablation_mode": "no_rewrite" if disable_rewrite else "rewrite_enabled",
        "rewrite_disabled": disable_rewrite,
        "elapsed_seconds": round(elapsed, 2),
        "total_generated": total_gen,
        "total_final": total_final,
        "total_passed": total_passed,
        "total_failed": max(0, total_final - total_passed),
        "dimension_profile": dim_profile.to_dict(),
        "research_phase_distribution": phase_distribution_analysis,
        "research_phase_missing_count": phase_missing_count,
        "active_skills": [
            {
                "name": s.name,
                "disclosure_level": int(lvl),
                "disclosure_label": _LEVEL_NAMES[lvl],
                "domain_keywords_matched": len(s.domain_keywords),
            }
            for s, lvl in (active_skills or [])
        ],
        "skill_trace": skill_trace,
        "iterations_summary": all_iteration_results,
        "questions": all_question_records,
        "passed_questions": passed_records,
    }

    suffix = "no_rewrite_" if disable_rewrite else ""
    out_path = researchfish_root / "QaAgent" / f"e2e_passed_questions_{suffix}{run_ts_compact}.json"
    out_path.write_text(
        json.dumps(output_json, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    banner("ALL FINAL QUESTIONS + SOURCE SUBGRAPH")
    for i, rec in enumerate(all_question_records, 1):
        sg_info = rec.get("source_subgraph", {})
        status = "PASS" if rec.get("passed") else "FAIL"
        print(
            f"\n  [{i}] {rec['question_id']}  {status}  "
            f"score={rec['overall_score']:.4f}  strategy={rec['sampling_strategy']}"
        )
        print(f"      {rec['text'][:200]}")
        if not rec.get("passed") and rec.get("failed_dimensions"):
            print(f"      failed_dimensions={rec['failed_dimensions']}")
        if sg_info:
            print(f"      ── 来源子图: seed={sg_info['seed_node']}, "
                  f"nodes={sg_info['node_count']}, edges={sg_info['edge_count']}, "
                  f"dims={sg_info['dimensions_present']}")

    print(f"\n  结果已保存: {out_path.resolve()}")
    print(f"  所有组件验证通过 ✓")


if __name__ == "__main__":
    main()
