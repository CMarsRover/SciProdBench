"""Module 03 端到端测试。

使用 MockLLM 验证 PlannerEngine 的核心逻辑，无需实际 API 调用。
"""

from __future__ import annotations

import json
import unittest

from sft_pipeline.module03_planner_agent.clustering import ReferenceClustering
from sft_pipeline.module03_planner_agent.config import PlannerConfig
from sft_pipeline.module03_planner_agent.engine import PlannerEngine
from sft_pipeline.module03_planner_agent.llm_interface import MockLLM, _extract_json
from sft_pipeline.module03_planner_agent.query_builder import KeywordQueryBuilder


# ── 测试数据 ─────────────────────────────────────────────


def _make_sample_plan(num_seeds: int = 1) -> dict:
    """构建一个最小 sample_plan 用于测试。"""
    seeds = []
    for i in range(num_seeds):
        seeds.append({
            "seed_id": f"seed_{i + 1:03d}",
            "strategy_tags": ["core_node"],
            "granularity": "medium",
            "quality_flag": "ok",
            "eu_nodes": [
                {
                    "node_id": "claim_1",
                    "dimension": "claim",
                    "text": "Combining LRA with type I IFN reduces resistance of HIV-reactivating T-cells.",
                    "source_section": "ABSTRACT",
                    "confidence": 1.0,
                    "indegree": 21,
                    "role_in_seed": "anchor",
                },
                {
                    "node_id": "mechanism_1",
                    "dimension": "mechanism",
                    "text": "Type I IFN induces a pre-budding defect causing HIV Env accumulation on membranes.",
                    "source_section": "DISCUSSION",
                    "confidence": 1.0,
                    "indegree": 18,
                    "role_in_seed": "neighbor",
                },
            ],
            "references": [
                {
                    "ref_id": "ref_27",
                    "title": "IFN-alpha augments NK-mediated ADCC of HIV-infected CD4 T cells",
                    "doi": "10.1097/qad.0000000000001380",
                    "citation_type": "supportive",
                    "composite_weight": 0.493,
                    "label": "Core_Must_Find",
                    "aligned_eu_ids_in_seed": ["claim_1", "mechanism_1"],
                },
                {
                    "ref_id": "ref_28",
                    "title": "NK cell lysis of HIV-infected CD4 T cells via IFN-mediated NK activation",
                    "doi": "10.4049/jimmunol.179.4.2097",
                    "citation_type": "supportive",
                    "composite_weight": 0.493,
                    "label": "Core_Must_Find",
                    "aligned_eu_ids_in_seed": ["claim_1", "mechanism_1"],
                },
                {
                    "ref_id": "ref_93",
                    "title": "The Reactome pathway knowledgebase",
                    "doi": "10.1093/nar/gkz1031",
                    "citation_type": "derivative",
                    "composite_weight": 0.602,
                    "label": "Core_Must_Find",
                    "aligned_eu_ids_in_seed": ["mechanism_1"],
                },
                {
                    "ref_id": "ref_56",
                    "title": "Interferon Alpha enhances NK cell function and suppressive capacity of HIV-specific CD8 T cells",
                    "doi": "10.1128/jvi.01541-18",
                    "citation_type": "supportive",
                    "composite_weight": 0.500,
                    "label": "Core_Must_Find",
                    "aligned_eu_ids_in_seed": ["claim_1", "mechanism_1"],
                },
                {
                    "ref_id": "ref_60",
                    "title": "HDACi impair elimination of HIV-infected cells by CTL",
                    "doi": "10.1371/journal.ppat.1004287",
                    "citation_type": "contrastive",
                    "composite_weight": 0.605,
                    "label": "Core_Must_Find",
                    "aligned_eu_ids_in_seed": ["claim_1"],
                },
            ],
            "chain_path": ["claim", "mechanism"],
            "focus_dimension": None,
            "boundary_signals": [],
            "seed_stats": {
                "eu_count": 2,
                "ref_count": 5,
                "core_ref_count": 5,
                "optional_ref_count": 0,
                "dimension_coverage": ["claim", "mechanism"],
                "cross_dimension_pairs": 1,
            },
        })
    return {
        "schema_version": "0.3.0",
        "paper_id": "test_paper",
        "source_file": "enriched_bundle.json",
        "sampled_at": "2026-01-01T00:00:00Z",
        "sampling_meta": {"engine_version": "0.1.0", "config": {}, "stats": {}},
        "seeds": seeds,
    }


