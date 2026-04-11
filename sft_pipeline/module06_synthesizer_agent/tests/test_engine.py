"""
Module 06 unit tests.

Uses MockLLM, no real API required, can run offline.
Covers:
  - TestContextBuilder
  - TestCitationValidator
  - TestSynthesizerEngine
  - TestSynthesizerEngine_FileInterface
  - TestSynthesizerConfig
  - TestBuildSearchTrace
  - TestAssembleContent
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
from sft_pipeline.module06_synthesizer_agent.prompts import (
    build_analysis_prompt,
    build_search_trace,
)
from sft_pipeline.module06_synthesizer_agent.validator import (
    CitationValidator,
    ValidationResult,
)


# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

# Minimal judged_results with L1-only subtask (no drilldown)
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
                    "level": 1,
                    "parent_id": None,
                    "description": "Investigate mechanism of X",
                    "eu_alignment": ["mechanism_1", "claim_1"],
                    "queries": [
                        {
                            "query_id": "seed_001_L1_00_sem1",
                            "query_type": "semantic",
                            "query_text": "What is the molecular mechanism of X?",
                            "search_status": "success",
                            "result_count": 3,
                        }
                    ],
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

# MockLLM analysis response — new placeholder format (valid citations only)
MOCK_ANALYSIS_RESPONSE = """\
[ROUND_SUMMARY_PLACEHOLDER_1]
From this search: X activates Y through Z-mediated signaling [ref_1][extra_1].

[SYNTHESIS_PLACEHOLDER]
Integrating findings across all search rounds: The mechanism of X involves Y pathway activation,
mediated by Z [ref_1]. This is consistent with evidence from multiple independent studies [extra_1].

[FINAL_ANSWER_PLACEHOLDER]
The mechanism of X involves activation of the Y pathway through Z-mediated signaling [ref_1].
Additional evidence confirms this mechanism [extra_1].
"""

# MockLLM analysis response with invalid citations
MOCK_ANALYSIS_RESPONSE_INVALID = """\
[ROUND_SUMMARY_PLACEHOLDER_1]
From this search: X mechanism involves Y [ref_1][ref_999].

[SYNTHESIS_PLACEHOLDER]
X works via Y [ref_1][ref_999].

