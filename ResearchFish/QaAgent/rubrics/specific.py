"""
specific.py – Question-specific rubric generation
=================================================
从“当前问题 + 来源子图”中派生问题专属 rubrics。

这一层不生成新科学事实；只使用问题文本和子图/边文本中已经出现的
专业术语、可观测量、机制对象和混淆变量信号。若专属 rubric 需要的
上下文不在子图中，返回 insufficient_context，避免 rewrite 幻觉补全。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..schemas import GeneratedQuestion, QuestionSpecificRubricResult, SubgraphSlice


TERM_PATTERN = re.compile(
    r"\b(?:pK_a|pKa|kcat|K_M|Ea|B-factor|NMR|RMSD|Arrhenius|Glu\d+|Lys\d+|"
    r"KE\d+|PDB|EVB|QM/MM|UV-Vis)\b"
    r"|\b[A-Z][A-Za-z0-9-]{2,}\b"
    r"|(?:活化能|表观活化能|前因子|焓垒|熵|静态互补|动力学耦合|"
    r"振动辅助|盐桥|构象约束|构象异质性|局部介电环境|重组能|"
    r"过渡态|催化碱|活性位点|定向演化|荧光光谱|晶体结构|"
    r"温度窗口|拟合误差|曲率|远端突变|混淆变量|对照实验|"
    r"质子化状态|水合状态)",
    re.IGNORECASE,
)

MECHANISM_CONTRAST_TERMS = (
    ("静态互补", "动力学耦合"),
    ("焓垒", "振动"),
    ("静态构象", "局部动力学"),
    ("transition state", "dynamic"),
    ("enthalpic", "vibrational"),
)

EXPERIMENT_TERMS = (
    "Arrhenius", "Ea", "前因子", "曲率", "温度窗口", "拟合误差",
    "B-factor", "NMR", "kcat", "K_M", "RMSD", "荧光光谱", "UV-Vis",
)

CONFOUNDER_TERMS = (
    "混淆", "同一突变", "同时改变", "替代解释", "confound",
    "alternative", "control", "对照", "质子化状态", "水合状态",
)

VAGUE_PLACEHOLDER = re.compile(
    r"(这里|此处|本文|本研究|这篇(?:论文|文章|工作)|该文|该论文|该工作|"
    r"该机制|这个机制|该体系|这个体系|具体研究对象|"
    r"\bthis\s+(?:paper|work|study|mechanism|system)\b|\bhere\b)",
    re.IGNORECASE,
)


@dataclass
class _Criterion:
    item_id: str
    axis: str
    criterion: str
    required_terms: list[str]
    required_observables: list[str]
    weight: float = 1.0


class QuestionSpecificRubricGenerator:
    """生成并评估问题专属 rubrics。"""

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> QuestionSpecificRubricResult:
        corpus_text = self._corpus_text(subgraph)
        q_text = question.text

        criteria = self._generate_criteria(q_text, corpus_text, subgraph)
        if not criteria:
            return QuestionSpecificRubricResult(
                status="insufficient_context",
                passed=True,
                score=1.0,
                missing_context=[
                    "未在问题/子图中识别出足够具体的机制对比、实验观测量或混淆变量信号"
                ],
            )

        items: list[dict] = []
        feedback: list[str] = []
        weighted_score = 0.0
        total_weight = 0.0
        for criterion in criteria:
            item = self._evaluate_criterion(criterion, q_text)
            items.append(item)
            weighted_score += item["score"] * criterion.weight
            total_weight += criterion.weight
            if not item["passed"]:
                feedback.append(item["feedback"])

        score = weighted_score / total_weight if total_weight else 1.0
        return QuestionSpecificRubricResult(
            status="evaluated",
            score=round(score, 4),
            passed=score >= 0.75 and not feedback,
            items=items,
            feedback_items=feedback,
        )

    def _generate_criteria(
        self,
        question_text: str,
        corpus_text: str,
        subgraph: SubgraphSlice,
    ) -> list[_Criterion]:
        available_terms = self._extract_terms(question_text + "\n" + corpus_text)
        criteria: list[_Criterion] = []

        mechanism_terms = self._matched_mechanism_terms(available_terms)
        if mechanism_terms and (
            "mechanism" in subgraph.graph.dimensions_present
            or self._has_any(question_text, [t for pair in MECHANISM_CONTRAST_TERMS for t in pair])
        ):
            criteria.append(_Criterion(
                item_id="qspec_mechanism_contrast",
                axis="mechanism",
                criterion=(
                    "问题是否把文本研究中的竞争机制解释说清楚，并使用具体专业术语"
                    "区分它们的物理含义与可观测预测"
                ),
                required_terms=mechanism_terms[:4],
                required_observables=[],
                weight=1.0,
            ))

        observables = [t for t in available_terms if self._term_in_list(t, EXPERIMENT_TERMS)]
        if observables and (
            "experiment" in subgraph.graph.dimensions_present
            or "evidence" in subgraph.graph.dimensions_present
        ):
            criteria.append(_Criterion(
                item_id="qspec_experiment_observables",
                axis="experiment",
                criterion=(
                    "问题是否点名文本研究中的实验观测量/测量限制，并把机制判断"
                    "落到这些可观测量上"
                ),
                required_terms=[],
                required_observables=observables[:4],
                weight=1.0,
            ))

        confounders = [
            t for t in available_terms
            if self._term_in_list(t, CONFOUNDER_TERMS)
        ]
        if confounders or re.search(r"还是|而非|而不是|排除|区分|distinguish|rather than|versus", question_text, re.I):
            criteria.append(_Criterion(
                item_id="qspec_confounder_control",
                axis="confounder",
                criterion=(
                    "问题是否识别同一扰动可能同时改变多个解释路径的混淆变量，"
                    "并要求控制实验或额外证据来区分"
                ),
                required_terms=confounders[:3],
                required_observables=[],
                weight=1.0,
            ))

        return criteria

    def _evaluate_criterion(self, criterion: _Criterion, question_text: str) -> dict:
        has_vague = bool(VAGUE_PLACEHOLDER.search(question_text))
        term_hits = [
            t for t in criterion.required_terms
            if t.lower() in question_text.lower()
        ]
        obs_hits = [
            t for t in criterion.required_observables
            if t.lower() in question_text.lower()
        ]

        if criterion.item_id == "qspec_mechanism_contrast":
            has_contrast = bool(re.search(
                r"区分|辨析|张力|矛盾|还是|而非|而不是|vs\.?|versus|rather than|distinguish",
                question_text,
                re.IGNORECASE,
            ))
            passed = len(term_hits) >= 2 and has_contrast and not has_vague
            missing = []
            if len(term_hits) < 2:
                missing.append("需要至少两个文本中的机制专业术语")
            if not has_contrast:
                missing.append("需要明确竞争机制或解释张力")
            if has_vague:
                missing.append("存在未锚定/泛化指代")
        elif criterion.item_id == "qspec_experiment_observables":
            passed = len(obs_hits) >= 1 and not has_vague
            missing = [] if len(obs_hits) >= 1 else ["需要至少一个文本中的实验观测量或测量限制"]
            if has_vague:
                missing.append("存在未锚定/泛化指代")
        else:
            has_control = bool(re.search(
                r"对照|控制|排除|混淆|替代解释|区分|distinguish|control|confound|alternative",
                question_text,
                re.IGNORECASE,
            ))
            passed = has_control and not has_vague
            missing = [] if has_control else ["需要说明混淆变量或控制实验/额外证据"]
            if has_vague:
                missing.append("存在未锚定/泛化指代")

        return {
            "item_id": criterion.item_id,
            "axis": criterion.axis,
            "criterion": criterion.criterion,
            "required_terms": criterion.required_terms,
            "required_observables": criterion.required_observables,
            "passed": passed,
            "score": 1.0 if passed else 0.0,
            "evidence_quotes": term_hits + obs_hits,
            "missing_elements": missing,
            "feedback": (
                f"{criterion.axis}: {criterion.criterion}; 缺失: {', '.join(missing)}"
                if missing else ""
            ),
        }

    @staticmethod
    def _corpus_text(subgraph: SubgraphSlice) -> str:
        parts = [n.text for n in subgraph.graph.nodes.values()]
        parts.extend(e.evidence_text for e in subgraph.graph.edges if e.evidence_text)
        parts.extend(e.rationale for e in subgraph.graph.edges if e.rationale)
        return "\n".join(parts)

    @staticmethod
    def _extract_terms(text: str) -> list[str]:
        seen: set[str] = set()
        terms: list[str] = []
        for match in TERM_PATTERN.finditer(text):
            term = match.group(0).strip()
            key = term.lower()
            if key and key not in seen:
                seen.add(key)
                terms.append(term)
        return terms

    @staticmethod
    def _matched_mechanism_terms(terms: list[str]) -> list[str]:
        joined = " ".join(terms)
        matched: list[str] = []
        for left, right in MECHANISM_CONTRAST_TERMS:
            if left.lower() in joined.lower() or right.lower() in joined.lower():
                matched.extend([t for t in (left, right) if t not in matched])
        matched.extend([
            t for t in terms
            if re.search(r"盐桥|构象|动力学|焓垒|振动|重组能|transition|dynamic|enthalpic", t, re.I)
            and t not in matched
        ])
        return matched

    @staticmethod
    def _term_in_list(term: str, candidates: tuple[str, ...]) -> bool:
        term_l = term.lower()
        return any(c.lower() in term_l or term_l in c.lower() for c in candidates)

    @staticmethod
    def _has_any(text: str, terms: list[str]) -> bool:
        text_l = text.lower()
        return any(t.lower() in text_l for t in terms)
