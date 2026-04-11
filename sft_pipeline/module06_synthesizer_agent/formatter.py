"""
OutputFormatter：将合成结果格式化为 SFT 训练数据并写入 JSONL 文件。

职责：
  - 从 LLM 生成文本中提取实际被引用的 cite_key 列表
  - 构建 citations_used（只包含被实际引用的文章）
  - 组装最终 SFT 数据条目
  - 写入 sft_data.jsonl（追加模式）
  - 生成 synthesis_report.json
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .builder import ArticleEntry, SearchRound
from .validator import ValidationResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# OutputFormatter
# ---------------------------------------------------------------------------

class OutputFormatter:
    """格式化并写出 SFT 数据。

    Usage::

        formatter = OutputFormatter(output_path, report_path)
        entry = formatter.build_entry(
            paper_id, seed_id, query_style, main_query,
            generated_content, search_rounds, cite_map, validation_result
        )
        formatter.write_entry(entry)
        formatter.write_report(paper_id, entries_meta)
    """

    def __init__(
        self,
        output_path: Path,
        report_path: Path,
    ) -> None:
        self.output_path = Path(output_path)
        self.report_path = Path(report_path)
        # 确保父目录存在
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        # 每次初始化时清空输出文件，避免追加到旧数据
        self.output_path.write_text("", encoding="utf-8")

    def build_entry(
        self,
        paper_id: str,
        seed_id: str,
        query_style: str,
        main_query: str,
        generated_content: str,
        search_rounds: list[SearchRound],
        cite_map: dict[str, ArticleEntry],
        validation_result: ValidationResult,
    ) -> dict:
        """构建单条 SFT 数据条目。

        Args:
            paper_id:           论文 ID
            seed_id:            seed ID
            query_style:        查询风格（如 "comprehensive_review"）
            main_query:         用户问题
            generated_content:  LLM 生成的完整文本（含 <think> 标签）
            search_rounds:      搜索轮次列表
            cite_map:           cite_key → ArticleEntry 的全局映射
            validation_result:  引用验证结果

        Returns:
            符合 sft_data.jsonl schema 的字典
        """
        entry_id = f"{paper_id}_{seed_id}"

        # 构建 citations_used（只包含被实际引用的文章）
        citations_used = self._build_citations_used(
            validation_result.found_cite_keys, cite_map
        )

        return {
            "id": entry_id,
            "paper_id": paper_id,
            "seed_id": seed_id,
            "query_style": query_style,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "messages": [
                {
                    "role": "user",
                    "content": main_query,
                },
                {
                    "role": "assistant",
                    "content": generated_content,
                },
            ],
            "citations_used": citations_used,
            "search_rounds_count": len(search_rounds),
            "validation": validation_result.to_dict(),
        }

    def write_entry(self, entry: dict) -> None:
        """将单条 SFT 数据追加写入 JSONL 文件。

        Args:
            entry: build_entry 返回的字典
        """
        with self.output_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        logger.debug("写入 SFT 条目：%s → %s", entry["id"], self.output_path)

    def write_report(
        self,
        paper_id: str,
        entries_meta: list[dict],
    ) -> None:
        """生成并写出 synthesis_report.json。

        Args:
            paper_id:     论文 ID
            entries_meta: 每条 seed 的处理元数据列表，每项包含：
                          seed_id, status, citations_used_count,
                          search_rounds, invalid_refs
        """
        total_seeds = len(entries_meta)
        success = sum(1 for e in entries_meta if e["status"] == "valid")
        invalid = sum(1 for e in entries_meta if e["status"] == "invalid")
        error = sum(1 for e in entries_meta if e["status"] == "error")
        skipped = sum(1 for e in entries_meta if e.get("skipped", False))

        total_citations = sum(
            e.get("citations_used_count", 0) for e in entries_meta
        )
        total_rounds = sum(
            e.get("search_rounds", 0) for e in entries_meta
        )
        written_count = total_seeds - skipped

        avg_citations = (
            total_citations / written_count if written_count > 0 else 0.0
        )
        avg_rounds = (
            total_rounds / written_count if written_count > 0 else 0.0
        )

        report = {
            "paper_id": paper_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stats": {
                "total_seeds": total_seeds,
                "success": success,
                "invalid": invalid,
                "error": error,
                "skipped": skipped,
                "total_citations_used": total_citations,
                "avg_citations_per_entry": round(avg_citations, 1),
                "avg_search_rounds_per_entry": round(avg_rounds, 1),
            },
            "entries": entries_meta,
        }

        self.report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("合成报告已写出：%s", self.report_path)

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _build_citations_used(
        self,
        found_cite_keys: set[str],
        cite_map: dict[str, ArticleEntry],
    ) -> list[dict]:
        """构建 citations_used 列表（只包含被实际引用的文章）。

        按 cite_key 排序（ref_* 在前，extra_* 在后）。
        """
        citations: list[dict] = []

        # 分离 ref 和 extra
        ref_keys = sorted(
            k for k in found_cite_keys if k.startswith("ref_")
        )
        extra_keys_unsorted = [
            k for k in found_cite_keys if k.startswith("extra_")]
        extra_keys = sorted(
            extra_keys_unsorted,
            key=lambda x: int(x.split("_")[1]) if x.split("_")[
                1].isdigit() else 0,
        )

        for key in ref_keys + extra_keys:
            entry = cite_map.get(key)
            if entry is None:
                # 无效引用，跳过（已在 ValidationResult 中记录）
                continue

            item: dict = {
                "cite_key": entry.cite_key,
                "title": entry.title,
                "source": entry.source,
            }
            if entry.ref_id:
                item["ref_id"] = entry.ref_id
            if entry.doi:
                item["doi"] = entry.doi
            if entry.url:
                item["url"] = entry.url

            citations.append(item)

        return citations
