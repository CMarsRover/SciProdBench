"""
Module 05 单元测试。

所有测试使用 Mock 模式，不依赖外部 API。
目标：>= 20 个测试，全部通过。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from ..config import JudgeConfig
from ..engine import JudgeEngine
from ..fetcher import MockAbstractFetcher
from ..matcher import RefMatcher


# ---------------------------------------------------------------------------
# 测试数据工厂
# ---------------------------------------------------------------------------

def _make_ref(
    ref_id: str = "ref_1",
    label: str = "Core_Must_Find",
    doi: str = "10.1038/test001",
    title: str = "HIV cure strategies using NK cells",
    abstract: str = "This is a test abstract about HIV cure.",
    citation_type: str = "supportive",
    composite_weight: float = 0.5,
    aligned_eu_ids: list | None = None,
    citation_context: str = "HIV persists in latent reservoirs.",
) -> dict:
    return {
        "ref_id": ref_id,
        "label": label,
        "doi": doi,
        "title": title,
        "abstract": abstract,
        "citation_type": citation_type,
        "composite_weight": composite_weight,
        "aligned_eu_ids": aligned_eu_ids or ["assumption_1"],
        "citation_context": citation_context,
    }


def _make_hit(
    rank: int = 1,
    title: str = "HIV cure strategies using NK cells",
    url: str = "https://doi.org/10.1038/test001",
    snippet: str = "NK cells can eliminate HIV-1-reactivating cells.",
    query_id: str = "seed_001_L1_00_sem1",
) -> dict:
    return {
        "rank": rank,
        "title": title,
        "url": url,
        "snippet": snippet,
        "query_id": query_id,
    }


def _make_search_results(
    paper_id: str = "test_paper",
    entries: list | None = None,
) -> dict:
    if entries is None:
        entries = []
    return {
        "schema_version": "0.1.0",
        "paper_id": paper_id,
        "source_file": "query_tasks.json",
        "search_results": entries,
    }


def _make_search_entry(
    seed_id: str = "seed_001",
    subtask_id: str = "seed_001_L1_00",
    ref_ids: list | None = None,
    query_id: str = "seed_001_L1_00_sem1",
    results: list | None = None,
) -> dict:
    return {
        "seed_id": seed_id,
        "subtask_id": subtask_id,
        "ref_ids": ref_ids or [],
        "query_id": query_id,
        "query_type": "semantic",
        "query_text": "How does IFN-alpha enhance NK-mediated killing?",
        "provider": "mock",
        "search_status": "success",
        "error_message": None,
        "results": results or [],
    }


def _make_enriched_bundle(
    paper_id: str = "test_paper",
    references: list | None = None,
) -> dict:
    return {
        "schema_version": "0.2.0",
        "paper_id": paper_id,
        "references": references or [],
    }


def _make_mock_config(**kwargs) -> JudgeConfig:
    defaults = {
        "mock": True,
        "use_cache": False,
        "extra_hits_per_subtask": 2,
        "title_sim_threshold": 0.75,
    }
    defaults.update(kwargs)
    return JudgeConfig(**defaults)


# ---------------------------------------------------------------------------
# TestRefMatcher
# ---------------------------------------------------------------------------

class TestRefMatcher(unittest.TestCase):
    """测试 RefMatcher 的匹配逻辑。"""

    def setUp(self):
        self.matcher = RefMatcher(title_sim_threshold=0.75)

    # --- normalize_doi ---

    def test_normalize_doi_https_prefix(self):
        self.assertEqual(
            RefMatcher.normalize_doi("https://doi.org/10.1038/387183a0"),
            "10.1038/387183a0",
        )

    def test_normalize_doi_http_prefix(self):
        self.assertEqual(
            RefMatcher.normalize_doi("http://dx.doi.org/10.1038/387183a0"),
            "10.1038/387183a0",
        )

    def test_normalize_doi_doi_colon(self):
        self.assertEqual(
            RefMatcher.normalize_doi("DOI: 10.1038/387183a0."),
            "10.1038/387183a0",
        )

    def test_normalize_doi_already_clean(self):
        self.assertEqual(
            RefMatcher.normalize_doi("10.1038/387183a0"),
            "10.1038/387183a0",
        )

    def test_normalize_doi_empty(self):
        self.assertEqual(RefMatcher.normalize_doi(""), "")

    # --- extract_doi_from_url ---

    def test_extract_doi_from_doi_url(self):
        doi = RefMatcher.extract_doi_from_url(
            "https://doi.org/10.1038/387183a0")
        self.assertEqual(doi, "10.1038/387183a0")

    def test_extract_doi_from_pubmed_url(self):
        doi = RefMatcher.extract_doi_from_url(
            "https://journals.asm.org/doi/10.1128/jvi.01541-18"
        )
        self.assertEqual(doi, "10.1128/jvi.01541-18")

    def test_extract_doi_from_url_no_doi(self):
        doi = RefMatcher.extract_doi_from_url(
            "https://example.com/no-doi-here")
        self.assertIsNone(doi)

    def test_extract_doi_from_empty_url(self):
        doi = RefMatcher.extract_doi_from_url("")
        self.assertIsNone(doi)

    # --- title_sim ---

    def test_title_sim_identical(self):
        self.assertAlmostEqual(
            RefMatcher.title_sim("HIV cure strategies", "HIV cure strategies"),
            1.0,
        )

    def test_title_sim_partial_overlap(self):
        sim = RefMatcher.title_sim(
            "HIV cure strategies", "HIV treatment methods")
        self.assertGreater(sim, 0.0)
        self.assertLess(sim, 1.0)

    def test_title_sim_no_overlap(self):
        sim = RefMatcher.title_sim(
            "HIV cure strategies", "quantum computing algorithms")
        self.assertAlmostEqual(sim, 0.0)

    def test_title_sim_empty_string(self):
        self.assertAlmostEqual(RefMatcher.title_sim("", "HIV cure"), 0.0)

    # --- match ---

    def test_match_doi_exact(self):
        ref = _make_ref(doi="10.1038/test001", title="Some Other Title")
        hits = [_make_hit(url="https://doi.org/10.1038/test001",
                          title="Different Title")]
        result = self.matcher.match(ref, hits)
        self.assertIsNotNone(result)
        self.assertEqual(result["rank"], 1)

    def test_match_title_similarity(self):
        ref = _make_ref(doi="", title="HIV cure strategies using NK cells")
        hits = [_make_hit(url="https://example.com/paper",
                          title="HIV cure strategies using NK cells")]
        result = self.matcher.match(ref, hits)
        self.assertIsNotNone(result)

    def test_match_title_below_threshold(self):
        ref = _make_ref(doi="", title="HIV cure strategies using NK cells")
        hits = [_make_hit(url="https://example.com/paper",
                          title="quantum computing")]
        result = self.matcher.match(ref, hits)
        self.assertIsNone(result)

    def test_match_no_hits(self):
        ref = _make_ref()
        result = self.matcher.match(ref, [])
        self.assertIsNone(result)

    def test_match_returns_best_rank(self):
        """命中多条时，返回 rank 最小的。"""
        ref = _make_ref(doi="10.1038/test001")
        hits = [
            _make_hit(rank=5, url="https://doi.org/10.1038/test001"),
            _make_hit(rank=2, url="https://doi.org/10.1038/test001"),
        ]
        result = self.matcher.match(ref, hits)
        self.assertEqual(result["rank"], 2)


# ---------------------------------------------------------------------------
# TestAbstractFetcherMock
# ---------------------------------------------------------------------------

class TestAbstractFetcherMock(unittest.TestCase):
    """测试 MockAbstractFetcher 的确定性输出。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.fetcher = MockAbstractFetcher(self.config)

    def test_mock_returns_abstract_for_title(self):
        abstract, source = self.fetcher.fetch(title="HIV cure strategies")
        self.assertIsNotNone(abstract)
        self.assertIn("HIV cure strategies", abstract)
        self.assertEqual(source, "mock")

    def test_mock_returns_abstract_for_doi(self):
        abstract, source = self.fetcher.fetch(doi="10.1038/test001")
        self.assertIsNotNone(abstract)
        self.assertEqual(source, "mock")

    def test_mock_returns_none_for_empty(self):
        abstract, source = self.fetcher.fetch(title="", doi="")
        self.assertIsNone(abstract)
        self.assertEqual(source, "failed")

    def test_mock_deterministic(self):
        """相同输入应返回相同结果。"""
        a1, s1 = self.fetcher.fetch(title="HIV cure strategies")
        a2, s2 = self.fetcher.fetch(title="HIV cure strategies")
        self.assertEqual(a1, a2)
        self.assertEqual(s1, s2)