[FINAL_ANSWER_PLACEHOLDER]
X works via Y [ref_1][ref_999][extra_99].
"""

# Legacy MOCK_RESPONSE kept for backward compatibility in engine tests
# (engine now uses placeholder-based assembly; the assembled result still
#  contains <think> tags because the skeleton provides them)
MOCK_RESPONSE = MOCK_ANALYSIS_RESPONSE
MOCK_RESPONSE_INVALID = MOCK_ANALYSIS_RESPONSE_INVALID

# Multi-seed test data (updated with new fields)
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
                    "level": 1,
                    "parent_id": None,
                    "description": "Mechanism A investigation",
                    "eu_alignment": ["mechanism_1"],
                    "queries": [{"query_text": "Mechanism A molecular pathway"}],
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
                    "level": 1,
                    "parent_id": None,
                    "description": "Mechanism B investigation",
                    "eu_alignment": ["claim_1"],
                    "queries": [{"query_text": "Mechanism B inhibition pathway"}],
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

# Drilldown test data: one L1 with one L2 child
DRILLDOWN_JUDGED = {
    "paper_id": "test_paper_drilldown",
    "judged_results": [
        {
            "seed_id": "seed_001",
            "main_query": "How does X interact with Y?",
            "query_style": "comprehensive_review",
            "subtasks": [
                {
                    "subtask_id": "seed_001_L1_00",
                    "level": 1,
                    "parent_id": None,
                    "description": "Investigate X-Y interaction",
                    "eu_alignment": ["mechanism_1"],
                    "queries": [{"query_text": "X Y interaction mechanism"}],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_1",
                            "citation_type": "supportive",
                            "aligned_eu_ids": ["mechanism_1"],
                            "title": "X-Y binding study",
                            "abstract": "X binds Y via domain Z.",
                            "citation_context": "X interacts with Y (ref_1)",
                        }
                    ],
                    "extra_hits": [],
                },
                {
                    "subtask_id": "seed_001_L2_00",
                    "level": 2,
                    "parent_id": "seed_001_L1_00",
                    "description": "Supplementary search for X-Y binding details",
                    "eu_alignment": ["mechanism_1"],
                    "queries": [{"query_text": "X Y domain Z binding affinity"}],
                    "ref_judgments": [
                        {
                            "ref_id": "ref_2",
                            "citation_type": "supportive",
                            "aligned_eu_ids": ["mechanism_1"],
                            "title": "Domain Z structure",
                            "abstract": "Domain Z mediates high-affinity binding.",
                            "citation_context": "",
                        }
                    ],
                    "extra_hits": [],
                },
            ],
        }
    ],
}


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def make_engine_with_mock(response: str = MOCK_ANALYSIS_RESPONSE) -> SynthesizerEngine:
    """Create a SynthesizerEngine backed by MockLLM."""
    config = SynthesizerConfig(mock=True)
    engine = SynthesizerEngine(config)
    # MockLLM matches by substring; cover both query styles used in test data
    engine._llm = MockLLM(
        responses={
            "mechanism": response,
            "What is": response,
            "How does": response,
        }
    )
    return engine


# ---------------------------------------------------------------------------
# TestContextBuilder
# ---------------------------------------------------------------------------

class TestContextBuilder:
    """Tests for ContextBuilder core logic."""

    def setup_method(self):
        self.builder = ContextBuilder()

    def test_basic_build(self):
        """Single subtask correctly builds a SearchRound."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, cite_map = self.builder.build(seed)

        assert len(rounds) == 1
        assert rounds[0].round_index == 1
        assert rounds[0].subtask_id == "seed_001_L1_00"
        assert rounds[0].description == "Investigate mechanism of X"

    def test_query_text_from_queries_field(self):
        """query_text is read from subtask.queries[0].query_text."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)

        assert rounds[0].query_text == "What is the molecular mechanism of X?"

    def test_l1_index_assigned(self):
        """L1 rounds get correct l1_index (1-based)."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)

        assert rounds[0].l1_index == 1
        assert rounds[0].level == 1

    def test_drilldown_attached_to_parent(self):
        """L2 subtask is attached to its L1 parent's drilldown_rounds."""
        seed = DRILLDOWN_JUDGED["judged_results"][0]
        rounds, cite_map = self.builder.build(seed)

        # Only L1 rounds returned at top level
        assert len(rounds) == 1
        l1 = rounds[0]
        assert l1.has_drilldown is True
        assert len(l1.drilldown_rounds) == 1

        l2 = l1.drilldown_rounds[0]
        assert l2.level == 2
        assert l2.parent_id == "seed_001_L1_00"
        assert l2.l2_index == 1
        assert l2.subtask_id == "seed_001_L2_00"

    def test_drilldown_articles_in_cite_map(self):
        """Articles from L2 drilldown rounds are included in cite_map."""
        seed = DRILLDOWN_JUDGED["judged_results"][0]
        _, cite_map = self.builder.build(seed)

        assert "ref_1" in cite_map   # from L1
        assert "ref_2" in cite_map   # from L2

    def test_extra_hit_global_numbering(self):
        """extra_hit global incrementing numbering (continuous across subtasks)."""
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
        """eu_alignment → eu_dimensions prefix extraction (deduplicated)."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)

        assert rounds[0].eu_dimensions == ["mechanism", "claim"]

    def test_abstract_fallback_to_context(self):
        """ref abstract is null → falls back to citation_context."""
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
        """extra_hit abstract is null → falls back to snippet."""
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
        """Subtask with no articles is skipped (no SearchRound generated)."""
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
        """cite_map contains all ref_ids and extra_N keys."""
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
    """Tests for CitationValidator citation extraction and validation logic."""

    def setup_method(self):
        self.validator = CitationValidator()

    def test_ref_pattern_extracted(self):
        """[ref_27] format correctly extracted."""
        content = "X works via Y [ref_27] and Z [ref_56]."
        result = self.validator.validate(content, {"ref_27", "ref_56"})

        assert "ref_27" in result.found_cite_keys
        assert "ref_56" in result.found_cite_keys

    def test_extra_pattern_extracted(self):
        """[extra_3] format correctly extracted."""
        content = "Evidence from [extra_3] and [extra_10]."
        result = self.validator.validate(content, {"extra_3", "extra_10"})

        assert "extra_3" in result.found_cite_keys
        assert "extra_10" in result.found_cite_keys

    def test_valid_citations_pass(self):
        """All citations in valid_cite_keys → passed."""
        content = "X [ref_1][extra_1]."
        result = self.validator.validate(content, {"ref_1", "extra_1"})

        assert result.status == "valid"
        assert result.citation_check == "passed"
        assert result.invalid_refs == []

    def test_invalid_ref_detected(self):
        """[ref_999] not in mapping → invalid."""
        content = "X [ref_1][ref_999]."
        result = self.validator.validate(content, {"ref_1"})

        assert result.status == "invalid"
        assert result.citation_check == "failed"
        assert "ref_999" in result.invalid_refs

    def test_invalid_extra_detected(self):
        """[extra_99] not in mapping → invalid."""
        content = "X [extra_1][extra_99]."
        result = self.validator.validate(content, {"extra_1"})

        assert result.status == "invalid"
        assert "extra_99" in result.invalid_refs

    def test_mixed_valid_invalid(self):
        """Partially valid, partially invalid → correctly classified."""
        content = "X [ref_1][ref_999][extra_1][extra_99]."
        result = self.validator.validate(content, {"ref_1", "extra_1"})

        assert result.status == "invalid"
        assert "ref_1" in result.found_cite_keys
        assert "extra_1" in result.found_cite_keys
        assert "ref_999" in result.invalid_refs
        assert "extra_99" in result.invalid_refs
        # Valid keys must not appear in invalid_refs
        assert "ref_1" not in result.invalid_refs
        assert "extra_1" not in result.invalid_refs


# ---------------------------------------------------------------------------
# TestSynthesizerEngine
# ---------------------------------------------------------------------------

class TestSynthesizerEngine:
    """Tests for SynthesizerEngine core processing logic."""

    def test_single_seed_success(self):
        """Single seed generates successfully with correct output format."""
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
        """messages contains user + assistant with correct format."""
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
        """Assembled assistant content contains <think> tags from skeleton."""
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
        """citations_used only contains actually cited articles."""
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
            # MOCK_ANALYSIS_RESPONSE cites ref_1 and extra_1
            assert "ref_1" in cite_keys
            assert "extra_1" in cite_keys

    def test_validation_passed(self):
        """Valid citations → validation.status = valid."""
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
        """Invalid citations + skip_invalid=True → not written to JSONL."""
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
            # With skip_invalid=True, invalid entries must not be written
            if output_path.exists():
                content = output_path.read_text(encoding="utf-8").strip()
                assert content == ""
            else:
                pass  # 文件未创建也是正确的

    def test_validation_failed_keep(self):
        """Invalid citations + skip_invalid=False → written and marked invalid."""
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
        """Multiple seeds produce multiple JSONL records."""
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
    """Tests for file-level interface."""

    def test_synthesize_file(self):
        """File-level interface reads and writes correctly."""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            # Write judged_results.json
            (input_dir / "judged_results.json").write_text(
                json.dumps(MINIMAL_JUDGED, ensure_ascii=False),
                encoding="utf-8",
            )
            out_path = engine.synthesize_file(input_dir)
            assert out_path.exists()
            assert out_path.name == "sft_data.jsonl"

    def test_output_is_valid_jsonl(self):
        """Each line of the output file is valid JSON."""
        engine = make_engine_with_mock(MOCK_RESPONSE)
        with tempfile.TemporaryDirectory() as tmpdir:
            input_dir = Path(tmpdir)
            (input_dir / "judged_results.json").write_text(
                json.dumps(MULTI_SEED_JUDGED, ensure_ascii=False),
                encoding="utf-8",
            )
            out_path = engine.synthesize_file(input_dir)
            for line in out_path.read_text(encoding="utf-8").strip().splitlines():
                # Each line must be valid JSON
                obj = json.loads(line)
                assert isinstance(obj, dict)

    def test_synthesis_report_generated(self):
        """synthesis_report.json is correctly generated."""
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
    """Tests for SynthesizerConfig."""

    def test_from_dict(self):
        """from_dict correctly overrides parameters."""
        config = SynthesizerConfig.from_dict({
            "llm_model": "claude-3-5-sonnet",
            "llm_temperature": 0.7,
            "max_articles_per_round": 5,
            "skip_invalid": True,
            "mock": True,
            "unknown_field": "ignored",  # unknown fields should be ignored
        })
        assert config.llm_model == "claude-3-5-sonnet"
        assert config.llm_temperature == 0.7
        assert config.max_articles_per_round == 5
        assert config.skip_invalid is True
        assert config.mock is True


# ---------------------------------------------------------------------------
# TestBuildSearchTrace
# ---------------------------------------------------------------------------

class TestBuildSearchTrace:
    """Tests for build_search_trace() skeleton generation."""

    def setup_method(self):
        self.builder = ContextBuilder()

    def test_skeleton_contains_think_tags(self):
        """Skeleton starts with <think> and ends with </think>."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "<think>" in skeleton
        assert "</think>" in skeleton

    def test_skeleton_contains_round_header(self):
        """Skeleton contains ## Search Round N header."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "## Search Round 1" in skeleton

    def test_skeleton_contains_query_text(self):
        """Skeleton uses query_text from queries field."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "What is the molecular mechanism of X?" in skeleton

    def test_skeleton_no_drilldown_has_round_summary_placeholder(self):
        """L1 without drilldown gets [ROUND_SUMMARY_PLACEHOLDER_N]."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "[ROUND_SUMMARY_PLACEHOLDER_1]" in skeleton
        assert "[REFLECTION_PLACEHOLDER_1]" not in skeleton

    def test_skeleton_with_drilldown_has_reflection_placeholder(self):
        """L1 with drilldown gets [REFLECTION_PLACEHOLDER_N] and drilldown section."""
        seed = DRILLDOWN_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("How does X interact with Y?", rounds)

        assert "[REFLECTION_PLACEHOLDER_1]" in skeleton
        assert "### Search Round 1.1 (Drill-down)" in skeleton
        assert "[DRILLDOWN_SUMMARY_PLACEHOLDER_1_1]" in skeleton
        # No ROUND_SUMMARY for L1 that has drilldown
        assert "[ROUND_SUMMARY_PLACEHOLDER_1]" not in skeleton

    def test_skeleton_contains_synthesis_placeholder(self):
        """Skeleton always contains [SYNTHESIS_PLACEHOLDER] and [FINAL_ANSWER_PLACEHOLDER]."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "[SYNTHESIS_PLACEHOLDER]" in skeleton
        assert "[FINAL_ANSWER_PLACEHOLDER]" in skeleton

    def test_skeleton_contains_article_entries(self):
        """Skeleton lists article cite_keys from search results."""
        seed = MINIMAL_JUDGED["judged_results"][0]
        rounds, _ = self.builder.build(seed)
        skeleton = build_search_trace("What is X?", rounds)

        assert "[ref_1]" in skeleton
        assert "[extra_1]" in skeleton


