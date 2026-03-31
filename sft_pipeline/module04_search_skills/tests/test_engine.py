"""
Module 04 单元测试（全部使用 Mock 模式，不依赖外部 API）。

测试覆盖：
  TestSearchConfig        (4 个测试)
  TestMockAdapter         (5 个测试)
  TestSerperAdapter       (3 个测试)
  TestTavilyAdapter       (3 个测试)
  TestSearchDispatcher    (4 个测试)
  TestSearchEngine        (7 个测试)
共 26 个测试。
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from sft_pipeline.module04_search_skills.adapters import (
    MockAdapter,
    SerperAdapter,
    TavilyAdapter,
)
from sft_pipeline.module04_search_skills.config import SearchConfig
from sft_pipeline.module04_search_skills.dispatcher import SearchDispatcher
from sft_pipeline.module04_search_skills.engine import SearchEngine


# ---------------------------------------------------------------------------
# 测试辅助数据
# ---------------------------------------------------------------------------

def _minimal_query_tasks(n_queries: int = 2) -> dict:
    """构造最小化的 query_tasks 字典。"""
    queries = [
        {
            "query_id": f"seed_001_L1_00_sem{i+1}",
            "query_type": "semantic",
            "query_text": f"Test query {i+1}: HIV NK cell killing mechanism",
            "generator": "llm",
        }
        for i in range(n_queries)
    ]
    return {
        "schema_version": "0.4.0",
        "paper_id": "test_paper_001",
        "source_file": "sample_plan.json",
        "generated_at": "2026-03-30T00:00:00+00:00",
        "generation_meta": {},
        "query_trees": [
            {
                "seed_id": "seed_001",
                "main_query": "Test main query",
                "query_style": "comprehensive_review",
                "subtasks": [
                    {
                        "subtask_id": "seed_001_L1_00",
                        "level": 1,
                        "parent_id": None,
                        "ref_ids": ["ref_01", "ref_02"],
                        "queries": queries,
                    }
                ],
            }
        ],
    }


# ===========================================================================
# TestSearchConfig
# ===========================================================================

class TestSearchConfig(unittest.TestCase):
    """SearchConfig 配置类测试。"""

    def test_default_values(self):
        """默认值正确。"""
        cfg = SearchConfig(provider="mock")
        self.assertEqual(cfg.provider, "mock")
        self.assertEqual(cfg.top_k, 10)
        self.assertEqual(cfg.timeout_seconds, 10)
        self.assertEqual(cfg.max_retries, 3)
        self.assertEqual(cfg.retry_delay_ms, 1000)
        self.assertEqual(cfg.request_interval_ms, 200)
        self.assertEqual(cfg.mock_failure_rate, 0.0)

    def test_invalid_provider_raises(self):
        """非法 provider 抛出 ValueError。"""
        with self.assertRaises(ValueError):
            SearchConfig(provider="unknown_provider")

    def test_invalid_top_k_raises(self):
        """top_k < 1 抛出 ValueError。"""
        with self.assertRaises(ValueError):
            SearchConfig(provider="mock", top_k=0)

    def test_env_var_api_key(self):
        """从环境变量读取 API Key。"""
        with patch.dict(os.environ, {"SERPER_API_KEY": "test_key_123"}):
            cfg = SearchConfig(provider="serper")
            self.assertEqual(cfg.serper_api_key, "test_key_123")

    def test_to_dict_excludes_api_keys(self):
        """to_dict() 不包含 API Key 明文。"""
        cfg = SearchConfig(provider="mock", serper_api_key="secret")
        d = cfg.to_dict()
        self.assertNotIn("serper_api_key", d)
        self.assertNotIn("tavily_api_key", d)
        self.assertIn("provider", d)
        self.assertIn("top_k", d)


# ===========================================================================
# TestMockAdapter
# ===========================================================================

class TestMockAdapter(unittest.TestCase):
    """MockAdapter 测试。"""

    def setUp(self):
        self.config = SearchConfig(
            provider="mock", top_k=5, request_interval_ms=0)
        self.adapter = MockAdapter(self.config)

    def test_returns_correct_count(self):
        """返回结果数量等于 top_k。"""
        hits = self.adapter.search("test query", top_k=5)
        self.assertEqual(len(hits), 5)

    def test_hit_fields_complete(self):
        """每个 Hit 包含所有必要字段。"""
        hits = self.adapter.search("test query", top_k=3)
        for hit in hits:
            self.assertIn("rank", hit)
            self.assertIn("title", hit)
            self.assertIn("url", hit)
            self.assertIn("snippet", hit)
            self.assertIn("source", hit)

    def test_deterministic_output(self):
        """相同 query 返回相同结果（确定性）。"""
        hits1 = self.adapter.search("deterministic query", top_k=3)
        hits2 = self.adapter.search("deterministic query", top_k=3)
        self.assertEqual(hits1, hits2)

    def test_different_queries_different_results(self):
        """不同 query 返回不同结果。"""
        hits1 = self.adapter.search("query alpha", top_k=3)
        hits2 = self.adapter.search("query beta", top_k=3)
        self.assertNotEqual(hits1[0]["url"], hits2[0]["url"])

    def test_failure_rate_simulation(self):
        """failure_rate=1.0 时必然抛出异常。"""
        cfg = SearchConfig(
            provider="mock", mock_failure_rate=1.0, request_interval_ms=0)
        adapter = MockAdapter(cfg)
        with self.assertRaises(RuntimeError):
            adapter.search("any query", top_k=3)

    def test_rank_starts_from_one(self):
        """rank 从 1 开始递增。"""
        hits = self.adapter.search("rank test", top_k=4)
        ranks = [h["rank"] for h in hits]
        self.assertEqual(ranks, [1, 2, 3, 4])


# ===========================================================================
# TestSerperAdapter
# ===========================================================================

class TestSerperAdapter(unittest.TestCase):
    """SerperAdapter 测试（使用 unittest.mock 模拟 HTTP）。"""

    def setUp(self):
        self.config = SearchConfig(
            provider="serper",
            serper_api_key="fake_key",
            top_k=3,
            request_interval_ms=0,
        )
        self.adapter = SerperAdapter(self.config)

    def test_parse_organic_results(self):
        """正确解析 organic 列表。"""
        mock_response = {
            "organic": [
                {"title": "Title 1", "link": "https://example.com/1",
                    "snippet": "Snippet 1"},
                {"title": "Title 2", "link": "https://example.com/2",
                    "snippet": "Snippet 2"},
            ]
        }
        mock_resp = MagicMock()
        mock_resp.json.return_value = mock_response
        mock_resp.raise_for_status = MagicMock()

        with patch("requests.post", return_value=mock_resp):
            hits = self.adapter.search("test query", top_k=3)

        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0]["title"], "Title 1")
        self.assertEqual(hits[0]["url"], "https://example.com/1")
        self.assertEqual(hits[0]["source"], "example.com")

    def test_missing_api_key_raises(self):
        """serper_api_key 被强制置为 None 时，search() 抛出 ValueError。"""
        # 绕过 __post_init__ 直接构造一个 key=None 的 config，模拟无 key 场景
        cfg = SearchConfig(provider="serper", serper_api_key="placeholder",
                           request_interval_ms=0)
        cfg.serper_api_key = None   # 强制清空
        adapter = SerperAdapter(cfg)
        with self.assertRaises(ValueError):
            adapter.search("test", top_k=3)

    def test_api_error_raises_runtime_error(self):
        """API 请求失败时抛出 RuntimeError（重试耗尽后）。"""
        cfg = SearchConfig(
            provider="serper",
            serper_api_key="fake_key",
            max_retries=1,
            retry_delay_ms=0,
            request_interval_ms=0,
        )
        adapter = SerperAdapter(cfg)
        with patch("requests.post", side_effect=Exception("Connection error")):
            with self.assertRaises(RuntimeError):
                adapter.search("test", top_k=3)


# ===========================================================================
# TestTavilyAdapter
# ===========================================================================

class TestTavilyAdapter(unittest.TestCase):
    """TavilyAdapter 测试（使用 unittest.mock 模拟 HTTP）。"""

    def setUp(self):
        self.config = SearchConfig(
            provider="tavily",
            tavily_api_key="fake_tavily_key",
            top_k=3,
            request_interval_ms=0,
        )
        self.adapter = TavilyAdapter(self.config)

    def test_parse_results(self):
        """正确解析 results 列表（content → snippet）。"""
        mock_response = {
            "results": [
                {"title": "Tavily Title 1", "url": "https://tavily.com/1",
                    "content": "Content 1"},
                {"title": "Tavily Title 2", "url": "https://tavily.com/2",
                    "content": "Content 2"},
            ]
        }
        mock_resp = MagicMock()
        mock_resp.json.return_value = mock_response
        mock_resp.raise_for_status = MagicMock()

        with patch("requests.post", return_value=mock_resp):
            hits = self.adapter.search("test query", top_k=3)

        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0]["snippet"], "Content 1")
        self.assertEqual(hits[1]["url"], "https://tavily.com/2")

    def test_missing_api_key_raises(self):
        """未配置 API Key 时抛出 ValueError。"""
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TAVILY_API_KEY", None)
            cfg = SearchConfig(provider="tavily")
            adapter = TavilyAdapter(cfg)
            with self.assertRaises(ValueError):
                adapter.search("test", top_k=3)

    def test_timeout_raises_runtime_error(self):
        """超时异常被包装为 RuntimeError。"""
        import requests as req_lib
        cfg = SearchConfig(
            provider="tavily",
            tavily_api_key="fake_key",
            max_retries=1,
            retry_delay_ms=0,
            request_interval_ms=0,
        )
        adapter = TavilyAdapter(cfg)
        with patch("requests.post", side_effect=req_lib.Timeout("timeout")):
            with self.assertRaises(RuntimeError):
                adapter.search("test", top_k=3)


# ===========================================================================
# TestSearchDispatcher
# ===========================================================================

class TestSearchDispatcher(unittest.TestCase):
    """SearchDispatcher 路由测试。"""

    def test_mock_provider_routes_to_mock(self):
        """provider=mock 时使用 MockAdapter。"""
        cfg = SearchConfig(provider="mock", top_k=3, request_interval_ms=0)
        dispatcher = SearchDispatcher(cfg)
        self.assertIsInstance(dispatcher._adapter, MockAdapter)

    def test_serper_provider_routes_to_serper(self):
        """provider=serper 时使用 SerperAdapter。"""
        cfg = SearchConfig(provider="serper",
                           serper_api_key="k", request_interval_ms=0)
        dispatcher = SearchDispatcher(cfg)
        self.assertIsInstance(dispatcher._adapter, SerperAdapter)

    def test_tavily_provider_routes_to_tavily(self):
        """provider=tavily 时使用 TavilyAdapter。"""
        cfg = SearchConfig(provider="tavily",
                           tavily_api_key="k", request_interval_ms=0)
        dispatcher = SearchDispatcher(cfg)
        self.assertIsInstance(dispatcher._adapter, TavilyAdapter)

    def test_dispatch_returns_hits(self):
        """dispatch() 返回非空 Hit 列表。"""
        cfg = SearchConfig(provider="mock", top_k=5, request_interval_ms=0)
        dispatcher = SearchDispatcher(cfg)
        hits = dispatcher.dispatch("test query", "semantic")
        self.assertEqual(len(hits), 5)
        self.assertIn("rank", hits[0])

    def test_provider_property(self):
        """provider 属性返回正确值。"""
        cfg = SearchConfig(provider="mock", request_interval_ms=0)
        dispatcher = SearchDispatcher(cfg)
        self.assertEqual(dispatcher.provider, "mock")


# ===========================================================================
# TestSearchEngine
# ===========================================================================

class TestSearchEngine(unittest.TestCase):
    """SearchEngine 端到端测试。"""

    def setUp(self):
        self.config = SearchConfig(
            provider="mock", top_k=3, request_interval_ms=0)
        self.engine = SearchEngine(self.config)

    def test_search_returns_correct_schema(self):
        """search() 返回符合 schema 的字典。"""
        qt = _minimal_query_tasks(n_queries=2)
        result = self.engine.search(qt)

        self.assertIn("schema_version", result)
        self.assertIn("paper_id", result)
        self.assertIn("generated_at", result)
        self.assertIn("generation_meta", result)
        self.assertIn("search_results", result)
        self.assertEqual(result["paper_id"], "test_paper_001")

    def test_search_results_count(self):
        """search_results 数量等于总 query 数。"""
        qt = _minimal_query_tasks(n_queries=3)
        result = self.engine.search(qt)
        self.assertEqual(len(result["search_results"]), 3)

    def test_result_entry_fields_complete(self):
        """每条 search_result 包含所有必要字段。"""
        qt = _minimal_query_tasks(n_queries=1)
        result = self.engine.search(qt)
        entry = result["search_results"][0]

        required_fields = [
            "seed_id", "subtask_id", "ref_ids", "query_id",
            "query_type", "query_text", "provider",
            "search_status", "error_message", "results",
        ]
        for field in required_fields:
            self.assertIn(field, entry, f"缺少字段：{field}")

    def test_ref_ids_passthrough(self):
        """ref_ids 从 query_tasks 透传到 search_results。"""
        qt = _minimal_query_tasks(n_queries=1)
        result = self.engine.search(qt)
        entry = result["search_results"][0]
        self.assertEqual(entry["ref_ids"], ["ref_01", "ref_02"])

    def test_stats_correct(self):
        """stats 统计数字正确。"""
        qt = _minimal_query_tasks(n_queries=4)
        result = self.engine.search(qt)
        stats = result["generation_meta"]["stats"]

        self.assertEqual(stats["total_queries_executed"], 4)
        self.assertEqual(stats["failed_queries"], 0)
        self.assertEqual(stats["total_results_collected"], 4 * 3)  # top_k=3

    def test_failed_query_does_not_interrupt(self):
        """失败的查询不中断整体流程，其他查询正常完成。"""
        call_count = 0

        def flaky_dispatch(query_text, query_type="semantic"):
            nonlocal call_count
            call_count += 1
            if call_count == 2:
                raise RuntimeError("模拟第 2 条查询失败")
            return [{"rank": 1, "title": "t", "url": "u", "snippet": "s", "source": "x"}]

        qt = _minimal_query_tasks(n_queries=3)
        self.engine._dispatcher.dispatch = flaky_dispatch
        result = self.engine.search(qt)

        self.assertEqual(len(result["search_results"]), 3)
        statuses = [r["search_status"] for r in result["search_results"]]
        self.assertIn("failed", statuses)
        self.assertEqual(statuses.count("success"), 2)
        self.assertEqual(result["generation_meta"]
                         ["stats"]["failed_queries"], 1)

    def test_search_file_writes_json(self):
        """search_file() 正确写出 search_results.json。"""
        qt = _minimal_query_tasks(n_queries=2)

        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            # 写入 query_tasks.json
            with open(input_dir / "query_tasks.json", "w", encoding="utf-8") as f:
                json.dump(qt, f)

            out_path = self.engine.search_file(input_dir)

            self.assertTrue(out_path.exists())
            self.assertEqual(out_path.name, "search_results.json")

            with open(out_path, encoding="utf-8") as f:
                data = json.load(f)

            self.assertEqual(data["paper_id"], "test_paper_001")
            self.assertEqual(len(data["search_results"]), 2)

    def test_search_file_missing_input_raises(self):
        """input 目录不含 query_tasks.json 时抛出 FileNotFoundError。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(FileNotFoundError):
                self.engine.search_file(Path(tmpdir))

    def test_empty_query_trees(self):
        """空 query_trees 时返回空 search_results。"""
        qt = {
            "schema_version": "0.4.0",
            "paper_id": "empty_paper",
            "source_file": "x.json",
            "generated_at": "2026-01-01T00:00:00+00:00",
            "generation_meta": {},
            "query_trees": [],
        }
        result = self.engine.search(qt)
        self.assertEqual(result["search_results"], [])
        self.assertEqual(result["generation_meta"]
                         ["stats"]["total_queries_executed"], 0)


if __name__ == "__main__":
    unittest.main()