# ---------------------------------------------------------------------------
# TestJudgeConfig
# ---------------------------------------------------------------------------

class TestJudgeConfig(unittest.TestCase):
    """测试 JudgeConfig 的默认值和参数校验。"""

    def test_default_values(self):
        config = JudgeConfig()
        self.assertEqual(config.title_sim_threshold, 0.75)
        self.assertEqual(config.extra_hits_per_subtask, 3)
        self.assertEqual(config.abstract_fetch_methods, [
                         "pubmed", "openalex", "crossref"])
        self.assertFalse(config.mock)

    def test_custom_values(self):
        config = JudgeConfig(
            title_sim_threshold=0.8,
            extra_hits_per_subtask=5,
            mock=True,
        )
        self.assertEqual(config.title_sim_threshold, 0.8)
        self.assertEqual(config.extra_hits_per_subtask, 5)
        self.assertTrue(config.mock)

    def test_invalid_threshold_raises(self):
        with self.assertRaises(ValueError):
            JudgeConfig(title_sim_threshold=1.5)

    def test_invalid_extra_hits_raises(self):
        with self.assertRaises(ValueError):
            JudgeConfig(extra_hits_per_subtask=-1)

    def test_to_dict_no_api_key(self):
        config = JudgeConfig(pubmed_api_key="secret")
        d = config.to_dict()
        self.assertNotIn("pubmed_api_key", d)

    def test_from_dict(self):
        config = JudgeConfig.from_dict({
            "title_sim_threshold": 0.8,
            "extra_hits_per_subtask": 5,
            "unknown_field": "ignored",
        })
        self.assertEqual(config.title_sim_threshold, 0.8)
        self.assertEqual(config.extra_hits_per_subtask, 5)


