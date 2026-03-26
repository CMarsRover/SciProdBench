"""Module 02 单元测试与集成测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from sft_pipeline.module02_sampling_engine.config import (
    SamplingConfig,
    determine_granularity,
)
from sft_pipeline.module02_sampling_engine.dedup import SeedDeduplicator
from sft_pipeline.module02_sampling_engine.engine import SamplingEngine
from sft_pipeline.module02_sampling_engine.samplers import (
    ArgumentChainSampler,
    CoreNodeSampler,
    CrossDimensionSampler,
    FullCoverageSampler,
    KnowledgeBoundarySampler,
    SingleDimensionSampler,
)

# ── 测试 fixtures ───────────────────────────────────────────

MINIMAL_EU_NODES = [
    {
        "node_id": "claim_1",
        "dimension": "claim",
        "text": "Main claim",
        "source_section": "ABSTRACT",
        "confidence": 1.0,
        "indegree": 15,
        "status": "resolved",
    },
    {
        "node_id": "mechanism_1",
        "dimension": "mechanism",
        "text": "Core mechanism",
        "source_section": "DISCUSSION",
        "confidence": 1.0,
        "indegree": 12,
        "status": "resolved",
    },
    {
        "node_id": "evidence_1",
        "dimension": "evidence",
        "text": "Key evidence",
        "source_section": "RESULTS",
        "confidence": 0.4,
        "indegree": 4,
        "status": "resolved",
    },
    {
        "node_id": "assumption_1",
        "dimension": "assumption",
        "text": "Background assumption",
        "source_section": "ABSTRACT",
        "confidence": 1.0,
        "indegree": 10,
        "status": "resolved",
    },
    {
        "node_id": "open_1",
        "dimension": "open",
        "text": "Unresolved question",
        "source_section": "DISCUSSION",
        "confidence": 0.2,
        "indegree": 2,
        "status": "partial",
    },
]

MINIMAL_REFERENCES = [
    {
        "ref_id": "ref_1",
        "title": "Background paper",
        "doi": "10.1000/ref1",
        "citation_type": "supportive",
        "composite_weight": 0.45,
        "label": "Core_Must_Find",
        "aligned_eu_ids": ["claim_1", "assumption_1"],
    },
    {
        "ref_id": "ref_2",
        "title": "Method paper",
        "doi": "10.1000/ref2",
        "citation_type": "derivative",
        "composite_weight": 0.73,
        "label": "Core_Must_Find",
        "aligned_eu_ids": ["claim_1", "mechanism_1", "evidence_1"],
    },
    {
        "ref_id": "ref_3",
        "title": "Contrast paper",
        "doi": "10.1000/ref3",
        "citation_type": "contrastive",
        "composite_weight": 0.55,
        "label": "Core_Must_Find",
        "aligned_eu_ids": ["mechanism_1"],
    },
    {
        "ref_id": "ref_4",
        "title": "Minor supportive",
        "doi": None,
        "citation_type": "supportive",
        "composite_weight": 0.25,
        "label": "Optional_Enhance",
        "aligned_eu_ids": ["open_1"],
    },
    {
        "ref_id": "ref_5",
        "title": "Low weight ref",
        "doi": None,
        "citation_type": "supportive",
        "composite_weight": 0.15,
        "label": "Optional_Enhance",
        "aligned_eu_ids": ["open_1", "evidence_1"],
    },
]

MINIMAL_EU_ASSOCIATIONS = [
    {
        "source": "claim_1",
        "source_dimension": "claim",
        "target": "mechanism_1",
        "target_dimension": "mechanism",
        "shared_ref_count": 1,
        "shared_refs": [{"ref_id": "ref_2", "citation_type": "derivative", "composite_weight": 0.73}],
        "strength": 0.8,
        "cross_dimension": True,
        "dominant_citation_type": "derivative",
    },
    {
        "source": "claim_1",
        "source_dimension": "claim",
        "target": "evidence_1",
        "target_dimension": "evidence",
        "shared_ref_count": 1,
        "shared_refs": [{"ref_id": "ref_2", "citation_type": "derivative", "composite_weight": 0.73}],
        "strength": 0.75,
        "cross_dimension": True,
        "dominant_citation_type": "derivative",
    },
    {
        "source": "mechanism_1",
        "source_dimension": "mechanism",
        "target": "open_1",
        "target_dimension": "open",
        "shared_ref_count": 0,
        "shared_refs": [],
        "strength": 0.3,
        "cross_dimension": True,
        "dominant_citation_type": "supportive",
    },
]

MINIMAL_ENRICHED_BUNDLE = {
    "schema_version": "0.2.0",
    "paper_id": "test_paper_001",
    "eu_nodes": MINIMAL_EU_NODES,
    "references": MINIMAL_REFERENCES,
    "eu_associations": MINIMAL_EU_ASSOCIATIONS,
    "enrichment_meta": {
        "stats": {
            "total_refs": 5,
            "core_must_find_count": 3,
            "optional_enhance_count": 2,
        }
    },
}


# ═══════════════════════════════════════════════════════════════
# 配置测试
# ═══════════════════════════════════════════════════════════════


class TestConfig(unittest.TestCase):
    def test_default_config(self):
        cfg = SamplingConfig()
        self.assertEqual(cfg.core_indegree_threshold, 10)
        self.assertEqual(cfg.dedup_threshold, 0.8)
        self.assertEqual(cfg.max_total_seeds, 10)
        self.assertEqual(cfg.dfs_excluded_start_dimensions,
                         ["open", "boundary"])
        self.assertIsNone(cfg.enabled_strategies)

    def test_max_total_seeds_none_means_unlimited(self):
        cfg = SamplingConfig(max_total_seeds=None)
        self.assertIsNone(cfg.max_total_seeds)

    def test_granularity(self):
        self.assertEqual(determine_granularity(6), "coarse")
        self.assertEqual(determine_granularity(5), "coarse")
        self.assertEqual(determine_granularity(4), "medium")
        self.assertEqual(determine_granularity(3), "medium")
        self.assertEqual(determine_granularity(2), "fine")
        self.assertEqual(determine_granularity(1), "fine")


# ═══════════════════════════════════════════════════════════════
# 采样器单元测试
# ═══════════════════════════════════════════════════════════════


class TestFullCoverageSampler(unittest.TestCase):
    def test_produces_one_seed(self):
        sampler = FullCoverageSampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], SamplingConfig())
        self.assertEqual(len(seeds), 1)

    def test_contains_all_eus(self):
        sampler = FullCoverageSampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], SamplingConfig())
        eu_ids = set(seeds[0]["eu_node_ids"])
        expected = {eu["node_id"] for eu in MINIMAL_EU_NODES}
        self.assertEqual(eu_ids, expected)

    def test_empty_input(self):
        sampler = FullCoverageSampler()
        seeds = sampler.sample([], [], [], SamplingConfig())
        self.assertEqual(len(seeds), 0)


class TestCoreNodeSampler(unittest.TestCase):
    def test_selects_high_indegree(self):
        sampler = CoreNodeSampler()
        config = SamplingConfig(core_indegree_threshold=10)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config)
        # claim_1(15), mechanism_1(12), assumption_1(10) are >= 10
        self.assertGreaterEqual(len(seeds), 2)

    def test_fallback_when_no_core(self):
        sampler = CoreNodeSampler()
        config = SamplingConfig(core_indegree_threshold=100)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], config)
        # 应降级选 top-2
        self.assertGreaterEqual(len(seeds), 1)


class TestArgumentChainSampler(unittest.TestCase):
    def test_template_chains(self):
        sampler = ArgumentChainSampler()
        config = SamplingConfig(min_chain_length=3)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config)
        # assumption→claim→mechanism→evidence 应完整
        chain_dims = [s.get("chain_path", []) for s in seeds]
        has_full_chain = any(
            path == ["assumption", "claim", "mechanism", "evidence"]
            for path in chain_dims
        )
        self.assertTrue(has_full_chain, f"未找到完整论证链，实际: {chain_dims}")

    def test_chain_path_present(self):
        sampler = ArgumentChainSampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, SamplingConfig())
        for seed in seeds:
            self.assertIsNotNone(seed.get("chain_path"))
            self.assertGreaterEqual(len(seed["chain_path"]), 3)

    def test_dfs_excludes_open_boundary_starts(self):
        """DFS 链不应以 open 或 boundary 维度开头。"""
        sampler = ArgumentChainSampler()
        config = SamplingConfig(
            dfs_excluded_start_dimensions=["open", "boundary"],
            min_chain_length=3,
        )
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config)
        for seed in seeds:
            chain = seed.get("chain_path", [])
            if chain:
                self.assertNotIn(
                    chain[0], ["open", "boundary"],
                    f"DFS 链不应以 {chain[0]} 开头: {chain}",
                )

    def test_dfs_excluded_empty_allows_all(self):
        """dfs_excluded_start_dimensions=[] 时不过滤起始维度。"""
        sampler = ArgumentChainSampler()
        config_no_filter = SamplingConfig(
            dfs_excluded_start_dimensions=[],
            min_chain_length=3,
        )
        config_with_filter = SamplingConfig(
            dfs_excluded_start_dimensions=["open", "boundary"],
            min_chain_length=3,
        )
        seeds_no_filter = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config_no_filter)
        seeds_with_filter = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config_with_filter)
        self.assertGreaterEqual(len(seeds_no_filter), len(seeds_with_filter))


class TestCrossDimensionSampler(unittest.TestCase):
    def test_uses_associations(self):
        sampler = CrossDimensionSampler()
        config = SamplingConfig(cross_dim_min_strength=0.5)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, config)
        # strength >= 0.5 的有 2 条（0.8 和 0.75），应有种子
        self.assertGreaterEqual(len(seeds), 1)

    def test_no_associations(self):
        sampler = CrossDimensionSampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], SamplingConfig())
        self.assertEqual(len(seeds), 0)


class TestSingleDimensionSampler(unittest.TestCase):
    def test_default_filters_single_eu_dims(self):
        """默认 min_nodes_per_dimension=2，fixture 每维度仅 1 EU，不产种子。"""
        sampler = SingleDimensionSampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], SamplingConfig())
        # fixture 中每维度仅 1 个 EU，默认阈值 2 → 无种子
        self.assertEqual(len(seeds), 0)

    def test_min_nodes_1_covers_all(self):
        """min_nodes_per_dimension=1 时，所有 5 个维度都产出种子。"""
        sampler = SingleDimensionSampler()
        config = SamplingConfig(min_nodes_per_dimension=1)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], config)
        dims = {s.get("focus_dimension") for s in seeds}
        self.assertEqual(len(dims), 5)

    def test_focus_dimension_set(self):
        sampler = SingleDimensionSampler()
        config = SamplingConfig(min_nodes_per_dimension=1)
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, [], config)
        for seed in seeds:
            self.assertIsNotNone(seed.get("focus_dimension"))


class TestKnowledgeBoundarySampler(unittest.TestCase):
    def test_detects_open_partial(self):
        sampler = KnowledgeBoundarySampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, SamplingConfig())
        self.assertGreaterEqual(len(seeds), 1)
        # 应包含 open_1
        all_eu_ids = set()
        for seed in seeds:
            all_eu_ids.update(seed["eu_node_ids"])
        self.assertIn("open_1", all_eu_ids)

    def test_boundary_signals_nonempty(self):
        sampler = KnowledgeBoundarySampler()
        seeds = sampler.sample(
            MINIMAL_EU_NODES, MINIMAL_REFERENCES, MINIMAL_EU_ASSOCIATIONS, SamplingConfig())
        for seed in seeds:
            self.assertTrue(
                len(seed.get("boundary_signals", [])) > 0,
                f"种子缺少 boundary_signals: {seed}",
            )


# ═══════════════════════════════════════════════════════════════
# 去重器测试
# ═══════════════════════════════════════════════════════════════


class TestSeedDeduplicator(unittest.TestCase):
    def test_jaccard(self):
        self.assertAlmostEqual(
            SeedDeduplicator.jaccard_similarity(
                {"a", "b", "c"}, {"b", "c", "d"}),
            2 / 4,
        )

    def test_identical_seeds_merged(self):
        dedup = SeedDeduplicator(threshold=0.8)
        seed = {
            "strategy_tags": ["a"],
            "eu_node_ids": ["eu1", "eu2"],
            "ref_ids": ["r1"],
            "roles": {},
            "chain_path": None,
            "focus_dimension": None,
            "boundary_signals": [],
        }
        result = dedup.deduplicate([seed, dict(seed)])
        self.assertEqual(len(result), 1)

    def test_different_seeds_kept(self):
        dedup = SeedDeduplicator(threshold=0.8)
        seed_a = {
            "strategy_tags": ["a"],
            "eu_node_ids": ["eu1"],
            "ref_ids": ["r1"],
            "roles": {},
            "chain_path": None,
            "focus_dimension": None,
            "boundary_signals": [],
        }
        seed_b = {
            "strategy_tags": ["b"],
            "eu_node_ids": ["eu99"],
            "ref_ids": ["r99"],
            "roles": {},
            "chain_path": None,
            "focus_dimension": None,
            "boundary_signals": [],
        }
        result = dedup.deduplicate([seed_a, seed_b])
        self.assertEqual(len(result), 2)

    def test_empty_input(self):
        dedup = SeedDeduplicator()
        self.assertEqual(dedup.deduplicate([]), [])


# ═══════════════════════════════════════════════════════════════
# 引擎集成测试
# ═══════════════════════════════════════════════════════════════


class TestSamplingEngine(unittest.TestCase):
    def test_end_to_end_minimal(self):
        engine = SamplingEngine()
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)

        self.assertEqual(plan["schema_version"], "0.3.0")
        self.assertEqual(plan["paper_id"], "test_paper_001")
        self.assertIn("seeds", plan)
        self.assertGreater(len(plan["seeds"]), 0)

    def test_seed_ids_unique(self):
        engine = SamplingEngine()
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        ids = [s["seed_id"] for s in plan["seeds"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_seed_ids_sequential_after_trim(self):
        """裁剪后 seed_id 应连续编号。"""
        config = SamplingConfig(max_total_seeds=3)
        engine = SamplingEngine(config=config)
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        ids = [s["seed_id"] for s in plan["seeds"]]
        for i, sid in enumerate(ids, start=1):
            self.assertEqual(sid, f"seed_{i:03d}")

    def test_every_seed_has_required_fields(self):
        engine = SamplingEngine()
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        for seed in plan["seeds"]:
            self.assertIn("seed_id", seed)
            self.assertIn("strategy_tags", seed)
            self.assertIn("granularity", seed)
            self.assertIn("quality_flag", seed)
            self.assertIn("eu_nodes", seed)
            self.assertIn("references", seed)
            self.assertIn("seed_stats", seed)
            self.assertGreater(len(seed["eu_nodes"]), 0)
            self.assertGreater(len(seed["references"]), 0)
            self.assertIn(seed["granularity"], ("coarse", "medium", "fine"))
            self.assertIn(seed["quality_flag"], ("ok", "warning"))

    def test_strategy_selection(self):
        config = SamplingConfig(enabled_strategies=["full_coverage"])
        engine = SamplingEngine(config=config)
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        for seed in plan["seeds"]:
            self.assertIn("full_coverage", seed["strategy_tags"])

    def test_empty_bundle(self):
        engine = SamplingEngine()
        plan = engine.sample(
            {"eu_nodes": [], "references": [], "eu_associations": []})
        self.assertEqual(len(plan["seeds"]), 0)

    def test_granularity_consistency(self):
        engine = SamplingEngine()
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        for seed in plan["seeds"]:
            eu_count = seed["seed_stats"]["eu_count"]
            expected = determine_granularity(eu_count)
            self.assertEqual(seed["granularity"], expected)

    def test_sampling_meta_stats(self):
        engine = SamplingEngine()
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        meta = plan["sampling_meta"]
        self.assertIn("stats", meta)
        stats = meta["stats"]
        self.assertEqual(stats["total_seeds"], len(plan["seeds"]))
        self.assertGreaterEqual(stats["pre_dedup_count"], stats["total_seeds"])

    def test_max_total_seeds_limits_output(self):
        """max_total_seeds 应限制最终种子数量。"""
        config = SamplingConfig(max_total_seeds=3)
        engine = SamplingEngine(config=config)
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        self.assertLessEqual(len(plan["seeds"]), 3)

    def test_max_total_seeds_none_unlimited(self):
        """max_total_seeds=None 不限制。"""
        config = SamplingConfig(max_total_seeds=None)
        engine = SamplingEngine(config=config)
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        # 不限制时应返回所有种子
        self.assertGreater(len(plan["seeds"]), 0)

    def test_trim_preserves_strategy_diversity(self):
        """裁剪时每个策略至少保留 1 条。"""
        config = SamplingConfig(max_total_seeds=5)
        engine = SamplingEngine(config=config)
        plan = engine.sample(MINIMAL_ENRICHED_BUNDLE)
        all_tags = set()
        for seed in plan["seeds"]:
            all_tags.update(seed.get("strategy_tags", []))
        # 至少应覆盖多个策略
        self.assertGreaterEqual(len(all_tags), 2)

    def test_score_seed_basic(self):
        """测试种子质量评分基本逻辑。"""
        engine = SamplingEngine()
        seed_high = {
            "seed_stats": {
                "eu_count": 5,
                "ref_count": 10,
                "core_ref_count": 8,
                "dimension_coverage": ["claim", "evidence", "mechanism"],
            },
            "strategy_tags": ["full_coverage", "core_node"],
            "quality_flag": "ok",
        }
        seed_low = {
            "seed_stats": {
                "eu_count": 1,
                "ref_count": 2,
                "core_ref_count": 0,
                "dimension_coverage": ["open"],
            },
            "strategy_tags": ["knowledge_boundary"],
            "quality_flag": "warning",
        }
        score_high = engine._score_seed(seed_high, total_eu=8, total_dim=7)
        score_low = engine._score_seed(seed_low, total_eu=8, total_dim=7)
        self.assertGreater(score_high, score_low)


# ═══════════════════════════════════════════════════════════════
# 真实数据回归测试（仅在文件存在时运行）
# ═══════════════════════════════════════════════════════════════

REAL_DATA_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "sft" / "10.1101_2020.05.04.075119" / "enriched_bundle.json"
)


@unittest.skipUnless(REAL_DATA_PATH.exists(), "真实数据文件不存在")
class TestWithRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(REAL_DATA_PATH, "r", encoding="utf-8") as f:
            cls.bundle = json.load(f)

    def test_real_data_produces_seeds(self):
        engine = SamplingEngine()
        plan = engine.sample(self.bundle)
        seeds = plan["seeds"]
        # 默认 max_total_seeds=10，预期 ≤ 10
        self.assertGreaterEqual(len(seeds), 3, f"种子数过少: {len(seeds)}")
        self.assertLessEqual(len(seeds), 10, f"种子数超过上限: {len(seeds)}")

    def test_real_data_unlimited(self):
        """不限制时应产出更多种子。"""
        config = SamplingConfig(max_total_seeds=None)
        engine = SamplingEngine(config=config)
        plan = engine.sample(self.bundle)
        seeds = plan["seeds"]
        self.assertGreaterEqual(len(seeds), 5, f"种子数过少: {len(seeds)}")

    def test_real_data_no_open_start_dfs_chains(self):
        """真实数据中 DFS 链不应以 open/boundary 开头。"""
        config = SamplingConfig(
            max_total_seeds=None,
            enabled_strategies=["argument_chain"],
        )
        engine = SamplingEngine(config=config)
        plan = engine.sample(self.bundle)
        for seed in plan["seeds"]:
            chain = seed.get("chain_path")
            if chain and len(chain) >= 3:
                self.assertNotIn(
                    chain[0], ["open", "boundary"],
                    f"DFS 链不应以 {chain[0]} 开头: {chain}",
                )

    def test_full_coverage_has_all_eus(self):
        config = SamplingConfig(enabled_strategies=["full_coverage"])
        engine = SamplingEngine(config=config)
        plan = engine.sample(self.bundle)
        self.assertEqual(len(plan["seeds"]), 1)
        seed = plan["seeds"][0]
        bundle_eu_ids = {eu["node_id"] for eu in self.bundle["eu_nodes"]}
        seed_eu_ids = {eu["node_id"] for eu in seed["eu_nodes"]}
        self.assertEqual(seed_eu_ids, bundle_eu_ids)

    def test_knowledge_boundary_contains_open(self):
        config = SamplingConfig(enabled_strategies=["knowledge_boundary"])
        engine = SamplingEngine(config=config)
        plan = engine.sample(self.bundle)
        if not plan["seeds"]:
            self.skipTest("无知识边界种子（可能无 open/partial 节点）")
        all_eu_ids = set()
        for seed in plan["seeds"]:
            for eu in seed["eu_nodes"]:
                all_eu_ids.add(eu["node_id"])
        # open_1 应被选入
        self.assertIn("open_1", all_eu_ids)

    def test_no_duplicate_seed_ids(self):
        engine = SamplingEngine()
        plan = engine.sample(self.bundle)
        ids = [s["seed_id"] for s in plan["seeds"]]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
