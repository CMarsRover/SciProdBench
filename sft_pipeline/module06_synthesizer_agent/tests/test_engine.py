"""
Module 06 单元测试。

使用 MockLLM，不依赖真实 API，可离线运行。
共 26 个测试用例，覆盖：
  - TestContextBuilder（7 个）
  - TestCitationValidator（6 个）
  - TestSynthesizerEngine（8 个）
  - TestSynthesizerEngine_FileInterface（3 个）
  - TestSynthesizerConfig（2 个）
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from sft_pipeline.model_llm.interface import MockLLM
from sft_pipeline.module06_synthesizer_agent.builder import (
    ArticleEntry,
    ContextBuilder,
    SearchRound,
)
from sft_pipeline.module06_synthesizer_agent.config import SynthesizerConfig
from sft_pipeline.module06_synthesizer_agent.engine import SynthesizerEngine
from sft_pipeline.module06_synthesizer_agent.validator import (
    CitationValidator,
    ValidationResult,
)


# ---------------------------------------------------------------------------
# 测试数据
# ---------------------------------------------------------------------------

MINIMAL_JUDGED = {
    "paper_id": "test_paper",
    "judged_results": [
        {
            "seed_id": "seed_001",
            "main_query": "What is the mechanism of X?",
            "query_style": "comprehensive_review",
            "subtasks": [
                {
                    "subtask_id": "seed_001_L1_00",
                    "description": "Investigate mechanism of X",
                    "eu_alignment": ["mechanism_1", "claim_1"],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_1",
                            "citation_type": "supportive",
                            "aligned_eu_ids": ["mechanism_1"],
                            "title": "Paper about X mechanism",
                            "abstract": "X works by activating Y pathway.",
                            "citation_context": "X activates Y (ref_1)",
                        }
                    ],
                    "extra_hits": [
                        {
                            "hit_rank": 1,
                            "title": "Additional study on X",
                            "url": "https://example.com/paper1",
                            "abstract": "Further evidence for X mechanism.",
                        }
                    ],
                }
            ],
        }
    ],
}

# MockLLM 返回的标准响应（含有效引用）
MOCK_RESPONSE = (
    "<think>\n"
    "## Search Round 1 [mechanism / claim]\n"
    "Query focus: Investigate mechanism of X\n"
    "\n"
    "From this search, I can establish that X operates through Y pathway [ref_1][extra_1].\n"
    "</think>\n"
    "\n"
    "Based on the available literature, X works by activating the Y pathway [ref_1].\n"
    "Additional evidence confirms this mechanism [extra_1]."
)

# 含无效引用的响应
MOCK_RESPONSE_INVALID = (
    "<think>\n"
    "X mechanism [ref_1][ref_999].\n"
    "</think>\n"
    "\n"
    "X works via Y [ref_1][ref_999][extra_99]."
)

# 多 seed 测试数据
MULTI_SEED_JUDGED = {
    "paper_id": "test_paper_multi",
    "judged_results": [
        {
            "seed_id": "seed_001",
            "main_query": "What is mechanism A?",
            "query_style": "comprehensive_review",
            "subtasks": [
                {
                    "subtask_id": "seed_001_L1_00",
                    "description": "Mechanism A investigation",
                    "eu_alignment": ["mechanism_1"],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_10",
                            "citation_type": "supportive",
                            "aligned_eu_ids": ["mechanism_1"],
                            "title": "Study on A",
                            "abstract": "A works via B.",
                            "citation_context": "",
                        }
                    ],
                    "extra_hits": [],
                }
            ],
        },
        {
            "seed_id": "seed_002",
            "main_query": "What is mechanism B?",
            "query_style": "focused_analysis",
            "subtasks": [
                {
                    "subtask_id": "seed_002_L1_00",
                    "description": "Mechanism B investigation",
                    "eu_alignment": ["claim_1"],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_20",
                            "citation_type": "contrastive",
                            "aligned_eu_ids": ["claim_1"],
                            "title": "Study on B",
                            "abstract": "B inhibits C.",
                            "citation_context": "",
                        }
                    ],
                    "extra_hits": [],
                }
            ],
        },
    ],
}


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def make_engine_with_mock(response: str = MOCK_RESPONSE) -> SynthesizerEngine:
    """创建使用 MockLLM 的 SynthesizerEngine。"""
    config = SynthesizerConfig(mock=True)
    engine = SynthesizerEngine(config)
    engine._llm = MockLLM(
        responses={"mechanism": response, "What is": response})
    return engine


# ---------------------------------------------------------------------------
# TestContextBuilder
# ---------------------------------------------------------------------------

class TestContextBuilder:
    """测试 ContextBuilder 的核心逻辑。"""

    def setup_method(self):
        self.builder = ContextBuilder()

    def test_basic_build(self):
        """单 subtask 正确构建 SearchRound。"""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, cite_map = self.builder.build(seed)

        assert len(rounds) == 1
        assert rounds[0].round_index == 1
        assert rounds[0].subtask_id == "seed_001_L1_00"
        assert rounds[0].description == "Investigate mechanism of X"

    def test_extra_hit_global_numbering(self):
        """extra_hit 全局递增编号（跨 subtask 连续）。"""
        seed = {
            "seed_id": "seed_x",
            "subtasks": [
                {
                    "subtask_id": "sub_1",
                    "description": "Round 1",
                    "eu_alignment": [],
                    "ref_judgments": [],
                    "extra_hits": [
                        {"hit_rank": 1, "title": "E1",
                            "url": "u1", "abstract": "a1"},
                        {"hit_rank": 2, "title": "E2",
                            "url": "u2", "abstract": "a2"},
                    ],
                },
                {
                    "subtask_id": "sub_2",
                    "description": "Round 2",
                    "eu_alignment": [],
                    "ref_judgments": [],
                    "extra_hits": [
                        {"hit_rank": 1, "title": "E3",
                            "url": "u3", "abstract": "a3"},
                    ],
                },
            ],
        }
        rounds, cite_map = self.builder.build(seed)

        assert "extra_1" in cite_map
        assert "extra_2" in cite_map
        assert "extra_3" in cite_map
        assert cite_map["extra_1"].title == "E1"
        assert cite_map["extra_3"].title == "E3"

    def test_eu_dimensions_extraction(self):
        """eu_alignment → eu_dimensions 前缀提取（去重）。"""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)

        assert rounds[0].eu_dimensions == ["mechanism", "claim"]

    def test_abstract_fallback_to_context(self):
        """ref abstract 为 null 时降级使用 citation_context。"""
        seed = {
            "seed_id": "seed_x",
            "subtasks": [
                {
                    "subtask_id": "sub_1",
                    "description": "Test",
                    "eu_alignment": [],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_5",
                            "citation_type": "supportive",
                            "aligned_eu_ids": [],
                            "title": "Paper 5",
                            "abstract": None,
                            "citation_context": "This is the context fallback.",
                        }
                    ],
                    "extra_hits": [],
                }
            ],
        }
        _, cite_map = self.builder.build(seed)

        assert "ref_5" in cite_map
        assert cite_map["ref_5"].abstract == "This is the context fallback."

    def test_abstract_fallback_to_snippet(self):
        """extra_hit abstract 为 null 时降级使用 snippet。"""
        seed = {
            "seed_id": "seed_x",
            "subtasks": [
                {
                    "subtask_id": "sub_1",
                    "description": "Test",
                    "eu_alignment": [],
                    "ref_judgments": [],
                    "extra_hits": [
                        {
                            "hit_rank": 1,
                            "title": "Extra Paper",
                            "url": "https://example.com",
                            "abstract": None,
                            "snippet": "Snippet fallback text.",
                        }
                    ],
                }
            ],
        }
        _, cite_map = self.builder.build(seed)

        assert "extra_1" in cite_map
        assert cite_map["extra_1"].abstract == "Snippet fallback text."

    def test_empty_subtask_skipped(self):
        """无文章的 subtask 被跳过（不生成 SearchRound）。"""
        seed = {
            "seed_id": "seed_x",
            "subtasks": [
                {
                    "subtask_id": "sub_empty",
                    "description": "Empty round",
                    "eu_alignment": [],
                    "ref_judgments": [],
                    "extra_hits": [],
                },
                {
                    "subtask_id": "sub_nonempty",
                    "description": "Non-empty round",
                    "eu_alignment": [],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_1",
                            "citation_type": "supportive",
                            "aligned_eu_ids": [],
                            "title": "Paper",
                            "abstract": "Abstract.",
                            "citation_context": "",
                        }
                    ],
                    "extra_hits": [],
                },
            ],
        }
        rounds, _ = self.builder.build(seed)

        assert len(rounds) == 1
        assert rounds[0].subtask_id == "sub_nonempty"

    def test_cite_map_completeness(self):
        """cite_map 包含所有 ref_id 和 extra_N。"""
        seed = MINIMAL_JUDGED["judged_results"][0]
        _, cite_map = self.builder.build(seed)

        assert "ref_1" in cite_map
        assert "extra_1" in cite_map
        assert cite_map["ref_1"].source == "ref_judgment"
        assert cite_map["extra_1"].source == "extra_hit"


# ---------------------------------------------------------------------------
# TestCitationValidator
# ---------------------------------------------------------------------------

class TestCitationValidator:
    """测试 CitationValidator 的引用提取和验证逻辑。"""

    def setup_method(self):
        self.validator = CitationValidator()

    def test_ref_pattern_extracted(self):
        """[ref_27] 格式正确提取。"""
        content = "X works via Y [ref_27] and Z [ref_56]."
        result = self.validator.validate(content, {"ref_27", "ref_56"})

        assert "ref_27" in result.found_cite_keys
        assert "ref_56" in result.found_cite_keys

    def test_extra_pattern_extracted(self):
        """[extra_3] 格式正确提取。"""
        content = "Evidence from [extra_3] and [extra_10]."
        result = self.validator.validate(content, {"extra_3", "extra_10"})

        assert "extra_3" in result.found_cite_keys
        assert "extra_10" in result.found_cite_keys

    def test_valid_citations_pass(self):
        """所有引用在 valid_cite_keys 中 → passed。"""
        content = "X [ref_1][extra_1]."
        result = self.validator.validate(content, {"ref_1", "extra_1"})

        assert result.status == "valid"
        assert result.citation_check == "passed"
        assert result.invalid_refs == []

    def test_invalid_ref_detected(self):
        """[ref_999] 不在映射中 → invalid。"""
        content = "X [ref_1][ref_999]."
        result = self.validator.validate(content, {"ref_1"})

        assert result.status == "invalid"
        assert result.citation_check == "failed"
        assert "ref_999" in result.invalid_refs

    def test_invalid_extra_detected(self):
        """[extra_99] 不在映射中 → invalid。"""
        content = "X [extra_1][extra_99]."
        result = self.validator.validate(content, {"extra_1"})

        assert result.status == "invalid"
        assert "extra_99" in result.invalid_refs

    def test_mixed_valid_invalid(self):
        """部分有效部分无效 → 正确分类。"""
        content = "X [ref_1][ref_999][extra_1][extra_99]."
        result = self.validator.validate(content, {"ref_1", "extra_1"})

        assert result.status == "invalid"
        assert "ref_1" in result.found_cite_keys
        assert "extra_1" in result.found_cite_keys
        assert "ref_999" in result.invalid_refs
        assert "extra_99" in result.invalid_refs
        # 有效的不应出现在 invalid_refs
        assert "ref_1" not in result.invalid_refs
        assert "extra_1" not in result.invalid_refs


# ---------------------------------------------------------------------------
# TestSynthesizerEngine
# ---------------------------------------------------------------------------

class TestSynthesizerEngine:
    """测试 SynthesizerEngine 的核心处理逻辑。"""

    def test_single_seed_success(self):
        """单 seed 生成成功，输出格式正确。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            assert output_path.exists()
            lines = output_path.read_text(
                encoding="utf-8").strip().splitlines()
            assert len(lines) == 1
            entry = json.loads(lines[0])
            assert entry["paper_id"] == "test_paper"
            assert entry["seed_id"] == "seed_001"

    def test_messages_format(self):
        """messages 包含 user + assistant，格式正确。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            entry = json.loads(output_path.read_text(encoding="utf-8").strip())
            messages = entry["messages"]
            assert len(messages) == 2
            assert messages[0]["role"] == "user"
            assert messages[1]["role"] == "assistant"
            assert messages[0]["content"] == "What is the mechanism of X?"

    def test_think_tag_present(self):
        """assistant content 包含 <think> 标签。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            entry = json.loads(output_path.read_text(encoding="utf-8").strip())
            assistant_content = entry["messages"][1]["content"]
            assert "<think>" in assistant_content
            assert "</think>" in assistant_content

    def test_citations_used_only_actual(self):
        """citations_used 只包含被实际引用的文章。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            entry = json.loads(output_path.read_text(encoding="utf-8").strip())
            cite_keys = {c["cite_key"] for c in entry["citations_used"]}
            # MOCK_RESPONSE 引用了 ref_1 和 extra_1
            assert "ref_1" in cite_keys
            assert "extra_1" in cite_keys

    def test_validation_passed(self):
        """有效引用 → validation.status = valid。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            entry = json.loads(output_path.read_text(encoding="utf-8").strip())
            assert entry["validation"]["status"] == "valid"
            assert entry["validation"]["citation_check"] == "passed"

    def test_validation_failed_skip(self):
        """无效引用 + skip_invalid=True → 不写入 JSONL。"""
        config = SynthesizerConfig(mock=True, skip_invalid=True)
        engine = SynthesizerEngine(config)
        engine._llm = MockLLM(responses={"What is": MOCK_RESPONSE_INVALID})

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            # skip_invalid=True 时，无效条目不写入
            if output_path.exists():
                content = output_path.read_text(encoding="utf-8").strip()
                assert content == ""
            else:
                pass  # 文件未创建也是正确的

    def test_validation_failed_keep(self):
        """无效引用 + skip_invalid=False → 写入并标记 invalid。"""
        config = SynthesizerConfig(mock=True, skip_invalid=False)
        engine = SynthesizerEngine(config)
        engine._llm = MockLLM(responses={"What is": MOCK_RESPONSE_INVALID})

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper",
                seeds=MINIMAL_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            assert output_path.exists()
            entry = json.loads(output_path.read_text(encoding="utf-8").strip())
            assert entry["validation"]["status"] == "invalid"
            assert len(entry["validation"]["invalid_refs"]) > 0

    def test_multi_seed_output(self):
        """多 seed 生成多条 JSONL 记录。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "sft_data.jsonl"
            report_path = Path(tmpdir) / "synthesis_report.json"
            engine._run(
                paper_id="test_paper_multi",
                seeds=MULTI_SEED_JUDGED["judged_results"],
                output_dir=Path(tmpdir),
                output_path=output_path,
                report_path=report_path,
            )
            lines = output_path.read_text(
                encoding="utf-8").strip().splitlines()
            assert len(lines) == 2
            ids = {json.loads(l)["seed_id"] for l in lines}
            assert "seed_001" in ids
            assert "seed_002" in ids


# ---------------------------------------------------------------------------
# TestSynthesizerEngine_FileInterface
# ---------------------------------------------------------------------------

class TestSynthesizerEngine_FileInterface:
    """测试文件级接口。"""

    def test_synthesize_file(self):
        """文件级接口读写正确。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            # 写入 judged_results.json
            (input_dir / "judged_results.json").write_text(
                json.dumps(MINIMAL_JUDGED, ensure_ascii=False),
                encoding="utf-8",
            )
            out_path = engine.synthesize_file(input_dir)
            assert out_path.exists()
            assert out_path.name == "sft_data.jsonl"

    def test_output_is_valid_jsonl(self):
        """输出文件每行是有效 JSON。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            (input_dir / "judged_results.json").write_text(
                json.dumps(MULTI_SEED_JUDGED, ensure_ascii=False),
                encoding="utf-8",
            )
            out_path = engine.synthesize_file(input_dir)
            for line in out_path.read_text(encoding="utf-8").strip().splitlines():
                # 每行必须是合法 JSON
                obj = json.loads(line)
                assert isinstance(obj, dict)

    def test_synthesis_report_generated(self):
        """synthesis_report.json 正确生成。"""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            (input_dir / "judged_results.json").write_text(
                json.dumps(MINIMAL_JUDGED, ensure_ascii=False),
                encoding="utf-8",
            )
            engine.synthesize_file(input_dir)
            report_path = input_dir / "synthesis_report.json"
            assert report_path.exists()
            report = json.loads(report_path.read_text(encoding="utf-8"))
            assert report["paper_id"] == "test_paper"
            assert "stats" in report
            assert "entries" in report
            assert report["stats"]["total_seeds"] == 1


# ---------------------------------------------------------------------------
# TestSynthesizerConfig
# ---------------------------------------------------------------------------

class TestSynthesizerConfig:
    """测试 SynthesizerConfig 配置类。"""

    def test_defaults(self):
        """默认值正确。"""
        config = SynthesizerConfig()
        assert config.llm_model == "gpt-4o"
        assert config.llm_temperature == 0.3
        assert config.llm_max_tokens == 8000
        assert config.max_articles_per_round == 8
        assert config.max_abstract_chars == 400
        assert config.max_context_chars == 200
        assert config.skip_invalid is False
        assert config.mock is False

    def test_from_dict(self):
        """from_dict 正确覆盖参数。"""
        config = SynthesizerConfig.from_dict({
            "llm_model": "claude-3-5-sonnet",
            "llm_temperature": 0.7,
            "max_articles_per_round": 5,
            "skip_invalid": True,
            "mock": True,
            "unknown_field": "ignored",  # 未知字段应被忽略
        })
        assert config.llm_model == "claude-3-5-sonnet"
        assert config.llm_temperature == 0.7
        assert config.max_articles_per_round == 5
        assert config.skip_invalid is True
        assert config.mock is True