# ---------------------------------------------------------------------------
# TestJudgeEngine_CoreMustFind
# ---------------------------------------------------------------------------

class TestJudgeEngine_CoreMustFind(unittest.TestCase):
    """测试 Core_Must_Find 引用的判定逻辑。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.engine = JudgeEngine(self.config)

    def _run(self, ref, hits):
        ref_id = ref["ref_id"]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=[ref_id], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref])
        result = self.engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        return subtask["ref_judgments"]

    def test_core_found_has_found_status(self):
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        hits = [_make_hit(url="https://doi.org/10.1038/test001")]
        judgments = self._run(ref, hits)
        self.assertEqual(len(judgments), 1)
        self.assertEqual(judgments[0]["match_status"], "found")

    def test_core_found_has_abstract(self):
        ref = _make_ref(label="Core_Must_Find",
                        abstract="Test abstract content.")
        hits = [_make_hit(url="https://doi.org/10.1038/test001")]
        judgments = self._run(ref, hits)
        self.assertEqual(judgments[0]["abstract"], "Test abstract content.")

    def test_core_missing_still_present(self):
        """Core_Must_Find 未命中时，仍然出现在 ref_judgments 中。"""
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/notfound")
        # title 与 ref 完全不同，确保标题匹配也不命中
        hits = [_make_hit(url="https://example.com/unrelated",
                          title="quantum computing algorithms")]
        judgments = self._run(ref, hits)
        self.assertEqual(len(judgments), 1)
        self.assertEqual(judgments[0]["match_status"], "missing")

    def test_core_missing_abstract_still_filled(self):
        """Core_Must_Find 未命中时，abstract 仍然来自 enriched_bundle。"""
        ref = _make_ref(
            label="Core_Must_Find",
            doi="10.1038/notfound",
            abstract="Known abstract from enriched_bundle.",
        )
        hits = []
        judgments = self._run(ref, hits)
        self.assertEqual(judgments[0]["abstract"],
                         "Known abstract from enriched_bundle.")

    def test_core_missing_matched_fields_are_null(self):
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/notfound")
        hits = []
        judgments = self._run(ref, hits)
        j = judgments[0]
        self.assertIsNone(j["matched_query_id"])
        self.assertIsNone(j["matched_hit_rank"])
        self.assertIsNone(j["matched_hit_url"])


# ---------------------------------------------------------------------------
# TestJudgeEngine_OptionalEnhance
# ---------------------------------------------------------------------------

class TestJudgeEngine_OptionalEnhance(unittest.TestCase):
    """测试 Optional_Enhance 引用的判定逻辑。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.engine = JudgeEngine(self.config)

    def _run(self, ref, hits):
        ref_id = ref["ref_id"]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=[ref_id], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref])
        result = self.engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        return subtask["ref_judgments"]

    def test_optional_found_is_kept(self):
        ref = _make_ref(label="Optional_Enhance", doi="10.1038/test001")
        hits = [_make_hit(url="https://doi.org/10.1038/test001")]
        judgments = self._run(ref, hits)
        self.assertEqual(len(judgments), 1)
        self.assertEqual(judgments[0]["match_status"], "found")

    def test_optional_not_found_is_dropped(self):
        """Optional_Enhance 未命中时，不出现在 ref_judgments 中。"""
        ref = _make_ref(label="Optional_Enhance", doi="10.1038/notfound")
        # title 与 ref 完全不同，确保标题匹配也不命中
        hits = [_make_hit(url="https://example.com/unrelated",
                          title="quantum computing algorithms")]
        judgments = self._run(ref, hits)
        self.assertEqual(len(judgments), 0)

    def test_optional_no_hits_is_dropped(self):
        ref = _make_ref(label="Optional_Enhance")
        judgments = self._run(ref, [])
        self.assertEqual(len(judgments), 0)


