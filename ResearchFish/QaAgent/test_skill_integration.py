"""
test_skill_integration.py – Skill 系统单元测试
================================================
覆盖: 解析、注册、领域匹配、渐进式披露、prompt 注入、agent 集成。
"""
from __future__ import annotations

import textwrap
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from .config import AgentConfig
from .context import ContextManager
from .prompt import PromptBuilder
from .schemas import (
    Dimension,
    EpistemicNode,
    HierarchyEdge,
    KnowledgeGraph,
    SubgraphSlice,
)
from .skill_loader import (
    DisclosureLevel,
    Skill,
    SkillRegistry,
    _extract_sections,
    _infer_domain_keywords,
    _parse_frontmatter,
)


# ── 测试数据 ──────────────────────────────────────────────────

SAMPLE_SKILL_MD = textwrap.dedent("""\
    ---
    name: skill-chem
    description: >
      用于化学科学认知图谱的批判性问题生成。当 agent 需要基于化学知识节点生成问题时使用。
    ---

    # Skill 名称

    本 skill 模拟高水平化学教师的提问策略。

    ## 核心流程 / Protocol

    * Step 1：识别知识类型
    * Step 2：挖掘"似是而非"的表述漏洞
    * Step 3：生成三层问题

    ## 注意事项

    * 不要生成答案
""")


def _make_chem_graph(n_nodes: int = 6) -> KnowledgeGraph:
    """构造一个包含化学相关节点的测试图谱。"""
    nodes = {}
    texts = [
        "理想共聚中两种活性中心活性相同，r₁·r₂=1 表明单体进入共聚物是随机的",
        "自由基聚合的链引发速率常数 ki 远小于链增长速率常数 kp",
        "含 C=C 双键的化合物均可进行自由基聚合反应",
        "取代基的位阻效应是影响聚合能力的主要因素",
        "通过 ΔG < 0 判断聚合反应自发性的热力学判据",
        "共轭效应使苯乙烯的聚合活性高于乙烯",
    ]
    dims = [
        Dimension.CLAIM, Dimension.MECHANISM, Dimension.ASSUMPTION,
        Dimension.BOUNDARY, Dimension.FORMULATION, Dimension.EVIDENCE,
    ]
    for i in range(min(n_nodes, len(texts))):
        nid = f"node_{i}"
        nodes[nid] = EpistemicNode(
            local_id=nid, dimension=dims[i % len(dims)],
            text=texts[i], confidence=0.8,
        )

    edges = [
        HierarchyEdge(source="node_0", target="node_1", relation_type="SUPPORTS"),
        HierarchyEdge(source="node_1", target="node_2", relation_type="IMPLIES"),
        HierarchyEdge(source="node_3", target="node_4", relation_type="CONSTRAINS"),
    ]
    return KnowledgeGraph(paper_id="test_chem_paper", nodes=nodes, edges=edges[:min(n_nodes-1, 3)])


def _make_bio_graph() -> KnowledgeGraph:
    """构造一个生物领域图谱（不应匹配化学 skill）。"""
    nodes = {
        "bio_0": EpistemicNode(
            local_id="bio_0", dimension=Dimension.CLAIM,
            text="CRISPR-Cas9 enables precise gene editing in human cells",
            confidence=0.9,
        ),
        "bio_1": EpistemicNode(
            local_id="bio_1", dimension=Dimension.EVIDENCE,
            text="Western blot confirms protein expression knockdown",
            confidence=0.85,
        ),
    }
    edges = [HierarchyEdge(source="bio_0", target="bio_1", relation_type="SUPPORTS")]
    return KnowledgeGraph(paper_id="test_bio_paper", nodes=nodes, edges=edges)


# ── 1. Skill 解析测试 ──────────────────────────────────────────

class TestSkillParsing(unittest.TestCase):
    """测试 YAML frontmatter 解析和 section 提取。"""

    def test_parse_frontmatter_basic(self):
        name, desc, meta, body = _parse_frontmatter(SAMPLE_SKILL_MD)
        self.assertEqual(name, "skill-chem")
        self.assertIn("化学", desc)
        self.assertIsInstance(meta, dict)
        self.assertIn("核心流程", body)

    def test_parse_frontmatter_no_yaml(self):
        name, desc, meta, body = _parse_frontmatter("# Just markdown\nNo frontmatter here.")
        self.assertEqual(name, "unknown")
        self.assertEqual(desc, "")
        self.assertIn("Just markdown", body)

    def test_extract_sections(self):
        sections = _extract_sections(SAMPLE_SKILL_MD.split("---\n", 2)[-1])
        titles = [t for t, _ in sections]
        self.assertIn("核心流程 / Protocol", titles)
        self.assertIn("注意事项", titles)

    def test_skill_from_markdown_file(self, tmp_path=None):
        """测试从文件加载 Skill 对象。"""
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_SKILL_MD)
            f.flush()
            path = Path(f.name)

        try:
            skill = Skill.from_markdown(path)
            self.assertEqual(skill.name, "skill-chem")
            self.assertIn("化学", skill.description)
            self.assertTrue(len(skill.domain_keywords) > 0)
            self.assertIn("核心流程", skill.body)
        finally:
            path.unlink(missing_ok=True)

    def test_infer_domain_keywords_chemistry(self):
        keywords = _infer_domain_keywords("skill-chem", "化学问题生成", "聚合反应和催化机理")
        self.assertTrue(any("化学" in kw for kw in keywords))
        self.assertTrue(any("聚合" in kw or "polymer" in kw for kw in keywords))


