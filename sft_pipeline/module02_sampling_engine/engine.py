"""SamplingEngine — 采样引擎主类。

串联所有采样器 → 去重合并 → 质量校验 → 组装输出。
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import SamplingConfig, determine_granularity
from .dedup import SeedDeduplicator
from .samplers import ALL_SAMPLERS, BaseSampler

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "0.3.0"


class SamplingEngine:
    """Module 02 主入口。"""

    def __init__(self, config: SamplingConfig | None = None):
        self.config = config or SamplingConfig()
        self._samplers = self._register_samplers()
        self._dedup = SeedDeduplicator(threshold=self.config.dedup_threshold)

    # ── 公共接口 ─────────────────────────────────────────────

    def sample(self, enriched_bundle: dict) -> dict:
        """接收 enriched_bundle dict，返回 sample_plan dict。"""
        eu_nodes = enriched_bundle.get("eu_nodes", [])
        references = enriched_bundle.get("references", [])
        eu_associations = enriched_bundle.get("eu_associations", [])

        # 1. 各策略采样
        all_raw_seeds: list[dict] = []
        strategy_counts_pre: dict[str, int] = {}

        for sampler in self._samplers:
            raw = sampler.sample(eu_nodes, references,
                                 eu_associations, self.config)
            strategy_counts_pre[sampler.strategy_id] = len(raw)
            all_raw_seeds.extend(raw)
            logger.info(
                "策略 %s 产出 %d 个原始种子", sampler.strategy_id, len(raw),
            )

        pre_dedup_count = len(all_raw_seeds)

        # 2. 去重合并
        deduped = self._dedup.deduplicate(all_raw_seeds)
        logger.info(
            "去重: %d → %d 个种子 (合并 %d)",
            pre_dedup_count, len(deduped), pre_dedup_count - len(deduped),
        )

        # 3. 组装完整种子
        eu_idx = {eu["node_id"]: eu for eu in eu_nodes}
        ref_idx = {ref["ref_id"]: ref for ref in references}

        assembled_seeds: list[dict] = []
        for i, raw in enumerate(deduped, start=1):
            seed = self._assemble_seed(raw, eu_idx, ref_idx, seed_num=i)
            assembled_seeds.append(seed)

        # 4. 质量校验
        for seed in assembled_seeds:
            seed["quality_flag"] = self._validate_seed(seed)

        # 5. 全局裁剪（按质量分保留 top-N）
        total_eu = len(eu_nodes)
        total_dim = len({eu.get("dimension", "") for eu in eu_nodes})
        final_seeds = self._trim_seeds(assembled_seeds, total_eu, total_dim)
        logger.info(
            "全局裁剪: %d → %d 个种子 (max_total_seeds=%s)",
            len(assembled_seeds), len(final_seeds),
            self.config.max_total_seeds,
        )

        # 重新编号 seed_id
        for i, seed in enumerate(final_seeds, start=1):
            seed["seed_id"] = f"seed_{i:03d}"

        # 6. 统计
        strategy_counts_final = self._count_strategies(final_seeds)

        sample_plan = {
            "schema_version": SCHEMA_VERSION,
            "paper_id": enriched_bundle.get("paper_id", ""),
            "source_file": "enriched_bundle.json",
            "sampled_at": datetime.now(timezone.utc).isoformat(),
            "sampling_meta": {
                "engine_version": self.config.engine_version,
                "config": self._config_to_dict(),
                "stats": {
                    "total_seeds": len(final_seeds),
                    "seeds_by_strategy": strategy_counts_final,
                    "pre_dedup_count": pre_dedup_count,
                    "dedup_merged_count": pre_dedup_count - len(final_seeds),
                    "avg_eu_per_seed": (
                        round(sum(s["seed_stats"]["eu_count"]
                              for s in final_seeds) / len(final_seeds), 1)
                        if final_seeds else 0
                    ),
                    "avg_ref_per_seed": (
                        round(sum(s["seed_stats"]["ref_count"]
                              for s in final_seeds) / len(final_seeds), 1)
                        if final_seeds else 0
                    ),
                },
            },
            "seeds": final_seeds,
        }

        return sample_plan

    def sample_file(
        self,
        input_path: Path | str,
        output_path: Path | str | None = None,
    ) -> Path:
        """文件级接口：读取 enriched_bundle.json，写出 sample_plan.json。"""
        input_path = Path(input_path)
        with open(input_path, "r", encoding="utf-8") as f:
            enriched_bundle = json.load(f)

        sample_plan = self.sample(enriched_bundle)

        if output_path is None:
            output_path = input_path.parent / "sample_plan.json"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(sample_plan, f, ensure_ascii=False, indent=2)

        return output_path

    # ── 内部方法 ─────────────────────────────────────────────

    def _register_samplers(self) -> list[BaseSampler]:
        """注册并过滤采样器。"""
        enabled = self.config.enabled_strategies
        samplers: list[BaseSampler] = []
        for cls in ALL_SAMPLERS:
            instance = cls()
            if enabled is None or instance.strategy_id in enabled:
                samplers.append(instance)
        return samplers

    def _assemble_seed(
        self,
        raw: dict,
        eu_idx: dict[str, dict],
        ref_idx: dict[str, dict],
        seed_num: int,
    ) -> dict:
        """将原始种子（仅含 ID）组装为完整种子结构。"""
        eu_node_ids = raw.get("eu_node_ids", [])
        ref_ids = raw.get("ref_ids", [])
        roles = raw.get("roles", {})
        eu_id_set = set(eu_node_ids)

        # 组装 EU 节点
        assembled_eus: list[dict] = []
        for eid in eu_node_ids:
            eu = eu_idx.get(eid)
            if not eu:
                continue
            assembled_eus.append({
                "node_id": eid,
                "dimension": eu.get("dimension", ""),
                "text": eu.get("text", ""),
                "source_section": eu.get("source_section", ""),
                "confidence": eu.get("confidence", 0.0),
                "indegree": eu.get("indegree", 0),
                "role_in_seed": roles.get(eid, "anchor"),
            })

        # 组装引用
        assembled_refs: list[dict] = []
        core_count = 0
        optional_count = 0
        for rid in ref_ids:
            ref = ref_idx.get(rid)
            if not ref:
                continue
            label = ref.get("label", "Optional_Enhance")
            if label == "Core_Must_Find":
                core_count += 1
            else:
                optional_count += 1

            # 过滤出本种子中关联的 EU
            aligned_in_seed = [
                eid for eid in ref.get("aligned_eu_ids", [])
                if eid in eu_id_set
            ]

            assembled_refs.append({
                "ref_id": rid,
                "title": ref.get("title", ""),
                "doi": ref.get("doi"),
                "citation_type": ref.get("citation_type", ""),
                "composite_weight": ref.get("composite_weight", 0.0),
                "label": label,
                "aligned_eu_ids_in_seed": aligned_in_seed,
            })

        # 维度覆盖
        dims = list(dict.fromkeys(
            eu.get("dimension", "") for eu in assembled_eus
        ))

        # 跨维度对数
        dim_set = set(dims)
        cross_pairs = len(dim_set) * (len(dim_set) -
                                      1) // 2 if len(dim_set) > 1 else 0

        eu_count = len(assembled_eus)

        return {
            "seed_id": f"seed_{seed_num:03d}",
            "strategy_tags": raw.get("strategy_tags", []),
            "granularity": determine_granularity(eu_count),
            "quality_flag": "ok",  # 稍后覆盖
            "eu_nodes": assembled_eus,
            "references": assembled_refs,
            "chain_path": raw.get("chain_path"),
            "focus_dimension": raw.get("focus_dimension"),
            "boundary_signals": raw.get("boundary_signals", []),
            "seed_stats": {
                "eu_count": eu_count,
                "ref_count": len(assembled_refs),
                "core_ref_count": core_count,
                "optional_ref_count": optional_count,
                "dimension_coverage": dims,
                "cross_dimension_pairs": cross_pairs,
            },
        }

    def _validate_seed(self, seed: dict) -> str:
        """校验种子质量，返回 'ok' 或 'warning'。"""
        stats = seed.get("seed_stats", {})

        if stats.get("eu_count", 0) < 1:
            return "warning"
        if stats.get("ref_count", 0) < 1:
            return "warning"

        # 非 knowledge_boundary 策略要求 Core 引用占比 >= 30%
        tags = seed.get("strategy_tags", [])
        is_boundary = "knowledge_boundary" in tags
        if not is_boundary:
            total_refs = stats.get("ref_count", 0)
            core_refs = stats.get("core_ref_count", 0)
            if total_refs > 0 and core_refs / total_refs < 0.3:
                return "warning"

        return "ok"

    def _count_strategies(self, seeds: list[dict]) -> dict[str, int]:
        """统计每个策略的种子数量（一个种子可能有多个 tag）。"""
        counts: dict[str, int] = {}
        for seed in seeds:
            for tag in seed.get("strategy_tags", []):
                counts[tag] = counts.get(tag, 0) + 1
        return counts

    def _trim_seeds(
        self,
        seeds: list[dict],
        total_eu: int,
        total_dim: int,
    ) -> list[dict]:
        """按质量分全局裁剪种子到 max_total_seeds。

        裁剪规则：
        1. 若 max_total_seeds 为 None 或种子数未超限，直接返回
        2. 每个策略至少保留 1 条最高分种子（保证策略多样性）
        3. 剩余名额按质量分降序填满
        """
        limit = self.config.max_total_seeds
        if limit is None or len(seeds) <= limit:
            return list(seeds)

        # 为每个种子计算质量分
        scored: list[tuple[float, int, dict]] = []
        for idx, seed in enumerate(seeds):
            score = self._score_seed(seed, total_eu, total_dim)
            scored.append((score, idx, seed))

        # 第 1 轮：每个策略保留分数最高的 1 条
        strategy_best: dict[str, tuple[float, int, dict]] = {}
        for score, idx, seed in scored:
            for tag in seed.get("strategy_tags", []):
                if tag not in strategy_best or score > strategy_best[tag][0]:
                    strategy_best[tag] = (score, idx, seed)

        selected_indices: set[int] = set()
        selected: list[dict] = []
        for _, (score, idx, seed) in strategy_best.items():
            if idx not in selected_indices and len(selected) < limit:
                selected_indices.add(idx)
                selected.append(seed)

        # 第 2 轮：剩余名额按质量分降序填充
        scored.sort(key=lambda x: x[0], reverse=True)
        for score, idx, seed in scored:
            if len(selected) >= limit:
                break
            if idx not in selected_indices:
                selected_indices.add(idx)
                selected.append(seed)

        # 按原始顺序排列
        index_order = {idx: pos for pos, (_, idx, _) in enumerate(
            sorted([(s, i, sd) for s, i, sd in scored], key=lambda x: x[1])
        )}
        selected.sort(key=lambda s: next(
            i for s2, i, sd in scored if sd is s
        ))

        return selected

    @staticmethod
    def _score_seed(seed: dict, total_eu: int, total_dim: int) -> float:
        """计算种子质量分（0~1 范围），用于全局裁剪排序。

        评分维度（加权求和）：
        - EU 覆盖率 (0.25): eu_count / total_eu
        - 维度多样性 (0.25): dimension_count / total_dim
        - Core 引用占比 (0.20): core_ref_count / ref_count
        - 策略多样性 (0.15): len(strategy_tags) 加分
        - 质量标记 (0.15): ok=1.0, warning=0.3
        """
        stats = seed.get("seed_stats", {})
        eu_count = stats.get("eu_count", 0)
        ref_count = stats.get("ref_count", 0)
        core_ref_count = stats.get("core_ref_count", 0)
        dim_count = len(stats.get("dimension_coverage", []))
        tags = seed.get("strategy_tags", [])
        quality = seed.get("quality_flag", "ok")

        # EU 覆盖率
        eu_ratio = min(eu_count / total_eu, 1.0) if total_eu > 0 else 0.0

        # 维度多样性
        dim_ratio = min(dim_count / total_dim, 1.0) if total_dim > 0 else 0.0

        # Core 引用占比
        core_ratio = core_ref_count / ref_count if ref_count > 0 else 0.0

        # 策略多样性（多标签有加分）
        tag_score = min(len(tags) / 3.0, 1.0)

        # 质量标记
        quality_score = 1.0 if quality == "ok" else 0.3

        return (
            0.25 * eu_ratio
            + 0.25 * dim_ratio
            + 0.20 * core_ratio
            + 0.15 * tag_score
            + 0.15 * quality_score
        )

    def _config_to_dict(self) -> dict[str, Any]:
        """将配置转为可序列化 dict。"""
        return {
            "optional_include_threshold": self.config.optional_include_threshold,
            "core_indegree_threshold": self.config.core_indegree_threshold,
            "association_strength_threshold": self.config.association_strength_threshold,
            "min_chain_length": self.config.min_chain_length,
            "max_chain_length": self.config.max_chain_length,
            "max_data_driven_seeds": self.config.max_data_driven_seeds,
            "dfs_excluded_start_dimensions": self.config.dfs_excluded_start_dimensions,
            "cross_dim_min_strength": self.config.cross_dim_min_strength,
            "cross_dim_merge_threshold": self.config.cross_dim_merge_threshold,
            "cross_dim_max_expansion": self.config.cross_dim_max_expansion,
            "min_nodes_per_dimension": self.config.min_nodes_per_dimension,
            "low_confidence_threshold": self.config.low_confidence_threshold,
            "low_weight_threshold": self.config.low_weight_threshold,
            "dedup_threshold": self.config.dedup_threshold,
            "max_total_seeds": self.config.max_total_seeds,
            "enabled_strategies": self.config.enabled_strategies,
        }