# ---------------------------------------------------------------------------
# TestJudgeEngine_ExtraHits
# ---------------------------------------------------------------------------

class TestJudgeEngine_ExtraHits(unittest.TestCase):
    """测试 extra_hits 收集逻辑。"""

    def setUp(self):
        self.config = _make_mock_config(extra_hits_per_subtask=2)
        self.engine = JudgeEngine(self.config)

    def _run(self, refs, hits):
        ref_ids = [r["ref_id"] for r in refs]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=ref_ids, results=hits)
        ])
        eb = _make_enriched_bundle(references=refs)
        result = self.engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        return subtask

    def test_extra_hits_count_respects_config(self):
        """extra_hits 数量不超过 extra_hits_per_subtask。"""
        refs = []
        hits = [
            _make_hit(
                rank=i, url=f"https://example.com/paper{i}", title=f"Paper {i}")
            for i in range(1, 6)
        ]
        subtask = self._run(refs, hits)
        self.assertLessEqual(len(subtask["extra_hits"]), 2)

    def test_extra_hits_not_include_matched_refs(self):
        """extra_hits 不包含已被 ref 匹配的 hit。"""
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        hits = [
            _make_hit(rank=1, url="https://doi.org/10.1038/test001",
                      title="Matched paper"),
            _make_hit(rank=2, url="https://example.com/extra1",
                      title="Extra paper 1"),
            _make_hit(rank=3, url="https://example.com/extra2",
                      title="Extra paper 2"),
        ]
        subtask = self._run([ref], hits)
        extra_urls = [h["url"] for h in subtask["extra_hits"]]
        self.assertNotIn("https://doi.org/10.1038/test001", extra_urls)

    def test_extra_hits_have_abstract_from_mock(self):
        """extra_hits 中的 abstract 由 MockAbstractFetcher 填充。"""
        refs = []
        hits = [
            _make_hit(rank=1, url="https://example.com/paper1", title="Some paper")]
        subtask = self._run(refs, hits)
        if subtask["extra_hits"]:
            eh = subtask["extra_hits"][0]
            self.assertIsNotNone(eh["abstract"])
            self.assertEqual(eh["abstract_source"], "mock")

    def test_extra_hits_zero_config(self):
        """extra_hits_per_subtask=0 时，extra_hits 为空。"""
        config = _make_mock_config(extra_hits_per_subtask=0)
        engine = JudgeEngine(config)
        refs = []
        hits = [_make_hit(rank=1, url="https://example.com/paper1")]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=[], results=hits)
        ])
        eb = _make_enriched_bundle(references=refs)
        result = engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertEqual(len(subtask["extra_hits"]), 0)


