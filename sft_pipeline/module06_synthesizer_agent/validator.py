"""
CitationValidator：验证 LLM 生成文本中的引用 ID 有效性。

验证规则：
  - 提取所有 [ref_XX] 和 [extra_N] 格式的引用标注
  - 验证每个 cite_key 是否在 valid_cite_keys 集合中
  - 统计 invalid_refs
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class ValidationResult:
    """引用验证结果。"""
    status: str                          # "valid" | "invalid"
    citation_check: str                  # "passed" | "failed"
    found_cite_keys: set[str] = field(default_factory=set)   # 实际被引用的 cite_key
    invalid_refs: list[str] = field(default_factory=list)    # 无效的 cite_key

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "citation_check": self.citation_check,
            "invalid_refs": self.invalid_refs,
        }


# ---------------------------------------------------------------------------
# CitationValidator
# ---------------------------------------------------------------------------

class CitationValidator:
    """验证 LLM 生成文本中的引用 ID 有效性。

    Usage::

        validator = CitationValidator()
        result = validator.validate(content, valid_cite_keys={"ref_27", "extra_1"})
    """

    # 匹配 [ref_27] 格式（ref_ 后跟一个或多个数字或字母数字）
    REF_PATTERN = re.compile(r'\[ref_\w+\]')
    # 匹配 [extra_3] 格式
    EXTRA_PATTERN = re.compile(r'\[extra_\d+\]')

    def validate(
        self,
        content: str,
        valid_cite_keys: set[str],
    ) -> ValidationResult:
        """从生成文本中提取所有引用标注，验证是否在 valid_cite_keys 中。

        Args:
            content:          LLM 生成的完整文本（含 <think> 标签）
            valid_cite_keys:  合法的 cite_key 集合（来自 ContextBuilder 的 cite_map）

        Returns:
            ValidationResult
        """
        # 提取所有引用标注（去掉方括号）
        ref_matches = {m[1:-1] for m in self.REF_PATTERN.findall(content)}
        extra_matches = {m[1:-1] for m in self.EXTRA_PATTERN.findall(content)}
        found_cite_keys = ref_matches | extra_matches

        # 验证有效性
        invalid_refs = sorted(
            key for key in found_cite_keys if key not in valid_cite_keys
        )

        if invalid_refs:
            return ValidationResult(
                status="invalid",
                citation_check="failed",
                found_cite_keys=found_cite_keys,
                invalid_refs=invalid_refs,
            )
        else:
            return ValidationResult(
                status="valid",
                citation_check="passed",
                found_cite_keys=found_cite_keys,
                invalid_refs=[],
            )

    def extract_cite_keys(self, content: str) -> set[str]:
        """仅提取文本中所有引用标注（不做验证）。

        Args:
            content: LLM 生成的完整文本

        Returns:
            所有被引用的 cite_key 集合
        """
        ref_matches = {m[1:-1] for m in self.REF_PATTERN.findall(content)}
        extra_matches = {m[1:-1] for m in self.EXTRA_PATTERN.findall(content)}
        return ref_matches | extra_matches