# ── 2. SkillRegistry 测试 ──────────────────────────────────────

class TestSkillRegistry(unittest.TestCase):
    """测试 skill 注册与领域匹配。"""

    def setUp(self):
        self.registry = SkillRegistry()
        self.chem_skill = Skill(
            name="skill-chem",
            description="化学批判性问题生成",
            body=SAMPLE_SKILL_MD.split("---\n", 2)[-1],
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=[
                "化学", "反应", "聚合", "催化", "分子",
                "热力学", "动力学", "共聚", "位阻", "取代基",
                "ΔG", "活性", "速率常数", "高分子", "共轭", "机理",
            ],
            trigger_dimensions=["claim", "mechanism", "assumption"],
        )
        self.registry.register(self.chem_skill)

    def test_register_and_retrieve(self):
        self.assertIn("skill-chem", self.registry.skills)
        self.assertEqual(self.registry.skills["skill-chem"].name, "skill-chem")

    def test_match_chemistry_graph_deep(self):
        """化学图谱应触发高披露层级。"""
        graph = _make_chem_graph()
        results = self.registry.match_skills(
            node_texts=[n.text for n in graph.nodes.values()],
            dimensions=graph.dimensions_present,
        )
        self.assertEqual(len(results), 1)
        skill, level = results[0]
        self.assertEqual(skill.name, "skill-chem")
        self.assertGreaterEqual(level, DisclosureLevel.ACTIVATION)

    def test_match_bio_graph_no_hit(self):
        """生物图谱不应匹配化学 skill。"""
        graph = _make_bio_graph()
        results = self.registry.match_skills(
            node_texts=[n.text for n in graph.nodes.values()],
            dimensions=graph.dimensions_present,
        )
        self.assertEqual(len(results), 0)

    def test_match_partial_hit_awareness(self):
        """少量关键词命中应返回 AWARENESS 级别。"""
        results = self.registry.match_skills(
            node_texts=["这个反应涉及化学过程"],
            dimensions=set(),
        )
        self.assertEqual(len(results), 1)
        _, level = results[0]
        self.assertEqual(level, DisclosureLevel.AWARENESS)

    def test_match_with_dimension_boost(self):
        """关键词充足 + 维度匹配 → DEEP_GUIDE。"""
        rich_texts = [
            "理想共聚中活性中心活性相同",
            "自由基聚合的链引发速率常数",
            "取代基的位阻效应影响聚合能力",
            "通过 ΔG 判断热力学自发性",
            "共轭效应使苯乙烯高分子聚合活性更高",
        ]
        results = self.registry.match_skills(
            node_texts=rich_texts,
            dimensions={"claim", "mechanism", "assumption"},
        )
        self.assertEqual(len(results), 1)
        _, level = results[0]
        self.assertEqual(level, DisclosureLevel.DEEP_GUIDE)

    def test_load_directory(self):
        """测试从目录加载 skill 文件。"""
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_path = Path(tmpdir) / "skill_test.md"
            skill_path.write_text(SAMPLE_SKILL_MD, encoding="utf-8")

            non_skill = Path(tmpdir) / "readme.md"
            non_skill.write_text("# Not a skill", encoding="utf-8")

            registry = SkillRegistry()
            loaded = registry.load_directory(Path(tmpdir))
            self.assertEqual(loaded, 1)
            self.assertIn("skill-chem", registry.skills)


# ── 3. PromptBuilder Skill 注入测试 ────────────────────────────

