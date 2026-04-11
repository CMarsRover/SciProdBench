"""
SynthesizerEngine: Module 06 main engine, orchestrating the full synthesis pipeline.

Processing steps:
  Step 1: ContextBuilder    — build hierarchical search-round context (L1 + L2 tree)
  Step 2: build_search_trace — generate fixed skeleton with PLACEHOLDER markers
  Step 3: build_analysis_prompt — build prompt asking LLM to fill placeholders
  Step 4: LLM generation    — fill in analytical sections
  Step 5: _assemble_content — merge LLM output back into skeleton
  Step 6: CitationValidator — validate citation ID correctness
  Step 7: OutputFormatter   — format and write SFT data
"""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Optional

from .builder import ContextBuilder
from .config import SynthesizerConfig
from .formatter import OutputFormatter
from .prompts import SYSTEM_PROMPT, build_analysis_prompt, build_search_trace
from .validator import CitationValidator

logger = logging.getLogger(__name__)

ENGINE_VERSION = "0.2.0"


# ---------------------------------------------------------------------------
# SynthesizerEngine
# ---------------------------------------------------------------------------

class SynthesizerEngine:
    """Rigorous citation-grounded synthesis agent main engine.

    Usage::

        config = SynthesizerConfig(mock=True)
        engine = SynthesizerEngine(config)

        # dict interface
        result = engine.synthesize(judged_results_dict)

        # file interface
        output_path = engine.synthesize_file(Path("sft_pipeline/sft/paper_id"))
    """

    def __init__(self, config: Optional[SynthesizerConfig] = None) -> None:
        self.config = config or SynthesizerConfig()
        self._builder = ContextBuilder(
            max_articles_per_round=self.config.max_articles_per_round,
            max_abstract_chars=self.config.max_abstract_chars,
            max_context_chars=self.config.max_context_chars,
        )
        self._validator = CitationValidator()
        self._llm = self._build_llm()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def synthesize(self, judged_results: dict) -> dict:
        """Accept a judged_results dict and return a synthesis summary.

        Actual SFT data is written to sft_data.jsonl; report to synthesis_report.json.
        Output directory defaults to current working directory (file interface overrides this).

        Args:
            judged_results: judged_results.json content from Module 05

        Returns:
            Summary dict containing paper_id, stats, entries_meta
        """
        paper_id = judged_results.get("paper_id", "unknown")
        seeds = judged_results.get("judged_results", [])

        logger.info(
            "paper_id=%s | seeds=%d | model=%s | mock=%s",
            paper_id, len(seeds), self.config.llm_model, self.config.mock,
        )

        output_dir = Path(".")
        return self._run(paper_id, seeds, output_dir)

    def synthesize_file(
        self,
        input_dir: Path,
        output_path: Optional[Path] = None,
        report_path: Optional[Path] = None,
    ) -> Path:
        """File-level interface: read judged_results.json, write sft_data.jsonl + synthesis_report.json.

        Args:
            input_dir:   directory containing judged_results.json
            output_path: sft_data.jsonl output path (defaults to input_dir)
            report_path: synthesis_report.json output path (defaults to input_dir)

        Returns:
            Output path of sft_data.jsonl
        """
        input_dir = Path(input_dir)
        judged_results_path = input_dir / "judged_results.json"

        if not judged_results_path.exists():
            raise FileNotFoundError(
                f"judged_results.json not found: {judged_results_path}"
            )

        logger.info("Reading judged_results: %s", judged_results_path)
        judged_results = json.loads(
            judged_results_path.read_text(encoding="utf-8")
        )

        paper_id = judged_results.get("paper_id", "unknown")
        seeds = judged_results.get("judged_results", [])

        if output_path is None:
            output_path = input_dir / self.config.output_filename
        if report_path is None:
            report_path = input_dir / self.config.report_filename

        output_path = Path(output_path)
        report_path = Path(report_path)

        logger.info(
            "paper_id=%s | seeds=%d | output=%s | report=%s",
            paper_id, len(seeds), output_path, report_path,
        )

        self._run(paper_id, seeds, input_dir, output_path, report_path)
        return output_path

    # ------------------------------------------------------------------
    # Internal methods
    # ------------------------------------------------------------------

    def _run(
        self,
        paper_id: str,
        seeds: list[dict],
        output_dir: Path,
        output_path: Optional[Path] = None,
        report_path: Optional[Path] = None,
    ) -> dict:
        """Core processing loop."""
        if output_path is None:
            output_path = output_dir / self.config.output_filename
        if report_path is None:
            report_path = output_dir / self.config.report_filename

        formatter = OutputFormatter(output_path, report_path)
        entries_meta: list[dict] = []

        for seed_idx, seed in enumerate(seeds, 1):
            seed_id = seed.get("seed_id", f"seed_{seed_idx:03d}")
            main_query = seed.get("main_query", "")
            query_style = seed.get("query_style", "")

            logger.info(
                "[%d/%d] Processing seed: %s",
                seed_idx, len(seeds), seed_id,
            )

            meta = self._process_seed(
                paper_id=paper_id,
                seed=seed,
                seed_id=seed_id,
                main_query=main_query,
                query_style=query_style,
                formatter=formatter,
            )
            entries_meta.append(meta)

        # Write report
        formatter.write_report(paper_id, entries_meta)

        # Summary stats
        total = len(entries_meta)
        success = sum(1 for e in entries_meta if e["status"] == "valid")
        invalid = sum(1 for e in entries_meta if e["status"] == "invalid")
        error = sum(1 for e in entries_meta if e["status"] == "error")
        skipped = sum(1 for e in entries_meta if e.get("skipped", False))

        logger.info(
            "Synthesis complete | total=%d | success=%d | invalid=%d | error=%d | skipped=%d",
            total, success, invalid, error, skipped,
        )

        return {
            "paper_id": paper_id,
            "stats": {
                "total_seeds": total,
                "success": success,
                "invalid": invalid,
                "error": error,
                "skipped": skipped,
            },
            "entries_meta": entries_meta,
        }

    def _process_seed(
        self,
        paper_id: str,
        seed: dict,
        seed_id: str,
        main_query: str,
        query_style: str,
        formatter: OutputFormatter,
    ) -> dict:
        """Process a single seed and return metadata dict."""
        # Step 1: Build hierarchical search-round context
        search_rounds, cite_map = self._builder.build(seed)

        if not search_rounds:
            logger.warning(
                "seed %s has no valid search rounds, skipping", seed_id)
            return {
                "seed_id": seed_id,
                "status": "error",
                "error": "no_search_rounds",
                "citations_used_count": 0,
                "search_rounds": 0,
                "invalid_refs": [],
                "skipped": True,
            }

        # Step 2: Generate fixed skeleton (deterministic)
        trace_skeleton = build_search_trace(main_query, search_rounds)

        # Step 3: Build analysis prompt
        analysis_prompt = build_analysis_prompt(main_query, trace_skeleton)

        # Step 4: LLM generates analytical content (with retry)
        llm_output = self._generate_with_retry(analysis_prompt)

        if llm_output is None:
            logger.error(
                "seed %s LLM generation failed, marking as error", seed_id)
            return {
                "seed_id": seed_id,
                "status": "error",
                "error": "llm_generation_failed",
                "citations_used_count": 0,
                "search_rounds": len(search_rounds),
                "invalid_refs": [],
                "skipped": True,
            }

        # Step 5: Assemble full content by merging LLM output into skeleton
        assembled_content = self._assemble_content(trace_skeleton, llm_output)

        # Step 6: Citation validation
        valid_cite_keys = set(cite_map.keys())
        validation_result = self._validator.validate(
            assembled_content, valid_cite_keys)

        # Decide whether to write
        should_write = True
        if validation_result.status == "invalid" and self.config.skip_invalid:
            should_write = False
            logger.info(
                "seed %s citation validation failed (invalid_refs=%s), skip_invalid=True, skipping",
                seed_id, validation_result.invalid_refs,
            )

        # Step 7: Format and write
        entry = formatter.build_entry(
            paper_id=paper_id,
            seed_id=seed_id,
            query_style=query_style,
            main_query=main_query,
            generated_content=assembled_content,
            search_rounds=search_rounds,
            cite_map=cite_map,
            validation_result=validation_result,
        )

        if should_write:
            formatter.write_entry(entry)

        return {
            "seed_id": seed_id,
            "status": validation_result.status,
            "citations_used_count": len(entry["citations_used"]),
            "search_rounds": len(search_rounds),
            "invalid_refs": validation_result.invalid_refs,
            "skipped": not should_write,
        }

    def _assemble_content(self, trace_skeleton: str, llm_output: str) -> str:
        """Merge LLM output (placeholder content) back into the skeleton.

        Strategy A (strict): parse placeholder markers from llm_output and
        replace each placeholder in trace_skeleton with the corresponding content.

        Strategy B (fallback): if parsing fails, directly concatenate
        trace_skeleton + llm_output and log a warning.

        Args:
            trace_skeleton: output of build_search_trace() containing PLACEHOLDER markers
            llm_output:     LLM response containing placeholder markers and their content

        Returns:
            Fully assembled assistant content (<think>...</think> + final answer)
        """
        # --- Strategy A: parse placeholder markers from llm_output ---
        # Pattern: a line containing only [PLACEHOLDER_NAME], followed by content
        # until the next placeholder marker or end of string.
        placeholder_pattern = re.compile(
            r'^\[([A-Z_]+(?:_\d+)*)\]\s*$',
            re.MULTILINE,
        )

        # Find all placeholder markers in the LLM output
        markers = list(placeholder_pattern.finditer(llm_output))

        if not markers:
            # Strategy B: fallback — replace skeleton placeholders with llm_output wholesale
            logger.warning(
                "_assemble_content: LLM output contains no placeholder markers, "
                "falling back to direct concatenation"
            )
            # Remove the [FINAL_ANSWER_PLACEHOLDER] from skeleton and append llm_output
            result = trace_skeleton.replace(
                "[FINAL_ANSWER_PLACEHOLDER]", "").rstrip()
            result = result + "\n\n" + llm_output.strip()
            return result

        # Build a mapping: placeholder_name → content
        placeholder_content: dict[str, str] = {}
        for i, match in enumerate(markers):
            name = match.group(1)
            content_start = match.end()
            content_end = markers[i + 1].start() if i + \
                1 < len(markers) else len(llm_output)
            content = llm_output[content_start:content_end].strip()
            placeholder_content[name] = content

        if not placeholder_content:
            logger.warning(
                "_assemble_content: failed to extract placeholder content, "
                "falling back to direct concatenation"
            )
            result = trace_skeleton.replace(
                "[FINAL_ANSWER_PLACEHOLDER]", "").rstrip()
            result = result + "\n\n" + llm_output.strip()
            return result

        # Replace each placeholder in the skeleton
        result = trace_skeleton
        for name, content in placeholder_content.items():
            placeholder_token = f"[{name}]"
            if placeholder_token in result:
                result = result.replace(placeholder_token, content, 1)
            else:
                logger.debug(
                    "_assemble_content: placeholder %s not found in skeleton", placeholder_token
                )

        # If any placeholders remain unfilled, log a warning
        remaining = placeholder_pattern.findall(result)
        if remaining:
            logger.warning(
                "_assemble_content: unfilled placeholders remain: %s", remaining
            )

        return result

    def _generate_with_retry(self, user_prompt: str) -> Optional[str]:
        """Call LLM with retry logic.

        Returns:
            Generated text, or None on failure
        """
        for attempt in range(self.config.retry_count):
            try:
                result = self._llm.generate(
                    prompt=user_prompt,
                    system_prompt=SYSTEM_PROMPT,
                    temperature=self.config.llm_temperature,
                    max_tokens=self.config.llm_max_tokens,
                )
                return result
            except Exception as exc:
                logger.warning(
                    "LLM generation failed (attempt %d/%d): %s",
                    attempt + 1, self.config.retry_count, exc,
                )
                if attempt < self.config.retry_count - 1:
                    time.sleep(1)

        return None

    def _build_llm(self):
        """Build LLM instance from config."""
        if self.config.mock:
            from sft_pipeline.model_llm.interface import MockLLM
            return MockLLM()

        from sft_pipeline.model_llm.config import LLMConfig
        from sft_pipeline.model_llm.interface import OpenAICompatibleLLM

        llm_config = LLMConfig(
            base_url=self.config.llm_base_url,
            model=self.config.llm_model,
            temperature=self.config.llm_temperature,
            max_tokens=self.config.llm_max_tokens,
            retry_count=self.config.retry_count,
            api_key=self.config.llm_api_key,
            api_key_env=self.config.llm_api_key_env,
        )

        return OpenAICompatibleLLM(config=llm_config)