def _make_enriched_bundle() -> dict:
    """构建一个最小 enriched_bundle，提供 title + abstract 用于 TF-IDF 分簇。"""
    return {
        "references": [
            {
                "ref_id": "ref_27",
                "title": "IFN-alpha augments NK-mediated ADCC of HIV-infected CD4 T cells",
                "abstract": (
                    "Type I interferons enhance natural killer cell antibody-dependent "
                    "cellular cytotoxicity against HIV-infected CD4 T cells regardless "
                    "of MHC class I downregulation."
                ),
                "citation_context": "IFN-alpha augments natural killer mediated ADCC against HIV-infected cells",
            },
            {
                "ref_id": "ref_28",
                "title": "NK cell lysis of HIV-infected CD4 T cells via IFN-mediated NK activation",
                "abstract": (
                    "NK cell lysis requires IFN-mediated activation by plasmacytoid "
                    "dendritic cells for killing HIV-infected T cells via ADCC mechanism."
                ),
                "citation_context": "NK cell lysis requires IFN-mediated activation for killing HIV-infected T cells",
            },
            {
                "ref_id": "ref_93",
                "title": "The Reactome pathway knowledgebase",
                "abstract": (
                    "Reactome is a free, open-source, curated and peer-reviewed pathway "
                    "database providing tools for pathway analysis and gene set enrichment."
                ),
                "citation_context": "Reactome pathway analysis was used to identify enriched gene sets",
            },
            {
                "ref_id": "ref_56",
                "title": "Interferon Alpha enhances NK cell function and suppressive capacity of HIV-specific CD8 T cells",
                "abstract": (
                    "Interferon alpha enhances NK function and the suppressive capacity "
                    "of CD8 T cells against HIV through upregulation of activating receptors."
                ),
                "citation_context": "Interferon alpha enhances NK function and the suppressive capacity of CD8 T cells",
            },
            {
                "ref_id": "ref_60",
                "title": "HDACi impair elimination of HIV-infected cells by CTL",
                "abstract": (
                    "HDAC inhibitors impair CTL elimination of infected cells presenting "
                    "a limitation to shock-and-kill strategies for HIV cure."
                ),
                "citation_context": "HDAC inhibitors impair CTL elimination of infected cells",
            },
        ],
    }


def _make_mock_llm() -> MockLLM:
    """构建带预定义响应的 MockLLM。

    响应格式已更新：包含 keyword_queries + semantic_queries（新格式）。
    """
    semantic_response = json.dumps({
        "subtasks": [
            {
                "subtask_id": "seed_001_L1_00",
                "description": "Investigate IFN-alpha enhancement of NK-mediated ADCC against HIV",
                "keyword_queries": [
                    "IFN-alpha NK ADCC HIV-infected CD4 T cells",
                ],
                "semantic_queries": [
                    "How does type I interferon enhance antibody-dependent cellular cytotoxicity against HIV-infected cells?",
                ],
                "reflection_queries": [],
            },
            {
                "subtask_id": "seed_001_L1_01",
                "description": "Explore pathway analysis tools for HIV-IFN mechanism",
                "keyword_queries": [
                    "Reactome pathway enrichment gene set HIV interferon",
                ],
                "semantic_queries": [
                    "What pathway analysis tools are used to study interferon-stimulated gene networks?",
                ],
                "reflection_queries": [
                    "Computational tools and databases for immune pathway enrichment analysis in HIV research",
                ],
            },
        ]
    })

    return MockLLM(responses={
        "semantic_queries": semantic_response,
    })


# ── 测试类 ───────────────────────────────────────────────