class TestPromptBuilderSkillInjection(unittest.TestCase):
    """测试 prompt 中的 skill 渐进式注入。"""

    def setUp(self):
        self.builder = PromptBuilder()
        self.chem_skill = Skill(
            name="skill-chem",
            description="化学批判性问题生成",
            body="# Skill\n\n## 核心流程 / Protocol\n\n* Step 1\n* Step 2\n\n## 注意事项\n\n* 不生成答案",
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=["化学"],
            trigger_dimensions=["claim"],
        )

    def test_no_skills_no_section(self):
        """无 skill 时 prompt 中不应有 skill 段落。"""
        prompt = self.builder.build_system_prompt()
        self.assertNotIn("领域专家技能", prompt)

    def test_awareness_level_injection(self):
        """AWARENESS 级别应出现简短摘要。"""
        prompt = self.builder.build_system_prompt(
            active_skills=[(self.chem_skill, DisclosureLevel.AWARENESS)],
        )
        self.assertIn("领域专家技能", prompt)
        self.assertIn("skill-chem", prompt)
        self.assertNotIn("必须主动运用", prompt)

    def test_activation_level_injection(self):
        """ACTIVATION 级别应注入核心协议。"""
        prompt = self.builder.build_system_prompt(
            active_skills=[(self.chem_skill, DisclosureLevel.ACTIVATION)],
        )
        self.assertIn("必须主动运用", prompt)
        self.assertIn("Step 1", prompt)

    def test_deep_guide_in_generation_prompt(self):
        """DEEP_GUIDE 级别应在 generation prompt 中嵌入完整协议。"""
        graph = _make_chem_graph(3)
        subgraph = SubgraphSlice(
            graph=graph, seed_node="node_0",
            sampling_strategy="bfs", depth=2,
        )
        prompt = self.builder.build_generation_prompt(
            subgraph, max_questions=3,
            active_skills=[(self.chem_skill, DisclosureLevel.DEEP_GUIDE)],
        )
        self.assertIn("领域专家深度指导", prompt)
        self.assertIn("完整协议", prompt)

    def test_activation_no_deep_guide_in_generation(self):
        """ACTIVATION 级别不应在 generation prompt 中出现深度指导。"""
        graph = _make_chem_graph(3)
        subgraph = SubgraphSlice(
            graph=graph, seed_node="node_0",
            sampling_strategy="bfs", depth=2,
        )
        prompt = self.builder.build_generation_prompt(
            subgraph, max_questions=3,
            active_skills=[(self.chem_skill, DisclosureLevel.ACTIVATION)],
        )
        self.assertNotIn("领域专家深度指导", prompt)

    def test_rewrite_prompt_with_skill(self):
        """改写 prompt 应包含 skill 一致性提示。"""
        from .schemas import GeneratedQuestion, RubricResult
        q = GeneratedQuestion(
            question_id="q1",
            text="理想共聚中活性中心真的活性相同吗？",
        )
        prompt = self.builder.build_rewrite_prompt(
            q,
            active_skills=[(self.chem_skill, DisclosureLevel.ACTIVATION)],
        )
        self.assertIn("skill-chem", prompt)
        self.assertIn("领域技能", prompt)

    def test_rewrite_prompt_without_skill(self):
        """无 skill 时改写 prompt 不应有 skill 相关内容。"""
        from .schemas import GeneratedQuestion
        q = GeneratedQuestion(question_id="q1", text="test question")
        prompt = self.builder.build_rewrite_prompt(q)
        self.assertNotIn("领域技能", prompt)

    def test_system_prompt_backward_compatible(self):
        """确保不传 active_skills 时与旧行为一致。"""
        prompt = self.builder.build_system_prompt(
            tools_info="some tools",
            additional_constraints="extra constraint",
        )
        self.assertIn("some tools", prompt)
        self.assertIn("extra constraint", prompt)
        self.assertIn("认知科学图谱", prompt)


class TestRuleFilter(unittest.TestCase):
    """测试规则过滤器的基础边界。"""

    def test_long_grounded_question_has_no_hard_length_cap(self):
        from .schemas import GeneratedQuestion
        from .tools.rule_filter import RuleFilter

        graph = _make_chem_graph(4)
        subgraph = SubgraphSlice(
            graph=graph,
            seed_node="node_0",
            sampling_strategy="bfs",
            depth=2,
        )
        long_context = (
            "在理想共聚反应性比、链增长速率、取代基位阻和热力学判据共同影响"
            "单体进入共聚物的讨论中，"
        )
        q = GeneratedQuestion(
            question_id="long_ok",
            text=(
                long_context * 25
                + "是否仍然可以把 r1 r2 接近 1 解释为随机共聚，"
                "而不是由实验条件或模型假设造成的表观结果？"
            ),
            target_dimensions=["claim"],
        )

        result = RuleFilter().filter(q, subgraph, graph)

        self.assertGreater(len(q.text), 500)
        self.assertTrue(result.passed, result.reasons)


class TestAntiRetrievalGate(unittest.TestCase):
    """测试抗检索 gate：只在必要时改写，改后仍可利用则丢弃。"""

    def test_parse_retrieval_exploitable_output(self):
        from .rubrics.base import AntiRetrievalJudge

        parsed = AntiRetrievalJudge._parse_anti_retrieval_output(
            '{"retrieval_exploitable": true, "reason": "只需堆砌文献结果"}'
        )

        self.assertTrue(parsed["retrieval_exploitable"])
        self.assertEqual(parsed["score_multiplier"], 0.5)
        self.assertIn("堆砌", parsed["reason"])

    def test_rewrite_for_anti_retrieval_preserves_metadata(self):
        from .schemas import GeneratedQuestion
        from .tools.rewriter import Rewriter

        rewriter = Rewriter.__new__(Rewriter)
        rewriter._request_rewrite = MagicMock(return_value="如果移除关键对照，该结论是否仍然成立？")
        rewriter._normalize_paper_specificity = MagicMock(side_effect=lambda text, **_: text)
        rewriter._should_keep_explicit_paper_anchor = MagicMock(return_value=False)
        q = GeneratedQuestion(
            question_id="q_retrieval",
            text="这篇文章报道了哪些实验结果？",
            target_dimensions=["evidence"],
            metadata={"sampling_strategy": "entropy_driven"},
        )

        rewritten = rewriter.rewrite_for_anti_retrieval(
            q,
            {"reason": "可通过检索结果列表回答"},
        )

        self.assertEqual(rewritten.metadata["original_text"], q.text)
        self.assertEqual(rewritten.metadata["rewrite_count"], 1)
        self.assertEqual(rewritten.metadata["rewrite_type"], "anti_retrieval")
        self.assertTrue(rewritten.metadata["anti_retrieval_rewrite"])

    def test_agent_gate_keeps_non_exploitable_without_rewrite(self):
        from .agent import QaAgent
        from .schemas import GeneratedQuestion

        agent = QaAgent(AgentConfig())
        agent.anti_retrieval_judge.evaluate = MagicMock(return_value={
            "retrieval_exploitable": False,
            "reason": "需要反事实判断",
            "score_multiplier": 1.0,
        })
        agent._rewriter = MagicMock()
        q = GeneratedQuestion(question_id="q_ok", text="如果缺少对照，该机制还能成立吗？")

        kept, dropped = agent._apply_anti_retrieval_gate([q], use_llm_rewrite=True)

        self.assertEqual(len(kept), 1)
        self.assertEqual(len(dropped), 0)
        self.assertEqual(kept[0].metadata["anti_retrieval_action"], "keep_original")
        agent._rewriter.rewrite_for_anti_retrieval.assert_not_called()

    def test_agent_gate_discards_rewrite_still_exploitable(self):
        from .agent import QaAgent
        from .schemas import GeneratedQuestion

        agent = QaAgent(AgentConfig())
        original = GeneratedQuestion(
            question_id="q_bad",
            text="总结这篇文章的所有实验结果？",
        )
        rewritten = GeneratedQuestion(
            question_id="q_bad",
            text="总结这些结果并说明它们支持什么结论？",
            metadata=original.metadata.copy(),
        )
        agent._rewriter = MagicMock()
        agent._rewriter.rewrite_for_anti_retrieval.return_value = rewritten
        agent.anti_retrieval_judge.evaluate = MagicMock(side_effect=[
            {
                "retrieval_exploitable": True,
                "reason": "可堆砌检索结果",
                "score_multiplier": 0.5,
            },
            {
                "retrieval_exploitable": True,
                "reason": "改写后仍只需总结结果",
                "score_multiplier": 0.5,
            },
        ])

        kept, dropped = agent._apply_anti_retrieval_gate(
            [original],
            use_llm_rewrite=True,
        )

        self.assertEqual(len(kept), 0)
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0].metadata["anti_retrieval_action"], "discard_after_rewrite")


