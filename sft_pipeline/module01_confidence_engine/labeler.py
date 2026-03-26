"""标签分类策略。

根据综合权重和对齐状态，将引用分为 Core_Must_Find / Optional_Enhance。
"""

from __future__ import annotations


class Labeler:
    """引用标签分类器。

    规则：
    1. 无对齐引用（aligned_eu_ids 为空）→ Optional_Enhance
    2. composite_weight >= core_threshold → Core_Must_Find
    3. 其余 → Optional_Enhance
    """

    CORE_MUST_FIND = "Core_Must_Find"
    OPTIONAL_ENHANCE = "Optional_Enhance"

    def __init__(self, core_threshold: float = 0.45):
        self.core_threshold = core_threshold

    def label(
        self,
        ref_id: str,
        composite_weight: float,
        has_alignment: bool,
    ) -> str:
        """为单个引用打标签。

        Args:
            ref_id: 引用 ID（用于日志/调试，不影响逻辑）
            composite_weight: 综合权重 ∈ [0.0, 1.0]
            has_alignment: 是否有非空的 EU 对齐

        Returns:
            Core_Must_Find 或 Optional_Enhance
        """
        if not has_alignment:
            return self.OPTIONAL_ENHANCE
        if composite_weight >= self.core_threshold:
            return self.CORE_MUST_FIND
        return self.OPTIONAL_ENHANCE

    def label_all(
        self,
        composite_weights: dict[str, float],
        aligned_eu_map: dict[str, list[str]],
    ) -> dict[str, str]:
        """批量打标签。

        Args:
            composite_weights: {ref_id: weight}
            aligned_eu_map: {ref_id: [eu_id, ...]}

        Returns:
            {ref_id: label}
        """
        return {
            rid: self.label(
                rid,
                weight,
                bool(aligned_eu_map.get(rid)),
            )
            for rid, weight in composite_weights.items()
        }