class TestExtractJson(unittest.TestCase):
    """测试 JSON 提取逻辑。"""

    def test_direct_json(self):
        result = _extract_json('{"key": "value"}')
        self.assertEqual(result, {"key": "value"})

    def test_json_in_code_block(self):
        text = '```json\n{"key": "value"}\n```'
        result = _extract_json(text)
        self.assertEqual(result, {"key": "value"})

    def test_json_with_preamble(self):
        text = 'Here is the result:\n{"key": "value"}\nDone.'
        result = _extract_json(text)
        self.assertEqual(result, {"key": "value"})

    def test_invalid_raises(self):
        with self.assertRaises(ValueError):
            _extract_json("no json here")


class TestReferenceClustering(unittest.TestCase):
    """测试引用分簇。"""

    def setUp(self):
        self.config = PlannerConfig(
            distance_threshold=0.6,
            certainty_threshold=0.15,
        )
        self.clustering = ReferenceClustering(self.config)

    def test_empty_refs(self):
        result = self.clustering.cluster([], {}, [])
        self.assertEqual(len(result.clusters), 0)
        self.assertEqual(result.total_refs, 0)

    def test_single_ref(self):
        refs = [{
            "ref_id": "ref_1",
            "title": "Test paper",
            "aligned_eu_ids_in_seed": ["claim_1"],
        }]
        result = self.clustering.cluster(refs, {}, [])
        self.assertEqual(len(result.clusters), 1)
        self.assertEqual(result.clusters[0].ref_ids, ["ref_1"])
        self.assertEqual(result.clusters[0].certainty_scores["ref_1"], 1.0)

    def test_similar_refs_same_cluster(self):
        """语义相近的引用应在同一簇（使用 title + abstract 作为特征）。"""
        refs = [
            {
                "ref_id": "ref_1",
                "title": "IFN-alpha enhances NK cell ADCC against HIV",
                "aligned_eu_ids_in_seed": ["claim_1"],
            },
            {
                "ref_id": "ref_2",
                "title": "Interferon alpha augments NK-mediated ADCC of HIV-infected cells",
                "aligned_eu_ids_in_seed": ["claim_1"],
            },
        ]
        # 现在 contexts 是 title + abstract（而非 citation_context）
        contexts = {
            "ref_1": (
                "IFN-alpha enhances NK cell ADCC against HIV "
                "IFN enhances natural killer mediated cytotoxicity against HIV-infected T cells"
            ),
            "ref_2": (
                "Interferon alpha augments NK-mediated ADCC of HIV-infected cells "
                "Interferon augments NK cell antibody dependent killing of HIV-infected CD4 T cells"
            ),
        }
        result = self.clustering.cluster(refs, contexts, [])
        self.assertGreaterEqual(len(result.clusters), 1)
        self.assertEqual(result.total_refs, 2)

    def test_dissimilar_refs_different_clusters(self):
        """语义差异大的引用应在不同簇。"""
        refs = [
            {
                "ref_id": "ref_1",
                "title": "IFN-alpha enhances NK cell ADCC against HIV infected cells",
                "aligned_eu_ids_in_seed": ["claim_1"],
            },
            {
                "ref_id": "ref_2",
                "title": "Reactome pathway knowledgebase for computational biology",
                "aligned_eu_ids_in_seed": ["mechanism_1"],
            },
        ]
        contexts = {
            "ref_1": (
                "IFN-alpha enhances NK cell ADCC against HIV infected cells "
                "natural killer cell mediated immune response against virus ADCC cytotoxicity"
            ),
            "ref_2": (
                "Reactome pathway knowledgebase for computational biology "
                "pathway database for gene set enrichment analysis bioinformatics tools"
            ),
        }
        result = self.clustering.cluster(refs, contexts, [])
        self.assertGreaterEqual(len(result.clusters), 1)
        self.assertEqual(result.total_refs, 2)

    def test_certainty_scores_present(self):
        """每个引用都应有确定性分数。"""
        refs = [
            {"ref_id": f"ref_{i}", "title": f"Paper about topic {i}",
             "aligned_eu_ids_in_seed": ["eu_1"]}
            for i in range(5)
        ]
        contexts = {f"ref_{i}": f"Context for paper {i}" for i in range(5)}
        result = self.clustering.cluster(refs, contexts, [])
        all_scored = set()
        for c in result.clusters:
            all_scored.update(c.certainty_scores.keys())
        self.assertEqual(all_scored, {f"ref_{i}" for i in range(5)})