# ── 4. Skill 对象方法测试 ──────────────────────────────────────

class TestSkillMethods(unittest.TestCase):
    """测试 Skill 的 awareness / activation / full prompt 输出。"""

    def setUp(self):
        self.skill = Skill(
            name="skill-chem",
            description="化学批判性问题生成",
            body=(
                "# Skill 名称\n\n本 skill 模拟高水平化学教师的提问策略。\n\n"
                "## 核心流程 / Protocol\n\n"
                "* Step 1：识别知识类型\n* Step 2：挖掘漏洞\n* Step 3：生成三层问题\n\n"
                "## 注意事项\n\n* 不要生成答案"
            ),
            source_path=Path("skills/skill_chem.md"),
        )

    def test_get_awareness_summary(self):
        summary = self.skill.get_awareness_summary()
        self.assertIn("skill-chem", summary)
        self.assertTrue(len(summary) < 200)

    def test_get_activation_prompt(self):
        protocol = self.skill.get_activation_prompt()
        self.assertIn("Step 1", protocol)
        self.assertIn("Step 2", protocol)
        self.assertNotIn("注意事项", protocol)

    def test_get_full_prompt(self):
        full = self.skill.get_full_prompt()
        self.assertIn("Step 1", full)
        self.assertIn("注意事项", full)
        self.assertIn("不要生成答案", full)


# ── 5. DisclosureLevel 枚举测试 ────────────────────────────────

class TestDisclosureLevel(unittest.TestCase):

    def test_ordering(self):
        self.assertLess(DisclosureLevel.DORMANT, DisclosureLevel.AWARENESS)
        self.assertLess(DisclosureLevel.AWARENESS, DisclosureLevel.ACTIVATION)
        self.assertLess(DisclosureLevel.ACTIVATION, DisclosureLevel.DEEP_GUIDE)

    def test_comparison_with_int(self):
        self.assertEqual(DisclosureLevel.DORMANT, 0)
        self.assertEqual(DisclosureLevel.DEEP_GUIDE, 3)


# ── 6. Agent 集成测试（mock LLM） ──────────────────────────────

class TestAgentSkillIntegration(unittest.TestCase):
    """测试 agent 层面的 skill 加载与检测。"""

    def _make_agent(self, skill_dir: str = "skills"):
        config = AgentConfig(skill_dir=skill_dir)
        from .agent import QaAgent
        agent = QaAgent(config)
        return agent

    def test_agent_loads_skills_on_init(self):
        """验证 agent 初始化时会创建 skill_registry 并尝试加载。"""
        agent = self._make_agent()
        self.assertIsInstance(agent.skill_registry, SkillRegistry)

    def test_agent_detect_skills_chemistry(self):
        agent = self._make_agent()
        agent.skill_registry = SkillRegistry()
        agent.skill_registry.register(Skill(
            name="skill-chem",
            description="化学",
            body="",
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=["化学", "聚合", "反应", "催化", "分子", "热力学"],
            trigger_dimensions=["claim", "mechanism"],
        ))

        graph = _make_chem_graph()
        results = agent._detect_skills(graph)
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0][0].name, "skill-chem")

    def test_agent_detect_skills_no_match(self):
        agent = self._make_agent()
        agent.skill_registry = SkillRegistry()
        agent.skill_registry.register(Skill(
            name="skill-chem",
            description="化学",
            body="",
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=["化学", "聚合", "反应"],
        ))

        graph = _make_bio_graph()
        results = agent._detect_skills(graph)
        self.assertEqual(len(results), 0)