# ---------------------------------------------------------------------------
# TestAssembleContent
# ---------------------------------------------------------------------------

class TestAssembleContent:
    """Tests for SynthesizerEngine._assemble_content()."""

    def setup_method(self):
        config = SynthesizerConfig(mock=True)
        self.engine = SynthesizerEngine(config)
        self.builder = ContextBuilder()

    def _make_skeleton(self, judged_seed: dict, main_query: str) -> str:
        rounds, _ = self.builder.build(judged_seed)
        return build_search_trace(main_query, rounds)

    def test_placeholder_replaced_in_skeleton(self):
        """LLM output with placeholder markers is correctly merged into skeleton."""
        skeleton = self._make_skeleton(
            MINIMAL_JUDGED["judged_results"][0],
            "What is the mechanism of X?",
        )
        llm_output = MOCK_ANALYSIS_RESPONSE
        result = self.engine._assemble_content(skeleton, llm_output)

        # Placeholder should be replaced
        assert "[ROUND_SUMMARY_PLACEHOLDER_1]" not in result
        assert "[SYNTHESIS_PLACEHOLDER]" not in result
        assert "[FINAL_ANSWER_PLACEHOLDER]" not in result

    def test_assembled_content_contains_think_tags(self):
        """Assembled content retains <think> and </think> from skeleton."""
        skeleton = self._make_skeleton(
            MINIMAL_JUDGED["judged_results"][0],
            "What is the mechanism of X?",
        )
        result = self.engine._assemble_content(
            skeleton, MOCK_ANALYSIS_RESPONSE)

        assert "<think>" in result
        assert "</think>" in result

    def test_assembled_content_contains_llm_text(self):
        """Assembled content includes the LLM-generated analytical text."""
        skeleton = self._make_skeleton(
            MINIMAL_JUDGED["judged_results"][0],
            "What is the mechanism of X?",
        )
        result = self.engine._assemble_content(
            skeleton, MOCK_ANALYSIS_RESPONSE)

        assert "From this search:" in result
        assert "Integrating findings" in result

    def test_fallback_when_no_placeholders_in_llm_output(self):
        """If LLM output has no placeholder markers, fallback concatenation is used."""
        skeleton = self._make_skeleton(
            MINIMAL_JUDGED["judged_results"][0],
            "What is the mechanism of X?",
        )
        plain_output = "X activates Y through Z [ref_1]."
        result = self.engine._assemble_content(skeleton, plain_output)

        # Fallback: skeleton content + llm output both present
        assert "I need to answer:" in result
        assert "X activates Y through Z [ref_1]." in result