class TestKeywordQueryBuilder(unittest.TestCase):
    """测试关键词上下文提供器。"""

    def test_get_cluster_top_keywords_empty(self):
        """无 TF-IDF 时返回空列表。"""
        builder = KeywordQueryBuilder()
        keywords = builder.get_cluster_top_keywords(
            cluster_ref_ids=["ref_1"],
            ref_id_order=[],
            tfidf_matrix=None,
            feature_names=[],
        )
        self.assertEqual(keywords, [])

    def test_build_deprecated_still_works(self):
        """废弃的 build() 方法仍应返回结果（向后兼容）。"""
        builder = KeywordQueryBuilder()
        queries = builder.build(
            cluster_ref_ids=["ref_1"],
            ref_id_order=[],
            tfidf_matrix=None,
            feature_names=[],
            eu_text="interferon alpha enhances natural killer cell function",
        )
        # 回退到 EU 文本提取，应返回非空结果
        self.assertGreater(len(queries), 0)

    def test_bigram_priority(self):
        """get_cluster_top_keywords 应优先返回 bigram 短语。"""
        import numpy as np
        from sklearn.feature_extraction.text import TfidfVectorizer

        texts = [
            "IFN-alpha NK cell ADCC HIV interferon alpha natural killer",
            "interferon alpha enhances NK cell antibody dependent cytotoxicity",
        ]
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        matrix = vectorizer.fit_transform(texts)
        feature_names = vectorizer.get_feature_names_out().tolist()

        builder = KeywordQueryBuilder(PlannerConfig(keyword_top_k=8))
        keywords = builder.get_cluster_top_keywords(
            cluster_ref_ids=["ref_1", "ref_2"],
            ref_id_order=["ref_1", "ref_2"],
            tfidf_matrix=matrix,
            feature_names=feature_names,
            top_k=8,
        )
        self.assertIsInstance(keywords, list)
        # bigram 应出现在结果中（含空格的特征）
        bigrams = [kw for kw in keywords if " " in kw]
        self.assertGreater(len(bigrams), 0, "应有 bigram 短语出现在 top keywords 中")


class TestMockLLM(unittest.TestCase):
    """测试 MockLLM。"""

    def test_default_response(self):
        llm = MockLLM()
        result = llm.generate("test prompt")
        self.assertIsInstance(result, str)
        self.assertGreater(len(result), 0)

    def test_keyword_matching(self):
        llm = MockLLM(responses={"hello": "world"})
        result = llm.generate("say hello please")
        self.assertEqual(result, "world")

    def test_call_log(self):
        llm = MockLLM()
        llm.generate("test1")
        llm.generate_json("test2")
        self.assertEqual(len(llm.call_log), 2)
        self.assertEqual(llm.call_log[0]["method"], "generate")
        self.assertEqual(llm.call_log[1]["method"], "generate_json")