# ── 7. 端到端 Prompt 构建测试 ──────────────────────────────────

class TestEndToEndPromptWithSkill(unittest.TestCase):
    """模拟完整流程：检测 → 注入 → 验证 prompt 内容。"""

    def test_full_pipeline_chem(self):
        registry = SkillRegistry()
        registry.register(Skill(
            name="skill-chem",
            description="化学批判性问题生成",
            body=(
                "# Skill\n\n## 核心流程 / Protocol\n\n"
                "* Step 1：识别知识类型\n"
                "  热力学判据类 / 定性活性比较类 / 结构-性质关系类\n"
                "* Step 2：挖掘\u201c似是而非\u201d的表述漏洞\n"
                "* Step 3：生成三层问题（质疑→转换→验证）\n\n"
                "## 注意事项\n\n* 不要生成答案"
            ),
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=[
                "化学", "反应", "聚合", "催化", "分子",
                "热力学", "动力学", "共聚", "位阻", "取代基",
                "ΔG", "活性", "速率常数", "高分子", "共轭", "机理",
            ],
            trigger_dimensions=["claim", "mechanism", "assumption"],
        ))

        graph = _make_chem_graph()
        node_texts = [n.text for n in graph.nodes.values()]
        matched = registry.match_skills(
            node_texts=node_texts,
            dimensions=graph.dimensions_present,
        )
        self.assertTrue(len(matched) > 0)

        builder = PromptBuilder()

        sys_prompt = builder.build_system_prompt(
            tools_info=builder.get_tools_description(),
            active_skills=matched,
        )
        self.assertIn("领域专家技能", sys_prompt)
        self.assertIn("skill-chem", sys_prompt)

        subgraph = SubgraphSlice(
            graph=graph, seed_node="node_0",
            sampling_strategy="bfs", depth=2,
        )
        gen_prompt = builder.build_generation_prompt(
            subgraph, max_questions=5, active_skills=matched,
        )
        self.assertIn("test_chem_paper", gen_prompt)

        _, level = matched[0]
        if level >= DisclosureLevel.DEEP_GUIDE:
            self.assertIn("领域专家深度指导", gen_prompt)

    def test_full_pipeline_no_skill(self):
        """非匹配领域的图谱走正常流程，无 skill 注入。"""
        registry = SkillRegistry()
        registry.register(Skill(
            name="skill-chem",
            description="化学",
            body="protocol",
            source_path=Path("skills/skill_chem.md"),
            domain_keywords=["化学", "聚合", "反应"],
        ))

        graph = _make_bio_graph()
        matched = registry.match_skills(
            node_texts=[n.text for n in graph.nodes.values()],
            dimensions=graph.dimensions_present,
        )
        self.assertEqual(len(matched), 0)

        builder = PromptBuilder()
        sys_prompt = builder.build_system_prompt(active_skills=matched or None)
        self.assertNotIn("领域专家技能", sys_prompt)


# ══════════════════════════════════════════════════════════════════
# DimensionProfiler (Tool) 单元测试
# ══════════════════════════════════════════════════════════════════

from .tools.dimension_profiler import DimensionProfiler, DimensionProfile


def _make_experimental_graph() -> KnowledgeGraph:
    """构造一个 experiment+evidence 主导的图谱。"""
    nodes = {}
    dims = [
        ("exp1", Dimension.EXPERIMENT),
        ("exp2", Dimension.EXPERIMENT),
        ("exp3", Dimension.EXPERIMENT),
        ("evi1", Dimension.EVIDENCE),
        ("evi2", Dimension.EVIDENCE),
        ("evi3", Dimension.EVIDENCE),
        ("clm1", Dimension.CLAIM),
        ("mch1", Dimension.MECHANISM),
    ]
    for nid, dim in dims:
        nodes[nid] = EpistemicNode(
            local_id=nid,
            dimension=dim,
            text=f"Node {nid} for testing",
            confidence=0.85,
        )
    edges = [
        HierarchyEdge(source="exp1", target="evi1", relation_type="produces", confidence=0.9),
        HierarchyEdge(source="evi1", target="clm1", relation_type="supports", confidence=0.8),
        HierarchyEdge(source="mch1", target="clm1", relation_type="explains", confidence=0.7),
        HierarchyEdge(source="exp2", target="evi2", relation_type="produces", confidence=0.85),
    ]
    return KnowledgeGraph(paper_id="test_exp_paper", nodes=nodes, edges=edges)


def _make_theoretical_graph() -> KnowledgeGraph:
    """构造一个 formulation+mechanism+claim 主导的图谱。"""
    nodes = {}
    dims = [
        ("frm1", Dimension.FORMULATION),
        ("frm2", Dimension.FORMULATION),
        ("mch1", Dimension.MECHANISM),
        ("mch2", Dimension.MECHANISM),
        ("clm1", Dimension.CLAIM),
        ("clm2", Dimension.CLAIM),
        ("evi1", Dimension.EVIDENCE),
    ]
    for nid, dim in dims:
        nodes[nid] = EpistemicNode(
            local_id=nid,
            dimension=dim,
            text=f"Node {nid} for testing",
            confidence=0.9,
        )
    edges = [
        HierarchyEdge(source="frm1", target="mch1", relation_type="derives", confidence=0.9),
        HierarchyEdge(source="mch1", target="clm1", relation_type="explains", confidence=0.85),
        HierarchyEdge(source="frm2", target="mch2", relation_type="derives", confidence=0.9),
    ]
    return KnowledgeGraph(paper_id="test_theo_paper", nodes=nodes, edges=edges)


