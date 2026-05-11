"""
mechanism.py – 机制对齐 Rubric
================================
双层评估:
  规则层 (mech_01~04): 子图中 mechanism 节点质量检查，快速、确定性
  语义层 (mech_05):    LLM 判断问题文本是否追问了因果机制

语义层核心判断:
  mech_05: 问题是否追问因果机制（如何/为何/通过什么过程/途径/信号通路），
           而非只询问事实性结论（是什么/有没有/何时/在哪里）。
"""
from __future__ import annotations

import re
from typing import Any

from ..config import LLMConfig
from ..schemas import (
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    SubgraphSlice,
)
from .base import (
    CRITERION_JUDGE_SYSTEM_PROMPT,
    CoreRubric,
    LLMJudgeMixin,
    RubricItem,
)

CAUSAL_MARKERS = re.compile(
    r"(mediated\s+by|leads\s+to|via|causes|results\s+in|"
    r"enabled\s+by|driven\s+by|through\s+the\s+action|"
    r"activated|inhibited|phosphorylat|catalyz|bind|"
    r"→|->|induc|trigger|regulat|modulat|stimulat)",
    re.IGNORECASE,
)

# 关键词回退：判断问题是否追问了因果机制
MECH_QUESTION_PATTERN = re.compile(
    r"how\s+does|by\s+what\s+mechanism|through\s+what|what\s+pathway"
    r"|what\s+process|why\s+does|what\s+causes|mediat|pathway"
    r"|如何(?:[导致引起造成使得促进抑制调控]|实现|发挥)"
    r"|怎样(?:[导致引起造成使得促进抑制调控])"
    r"|通过.{0,10}(?:途径|机制|过程|步骤|信号通路)"
    r"|为(?:何|什么).{0,20}(?:导致|引起|造成|使得|上调|下调|增强|抑制|激活|磷酸化)"
    r"|什么.{0,6}(?:机制|过程|途径|信号通路|步骤)(?:[导致引起造成使得促进抑制调控]|[？?]|$)",
    re.IGNORECASE,
)

TEXT_SPECIFIC_TERM_PATTERN = re.compile(
    r"\b[A-Z][A-Za-z0-9-]{2,}\b"
    r"|\b[A-Za-z]+[-/][A-Za-z0-9-]+\b"
    r"|\b(?:pK_a|pKa|kcat|K_M|Ea|B-factor|NMR|RMSD|Arrhenius|Glu\d+|Lys\d+|"
    r"KE\d+|PDB|EVB|QM/MM)\b"
    r"|(?:活化能|前因子|焓垒|熵|静态互补|动力学耦合|振动辅助|"
    r"盐桥|构象约束|构象异质性|局部介电环境|重组能|过渡态|"
    r"催化碱|活性位点|定向演化|荧光光谱|晶体结构)",
    re.IGNORECASE,
)

# ── LLM Prompt ─────────────────────────────────────────────

MECH_JUDGE_SYSTEM_PROMPT = """\
你是科学问题质量评审专家，专门评估问题与"机制维度"的对齐程度。

一个好的"机制对齐"问题应该追问因果链条，要求回答者解释"A 通过什么过程/途径/机制导致 B"，
而不是只询问"A 有没有""A 是什么"等表面事实。

请对给定问题进行评判，严格输出 JSON。"""

MECH_JUDGE_USER_TEMPLATE = """\
## 问题
{question_text}

## 来源子图上下文
{subgraph_context}

## 评判标准

### mech_05: 因果机制追问
问题是否追问了因果机制？
- pass: 问题询问"如何""为何""通过什么过程/途径/机制/信号通路""是什么步骤导致"等，
         要求回答者解释因果链条，而不只是复述结论
- fail: 问题只询问"是什么""有没有""何时""在哪里""是否"等事实性问题，
         不需要解释任何因果机制或作用过程

请输出:
```json
{{
  "mech_05": {{"passed": true/false, "reason": "..."}}
}}
```"""