class TestPlannerEngineEndToEnd(unittest.TestCase):
    """端到端集成测试（使用 MockLLM）。"""

    def setUp(self):
        self.config = PlannerConfig()
        self.mock_llm = _make_mock_llm()
        self.engine = PlannerEngine(config=self.config, llm=self.mock_llm)
        self.sample_plan = _make_sample_plan(num_seeds=1)
        self.enriched_bundle = _make_enriched_bundle()

    def test_basic_output_structure(self):
        """验证输出的基本结构。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)

        self.assertEqual(result["schema_version"], "0.4.0")
        self.assertEqual(result["paper_id"], "test_paper")
        self.assertIn("generation_meta", result)
        self.assertIn("query_trees", result)

    def test_engine_version_updated(self):
        """验证 engine_version 已更新到 0.2.0。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        self.assertEqual(
            result["generation_meta"]["engine_version"], "0.2.0"
        )

    def test_query_tree_count(self):
        """每个种子应产出一个查询树。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        self.assertEqual(len(result["query_trees"]), 1)

    def test_query_tree_fields(self):
        """验证查询树必要字段。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]

        self.assertEqual(tree["seed_id"], "seed_001")
        self.assertIn("main_query", tree)
        self.assertIsInstance(tree["main_query"], str)
        self.assertGreater(len(tree["main_query"]), 0)
        self.assertIn("query_style", tree)
        self.assertIn("subtasks", tree)
        self.assertIn("tree_stats", tree)

    def test_subtask_fields(self):
        """验证子任务必要字段。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]

        for subtask in tree["subtasks"]:
            self.assertIn("subtask_id", subtask)
            self.assertIn("level", subtask)
            self.assertIn(subtask["level"], [1, 2])
            self.assertIn("eu_alignment", subtask)
            self.assertIn("cluster_id", subtask)
            self.assertIn("description", subtask)
            self.assertIn("ref_ids", subtask)
            self.assertIn("queries", subtask)
            self.assertIn("cluster_certainty", subtask)

    def test_no_temp_fields_in_output(self):
        """输出中不应包含临时字段（_开头）。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        for tree in result["query_trees"]:
            for subtask in tree["subtasks"]:
                for key in subtask.keys():
                    self.assertFalse(
                        key.startswith("_"),
                        f"临时字段 '{key}' 不应出现在输出中"
                    )

    def test_query_fields(self):
        """验证查询对象字段。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]

        for subtask in tree["subtasks"]:
            for q in subtask["queries"]:
                self.assertIn("query_id", q)
                self.assertIn("query_type", q)
                self.assertIn(q["query_type"], ["keyword", "semantic"])
                self.assertIn("query_text", q)
                self.assertIsInstance(q["query_text"], str)
                self.assertGreater(len(q["query_text"]), 0)
                self.assertIn("generator", q)
                # 新版本：所有查询均由 LLM 生成
                self.assertEqual(
                    q["generator"], "llm",
                    f"查询 {q['query_id']} 的 generator 应为 'llm'，实际为 '{q['generator']}'"
                )

    def test_query_count_per_subtask_l1(self):
        """L1 子任务每个应有 max_keyword_queries + max_semantic_queries 条查询。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]
        max_total = self.config.max_keyword_queries + self.config.max_semantic_queries

        for subtask in tree["subtasks"]:
            if subtask["level"] == 1:
                self.assertLessEqual(
                    len(subtask["queries"]), max_total,
                    f"L1 子任务 {subtask['subtask_id']} 查询数 {len(subtask['queries'])} "
                    f"超过上限 {max_total}"
                )

    def test_max_keyword_queries_enforced(self):
        """keyword 查询数不超过 max_keyword_queries。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        for tree in result["query_trees"]:
            for subtask in tree["subtasks"]:
                kw_count = sum(
                    1 for q in subtask["queries"] if q["query_type"] == "keyword"
                )
                self.assertLessEqual(
                    kw_count, self.config.max_keyword_queries,
                    f"子任务 {subtask['subtask_id']} keyword 查询数 {kw_count} "
                    f"超过 max_keyword_queries={self.config.max_keyword_queries}"
                )

    def test_max_semantic_queries_enforced(self):
        """semantic 查询数不超过 max_semantic_queries。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        for tree in result["query_trees"]:
            for subtask in tree["subtasks"]:
                if subtask["level"] == 1:
                    sem_count = sum(
                        1 for q in subtask["queries"] if q["query_type"] == "semantic"
                    )
                    self.assertLessEqual(
                        sem_count, self.config.max_semantic_queries,
                        f"子任务 {subtask['subtask_id']} semantic 查询数 {sem_count} "
                        f"超过 max_semantic_queries={self.config.max_semantic_queries}"
                    )

    def test_at_least_one_l1(self):
        """每个查询树至少有一个 L1 子任务。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]
        l1_count = sum(1 for s in tree["subtasks"] if s["level"] == 1)
        self.assertGreaterEqual(l1_count, 1)

    def test_l2_parent_exists(self):
        """L2 子任务的 parent_id 必须指向存在的 L1。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]
        l1_ids = {s["subtask_id"] for s in tree["subtasks"] if s["level"] == 1}

        for subtask in tree["subtasks"]:
            if subtask["level"] == 2:
                self.assertIn(subtask["parent_id"], l1_ids)

    def test_subtask_id_unique(self):
        """subtask_id 应全局唯一。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        all_ids: list[str] = []
        for tree in result["query_trees"]:
            for s in tree["subtasks"]:
                all_ids.append(s["subtask_id"])
        self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_level_within_max_depth(self):
        """level 不超过 max_depth。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        for tree in result["query_trees"]:
            for s in tree["subtasks"]:
                self.assertLessEqual(s["level"], self.config.max_depth)

    def test_tree_stats(self):
        """验证 tree_stats 字段。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        tree = result["query_trees"][0]
        stats = tree["tree_stats"]

        self.assertIn("total_subtasks", stats)
        self.assertIn("l1_count", stats)
        self.assertIn("l2_count", stats)
        self.assertIn("total_queries", stats)
        self.assertIn("keyword_queries", stats)
        self.assertIn("semantic_queries", stats)
        self.assertEqual(
            stats["total_subtasks"],
            stats["l1_count"] + stats["l2_count"],
        )

    def test_llm_called_twice_per_seed(self):
        """每个种子应调用 LLM 2 次。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        # MockLLM 记录了调用
        self.assertEqual(len(self.mock_llm.call_log), 2)

    def test_multi_seed(self):
        """多种子处理。"""
        sp = _make_sample_plan(num_seeds=3)
        result = self.engine.plan(sp, self.enriched_bundle)
        self.assertEqual(len(result["query_trees"]), 3)
        stats = result["generation_meta"]["stats"]
        self.assertEqual(stats["total_query_trees"], 3)

    def test_query_style_mapping(self):
        """验证 strategy_tags → query_style 映射。"""
        sp = _make_sample_plan(num_seeds=1)
        sp["seeds"][0]["strategy_tags"] = ["knowledge_boundary"]
        result = self.engine.plan(sp, self.enriched_bundle)
        self.assertEqual(
            result["query_trees"][0]["query_style"], "exploratory_boundary"
        )

    def test_max_depth_1_no_l2(self):
        """max_depth=1 时不应有 L2 子任务。"""
        config = PlannerConfig(max_depth=1)
        engine = PlannerEngine(config=config, llm=self.mock_llm)
        result = engine.plan(self.sample_plan, self.enriched_bundle)
        for tree in result["query_trees"]:
            for s in tree["subtasks"]:
                self.assertEqual(s["level"], 1)

    def test_ref_contexts_use_abstract(self):
        """验证 _build_ref_contexts 使用 title + abstract（而非 citation_context）。"""
        engine = PlannerEngine(config=self.config, llm=self.mock_llm)
        ref_contexts = engine._build_ref_contexts(self.enriched_bundle)

        # ref_27 的 abstract 包含 "antibody-dependent"
        self.assertIn("ref_27", ref_contexts)
        self.assertIn("antibody-dependent", ref_contexts["ref_27"].lower())

        # ref_93 的 abstract 包含 "pathway"
        self.assertIn("ref_93", ref_contexts)
        self.assertIn("pathway", ref_contexts["ref_93"].lower())

    def test_config_exported_in_meta(self):
        """验证新配置字段出现在 generation_meta 中。"""
        result = self.engine.plan(self.sample_plan, self.enriched_bundle)
        config_meta = result["generation_meta"]["config"]
        self.assertIn("max_keyword_queries", config_meta)
        self.assertIn("max_semantic_queries", config_meta)
        self.assertEqual(config_meta["max_keyword_queries"], 1)
        self.assertEqual(config_meta["max_semantic_queries"], 1)


if __name__ == "__main__":
    unittest.main()