class TestDimensionProfiler(unittest.TestCase):
    """DimensionProfiler (Tool) 核心功能测试 — 只验证客观数据，不验证主观判断。"""

    def test_experimental_graph_ratios(self):
        """实验图谱: experiment+evidence 应占主导比例。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        self.assertIn("experiment", result.dim_ratios)
        self.assertIn("evidence", result.dim_ratios)
        # 3 exp + 3 evi out of 8 nodes = 75%
        exp_evi_ratio = result.dim_ratios["experiment"] + result.dim_ratios["evidence"]
        self.assertGreater(exp_evi_ratio, 0.7)

    def test_theoretical_graph_ratios(self):
        """理论图谱: formulation+mechanism+claim 应占主导。"""
        profiler = DimensionProfiler()
        graph = _make_theoretical_graph()
        result = profiler.profile(graph)

        frm_mch_clm = (
            result.dim_ratios.get("formulation", 0)
            + result.dim_ratios.get("mechanism", 0)
            + result.dim_ratios.get("claim", 0)
        )
        self.assertGreater(frm_mch_clm, 0.8)

    def test_profile_basic_fields(self):
        """DimensionProfile 包含所有必要字段。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        self.assertEqual(result.paper_id, "test_exp_paper")
        self.assertEqual(result.total_nodes, 8)
        self.assertEqual(result.total_edges, 4)
        self.assertGreater(result.connectivity, 0)
        self.assertGreater(result.avg_confidence, 0)

    def test_edge_type_counts(self):
        """边类型统计应正确。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        self.assertIn("produces", result.edge_type_counts)
        self.assertEqual(result.edge_type_counts["produces"], 2)
        self.assertIn("supports", result.edge_type_counts)

    def test_dim_pair_counts(self):
        """维度对连接统计应正确。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        self.assertIn("experiment → evidence", result.dim_pair_counts)
        self.assertEqual(result.dim_pair_counts["experiment → evidence"], 2)

    def test_missing_dims_detected(self):
        """缺失维度应被正确识别。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        self.assertIn("assumption", result.missing_dims)
        self.assertIn("boundary", result.missing_dims)
        self.assertIn("formulation", result.missing_dims)
        self.assertNotIn("experiment", result.missing_dims)

    def test_to_prompt_text_is_markdown(self):
        """to_prompt_text 应返回 Markdown 格式的表格。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)
        text = result.to_prompt_text()

        self.assertIn("profile_paper_dimensions", text)
        self.assertIn("节点维度分布", text)
        self.assertIn("experiment", text)
        self.assertIn("|", text)  # Markdown table

    def test_to_dict_serializable(self):
        """to_dict 应返回可 JSON 序列化的字典。"""
        import json
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)
        d = result.to_dict()

        serialized = json.dumps(d, ensure_ascii=False)
        self.assertIn("dim_ratios", serialized)
        self.assertIn("dim_counts", serialized)
        self.assertIn("missing_dims", serialized)

    def test_tool_description_exists(self):
        """DimensionProfiler 应有 TOOL_DESCRIPTION 类属性。"""
        self.assertIn("profile_paper_dimensions", DimensionProfiler.TOOL_DESCRIPTION)

    def test_prompt_builder_includes_tool(self):
        """PromptBuilder.get_tools_description 应包含 dimension profiler。"""
        builder = PromptBuilder()
        tools_desc = builder.get_tools_description()
        self.assertIn("profile_paper_dimensions", tools_desc)

    def test_system_prompt_profiling_injection(self):
        """profiling_text 传入时应出现在 system prompt 中。"""
        profiler = DimensionProfiler()
        graph = _make_experimental_graph()
        result = profiler.profile(graph)

        builder = PromptBuilder()
        prompt_with = builder.build_system_prompt(profiling_text=result.to_prompt_text())
        prompt_without = builder.build_system_prompt()

        self.assertIn("节点维度分布", prompt_with)
        self.assertNotIn("节点维度分布", prompt_without)
        self.assertGreater(len(prompt_with), len(prompt_without))


# ══════════════════════════════════════════════════════════════════
# _parse_llm_output research_phase 提取测试
# ══════════════════════════════════════════════════════════════════

from .tools.question_generator import QuestionGenerator