# ---------------------------------------------------------------------------
# TestJudgeEngine_TreeStructure
# ---------------------------------------------------------------------------

class TestJudgeEngine_TreeStructure(unittest.TestCase):
    """测试输出树状结构的完整性。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.engine = JudgeEngine(self.config)

    def test_output_has_required_top_level_fields(self):
        sr = _make_search_results()
        eb = _make_enriched_bundle()
        result = self.engine.judge(sr, eb)
        for field in ("schema_version", "paper_id", "source_files",
                      "generated_at", "generation_meta", "judged_results"):
            self.assertIn(field, result)

    def test_output_paper_id_matches(self):
        sr = _make_search_results(paper_id="my_paper")
        eb = _make_enriched_bundle(paper_id="my_paper")
        result = self.engine.judge(sr, eb)
        self.assertEqual(result["paper_id"], "my_paper")

    def test_stats_core_counts_correct(self):
        # ref_found: DOI 命中；ref_missing: DOI 不同且 title 不同，确保不被匹配
        ref_found = _make_ref(
            ref_id="ref_1", label="Core_Must_Find", doi="10.1038/found",
            title="HIV cure strategies using NK cells")
        ref_missing = _make_ref(
            ref_id="ref_2", label="Core_Must_Find", doi="10.1038/missing",
            title="Latent HIV reservoir eradication in CD4 T cells")
        hits = [_make_hit(
            url="https://doi.org/10.1038/found",
            title="HIV cure strategies using NK cells")]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=["ref_1", "ref_2"], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref_found, ref_missing])
        result = self.engine.judge(sr, eb)
        stats = result["generation_meta"]["stats"]
        self.assertEqual(stats["core_must_find_total"], 2)
        self.assertEqual(stats["core_must_find_found"], 1)
        self.assertEqual(stats["core_must_find_missing"], 1)

    def test_stats_optional_counts_correct(self):
        # ref_found: DOI 命中；ref_dropped: DOI 不同且 title 不同，确保不被匹配
        ref_found = _make_ref(
            ref_id="ref_1", label="Optional_Enhance", doi="10.1038/found",
            title="HIV cure strategies using NK cells")
        ref_dropped = _make_ref(
            ref_id="ref_2", label="Optional_Enhance", doi="10.1038/dropped",
            title="Latent HIV reservoir eradication in CD4 T cells")
        hits = [_make_hit(
            url="https://doi.org/10.1038/found",
            title="HIV cure strategies using NK cells")]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=["ref_1", "ref_2"], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref_found, ref_dropped])
        result = self.engine.judge(sr, eb)
        stats = result["generation_meta"]["stats"]
        self.assertEqual(stats["optional_enhance_found"], 1)
        self.assertEqual(stats["optional_enhance_dropped"], 1)

    def test_subtask_has_queries_field(self):
        sr = _make_search_results(entries=[_make_search_entry()])
        eb = _make_enriched_bundle()
        result = self.engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertIn("queries", subtask)
        self.assertIsInstance(subtask["queries"], list)

    def test_ref_judgment_has_all_fields(self):
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        hits = [_make_hit(url="https://doi.org/10.1038/test001")]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=["ref_1"], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref])
        result = self.engine.judge(sr, eb)
        j = result["judged_results"][0]["subtasks"][0]["ref_judgments"][0]
        for field in (
            "ref_id", "label", "citation_type", "composite_weight",
            "aligned_eu_ids", "match_status", "matched_query_id",
            "matched_hit_rank", "matched_hit_title", "matched_hit_url",
            "title", "doi", "abstract", "citation_context",
        ):
            self.assertIn(field, j, f"缺少字段：{field}")


# ---------------------------------------------------------------------------
# TestJudgeEngine_FileInterface
# ---------------------------------------------------------------------------

class TestJudgeEngine_FileInterface(unittest.TestCase):
    """测试文件级接口的读写正确性。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.engine = JudgeEngine(self.config)

    def test_judge_file_creates_output(self):
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        hits = [_make_hit(url="https://doi.org/10.1038/test001")]
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=["ref_1"], results=hits)
        ])
        eb = _make_enriched_bundle(references=[ref])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "search_results.json").write_text(
                json.dumps(sr), encoding="utf-8"
            )
            (tmpdir / "enriched_bundle.json").write_text(
                json.dumps(eb), encoding="utf-8"
            )
            out_path = self.engine.judge_file(tmpdir)
            self.assertTrue(out_path.exists())
            data = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertIn("judged_results", data)

    def test_judge_file_missing_search_results_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "enriched_bundle.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                self.engine.judge_file(tmpdir)

    def test_judge_file_missing_enriched_bundle_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "search_results.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                self.engine.judge_file(tmpdir)

    def test_judge_file_custom_output_path(self):
        sr = _make_search_results()
        eb = _make_enriched_bundle()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "search_results.json").write_text(
                json.dumps(sr), encoding="utf-8"
            )
            (tmpdir / "enriched_bundle.json").write_text(
                json.dumps(eb), encoding="utf-8"
            )
            custom_out = tmpdir / "custom_output.json"
            out_path = self.engine.judge_file(tmpdir, custom_out)
            self.assertEqual(out_path, custom_out)
            self.assertTrue(custom_out.exists())


