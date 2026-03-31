"""
SynthesizerEngine：Module 06 的主引擎，串联所有合成流程。

处理逻辑：
  Step 1：ContextBuilder — 构建搜索轮次上下文
  Step 2：构建英文 Prompt（System + User）
  Step 3：LLM 生成结构化 CoT + 最终回答
  Step 4：CitationValidator — 验证引用 ID 有效性
  Step 5：OutputFormatter — 格式化并写出 SFT 数据
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

from .builder import ContextBuilder
from .config import SynthesizerConfig
from .formatter import OutputFormatter
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .validator import CitationValidator

logger = logging.getLogger(__name__)

ENGINE_VERSION = "0.1.0"


# ---------------------------------------------------------------------------
# SynthesizerEngine
# ---------------------------------------------------------------------------

class SynthesizerEngine:
    """严谨溯源合成智能体主引擎。

    Usage::

        config = SynthesizerConfig(mock=True)
        engine = SynthesizerEngine(config)

        # 字典接口
        result = engine.synthesize(judged_results_dict)

        # 文件接口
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
    # 公开接口
    # ------------------------------------------------------------------

    def synthesize(self, judged_results: dict) -> dict:
        """接收 judged_results dict，返回合成统计摘要。

        实际 SFT 数据写入 sft_data.jsonl，报告写入 synthesis_report.json。
        输出目录默认为当前工作目录（文件接口会覆盖此行为）。

        Args:
            judged_results: Module 05 输出的 judged_results.json 内容

        Returns:
            包含 paper_id、stats、entries_meta 的摘要字典
        """
        paper_id = judged_results.get("paper_id", "unknown")
        seeds = judged_results.get("judged_results", [])

        logger.info(
            "paper_id=%s | seeds=%d | model=%s | mock=%s",
            paper_id, len(seeds), self.config.llm_model, self.config.mock,
        )

        # 使用临时目录（文件接口会传入正确路径）
        output_dir = Path(".")
        return self._run(paper_id, seeds, output_dir)

    def synthesize_file(
        self,
        input_dir: Path,
        output_path: Optional[Path] = None,
        report_path: Optional[Path] = None,
    ) -> Path:
        """文件级接口：读取 judged_results.json，写出 sft_data.jsonl + synthesis_report.json。

        Args:
            input_dir:   包含 judged_results.json 的目录
            output_path: sft_data.jsonl 输出路径（默认写到 input_dir）
            report_path: synthesis_report.json 输出路径（默认写到 input_dir）

        Returns:
            sft_data.jsonl 的输出路径
        """
        input_dir = Path(input_dir)
        judged_results_path = input_dir / "judged_results.json"

        if not judged_results_path.exists():
            raise FileNotFoundError(
                f"judged_results.json 不存在：{judged_results_path}"
            )

        logger.info("读取 judged_results: %s", judged_results_path)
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
    # 内部方法
    # ------------------------------------------------------------------

    def _run(
        self,
        paper_id: str,
        seeds: list[dict],
        output_dir: Path,
        output_path: Optional[Path] = None,
        report_path: Optional[Path] = None,
    ) -> dict:
        """核心处理循环。"""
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
                "[%d/%d] 处理 seed: %s",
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

        # 写出报告
        formatter.write_report(paper_id, entries_meta)

        # 统计摘要
        total = len(entries_meta)
        success = sum(1 for e in entries_meta if e["status"] == "valid")
        invalid = sum(1 for e in entries_meta if e["status"] == "invalid")
        error = sum(1 for e in entries_meta if e["status"] == "error")
        skipped = sum(1 for e in entries_meta if e.get("skipped", False))

        logger.info(
            "合成完成 | total=%d | success=%d | invalid=%d | error=%d | skipped=%d",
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
        """处理单个 seed，返回元数据字典。"""
        # Step 1：构建搜索轮次上下文
        search_rounds, cite_map = self._builder.build(seed)

        if not search_rounds:
            logger.warning("seed %s 无有效搜索轮次，跳过", seed_id)
            return {
                "seed_id": seed_id,
                "status": "error",
                "error": "no_search_rounds",
                "citations_used_count": 0,
                "search_rounds": 0,
                "invalid_refs": [],
                "skipped": True,
            }

        # Step 2：构建 Prompt
        user_prompt = build_user_prompt(main_query, search_rounds)

        # Step 3：LLM 生成（带重试）
        generated_content = self._generate_with_retry(user_prompt)

        if generated_content is None:
            logger.error("seed %s LLM 生成失败，标记 error", seed_id)
            return {
                "seed_id": seed_id,
                "status": "error",
                "error": "llm_generation_failed",
                "citations_used_count": 0,
                "search_rounds": len(search_rounds),
                "invalid_refs": [],
                "skipped": True,
            }

        # Step 4：引用验证
        valid_cite_keys = set(cite_map.keys())
        validation_result = self._validator.validate(
            generated_content, valid_cite_keys)

        # 决定是否写入
        should_write = True
        if validation_result.status == "invalid" and self.config.skip_invalid:
            should_write = False
            logger.info(
                "seed %s 引用验证失败（invalid_refs=%s），skip_invalid=True，跳过写入",
                seed_id, validation_result.invalid_refs,
            )

        # Step 5：格式化并写出
        entry = formatter.build_entry(
            paper_id=paper_id,
            seed_id=seed_id,
            query_style=query_style,
            main_query=main_query,
            generated_content=generated_content,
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

    def _generate_with_retry(self, user_prompt: str) -> Optional[str]:
        """调用 LLM 生成，带重试逻辑。

        Returns:
            生成的文本，失败时返回 None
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
                    "LLM 生成失败 (attempt %d/%d): %s",
                    attempt + 1, self.config.retry_count, exc,
                )
                if attempt < self.config.retry_count - 1:
                    time.sleep(1)

        return None

    def _build_llm(self):
        """根据配置构建 LLM 实例。

        优先使用 SynthesizerConfig 中的非空值；
        若为空，则回退到 sft_pipeline/model_llm/config.py 中的默认值。
        """
        if self.config.mock:
            from sft_pipeline.model_llm.interface import MockLLM
            return MockLLM()

        from sft_pipeline.model_llm.config import LLMConfig
        from sft_pipeline.model_llm.interface import OpenAICompatibleLLM

        # 先用 LLMConfig 默认值构造基础配置
        llm_config = LLMConfig(
            model=self.config.llm_model,
            temperature=self.config.llm_temperature,
            max_tokens=self.config.llm_max_tokens,
            retry_count=self.config.retry_count,
            api_key_env=self.config.llm_api_key_env,
        )
        # 只在 SynthesizerConfig 中有非空值时才覆盖，避免空字符串覆盖默认值
        if self.config.llm_base_url:
            llm_config.base_url = self.config.llm_base_url
        if self.config.llm_api_key:
            llm_config.api_key = self.config.llm_api_key

        return OpenAICompatibleLLM(config=llm_config)
