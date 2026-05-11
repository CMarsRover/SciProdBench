"""
evidence.py – 证据对齐 Rubric
================================
双层评估:
  规则层 (evid_01~06): 子图质量检查，快速、确定性
  语义层 (evid_07):    LLM 判断问题文本是否要求引用子图中的具体证据

语义层核心判断:
  evid_07: 问题是否要求引用子图中的具体证据（观测数据/实验结果/统计数值），
           而非只要求描述结论或泛泛解释。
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

EVIDENCE_MARKERS = re.compile(
    r"(p\s*[<>=]\s*\d|fold[- ]change|significant|observed|measured|"
    r"compared\s+to|higher\s+than|lower\s+than|increased|decreased|"
    r"\d+\.\d+|percent|ratio|correlation|r\s*=|CI\s|odds|hazard)",
    re.IGNORECASE,
)

PRESUPPOSITION_PATTERN = re.compile(
    r"(?:已[被经发]|已检测|已证[明实]|已确[认定]|已观察|已报[道告]|已知|已表明|已建立|已显示|已验证)"
    r"|(?:检测到的|观察到的|发现的|获得的|证[实明]的|确[认定]的|测[量定]的|分离的|纯化的|鉴定的)"
    r"(?:多[个种条项]|若干|一[系批]列)",
    re.IGNORECASE,
)

TESTABLE_FORM = re.compile(
    r"(能否|是否|在何条件下|在什么条件下|是否可以|可否|有无|有没有"
    r"|whether|can\b|could\b|if\b|under what condition)",
    re.IGNORECASE,
)

COMPARISON_TRIGGER = re.compile(
    r"与.{1,80}相比|相较于|相对于|不同于|区别于"
    r"|compared\s+(?:to|with)\b|in\s+contrast\s+to\b|relative\s+to\b"
    r"|versus\b|vs\.?\s",
    re.IGNORECASE,
)

UNANCHORED_EVIDENCE_REF = re.compile(
    r"(所呈现的?实验证据|上述证据|这些证据|该证据|前述证据"
    r"|presented evidence|the evidence shown|the presented data|these data|these results)",
    re.IGNORECASE,
)

EVIDENCE_ANCHOR_MARKER = re.compile(
    r"(Fig\.?\s*\d+|lane\s*\d+|BLASTN|contig|bp|k141_\d+|exonuclease|CPE|RCA|siRNA|RNAi"
    r"|\d+\s*copies?/well|\d+\s*ng|\d+\s*bp)",
    re.IGNORECASE,
)

CONDITION_SPECIFICITY = re.compile(
    r"\d+.*(?:copies|mol|mg|μg|ng|mL|μL|well|h(?:our)?s?|day|min|MOI|pfu|"
    r"U/mL|cells?/well|μM|nM|mM)"
    r"|(?:转染|感染|处理|培养|攻[毒击]|孵育|接种|注射|给药)"
    r".*(?:后|前|时|期间|条件下)"
    r"|(?:transfect|infect|treat|incubat|challeng|inoculat|inject)"
    r".*(?:with|at|for|using)",
    re.IGNORECASE,
)

# 关键词回退：判断问题是否要求援引具体证据
EVID_CITE_PATTERN = re.compile(
    r"what\s+(?:evidence|data|results?|finding|observation|experiment)"
    r"|(?:evidence|data|results?)\s+(?:support|show|demonstrate|suggest|indicate)"
    r"|cite\b|以(?:何|什么|哪些)(?:实验|数据|结果|证据)(?:支持|证明|表明|说明)"
    r"|什么(?:证据|数据|实验结果|观测结果|数值)(?:表明|支持|证明|说明)"
    r"|通过(?:什么|哪些)(?:实验|数据|结果|观察)(?:证明|得出|支持)"
    r"|(?:实验|数据|结果|证据)(?:如何|怎样)(?:支持|表明|证明)",
    re.IGNORECASE,
)

# ── LLM Prompt ─────────────────────────────────────────────

EVID_JUDGE_SYSTEM_PROMPT = """\
你是科学问题质量评审专家，专门评估问题与"证据维度"的对齐程度。

一个好的"证据对齐"问题应该要求回答者援引子图中的具体证据（观测数据、实验结果、统计数值等），
而不是泛泛描述结论或作原理性解释。

请对给定问题进行评判，严格输出 JSON。"""

EVID_JUDGE_USER_TEMPLATE = """\
## 问题
{question_text}

## 来源子图上下文
{subgraph_context}

## 评判标准

### evid_07: 证据引用要求
问题是否要求回答者援引子图中的具体证据？
- pass: 问题明确要求给出具体的实验结果/数据/观察事实，或问题结构上迫使回答者必须援引具体证据
         （如"通过什么实验/数据/结果""什么证据支持""数值是多少"等）