class TestParseLlmOutputResearchPhase(unittest.TestCase):
    """验证 _parse_llm_output 正确提取 research_phase 和其他新增字段。"""

    def setUp(self):
        self.gen = QuestionGenerator(llm_config=None)
        self.subgraph = SubgraphSlice(
            graph=KnowledgeGraph(
                paper_id="test",
                nodes={
                    "n1": EpistemicNode(
                        local_id="n1", dimension=Dimension.CLAIM,
                        text="test claim", confidence=0.9,
                    ),
                },
                edges=[],
            ),
            seed_node="n1",
            sampling_strategy="bfs",
            depth=1,
        )

    def test_extracts_research_phase(self):
        """应从 LLM 输出中提取 research_phase。"""
        raw = '''[
            {
                "question": "为什么催化剂在高温下活性会降低？",
                "target_dimensions": ["mechanism", "evidence"],
                "research_phase": "experiment_analysis"
            }
        ]'''
        results = self.gen._parse_llm_output(raw, self.subgraph, 5)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].metadata["research_phase"], "experiment_analysis")

    def test_extracts_phase_alias(self):
        """应兼容 LLM 返回 'phase' 而非 'research_phase' 的情况。"""
        raw = '''[
            {
                "question": "这个假设成立的边界条件是什么？",
                "target_dimensions": ["boundary", "assumption"],
                "phase": "topic_design"
            }
        ]'''
        results = self.gen._parse_llm_output(raw, self.subgraph, 5)
        self.assertEqual(results[0].metadata["research_phase"], "topic_design")

    def test_extracts_requires_computation(self):
        """应提取 requires_computation 和 data_source 字段。"""
        raw = '''[
            {
                "question": "数据集中 RMSD 的分布是否符合正态？",
                "target_dimensions": ["evidence"],
                "research_phase": "experiment_design",
                "requires_computation": true,
                "data_source": "PDB:1ABC"
            }
        ]'''
        results = self.gen._parse_llm_output(raw, self.subgraph, 5)
        self.assertTrue(results[0].metadata["requires_computation"])
        self.assertEqual(results[0].metadata["data_source"], "PDB:1ABC")

    def test_no_phase_field_leaves_metadata_clean(self):
        """LLM 未返回 research_phase 时 metadata 中不应有空值。"""
        raw = '''[
            {
                "question": "这个方法和传统方法相比有什么优势？",
                "target_dimensions": ["contrast"]
            }
        ]'''
        results = self.gen._parse_llm_output(raw, self.subgraph, 5)
        self.assertNotIn("research_phase", results[0].metadata)
        self.assertEqual(results[0].metadata["template_type"], "llm_generated")

    def test_multiple_questions_with_different_phases(self):
        """多个问题应各自保留各自的 research_phase。"""
        raw = '''[
            {"question": "Q1 long enough text here", "target_dimensions": ["claim"], "research_phase": "literature_review"},
            {"question": "Q2 also long enough text", "target_dimensions": ["experiment"], "research_phase": "experiment_design"},
            {"question": "Q3 with no phase at all", "target_dimensions": ["mechanism"]}
        ]'''
        results = self.gen._parse_llm_output(raw, self.subgraph, 5)
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0].metadata["research_phase"], "literature_review")
        self.assertEqual(results[1].metadata["research_phase"], "experiment_design")
        self.assertNotIn("research_phase", results[2].metadata)


# ══════════════════════════════════════════════════════════════════
# QuestionSpecificRubric + rewrite memory 测试
# ══════════════════════════════════════════════════════════════════

def _make_qspec_subgraph() -> SubgraphSlice:
    nodes = {
        "m1": EpistemicNode(
            local_id="m1",
            dimension=Dimension.MECHANISM,
            text=(
                "KE07 Kemp eliminase evolution can be interpreted as a contrast "
                "between static complementarity to the transition state and "
                "dynamic coupling through vibrational motions."
            ),
            confidence=0.9,
        ),
        "e1": EpistemicNode(
            local_id="e1",
            dimension=Dimension.EXPERIMENT,
            text=(
                "Arrhenius plots estimate Ea and the pre-exponential factor "
                "from temperature-dependent kcat measurements."
            ),
            confidence=0.9,
        ),
        "a1": EpistemicNode(
            local_id="a1",
            dimension=Dimension.ASSUMPTION,
            text=(
                "The same mutational changes may alter active site electrostatics "
                "and lead to disorder, creating a possible confounder."
            ),
            confidence=0.8,
        ),
    }
    graph = KnowledgeGraph(
        paper_id="qspec_paper",
        nodes=nodes,
        edges=[
            HierarchyEdge(source="m1", target="e1", relation_type="explains"),
            HierarchyEdge(source="a1", target="m1", relation_type="constrains"),
        ],
    )
    return SubgraphSlice(graph=graph, seed_node="m1", sampling_strategy="bfs")