class MechanismAlignmentRubric(LLMJudgeMixin, CoreRubric):
    dimension = RubricDimension.MECHANISM

    def __init__(
        self,
        pass_threshold: float = 0.6,
        llm_config: LLMConfig | None = None,
    ):
        self._init_llm(llm_config)
        super().__init__(pass_threshold)

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("mech_01", "mechanism 节点含因果链条标志词"),
            RubricItem("mech_02", "mechanism 非 claim 的简单复述"),
            RubricItem("mech_03", "explains 边提供了因果解释而非关联描述"),
            RubricItem("mech_04", "mechanism 包含实体+活动+状态变化三要素"),
            RubricItem("mech_05", "问题追问了因果机制（LLM/规则语义判断）"),
            RubricItem("mech_06", "机制对比使用文本研究中的具体专业术语与可观测量"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []

        mech_nodes = [
            n for n in sub.nodes.values()
            if n.dimension.value == "mechanism"
        ]
        explains_edges = [
            e for e in sub.edges if e.relation_type == "explains"
        ]

        if not mech_nodes:
            return self._make_score(
                1.0, "子图中无 mechanism 节点，机制对齐不适用", [],
                applicable=False,
            )

        # 01: 因果链条标志词
        has_causal = sum(
            1 for n in mech_nodes if CAUSAL_MARKERS.search(n.text)
        )
        causal_ratio = has_causal / len(mech_nodes)
        items.append({
            "item": "mech_01",
            "passed": causal_ratio >= 0.5,
            "detail": f"{has_causal}/{len(mech_nodes)} mechanism 含因果标志词",
        })

        # 02: 非 claim 复述
        claim_texts = [
            n.text.lower()
            for n in sub.nodes.values()
            if n.dimension.value == "claim"
        ]
        paraphrase_count = 0
        for mn in mech_nodes:
            for ct in claim_texts:
                if self._is_paraphrase(mn.text.lower(), ct):
                    paraphrase_count += 1
                    break
        non_para_ratio = 1.0 - (paraphrase_count / len(mech_nodes))
        items.append({
            "item": "mech_02",
            "passed": non_para_ratio >= 0.7,
            "detail": f"{paraphrase_count}/{len(mech_nodes)} mechanism 疑似复述 claim",
        })

        # 03: explains 边质量
        good_explains = 0
        for e in explains_edges:
            if e.evidence_text.strip() and CAUSAL_MARKERS.search(e.evidence_text):
                good_explains += 1
        explain_ratio = (
            good_explains / len(explains_edges) if explains_edges else 1.0
        )
        items.append({
            "item": "mech_03",
            "passed": explain_ratio >= 0.5,
            "detail": f"{good_explains}/{len(explains_edges)} explains 边含因果解释",
        })

        # 04: 三要素检测（实体 + 活动/过程 + 状态变化）
        triad_count = sum(1 for n in mech_nodes if self._has_causal_triad(n.text))
        triad_ratio = triad_count / len(mech_nodes)
        items.append({
            "item": "mech_04",
            "passed": triad_ratio >= 0.4,
            "detail": f"{triad_count}/{len(mech_nodes)} mechanism 含三要素",
        })

        # 05: 问题是否追问了因果机制
        if self.use_llm:
            llm_r = self._llm_judge(question, subgraph)
        else:
            llm_r = self._keyword_fallback(question)
        r5 = llm_r.get("mech_05", {"passed": False, "reason": "未知"})
        mech_q_score = 1.0 if r5["passed"] else 0.0
        items.append({
            "item": "mech_05",
            "passed": r5["passed"],
            "detail": r5["reason"],
            "confidence": r5.get("confidence"),
            "evidence_quotes": r5.get("evidence_quotes", []),
            "missing_elements": r5.get("missing_elements", []),
        })

        r6 = llm_r.get("mech_06", self._specific_term_fallback(question).get("mech_06"))
        specific_term_score = 1.0 if r6["passed"] else 0.0
        items.append({
            "item": "mech_06",
            "passed": r6["passed"],
            "detail": r6["reason"],
            "confidence": r6.get("confidence"),
            "evidence_quotes": r6.get("evidence_quotes", []),
            "missing_elements": r6.get("missing_elements", []),
        })

        # 语义层包含机制追问与“文本专业术语”约束，避免泛化机制问法。
        weights = [0.16, 0.19, 0.16, 0.12, 0.22, 0.15]
        ratios  = [
            causal_ratio,
            non_para_ratio,
            explain_ratio,
            triad_ratio,
            mech_q_score,
            specific_term_score,
        ]
        score = sum(w * r for w, r in zip(weights, ratios))

        mode = "LLM" if self.use_llm else "关键词"
        return self._make_score(
            score,
            f"机制对齐评估 ({mode}): {sum(1 for i in items if i['passed'])}/{len(items)} 通过",
            items,
        )

    def _llm_judge(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> dict[str, dict[str, Any]]:
        """用 LLM 判断问题是否追问了因果机制。"""
        ctx = self._build_subgraph_context(subgraph)
        user_prompt = self._build_criterion_judge_user_prompt(
            question_text=question.text,
            subgraph_context=ctx,
            criteria=[
                {
                    "criterion_id": "mech_05",
                    "title": "Causal Mechanism Question",
                    "category": "Explicit Criteria",
                    "weight": 0.22,
                    "criterion": (
                        "The question asks how, why, through what process/pathway/"
                        "mechanism, or by what causal steps one entity/activity "
                        "leads to another outcome, rather than merely asking for "
                        "a surface fact such as what, whether, when, or where."
                    ),
                },
                {
                    "criterion_id": "mech_06",
                    "title": "Text-Specific Mechanistic Terminology",
                    "category": "Instruction Following",
                    "weight": 0.15,
                    "criterion": (
                        "The question states mechanistic alternatives using "
                        "specific professional terms, observables, or named "
                        "objects that appear in the source text/subgraph. It "
                        "must not rely on vague placeholders such as this "
                        "mechanism, this study, here, the system, or generic "
                        "labels that are not text-specific. For mechanistic "
                        "contrast questions, the competing mechanisms and their "
                        "observable predictions should be named explicitly."
                    ),
                },
            ],
        )
        return self._call_llm_judge(
            CRITERION_JUDGE_SYSTEM_PROMPT,
            user_prompt,
            ["mech_05", "mech_06"],
        )

    @staticmethod
    def _keyword_fallback(question: GeneratedQuestion) -> dict[str, dict[str, Any]]:
        """无 LLM 时的关键词回退。"""
        has_mech_q = bool(MECH_QUESTION_PATTERN.search(question.text))
        return {
            "mech_05": {
                "passed": has_mech_q,
                "reason": (
                    "问题含因果机制追问标记" if has_mech_q
                    else "未检测到因果机制追问标记（关键词回退）"
                ),
            }
        }

    @staticmethod
    def _specific_term_fallback(question: GeneratedQuestion) -> dict[str, dict[str, Any]]:
        """关键词回退：问题需包含文本研究中的具体专业术语或可观测量。"""
        hits = TEXT_SPECIFIC_TERM_PATTERN.findall(question.text)
        passed = len(hits) >= 2
        return {
            "mech_06": {
                "passed": passed,
                "reason": (
                    f"检测到文本专业术语/可观测量: {hits[:5]}"
                    if passed
                    else "缺少足够的文本专业术语或可观测量（关键词回退）"
                ),
            }
        }

    @staticmethod
    def _is_paraphrase(text_a: str, text_b: str, threshold: float = 0.7) -> bool:
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "of", "in", "to",
            "and", "or", "that", "this", "for", "with", "on", "at", "by",
        }
        words_a = set(text_a.split()) - stop_words
        words_b = set(text_b.split()) - stop_words
        if not words_a or not words_b:
            return False
        overlap = len(words_a & words_b)
        return overlap / min(len(words_a), len(words_b)) >= threshold

    @staticmethod
    def _has_causal_triad(text: str) -> bool:
        entity_pattern = re.compile(
            r"\b[A-Z][a-z]*(?:\s+[A-Z][a-z]*)*\b|"
            r"\b(?:protein|gene|enzyme|receptor|pathway|cell|kinase|factor)\b",
            re.IGNORECASE,
        )
        activity_pattern = re.compile(
            r"\b(?:activat|inhibit|phosphorylat|catalyz|bind|induc|"
            r"regulat|express|transcrib|translat|degrad|transport|signal)\w*\b",
            re.IGNORECASE,
        )
        state_pattern = re.compile(
            r"\b(?:increas|decreas|chang|elevat|reduc|enhanc|suppress|"
            r"upregulat|downregulat|accumulat|deplet|loss|gain)\w*\b",
            re.IGNORECASE,
        )
        return bool(
            entity_pattern.search(text)
            and activity_pattern.search(text)
            and state_pattern.search(text)
        )
