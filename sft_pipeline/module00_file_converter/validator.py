"""
validator.py – 字段完整性 + 交叉引用一致性校验。

校验分两级：
  1. FieldValidator  – 单文件字段完整性
  2. CrossRefValidator – 跨文件引用一致性
"""

from __future__ import annotations

import logging
from typing import List, Tuple

from sft_pipeline.module00_file_converter.schema import AnchorBundle

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """不可恢复的校验错误（致命）。"""


# ────────────────────────────────────────────────────────────────
# 字段完整性校验
# ────────────────────────────────────────────────────────────────

class FieldValidator:
    """检查 AnchorBundle 内各字段的完整性。"""

    def __init__(self, bundle: AnchorBundle):
        self.bundle = bundle
        self.warnings: List[str] = []
        self.errors: List[str] = []

    def run(self) -> Tuple[List[str], List[str]]:
        """执行全部字段级检查，返回 (warnings, errors)。"""
        self._check_paper_id()
        self._check_eu_nodes()
        self._check_references()
        self._check_alignments()
        self._clamp_confidence()
        return self.warnings, self.errors

    # ── 各项检查 ──────────────────────────────────────────────

    def _check_paper_id(self):
        if not self.bundle.paper_id:
            self.errors.append("paper_id is empty")

    def _check_eu_nodes(self):
        if not self.bundle.eu_nodes:
            self.warnings.append("eu_nodes list is empty")

    def _check_references(self):
        if not self.bundle.references:
            self.warnings.append("references list is empty")

    def _check_alignments(self):
        if not self.bundle.alignments:
            self.warnings.append("alignments list is empty")

    def _clamp_confidence(self):
        """将 confidence 修剪到 [0.0, 1.0] 范围。"""
        clamped = 0
        for eu in self.bundle.eu_nodes:
            if eu.confidence < 0.0:
                eu.confidence = 0.0
                clamped += 1
            elif eu.confidence > 1.0:
                eu.confidence = 1.0
                clamped += 1
        if clamped:
            self.warnings.append(
                f"{clamped} eu_node(s) had confidence clamped to [0.0, 1.0]"
            )


# ────────────────────────────────────────────────────────────────
# 交叉引用一致性校验
# ────────────────────────────────────────────────────────────────

class CrossRefValidator:
    """检查 alignment 中的 ref_id / cognitive_node_id 是否在对应列表中存在。"""

    def __init__(self, bundle: AnchorBundle):
        self.bundle = bundle
        self.warnings: List[str] = []

    def run(self) -> List[str]:
        """执行交叉引用检查，返回 warnings；同时原地移除无效记录。"""
        self._check_alignment_ref_ids()
        self._check_alignment_node_ids()
        return self.warnings

    # ── ref_id 存在性 ─────────────────────────────────────────

    def _check_alignment_ref_ids(self):
        valid_refs = self.bundle.ref_ids()
        before = len(self.bundle.alignments)
        self.bundle.alignments = [
            a for a in self.bundle.alignments if a.ref_id in valid_refs
        ]
        dropped = before - len(self.bundle.alignments)
        if dropped:
            self.warnings.append(
                f"{dropped} alignment(s) with unknown ref_id were dropped"
            )

    # ── cognitive_node_id 存在性 ──────────────────────────────

    def _check_alignment_node_ids(self):
        valid_nodes = self.bundle.eu_node_ids()
        total_dropped = 0
        for alignment in self.bundle.alignments:
            for dim, items in alignment.cognitive_nodes.items():
                before = len(items)
                alignment.cognitive_nodes[dim] = [
                    it for it in items if it.local_id in valid_nodes
                ]
                total_dropped += before - len(alignment.cognitive_nodes[dim])
        if total_dropped:
            self.warnings.append(
                f"{total_dropped} cognitive_node reference(s) with unknown node_id were dropped"
            )