# ---------------------------------------------------------------------------
# 辅助：构造 query_tasks 测试数据
# ---------------------------------------------------------------------------

def _make_query_tasks(
    paper_id: str = "test_paper",
    trees: list | None = None,
) -> dict:
    return {
        "schema_version": "0.4.0",
        "paper_id": paper_id,
        "query_trees": trees or [],
    }


def _make_query_tree(
    seed_id: str = "seed_001",
    main_query: str = "How does IFN-alpha enhance NK-mediated killing?",
    query_style: str = "comprehensive_review",
    subtasks: list | None = None,
) -> dict:
    return {
        "seed_id": seed_id,
        "main_query": main_query,
        "query_style": query_style,
        "subtasks": subtasks or [],
    }


def _make_query_subtask(
    subtask_id: str = "seed_001_L1_00",
    level: int = 1,
    parent_id: str | None = None,
    eu_alignment: list | None = None,
    description: str = "Test subtask description",
    cluster_certainty: dict | None = None,
    ref_ids: list | None = None,
) -> dict:
    return {
        "subtask_id": subtask_id,
        "level": level,
        "parent_id": parent_id,
        "eu_alignment": eu_alignment or ["claim_1"],
        "description": description,
        "cluster_certainty": cluster_certainty or {"mean": 0.3, "min": 0.2, "outlier_ref_ids": []},
        "ref_ids": ref_ids or [],
        "queries": [],
    }


