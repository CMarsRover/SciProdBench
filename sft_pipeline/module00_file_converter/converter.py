"""
converter.py – FileConverter 主类。

职责：
  1. 根据 paper_id 定位三个源文件
  2. 读取并解析 JSON
  3. 合并为 AnchorBundle
  4. 调用 Validator 校验
  5. 写出 anchor_bundle.json + convert_report.json
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sft_pipeline.module00_file_converter.schema import (
    SCHEMA_VERSION,
    Alignment,
    AnchorBundle,
    AnchorMeta,
    CognitiveNodeAlignment,
    ConvertReport,
    EUNode,
    Reference,
)
from sft_pipeline.module00_file_converter.validator import (
    CrossRefValidator,
    FieldValidator,
    ValidationError,
)

logger = logging.getLogger(__name__)


class FileConverter:
    """
    将 output_align/ 和 output_graphs/ 的三类文件
    合并为统一的 AnchorBundle。

    Parameters
    ----------
    base_dir : Path
        项目根目录（包含 output_align/ 和 output_graphs/）。
    """

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.align_root = self.base_dir / "output_align"
        self.graph_root = self.base_dir / "output_graphs"

    # ── 公共 API ──────────────────────────────────────────────

    def convert_single(self, paper_id: str) -> Tuple[AnchorBundle, ConvertReport]:
        """
        转换单篇论文。

        Returns
        -------
        (AnchorBundle, ConvertReport)

        Raises
        ------
        FileNotFoundError  如果任一源文件缺失。
        ValidationError    如果 paper_id 不一致等致命错误。
        """
        report = ConvertReport(paper_id=paper_id)
        now = datetime.now(timezone.utc).isoformat()
        report.converted_at = now

        # 1. 定位文件
        paths = self._resolve_paths(paper_id)

        # 2. 读取
        align_data = self._load_json(paths["align_file"])
        eu_data = self._load_json(paths["eu_file"])
        graph_data = self._load_json(paths["graph_file"])

        # 3. 合并
        bundle = self._merge(paper_id, align_data, eu_data, graph_data, paths)
        bundle.created_at = now

        # 4. 校验
        self._validate(bundle, report)

        # 5. 统计
        report.stats = {
            "eu_nodes_count": len(bundle.eu_nodes),
            "references_count": len(bundle.references),
            "alignments_count": len(bundle.alignments),
        }

        return bundle, report

    def save(
        self,
        bundle: AnchorBundle,
        report: ConvertReport,
        out_dir: Path,
    ) -> Path:
        """
        将 AnchorBundle 和 ConvertReport 写入 out_dir/{paper_id}/。

        Returns
        -------
        Path  bundle 的输出路径。
        """
        paper_dir = Path(out_dir) / bundle.paper_id
        paper_dir.mkdir(parents=True, exist_ok=True)

        bundle_path = bundle.save(paper_dir / "anchor_bundle.json")
        report.save(paper_dir / "convert_report.json")

        return bundle_path

    def run(self, paper_id: str, out_dir: Path) -> Tuple[str, ConvertReport]:
        """
        一站式接口：convert + validate + save。

        Returns
        -------
        (status, ConvertReport)
            status 为 "OK" | "WARNING" | "SKIPPED" | "ERROR"
        """
        try:
            bundle, report = self.convert_single(paper_id)
            self.save(bundle, report, out_dir)
            return report.status, report
        except FileNotFoundError as e:
            report = ConvertReport(
                paper_id=paper_id,
                status="SKIPPED",
                errors=[str(e)],
                converted_at=datetime.now(timezone.utc).isoformat(),
            )
            return "SKIPPED", report
        except ValidationError as e:
            report = ConvertReport(
                paper_id=paper_id,
                status="ERROR",
                errors=[str(e)],
                converted_at=datetime.now(timezone.utc).isoformat(),
            )
            return "ERROR", report

    # ── 文件发现 ──────────────────────────────────────────────

    def _resolve_paths(self, paper_id: str) -> Dict[str, Path]:
        align_file = (
            self.align_root / paper_id / "vlm"
            / f"{paper_id}_cognitive_nodes_aligned_llm.json"
        )
        eu_file = (
            self.align_root / paper_id / "vlm"
            / f"{paper_id}_epistemic_units_corrected.json"
        )
        graph_file = (
            self.graph_root / paper_id
            / f"{paper_id}_v2_graph_Final.json"
        )

        missing = []
        for label, p in [
            ("align_file", align_file),
            ("eu_file", eu_file),
            ("graph_file", graph_file),
        ]:
            if not p.exists():
                missing.append(f"{label}: {p}")

        if missing:
            raise FileNotFoundError(
                f"Missing source file(s) for '{paper_id}': "
                + "; ".join(missing)
            )

        return {
            "align_file": align_file,
            "eu_file": eu_file,
            "graph_file": graph_file,
        }

    def discover_paper_ids(self) -> List[str]:
        """
        扫描 output_align/ 下所有子目录名，作为候选 paper_id 列表。
        """
        if not self.align_root.exists():
            logger.warning("output_align directory not found: %s", self.align_root)
            return []
        return sorted(
            d.name for d in self.align_root.iterdir() if d.is_dir()
        )

    # ── JSON 读取 ─────────────────────────────────────────────

    @staticmethod
    def _load_json(path: Path) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # ── 合并逻辑 ──────────────────────────────────────────────

    def _merge(
        self,
        paper_id: str,
        align_data: dict,
        eu_data: dict,
        graph_data: dict,
        paths: Dict[str, Path],
    ) -> AnchorBundle:
        """将三个源文件合并为一个 AnchorBundle。"""

        # -- paper_id 一致性检查 --
        align_pid = align_data.get("paper_id", "")
        eu_pid = eu_data.get("paper_id", "")
        # graph anchor.paper_id 通常是 "anchor"，不做一致性约束

        if align_pid and eu_pid and align_pid != eu_pid:
            raise ValidationError(
                f"paper_id mismatch: align='{align_pid}', eu='{eu_pid}'"
            )

        # -- anchor 元信息 --
        anchor_raw = graph_data.get("anchor", {})
        authors_raw = anchor_raw.get("authors", [])
        authors = [
            a.get("name", "") if isinstance(a, dict) else str(a)
            for a in authors_raw
        ]
        anchor = AnchorMeta(
            paper_id=paper_id,
            title=anchor_raw.get("title", ""),
            authors=authors,
            doi=anchor_raw.get("doi"),
            abstract=anchor_raw.get("abstract"),
        )

        # -- eu_nodes --
        eu_nodes = self._parse_eu_nodes(eu_data)

        # -- references --
        references = self._parse_references(graph_data)

        # -- alignments --
        alignments = self._parse_alignments(align_data)

        # -- source_files --
        source_files = {k: str(v) for k, v in paths.items()}

        return AnchorBundle(
            schema_version=SCHEMA_VERSION,
            paper_id=paper_id,
            source_files=source_files,
            anchor=anchor,
            eu_nodes=eu_nodes,
            references=references,
            alignments=alignments,
        )

    # ── 子解析器 ──────────────────────────────────────────────

    @staticmethod
    def _parse_eu_nodes(eu_data: dict) -> List[EUNode]:
        nodes: List[EUNode] = []
        for unit in eu_data.get("units", []):
            props = unit.get("properties", {})
            nodes.append(EUNode(
                node_id=props.get("local_id", ""),
                labels=unit.get("labels", []),
                dimension=props.get("dimension", ""),
                text=props.get("text", ""),
                source_section=props.get("source_section", ""),
                search_queries=props.get("search_queries", {}),
                status=props.get("status", ""),
                confidence=float(props.get("confidence", 0.0)),
                indegree=int(props.get("indegree", 0)),
            ))
        return nodes

    @staticmethod
    def _parse_references(graph_data: dict) -> List[Reference]:
        refs: List[Reference] = []
        for item in graph_data.get("references", []):
            paper = item.get("paper", {})
            authors_raw = paper.get("authors", [])
            authors = [
                a.get("name", "") if isinstance(a, dict) else str(a)
                for a in authors_raw
            ]
            refs.append(Reference(
                ref_id=paper.get("paper_id", ""),
                ref_num=item.get("ref_num", 0),
                raw_text=item.get("raw_text", ""),
                doi=paper.get("doi"),
                title=paper.get("title", ""),
                authors=authors,
                year=paper.get("year"),
                venue=paper.get("venue"),
                abstract=paper.get("abstract"),
                citation_type=paper.get("citation_type"),
                citation_type_confidence=paper.get("citation_type_confidence"),
                citation_type_reasoning=paper.get("citation_type_reasoning"),
                citation_context=paper.get("citation_context"),
            ))
        return refs

    @staticmethod
    def _parse_alignments(align_data: dict) -> List[Alignment]:
        alignments: List[Alignment] = []
        for item in align_data.get("alignments", []):
            cn_raw = item.get("cognitive_nodes", {})
            cn_parsed: Dict[str, List[CognitiveNodeAlignment]] = {}
            for dim, entries in cn_raw.items():
                cn_parsed[dim] = [
                    CognitiveNodeAlignment(
                        local_id=e.get("local_id", ""),
                        anchor_text=e.get("anchor_text", ""),
                        confidence=float(e.get("confidence", 0.0)),
                    )
                    for e in entries
                ]
            alignments.append(Alignment(
                ref_id=item.get("ref_id", ""),
                citation_type=item.get("citation_type", ""),
                cognitive_nodes=cn_parsed,
                alignment_reasoning=item.get("alignment_reasoning", ""),
                alignment_source=item.get("alignment_source", ""),
            ))
        return alignments

    # ── 校验调度 ──────────────────────────────────────────────

    @staticmethod
    def _validate(bundle: AnchorBundle, report: ConvertReport):
        """运行两级校验，将结果收集到 report 中。"""

        # 1. 字段完整性
        fv = FieldValidator(bundle)
        f_warnings, f_errors = fv.run()
        report.warnings.extend(f_warnings)
        report.errors.extend(f_errors)

        if f_errors:
            report.status = "ERROR"
            bundle.convert_status = "ERROR"
            raise ValidationError(
                "Field validation failed: " + "; ".join(f_errors)
            )

        # 2. 交叉引用
        cv = CrossRefValidator(bundle)
        c_warnings = cv.run()
        report.warnings.extend(c_warnings)

        if report.warnings:
            report.status = "WARNING"
            bundle.convert_status = "WARNING"
        else:
            report.status = "OK"
            bundle.convert_status = "OK"