- fail: 问题只要求描述结论、解释机制或作定性判断，无需援引具体证据数据；
         或问题是泛泛的"是否/有没有"而不需要具体证据支撑

请输出:
```json
{{
  "evid_07": {{"passed": true/false, "reason": "..."}}
}}
```"""


class EvidenceAlignmentRubric(LLMJudgeMixin, CoreRubric):
    dimension = RubricDimension.EVIDENCE

    def __init__(
        self,
        pass_threshold: float = 0.6,
        llm_config: LLMConfig | None = None,
    ):
        self._init_llm(llm_config)
        super().__init__(pass_threshold)

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("evid_01", "evidence 节点含有可验证的观测事实"),
            RubricItem("evid_02", "supports 边有非空 evidence_text"),
            RubricItem("evid_03", "evidence_text 可在 evidence 节点文本中找到对应"),
            RubricItem("evid_04", "evidence 支撑的 claim 在语义上相关"),
            RubricItem("evid_05", "问题不预设未给定事实（前提泄漏检查）"),
            RubricItem("evid_06", "问题中的证据指代必须给出可定位锚点（证据锚定完整性）"),
            RubricItem("evid_07", "问题要求引用子图中的具体证据（LLM/规则语义判断）"),
            RubricItem("evid_08", "比较类问题须给出比较对象与比较维度（比较具体化）"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []

        evidence_nodes = [
            n for n in sub.nodes.values()
            if n.dimension.value == "evidence"
        ]
        support_edges = [
            e for e in sub.edges if e.relation_type == "supports"
        ]

        if not evidence_nodes:
            return self._make_score(
                1.0, "子图中无 evidence 节点，证据对齐不适用", [],
                applicable=False,
            )

        # 01: evidence 含可验证事实
        has_facts = sum(1 for n in evidence_nodes if EVIDENCE_MARKERS.search(n.text))
        fact_ratio = has_facts / len(evidence_nodes)
        items.append({
            "item": "evid_01",
            "passed": fact_ratio >= 0.5,
            "detail": f"{has_facts}/{len(evidence_nodes)} evidence 含可验证事实",
        })

        # 02: supports 边有 evidence_text
        has_evidence_text = sum(
            1 for e in support_edges if e.evidence_text.strip()
        )
        et_ratio = (
            has_evidence_text / len(support_edges) if support_edges else 1.0
        )
        items.append({
            "item": "evid_02",
            "passed": et_ratio >= 0.7,
            "detail": f"{has_evidence_text}/{len(support_edges)} supports 边有 evidence_text",
        })

        # 03: evidence_text 可在节点文本中对应
        traceable = 0
        for e in support_edges:
            if not e.evidence_text.strip():
                continue
            src_node = sub.nodes.get(e.source)
            if src_node and self._text_overlap(e.evidence_text, src_node.text):
                traceable += 1
        trace_denom = max(1, has_evidence_text)
        trace_ratio = traceable / trace_denom
        items.append({
            "item": "evid_03",
            "passed": trace_ratio >= 0.5,
            "detail": f"{traceable}/{trace_denom} evidence_text 可溯源",
        })

        # 04: 语义相关性（简单关键词重叠）
        related = 0
        for e in support_edges:
            src = sub.nodes.get(e.source)
            tgt = sub.nodes.get(e.target)
            if src and tgt and self._semantic_related(src.text, tgt.text):
                related += 1
        rel_ratio = related / len(support_edges) if support_edges else 1.0
        items.append({
            "item": "evid_04",
            "passed": rel_ratio >= 0.5,
            "detail": f"{related}/{len(support_edges)} supports 边语义相关",
        })

        # 05: 前提泄漏 — 问题不得预设未给定事实
        q_text = question.text
        presup_hits = PRESUPPOSITION_PATTERN.findall(q_text)
        has_testable = bool(TESTABLE_FORM.search(q_text))
        presup_ok = len(presup_hits) == 0 or has_testable
        presup_score = 1.0 if presup_ok else 0.0
        items.append({
            "item": "evid_05",
            "passed": presup_ok,
            "detail": (
                f"前提泄漏: {presup_hits}, 缺少可检验形式"
                if not presup_ok
                else ("OK（含可检验形式）" if presup_hits else "OK")
            ),
        })

        # 06: 证据锚定完整性 — 出现“上述/所呈现证据”时，必须有具体证据锚点
        unanchored_ref = UNANCHORED_EVIDENCE_REF.findall(q_text)
        has_anchor = bool(EVIDENCE_ANCHOR_MARKER.search(q_text))
        # 回退：问题文本与至少一条 evidence 有实词重叠，也视作给出锚点
        overlap_anchor = any(self._semantic_related(q_text, n.text, min_overlap=3) for n in evidence_nodes)
        anchor_ok = len(unanchored_ref) == 0 or has_anchor or overlap_anchor
        anchor_score = 1.0 if anchor_ok else 0.0
        items.append({
            "item": "evid_06",
            "passed": anchor_ok,
            "detail": (
                "OK"
                if anchor_ok
                else f"未锚定证据指代: {unanchored_ref}（缺少可定位实验/观测锚点）"
            ),
        })

        # 07: 问题是否要求引用具体证据（LLM/规则语义判断）
        if self.use_llm:
            llm_r = self._llm_judge(question, subgraph)
        else:
            llm_r = self._keyword_fallback(question)
        r7 = llm_r.get("evid_07", {"passed": False, "reason": "未知"})
        cite_score = 1.0 if r7["passed"] else 0.0
        items.append({
            "item": "evid_07",
            "passed": r7["passed"],
            "detail": r7["reason"],
            "confidence": r7.get("confidence"),
            "evidence_quotes": r7.get("evidence_quotes", []),
            "missing_elements": r7.get("missing_elements", []),
        })

        # 08: 比较具体化 — 涉及比较时双方条件 + 维度必须显式给出
        comp_triggers = COMPARISON_TRIGGER.findall(q_text)
        if comp_triggers:
            cond_hits = CONDITION_SPECIFICITY.findall(q_text)
            has_axis = bool(re.search(
                r"(证据强度|机制覆盖|边界|局限|因果直接性|适用范围"
                r"|evidence strength|mechanism coverage|boundary|limitation|causal|directness|scope)",
                q_text,
                re.IGNORECASE,
            ))
            comp_ok = len(cond_hits) >= 2 and has_axis
            comp_specific_score = 1.0 if comp_ok else 0.0
            items.append({
                "item": "evid_08",
                "passed": comp_ok,
                "detail": (
                    f"比较标记 {comp_triggers}，条件具化={len(cond_hits)}，比较维度={has_axis}"
                    if not comp_ok
                    else f"OK（比较对象与维度明确: 条件={len(cond_hits)}）"
                ),
            })
        else:
            comp_specific_score = 1.0
            items.append({
                "item": "evid_08",
                "passed": True,
                "detail": "OK（无比较结构）",
            })

        # evid_07（语义对齐）权重最高；新增 evid_06/evid_08 保证题目自足且比较具体
        weights = [0.10, 0.14, 0.10, 0.10, 0.10, 0.12, 0.22, 0.12]
        ratios = [
            fact_ratio,
            et_ratio,
            trace_ratio,
            rel_ratio,
            presup_score,
            anchor_score,
            cite_score,
            comp_specific_score,
        ]
        score = sum(w * r for w, r in zip(weights, ratios))

        mode = "LLM" if self.use_llm else "关键词"
        return self._make_score(
            score,
            f"证据对齐评估 ({mode}): {sum(1 for i in items if i['passed'])}/{len(items)} 通过",
            items,
        )

    def _llm_judge(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> dict[str, dict[str, Any]]:
        """用 LLM 判断问题是否要求引用具体证据。"""
        ctx = self._build_subgraph_context(subgraph)
        user_prompt = self._build_criterion_judge_user_prompt(
            question_text=question.text,
            subgraph_context=ctx,
            criteria=[{
                "criterion_id": "evid_07",
                "title": "Concrete Evidence Requirement",
                "category": "Explicit Criteria",
                "weight": 0.22,
                "criterion": (
                    "The question requires the respondent to cite concrete "
                    "experimental evidence, data, observations, or numerical "
                    "results from the source subgraph, rather than only describing "
                    "a conclusion, mechanism, or qualitative judgment."
                ),
            }],
        )
        return self._call_llm_judge(
            CRITERION_JUDGE_SYSTEM_PROMPT,
            user_prompt,
            ["evid_07"],
        )

    @staticmethod
    def _keyword_fallback(question: GeneratedQuestion) -> dict[str, dict[str, Any]]:
        """无 LLM 时的关键词回退。"""
        has_cite = bool(EVID_CITE_PATTERN.search(question.text))
        return {
            "evid_07": {
                "passed": has_cite,
                "reason": (
                    "问题含证据引用要求标记" if has_cite
                    else "未检测到证据引用要求（关键词回退）"
                ),
            }
        }

    @staticmethod
    def _text_overlap(fragment: str, full_text: str, min_words: int = 3) -> bool:
        frag_words = set(fragment.lower().split())
        full_words = set(full_text.lower().split())
        overlap = frag_words & full_words
        return len(overlap) >= min(min_words, len(frag_words))

    @staticmethod
    def _semantic_related(text_a: str, text_b: str, min_overlap: int = 4) -> bool:
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "of", "in", "to",
            "and", "or", "that", "this", "for", "with", "on", "at", "by",
        }
        words_a = set(text_a.lower().split()) - stop_words
        words_b = set(text_b.lower().split()) - stop_words
        return len(words_a & words_b) >= min_overlap