# ---------------------------------------------------------------------------
# TestJudgeEngine_L1L2Hierarchy
# ---------------------------------------------------------------------------

class TestJudgeEngine_L1L2Hierarchy(unittest.TestCase):
    """测试 L1/L2 层级元数据从 query_tasks 透传到 judged_results。"""

    def setUp(self):
        self.config = _make_mock_config()
        self.engine = JudgeEngine(self.config)

    def _build_inputs(self, subtask_id="seed_001_L1_00", level=1,
                      parent_id=None, eu_alignment=None,
                      description="Test desc",
                      cluster_certainty=None,
                      main_query="Test main query",
                      query_style="comprehensive_review"):
        """构造一组完整的测试输入（search_results + enriched_bundle + query_tasks）。"""
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        sr = _make_search_results(entries=[
            _make_search_entry(
                subtask_id=subtask_id,
                ref_ids=["ref_1"],
                results=[_make_hit(url="https://doi.org/10.1038/test001")],
            )
        ])
        eb = _make_enriched_bundle(references=[ref])
        qt = _make_query_tasks(trees=[
            _make_query_tree(
                main_query=main_query,
                query_style=query_style,
                subtasks=[
                    _make_query_subtask(
                        subtask_id=subtask_id,
                        level=level,
                        parent_id=parent_id,
                        eu_alignment=eu_alignment or ["claim_1"],
                        description=description,
                        cluster_certainty=cluster_certainty or {
                            "mean": 0.3, "min": 0.2, "outlier_ref_ids": []},
                    )
                ],
            )
        ])
        return sr, eb, qt

    def test_l1_subtask_level_is_1(self):
        """L1 subtask 输出中 level=1，parent_id=null。"""
        sr, eb, qt = self._build_inputs(
            subtask_id="seed_001_L1_00", level=1, parent_id=None)
        result = self.engine.judge(sr, eb, qt)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertEqual(subtask["level"], 1)
        self.assertIsNone(subtask["parent_id"])

    def test_l2_subtask_level_and_parent_id(self):
        """L2 subtask 输出中 level=2，parent_id 正确透传。"""
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        sr = _make_search_results(entries=[
            _make_search_entry(
                subtask_id="seed_001_L1_00",
                ref_ids=["ref_1"],
                results=[],
            ),
            _make_search_entry(
                subtask_id="seed_001_L2_00",
                ref_ids=["ref_1"],
                results=[],
            ),
        ])
        eb = _make_enriched_bundle(references=[ref])
        qt = _make_query_tasks(trees=[
            _make_query_tree(subtasks=[
                _make_query_subtask(
                    subtask_id="seed_001_L1_00", level=1, parent_id=None),
                _make_query_subtask(
                    subtask_id="seed_001_L2_00", level=2,
                    parent_id="seed_001_L1_00"),
            ])
        ])
        result = self.engine.judge(sr, eb, qt)
        subtasks = result["judged_results"][0]["subtasks"]
        l2 = next(s for s in subtasks if s["subtask_id"] == "seed_001_L2_00")
        self.assertEqual(l2["level"], 2)
        self.assertEqual(l2["parent_id"], "seed_001_L1_00")

    def test_seed_main_query_and_style_propagated(self):
        """seed 输出中含 main_query 和 query_style。"""
        sr, eb, qt = self._build_inputs(
            main_query="How does IFN-alpha work?",
            query_style="focused_deep_dive",
        )
        result = self.engine.judge(sr, eb, qt)
        tree = result["judged_results"][0]
        self.assertEqual(tree["main_query"], "How does IFN-alpha work?")
        self.assertEqual(tree["query_style"], "focused_deep_dive")

    def test_eu_alignment_propagated(self):
        """subtask 输出中含正确的 eu_alignment 列表。"""
        sr, eb, qt = self._build_inputs(
            eu_alignment=["claim_1", "mechanism_1", "assumption_2"])
        result = self.engine.judge(sr, eb, qt)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertIn("eu_alignment", subtask)
        self.assertEqual(subtask["eu_alignment"],
                         ["claim_1", "mechanism_1", "assumption_2"])

    def test_cluster_certainty_propagated(self):
        """subtask 输出中含正确的 cluster_certainty dict。"""
        certainty = {"mean": 0.139, "min": 0.132,
                     "outlier_ref_ids": ["ref_34", "ref_44"]}
        sr, eb, qt = self._build_inputs(cluster_certainty=certainty)
        result = self.engine.judge(sr, eb, qt)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertIn("cluster_certainty", subtask)
        self.assertEqual(subtask["cluster_certainty"]["mean"], 0.139)
        self.assertEqual(subtask["cluster_certainty"]["outlier_ref_ids"],
                         ["ref_34", "ref_44"])

    def test_description_propagated(self):
        """subtask 输出中含正确的 description 字段。"""
        sr, eb, qt = self._build_inputs(
            description="Supplementary search for outlier references in seed_001_L1_05")
        result = self.engine.judge(sr, eb, qt)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertIn("description", subtask)
        self.assertIn("outlier", subtask["description"])

    def test_fallback_without_query_tasks(self):
        """query_tasks=None 时，level 默认 1，parent_id 为 null，不报错。"""
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        sr = _make_search_results(entries=[
            _make_search_entry(ref_ids=["ref_1"], results=[])
        ])
        eb = _make_enriched_bundle(references=[ref])
        # 不传 query_tasks
        result = self.engine.judge(sr, eb)
        subtask = result["judged_results"][0]["subtasks"][0]
        self.assertEqual(subtask["level"], 1)
        self.assertIsNone(subtask["parent_id"])

    def test_judge_file_reads_query_tasks_automatically(self):
        """judge_file() 自动读取 query_tasks.json 并透传层级元数据。"""
        import tempfile
        ref = _make_ref(label="Core_Must_Find", doi="10.1038/test001")
        sr = _make_search_results(entries=[
            _make_search_entry(
                subtask_id="seed_001_L1_00",
                ref_ids=["ref_1"],
                results=[],
            )
        ])
        eb = _make_enriched_bundle(references=[ref])
        qt = _make_query_tasks(trees=[
            _make_query_tree(
                main_query="Test main query",
                query_style="focused_deep_dive",
                subtasks=[
                    _make_query_subtask(
                        subtask_id="seed_001_L1_00",
                        level=1,
                        eu_alignment=["claim_1", "evidence_1"],
                    )
                ],
            )
        ])
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir = Path(tmpdir)
            (tmpdir / "search_results.json").write_text(
                __import__("json").dumps(sr), encoding="utf-8")
            (tmpdir / "enriched_bundle.json").write_text(
                __import__("json").dumps(eb), encoding="utf-8")
            (tmpdir / "query_tasks.json").write_text(
                __import__("json").dumps(qt), encoding="utf-8")
            out_path = self.engine.judge_file(tmpdir)
            data = __import__("json").loads(
                out_path.read_text(encoding="utf-8"))
        tree = data["judged_results"][0]
        self.assertEqual(tree.get("main_query"), "Test main query")
        self.assertEqual(tree.get("query_style"), "focused_deep_dive")
        subtask = tree["subtasks"][0]
        self.assertEqual(subtask["level"], 1)
        self.assertEqual(subtask["eu_alignment"], ["claim_1", "evidence_1"])


if __name__ == "__main__":
    unittest.main()
