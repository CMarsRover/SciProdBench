"""ConfidenceEngine 主类 — 串联评分、聚合、标签、EU关联分析。"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path

from .config import EngineConfig
from .eu_analyzer import EUAssociationAnalyzer
from .labeler import Labeler
from .scorers import (
    AuthorityScorer,
    BaseScorer,
    CitationTypeScorer,
    CooccurrenceScorer,
    EUConfidenceScorer,
    IndegreeScorer,
)


class ConfidenceEngine:
    """图谱分析与置信度引擎主入口。

    主流程：解析 → 评分 → 聚合 → 标签 → EU关联 → 组装输出
    """

    def __init__(
        self,
        config: EngineConfig | None = None,
        authority_data: dict[str, float] | None = None,
    ):
        self.config = config or EngineConfig()

        # 初始化各维度评分器
        self._scorers: dict[str, BaseScorer] = {
            "indegree": IndegreeScorer(),
            "cooccurrence": CooccurrenceScorer(),
            "citation_type": CitationTypeScorer(self.config),
            "eu_confidence": EUConfidenceScorer(),
            "authority": AuthorityScorer(authority_data),
        }

        self._labeler = Labeler(self.config.core_threshold)
        self._eu_analyzer = EUAssociationAnalyzer()

    # ── 公开接口 ────────────────────────────────────────────

    def enrich(self, bundle: dict) -> dict:
        """接收 anchor_bundle dict，返回 enriched_bundle dict。

        不修改原始 bundle，返回深拷贝后的增强版本。
        """
        result = copy.deepcopy(bundle)

        refs = result.get("references", [])
        alignments = result.get("alignments", [])
        eu_nodes = result.get("eu_nodes", [])

        # Step 1: 各维度独立评分
        all_scores = self._compute_all_scores(refs, alignments, eu_nodes)

        # Step 2: 构建 aligned_eu_map
        aligned_eu_map = self._build_aligned_eu_map(alignments)

        # Step 3: 聚合综合权重
        composite_weights = self._aggregate_weights(refs, all_scores)

        # Step 4: 打标签
        labels = self._labeler.label_all(composite_weights, aligned_eu_map)

        # Step 5: 构建 ref_types
        ref_types = {ref["ref_id"]: ref.get(
            "citation_type", "supportive") for ref in refs}

        # Step 6: EU 关联分析
        eu_associations = self._eu_analyzer.analyze(
            alignments, eu_nodes, composite_weights, ref_types,
        )

        # Step 7: 写入扩展字段到 references
        for ref in refs:
            rid = ref["ref_id"]
            ref["composite_weight"] = round(composite_weights.get(rid, 0.0), 4)
            ref["label"] = labels.get(rid, Labeler.OPTIONAL_ENHANCE)
            ref["weight_components"] = {
                f"{dim}_score": (
                    round(scores[rid], 4) if scores.get(
                        rid) is not None else None
                )
                for dim, scores in all_scores.items()
            }
            ref["aligned_eu_ids"] = aligned_eu_map.get(rid, [])

        # Step 8: 写入顶层字段
        result["schema_version"] = "0.2.0"
        result["eu_associations"] = eu_associations
        result["enrichment_meta"] = self._build_meta(
            refs, labels, eu_associations)

        return result

    def enrich_file(
        self,
        input_path: str | Path,
        output_path: str | Path | None = None,
    ) -> Path:
        """文件级接口：读取 anchor_bundle.json，写出 enriched_bundle.json。

        Args:
            input_path: anchor_bundle.json 的路径
            output_path: 输出路径，默认写入同目录下 enriched_bundle.json

        Returns:
            输出文件的 Path
        """
        input_path = Path(input_path)
        if output_path is None:
            output_path = input_path.parent / "enriched_bundle.json"
        else:
            output_path = Path(output_path)

        with open(input_path, "r", encoding="utf-8") as f:
            bundle = json.load(f)

        enriched = self.enrich(bundle)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(enriched, f, ensure_ascii=False, indent=2)

        return output_path

    # ── 内部方法 ────────────────────────────────────────────

    def _compute_all_scores(
        self,
        refs: list[dict],
        alignments: list[dict],
        eu_nodes: list[dict],
    ) -> dict[str, dict[str, float | None]]:
        """对每个维度执行评分，返回 {dim: {ref_id: score}}。"""
        return {
            dim: scorer.score_all(refs, alignments, eu_nodes)
            for dim, scorer in self._scorers.items()
        }

    def _aggregate_weights(
        self,
        refs: list[dict],
        all_scores: dict[str, dict[str, float | None]],
    ) -> dict[str, float]:
        """聚合各维度评分为综合权重。

        当某维度分数为 None 时，其权重自动重分配给其余维度。
        """
        config_weights = self.config.weight_dict()
        composite: dict[str, float] = {}

        for ref in refs:
            rid = ref["ref_id"]

            # 收集当前引用的有效维度
            active: dict[str, float] = {}
            for dim, w in config_weights.items():
                score = all_scores[dim].get(rid)
                if score is not None:
                    active[dim] = w

            # 归一化权重
            total_w = sum(active.values()) if active else 1.0
            if total_w == 0:
                total_w = 1.0

            # 加权求和
            weighted_sum = 0.0
            for dim, w in active.items():
                score = all_scores[dim][rid]
                weighted_sum += (w / total_w) * score

            composite[rid] = min(max(weighted_sum, 0.0), 1.0)

        return composite

    @staticmethod
    def _build_aligned_eu_map(alignments: list[dict]) -> dict[str, list[str]]:
        """构建 {ref_id: [eu_id, ...]} 映射。"""
        result: dict[str, list[str]] = {}
        for alignment in alignments:
            rid = alignment["ref_id"]
            eu_ids: list[str] = []
            cognitive_nodes = alignment.get("cognitive_nodes", {})
            for _dim, entries in cognitive_nodes.items():
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    local_id = entry.get("local_id", "")
                    if local_id and local_id not in eu_ids:
                        eu_ids.append(local_id)
            result[rid] = eu_ids
        return result

    def _build_meta(
        self,
        refs: list[dict],
        labels: dict[str, str],
        eu_associations: list[dict],
    ) -> dict:
        """构建 enrichment_meta 顶层字段。"""
        core_count = sum(
            1 for lbl in labels.values() if lbl == Labeler.CORE_MUST_FIND
        )
        optional_count = len(labels) - core_count

        weights = [
            ref.get("composite_weight", 0.0) for ref in refs
        ]
        avg_weight = sum(weights) / len(weights) if weights else 0.0

        return {
            "engine_version": self.config.engine_version,
            "enriched_at": datetime.now(timezone.utc).isoformat(),
            "config": self.config.to_dict(),
            "stats": {
                "total_refs": len(refs),
                "core_must_find_count": core_count,
                "optional_enhance_count": optional_count,
                "avg_composite_weight": round(avg_weight, 4),
                "eu_associations_count": len(eu_associations),
            },
        }
