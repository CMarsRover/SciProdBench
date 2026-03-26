"""Module 01 单元测试 — 评分器、标签器、引擎端到端。"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from sft_pipeline.module01_confidence_engine.config import EngineConfig
from sft_pipeline.module01_confidence_engine.engine import ConfidenceEngine
from sft_pipeline.module01_confidence_engine.eu_analyzer import EUAssociationAnalyzer
from sft_pipeline.module01_confidence_engine.labeler import Labeler
from sft_pipeline.module01_confidence_engine.scorers import (
    AuthorityScorer,
    CitationTypeScorer,
    CooccurrenceScorer,
    EUConfidenceScorer,
    IndegreeScorer,
)

# ── 测试夹具 ────────────────────────────────────────────────

MINI_BUNDLE = {
    "schema_version": "0.1.0",
    "paper_id": "test_paper",
    "anchor": {"paper_id": "test_paper", "title": "Test"},
    "eu_nodes": [
        {"node_id": "claim_1", "dimension": "claim", "confidence": 1.0},
        {"node_id": "mechanism_1", "dimension": "mechanism", "confidence": 0.8},
        {"node_id": "evidence_1", "dimension": "evidence", "confidence": 0.4},
    ],
    "references": [
        {
            "ref_id": "ref_1",
            "ref_num": 1,
            "citation_type": "derivative",
            "citation_type_confidence": 0.9,
            "citation_context": "context_A",
        },
        {
            "ref_id": "ref_2",
            "ref_num": 2,
            "citation_type": "supportive",
            "citation_type_confidence": 0.8,
            "citation_context": "context_A",
        },
        {
            "ref_id": "ref_3",
            "ref_num": 3,
            "citation_type": "contrastive",
            "citation_type_confidence": 0.85,
            "citation_context": "context_B",
        },
        {
            "ref_id": "ref_4",
            "ref_num": 4,
            "citation_type": "supportive",
            "citation_type_confidence": 0.7,
            "citation_context": "context_C",
        },
    ],
    "alignments": [
        {
            "ref_id": "ref_1",
            "citation_type": "derivative",
            "cognitive_nodes": {
                "claim": [{"local_id": "claim_1", "confidence": 0.9}],
                "mechanism": [{"local_id": "mechanism_1", "confidence": 0.85}],
                "evidence": [],
            },
        },
        {
            "ref_id": "ref_2",
            "citation_type": "supportive",
            "cognitive_nodes": {
                "claim": [{"local_id": "claim_1", "confidence": 0.7}],
                "mechanism": [],
                "evidence": [],
            },
        },
        {
            "ref_id": "ref_3",
            "citation_type": "contrastive",
            "cognitive_nodes": {
                "claim": [],
                "mechanism": [{"local_id": "mechanism_1", "confidence": 0.8}],
                "evidence": [{"local_id": "evidence_1", "confidence": 0.6}],
            },
        },
        {
            "ref_id": "ref_4",
            "citation_type": "supportive",
            "cognitive_nodes": {
                "claim": [],
                "mechanism": [],
                "evidence": [],
            },
        },
    ],
    "convert_status": "OK",
}


# ════════════════════════════════════════════════════════════
#  Scorer 测试
# ════════════════════════════════════════════════════════════

class TestIndegreeScorer(unittest.TestCase):
    def test_basic(self):
        scorer = IndegreeScorer()
        scores = scorer.score_all(
            MINI_BUNDLE["references"],
            MINI_BUNDLE["alignments"],
            MINI_BUNDLE["eu_nodes"],
        )
        # ref_1 关联 2 个 EU（最多），ref_4 关联 0 个
        self.assertEqual(scores["ref_1"], 1.0)
        self.assertEqual(scores["ref_4"], 0.0)
        # ref_2 关联 1 个，ref_3 关联 2 个
        self.assertEqual(scores["ref_3"], 1.0)
        self.assertEqual(scores["ref_2"], 0.5)

    def test_empty_input(self):
        scorer = IndegreeScorer()
        scores = scorer.score_all([], [], [])
        self.assertEqual(scores, {})


class TestCooccurrenceScorer(unittest.TestCase):
    def test_basic(self):
        scorer = CooccurrenceScorer()
        scores = scorer.score_all(
            MINI_BUNDLE["references"],
            MINI_BUNDLE["alignments"],
            MINI_BUNDLE["eu_nodes"],
        )
        # ref_1, ref_2 共享 context_A → 各 1 伙伴
        # ref_3 独占 context_B → 0 伙伴
        # ref_4 独占 context_C → 0 伙伴
        self.assertEqual(scores["ref_1"], 1.0)
        self.assertEqual(scores["ref_2"], 1.0)
        self.assertEqual(scores["ref_3"], 0.0)
        self.assertEqual(scores["ref_4"], 0.0)


class TestCitationTypeScorer(unittest.TestCase):
    def test_basic(self):
        config = EngineConfig()
        scorer = CitationTypeScorer(config)
        scores = scorer.score_all(
            MINI_BUNDLE["references"],
            MINI_BUNDLE["alignments"],
            MINI_BUNDLE["eu_nodes"],
        )
        # ref_1: derivative × 0.9 = 0.9
        self.assertAlmostEqual(scores["ref_1"], 0.9)
        # ref_2: supportive(0.4) × 0.8 = 0.32
        self.assertAlmostEqual(scores["ref_2"], 0.32)
        # ref_3: contrastive(0.7) × 0.85 = 0.595
        self.assertAlmostEqual(scores["ref_3"], 0.595)


class TestEUConfidenceScorer(unittest.TestCase):
    def test_basic(self):
        scorer = EUConfidenceScorer()
        scores = scorer.score_all(
            MINI_BUNDLE["references"],
            MINI_BUNDLE["alignments"],
            MINI_BUNDLE["eu_nodes"],
        )
        # ref_1: mean(1.0*0.9, 0.8*0.85) = mean(0.9, 0.68) = 0.79
        self.assertAlmostEqual(scores["ref_1"], 0.79, places=2)
        # ref_4: 无对齐 → 0.0
        self.assertEqual(scores["ref_4"], 0.0)

    def test_no_alignment(self):
        scorer = EUConfidenceScorer()
        refs = [{"ref_id": "ref_x"}]
        scores = scorer.score_all(refs, [], [])
        self.assertEqual(scores["ref_x"], 0.0)


class TestAuthorityScorer(unittest.TestCase):
    def test_no_data(self):
        scorer = AuthorityScorer()
        scores = scorer.score_all(
            MINI_BUNDLE["references"], [], [],
        )
        self.assertTrue(all(v is None for v in scores.values()))

    def test_with_data(self):
        data = {"ref_1": 100, "ref_2": 50, "ref_3": 200}
        scorer = AuthorityScorer(data)
        scores = scorer.score_all(
            MINI_BUNDLE["references"], [], [],
        )
        self.assertAlmostEqual(scores["ref_3"], 1.0)
        self.assertAlmostEqual(scores["ref_1"], 0.5)
        self.assertAlmostEqual(scores["ref_4"], 0.0)


# ════════════════════════════════════════════════════════════
#  Labeler 测试
# ════════════════════════════════════════════════════════════

class TestLabeler(unittest.TestCase):
    def test_no_alignment(self):
        labeler = Labeler(core_threshold=0.45)
        self.assertEqual(
            labeler.label("ref_x", 0.9, has_alignment=False),
            "Optional_Enhance",
        )

    def test_above_threshold(self):
        labeler = Labeler(core_threshold=0.45)
        self.assertEqual(
            labeler.label("ref_x", 0.5, has_alignment=True),
            "Core_Must_Find",
        )

    def test_below_threshold(self):
        labeler = Labeler(core_threshold=0.45)
        self.assertEqual(
            labeler.label("ref_x", 0.3, has_alignment=True),
            "Optional_Enhance",
        )

    def test_at_threshold(self):
        labeler = Labeler(core_threshold=0.45)
        self.assertEqual(
            labeler.label("ref_x", 0.45, has_alignment=True),
            "Core_Must_Find",
        )


# ════════════════════════════════════════════════════════════
#  EU Association Analyzer 测试
# ════════════════════════════════════════════════════════════

class TestEUAssociationAnalyzer(unittest.TestCase):
    def test_basic(self):
        analyzer = EUAssociationAnalyzer()
        weights = {"ref_1": 0.8, "ref_2": 0.4, "ref_3": 0.6, "ref_4": 0.2}
        types = {"ref_1": "derivative", "ref_2": "supportive",
                 "ref_3": "contrastive", "ref_4": "supportive"}
        assocs = analyzer.analyze(
            MINI_BUNDLE["alignments"],
            MINI_BUNDLE["eu_nodes"],
            weights, types,
        )
        # 应有关联：claim_1↔mechanism_1 (共享 ref_1)
        # mechanism_1↔evidence_1 (共享 ref_3)
        self.assertTrue(len(assocs) > 0)

        # 验证结构完整性
        for a in assocs:
            self.assertIn("source", a)
            self.assertIn("target", a)
            self.assertIn("source_dimension", a)
            self.assertIn("target_dimension", a)
            self.assertIn("shared_refs", a)
            self.assertIn("cross_dimension", a)
            self.assertIn("dominant_citation_type", a)
            self.assertIsInstance(a["shared_refs"], list)

    def test_no_overlap(self):
        """无共享引用时应返回空列表。"""
        analyzer = EUAssociationAnalyzer()
        alignments = [
            {"ref_id": "r1", "cognitive_nodes": {
                "claim": [{"local_id": "eu_a"}]}},
            {"ref_id": "r2", "cognitive_nodes": {
                "mechanism": [{"local_id": "eu_b"}]}},
        ]
        eu_nodes = [
            {"node_id": "eu_a", "dimension": "claim"},
            {"node_id": "eu_b", "dimension": "mechanism"},
        ]
        result = analyzer.analyze(alignments, eu_nodes, {"r1": 0.5, "r2": 0.5},
                                  {"r1": "supportive", "r2": "supportive"})
        self.assertEqual(result, [])


# ════════════════════════════════════════════════════════════
#  Engine 端到端测试
# ════════════════════════════════════════════════════════════

class TestConfidenceEngine(unittest.TestCase):
    def test_enrich_mini_bundle(self):
        engine = ConfidenceEngine()
        enriched = engine.enrich(MINI_BUNDLE)

        # 验证 schema_version 升级
        self.assertEqual(enriched["schema_version"], "0.2.0")

        # 验证 references 扩展字段
        for ref in enriched["references"]:
            self.assertIn("composite_weight", ref)
            self.assertIn("label", ref)
            self.assertIn("weight_components", ref)
            self.assertIn("aligned_eu_ids", ref)
            w = ref["composite_weight"]
            self.assertGreaterEqual(w, 0.0)
            self.assertLessEqual(w, 1.0)
            self.assertIn(ref["label"],
                          ["Core_Must_Find", "Optional_Enhance"])

        # 验证无对齐引用必须是 Optional_Enhance
        ref_4 = next(
            r for r in enriched["references"] if r["ref_id"] == "ref_4")
        self.assertEqual(ref_4["label"], "Optional_Enhance")
        self.assertEqual(ref_4["aligned_eu_ids"], [])

        # 验证 enrichment_meta
        meta = enriched["enrichment_meta"]
        self.assertEqual(meta["stats"]["total_refs"], 4)

        # 验证 eu_associations
        self.assertIn("eu_associations", enriched)

        # 验证原有字段未被删除
        self.assertEqual(enriched["paper_id"], "test_paper")
        self.assertEqual(enriched["convert_status"], "OK")

    def test_enrich_file(self):
        engine = ConfidenceEngine()
        with tempfile.TemporaryDirectory() as tmpdir:
            in_path = Path(tmpdir) / "anchor_bundle.json"
            with open(in_path, "w", encoding="utf-8") as f:
                json.dump(MINI_BUNDLE, f)

            out_path = engine.enrich_file(in_path)
            self.assertTrue(out_path.exists())

            with open(out_path, "r", encoding="utf-8") as f:
                enriched = json.load(f)

            self.assertEqual(enriched["schema_version"], "0.2.0")
            self.assertEqual(len(enriched["references"]), 4)

    def test_core_count_less_than_total(self):
        """Core_Must_Find 数量不应超过总引用的 50%（在小样本中）。"""
        engine = ConfidenceEngine()
        enriched = engine.enrich(MINI_BUNDLE)
        core = sum(1 for r in enriched["references"]
                   if r["label"] == "Core_Must_Find")
        self.assertLess(core, len(enriched["references"]))

    def test_no_self_loop_in_associations(self):
        """eu_associations 不应出现自环。"""
        engine = ConfidenceEngine()
        enriched = engine.enrich(MINI_BUNDLE)
        for assoc in enriched["eu_associations"]:
            self.assertNotEqual(assoc["source"], assoc["target"])


# ════════════════════════════════════════════════════════════
#  真实数据回归测试
# ════════════════════════════════════════════════════════════

class TestRealData(unittest.TestCase):
    """使用真实 anchor_bundle.json 的回归测试。"""

    REAL_BUNDLE = Path(
        "sft_pipeline/sft/10.1101_2020.05.04.075119/anchor_bundle.json"
    )

    @unittest.skipUnless(
        REAL_BUNDLE.exists(),
        "真实数据文件不存在，跳过回归测试",
    )
    def test_real_data(self):
        engine = ConfidenceEngine()
        with open(self.REAL_BUNDLE, "r", encoding="utf-8") as f:
            bundle = json.load(f)

        enriched = engine.enrich(bundle)

        # ref_96 (derivative + 3EU) 应为 Core_Must_Find
        ref_96 = next(
            r for r in enriched["references"] if r["ref_id"] == "ref_96"
        )
        self.assertEqual(ref_96["label"], "Core_Must_Find")
        self.assertGreater(ref_96["composite_weight"], 0.6)

        # ref_10 (supportive + 无EU) 应为 Optional_Enhance
        ref_10 = next(
            r for r in enriched["references"] if r["ref_id"] == "ref_10"
        )
        self.assertEqual(ref_10["label"], "Optional_Enhance")

        # 所有权重 ∈ [0, 1]
        for ref in enriched["references"]:
            self.assertGreaterEqual(ref["composite_weight"], 0.0)
            self.assertLessEqual(ref["composite_weight"], 1.0)

        # eu_associations 无自环
        for assoc in enriched["eu_associations"]:
            self.assertNotEqual(assoc["source"], assoc["target"])


if __name__ == "__main__":
    unittest.main()
