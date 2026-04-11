"""权重配置与阈值常量。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EngineConfig:
    """置信度引擎的全局配置。

    所有权重值在聚合时会自动归一化，因此只需关注相对比例。
    当某个维度的评分为 None 时（如 authority 尚未接入），
    其权重份额会自动分配给其余维度。
    """

    # ── 各维度权重 ──────────────────────────────────────────
    w_indegree: float = 0.25
    w_cooccurrence: float = 0.15
    w_citation_type: float = 0.30
    w_eu_confidence: float = 0.25
    w_authority: float = 0.05

    # ── 标签阈值 ────────────────────────────────────────────
    core_threshold: float = 0.45

    # ── 引用类型基础权重 ────────────────────────────────────
    type_base_weights: dict[str, float] = field(default_factory=lambda: {
        "derivative": 1.0,
        "contrastive": 0.7,
        "supportive": 0.4,
    })

    # ── 引擎版本 ────────────────────────────────────────────
    engine_version: str = "0.1.0"

    # ── 辅助方法 ────────────────────────────────────────────

    def weight_dict(self) -> dict[str, float]:
        """返回 {维度名: 权重} 的有序字典。"""
        return {
            "indegree": self.w_indegree,
            "cooccurrence": self.w_cooccurrence,
            "citation_type": self.w_citation_type,
            "eu_confidence": self.w_eu_confidence,
            "authority": self.w_authority,
        }

    def to_dict(self) -> dict:
        """序列化为可 JSON 输出的 dict，用于写入 enrichment_meta.config。"""
        return {
            "w_indegree": self.w_indegree,
            "w_cooccurrence": self.w_cooccurrence,
            "w_citation_type": self.w_citation_type,
            "w_eu_confidence": self.w_eu_confidence,
            "w_authority": self.w_authority,
            "core_threshold": self.core_threshold,
            "type_base_weights": dict(self.type_base_weights),
        }
