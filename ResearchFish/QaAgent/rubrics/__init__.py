"""
rubrics – 六维评估体系
======================
核心层（固定）: 六个维度不变，保证跨论文可比性。
动态层（可变）: 每篇文章、每个子问题动态选条目。
"""

from .base import (
    AntiRetrievalJudge,
    CoreRubric,
    DynamicRubric,
    LLMJudgeMixin,
    RubricRegistry,
)
from .structure import StructureAlignmentRubric
from .evidence import EvidenceAlignmentRubric
from .mechanism import MechanismAlignmentRubric
from .boundary import BoundaryAlignmentRubric
from .counterfactual import CounterfactualRubric
from .citation import CitationAlignmentRubric
from .specific import QuestionSpecificRubricGenerator
from .scorer import MultiDimensionScorer

__all__ = [
    "CoreRubric",
    "DynamicRubric",
    "LLMJudgeMixin",
    "AntiRetrievalJudge",
    "RubricRegistry",
    "StructureAlignmentRubric",
    "EvidenceAlignmentRubric",
    "MechanismAlignmentRubric",
    "BoundaryAlignmentRubric",
    "CounterfactualRubric",
    "CitationAlignmentRubric",
    "QuestionSpecificRubricGenerator",
    "MultiDimensionScorer",
]