class TestQuestionSpecificRubricGenerator(unittest.TestCase):

    def test_extracts_mechanism_experiment_confounder_rubrics(self):
        from .rubrics.specific import QuestionSpecificRubricGenerator
        from .schemas import GeneratedQuestion

        q = GeneratedQuestion(
            question_id="qspec_ok",
            text=(
                "在 KE07 Kemp eliminase 的 Arrhenius Ea 变化中，如何区分 "
                "dynamic coupling 和 static complementarity，并用什么 control "
                "排除同一突变导致 disorder 的混淆？"
            ),
            target_dimensions=["mechanism", "experiment"],
        )
        result = QuestionSpecificRubricGenerator().evaluate(q, _make_qspec_subgraph())

        self.assertEqual(result.status, "evaluated")
        axes = {item["axis"] for item in result.items}
        self.assertIn("mechanism", axes)
        self.assertIn("experiment", axes)
        self.assertIn("confounder", axes)
        self.assertTrue(result.passed)

    def test_marks_insufficient_context_when_requested_terms_not_in_nodes(self):
        from .rubrics.specific import QuestionSpecificRubricGenerator
        from .schemas import GeneratedQuestion

        graph = KnowledgeGraph(
            paper_id="qspec_missing",
            nodes={
                "c1": EpistemicNode(
                    local_id="c1",
                    dimension=Dimension.CLAIM,
                    text="A general claim about bacterial growth across strains.",
                    confidence=0.7,
                )
            },
            edges=[],
        )
        subgraph = SubgraphSlice(graph=graph, seed_node="c1", sampling_strategy="bfs")
        q = GeneratedQuestion(
            question_id="qspec_missing",
            text="HMM smoothing artifacts 在 essentiality analysis 中如何造成 false positives？",
            target_dimensions=["mechanism"],
        )

        result = QuestionSpecificRubricGenerator().evaluate(q, subgraph)
        self.assertEqual(result.status, "insufficient_context")
        self.assertTrue(result.passed)
        self.assertIn("question_specific/mechanism", result.missing_context[0])

    def test_rewriter_does_not_rewrite_only_insufficient_context(self):
        from .config import LLMConfig
        from .schemas import GeneratedQuestion, QuestionSpecificRubricResult, RubricResult
        from .tools.rewriter import Rewriter

        q = GeneratedQuestion(question_id="q1", text="HMM smoothing 为什么会误判？")
        rr = RubricResult(
            question_id="q1",
            question_specific=QuestionSpecificRubricResult(
                status="insufficient_context",
                missing_context=["question_specific/mechanism: 子图无 HMM 节点"],
            ),
        )
        rewriter = Rewriter(LLMConfig(api_key="test"))
        rewriter._request_rewrite = MagicMock(return_value="SHOULD NOT BE USED")

        rewritten = rewriter.rewrite_with_feedback(q, rr)
        self.assertIs(rewritten, q)
        rewriter._request_rewrite.assert_not_called()

    def test_rewriter_does_not_chase_question_specific_only_failures(self):
        from .config import LLMConfig
        from .schemas import GeneratedQuestion, QuestionSpecificRubricResult, RubricResult
        from .tools.rewriter import Rewriter

        q = GeneratedQuestion(question_id="q1", text="Glu101 pKa 为什么说明 disorder？")
        rr = RubricResult(
            question_id="q1",
            question_specific=QuestionSpecificRubricResult(
                status="evaluated",
                passed=False,
                score=0.0,
                items=[{
                    "axis": "mechanism",
                    "item_id": "qspec_mechanism_contrast",
                    "criterion": "需要区分文本中的机制项",
                    "passed": False,
                    "missing_elements": ["需要至少两个文本中的机制专业术语"],
                    "required_terms": ["electrostatics", "disorder"],
                }],
            ),
        )
        rewriter = Rewriter(LLMConfig(api_key="test"))
        rewriter._request_rewrite = MagicMock(return_value="SHOULD NOT BE USED")

        rewritten = rewriter.rewrite_with_feedback(q, rr)
        self.assertIs(rewritten, q)
        rewriter._request_rewrite.assert_not_called()


class TestPlannerGenerationRewriteCaps(unittest.TestCase):

    def test_plan_caps_generation_per_strategy_and_rewrites(self):
        from .planner import Planner

        plan = Planner().create_plan(_make_chem_graph(), target_questions=8)
        generate_steps = [s for s in plan.steps if s.action == "generate"]
        rewrite_steps = [s for s in plan.steps if s.action == "rewrite"]

        self.assertTrue(generate_steps)
        self.assertTrue(rewrite_steps)
        self.assertTrue(all(s.params["max_questions"] <= 2 for s in generate_steps))
        self.assertTrue(all(s.params["max_rewrites"] <= 2 for s in rewrite_steps))


class TestQuestionSpecificMemory(unittest.TestCase):

    def test_memory_compacts_and_retrieves_question_specific_failures(self):
        import tempfile
        from .memory import Memory

        with tempfile.TemporaryDirectory() as tmpdir:
            memory = Memory(tmpdir)
            memory.save_rewrite_pattern(
                paper_id="paper_qspec",
                question_id="q1",
                rewrite_round=0,
                failed_dims=["question_specific:mechanism"],
                rewrite_type="llm",
                score_before=0.4,
                score_after=0.7,
                dim_deltas={
                    "mechanism_alignment": {
                        "before": 0.3,
                        "after": 0.8,
                        "delta": 0.5,
                    }
                },
                text_before="old text " * 80,
                text_after="new text with static complementarity and dynamic coupling",
                question_specific_failures=[{
                    "axis": "mechanism",
                    "item_id": "qspec_mechanism_contrast",
                    "criterion": "long criterion " * 30,
                    "missing_elements": ["需要至少两个文本中的机制专业术语"],
                    "required_terms": ["static complementarity", "dynamic coupling"],
                }],
            )

            matches = memory.get_effective_rewrites(
                ["question_specific:mechanism"],
                paper_id="paper_qspec",
                min_delta=0.01,
            )
            self.assertEqual(len(matches), 1)
            data = matches[0].data
            self.assertIn("failure_signature", data)
            self.assertIn("question_specific:mechanism", data["failure_signature"])
            self.assertLessEqual(len(data["text_before"]), 300)

            summary = memory.get_rewrite_summary("paper_qspec")
            self.assertGreaterEqual(summary.get("record_count", 0), 1)
            self.assertIn("top_patterns", summary)


if __name__ == "__main__":
    unittest.main()
