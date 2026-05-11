"""
counterfactual.py – 反事实/鲁棒 Rubric
========================================
双层评估:
  拓扑层 (cf_01~02): 图结构鲁棒性，快速、确定性
  语义层 (cf_03~05): LLM 判断问题文本的反事实推理质量

语义层检查:
  cf_03: 问题是否蕴含反事实思维（若 X 不成立会怎样）
  cf_04: 问题能否引导出非平凡推理（不能靠删一个词就回答）
  cf_05: 问题是否考虑了替代解释（排除竞争假说）
"""
from __future__ import annotations

import json
import re
from collections import deque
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
    _call_with_retries,
)

CF_JUDGE_SYSTEM_PROMPT = """\
你是科学问题质量评审专家，专门评估问题的"反事实推理能力"。

一个好的科学问题应该能引导出"如果关键条件/证据/机制改变，结论是否还成立"的思考。

请对给定问题进行三项评判，每项给出 pass/fail 和简短理由。严格输出 JSON。"""

CF_JUDGE_USER_TEMPLATE = """\
## 问题
{question_text}

## 来源子图上下文
{subgraph_context}

## 评判标准

### cf_03: 反事实蕴含
问题是否蕴含反事实思维？即：回答此问题时，是否需要考虑"若某个关键前提/证据/条件不成立，结论会如何变化"？
- pass: 问题天然要求推理"移除/改变某要素后的后果"
- fail: 问题只要求正面描述现有事实，不涉及条件变更

### cf_04: 推理非平凡性
回答此问题是否需要多步推理？还是只需从子图中摘抄一个事实即可回答？
- pass: 需要综合多个节点/边的信息，或进行推理链条组合
- fail: 答案可直接从单个节点文本中提取

### cf_05: 替代解释考虑
问题是否引导考虑替代解释或竞争假说？即回答时是否需要排除其他可能性？
- pass: 问题隐含或显式要求考虑"还有没有其他解释"
- fail: 问题假定唯一解释路径，不鼓励替代思考

请输出:
```json
{{
  "cf_03": {{"passed": true/false, "reason": "..."}},
  "cf_04": {{"passed": true/false, "reason": "..."}},
  "cf_05": {{"passed": true/false, "reason": "..."}}
}}
```"""

# 正则回退: 当 LLM 不可用时的关键词检测
CF_KEYWORD_PATTERN = re.compile(
    r"如果|若|假[设如]|假定|倘若|一旦|万一|即[使便]"
    r"|without\b|if\b.*(?:not|remov|absent|lack|without)"
    r"|what\s+(?:would|could|might)\s+happen"
    r"|would\s+(?:still|change|differ|remain)"
    r"|in\s+the\s+absence\s+of"
    r"|alternatively|other\s+explanation|competing\s+hypothes",
    re.IGNORECASE,
)

ALTERNATIVE_PATTERN = re.compile(
    r"还是|或者|另一种|替代|其他可能|排除|竞争假[说设]|其他解释"
    r"|alternatively|other\s+explanation|competing|rival|rule\s+out",
    re.IGNORECASE,
)


class CounterfactualRubric(CoreRubric):
    dimension = RubricDimension.COUNTERFACT

    def __init__(
        self,
        pass_threshold: float = 0.6,
        llm_config: LLMConfig | None = None,
    ):
        self._llm_config = llm_config
        self._client = None
        super().__init__(pass_threshold)

    @property
    def client(self):
        if self._client is None and self._llm_config and self._llm_config.api_key:
            from openai import OpenAI
            kwargs: dict[str, Any] = {"api_key": self._llm_config.api_key}
            if self._llm_config.api_base_url:
                kwargs["base_url"] = self._llm_config.api_base_url
            self._client = OpenAI(**kwargs)
        return self._client

    @property
    def use_llm(self) -> bool:
        return self.client is not None

    def _define_core_items(self) -> list[RubricItem]:
        return [
            RubricItem("cf_01", "移除 seed 节点后子图断裂（seed 是关键节点）"),
            RubricItem("cf_02", "移除最高置信度 evidence 后 claim 仍有支撑路径"),
            RubricItem("cf_03", "问题蕴含反事实思维（若 X 不成立会怎样）"),
            RubricItem("cf_04", "回答需多步推理（非单节点摘抄）"),
            RubricItem("cf_05", "问题引导考虑替代解释或竞争假说"),
        ]

    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        sub = subgraph.graph
        items: list[dict[str, Any]] = []

        if len(sub.nodes) < 2:
            return self._make_score(
                1.0, "子图节点数不足，反事实检查不适用", [],
                applicable=False,
            )

        # ── 拓扑层 ─────────────────────────────────────────

        # cf_01: seed 节点重要性
        seed = subgraph.seed_node
        without_seed = {k for k in sub.nodes if k != seed}
        seed_edges = [
            e for e in sub.edges
            if e.source != seed and e.target != seed
        ]
        components_after = self._count_components(without_seed, seed_edges)
        seed_critical = components_after > 1
        items.append({
            "item": "cf_01",
            "passed": seed_critical,
            "detail": (
                f"移除 seed 后 {components_after} 个连通分量"
                if seed_critical else "移除 seed 后仍连通"
            ),
        })

        # cf_02: evidence 移除后 claim 支撑
        evidence_nodes = sorted(
            [n for n in sub.nodes.values() if n.dimension.value == "evidence"],
            key=lambda x: -x.confidence,
        )
        claim_nodes = [
            n for n in sub.nodes.values() if n.dimension.value == "claim"
        ]
        if evidence_nodes and claim_nodes:
            top_evid = evidence_nodes[0]
            remaining_edges = [
                e for e in sub.edges
                if e.source != top_evid.local_id and e.target != top_evid.local_id
            ]
            claim_ids = {n.local_id for n in claim_nodes}
            remaining_evid_ids = {n.local_id for n in evidence_nodes[1:]}
            still_supported = any(
                e.source in remaining_evid_ids and e.target in claim_ids
                and e.relation_type == "supports"
                for e in remaining_edges
            )
            items.append({
                "item": "cf_02",
                "passed": still_supported,
                "detail": (
                    "移除最强 evidence 后 claim 仍有支撑"
                    if still_supported else "移除最强 evidence 后 claim 失去支撑"
                ),
            })
        else:
            items.append({
                "item": "cf_02",
                "passed": True,
                "detail": "无 evidence-claim 路径可测",
            })

        # ── 语义层 ─────────────────────────────────────────

        if self.use_llm:
            llm_results = self._llm_judge(question, subgraph)
        else:
            llm_results = self._keyword_fallback(question)

        for key in ("cf_03", "cf_04", "cf_05"):
            r = llm_results.get(key, {"passed": False, "reason": "未知"})
            items.append({
                "item": key,
                "passed": r["passed"],
                "detail": r["reason"],
                "confidence": r.get("confidence"),
                "evidence_quotes": r.get("evidence_quotes", []),
                "missing_elements": r.get("missing_elements", []),
            })

        # ── 加权得分 ───────────────────────────────────────
        topo_score = (
            0.5 * (1.0 if items[0]["passed"] else 0.5)
            + 0.5 * (1.0 if items[1]["passed"] else 0.3)
        )
        semantic_score = sum(
            1.0 if items[i]["passed"] else 0.0 for i in (2, 3, 4)
        ) / 3.0

        # 拓扑层 30%, 语义层 70%
        score = 0.30 * topo_score + 0.70 * semantic_score

        mode = "LLM" if self.use_llm else "关键词"
        return self._make_score(
            score,
            f"反事实评估 ({mode}): {sum(1 for i in items if i['passed'])}/{len(items)} 通过",
            items,
        )

    def _llm_judge(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> dict[str, dict[str, Any]]:
        """用 LLM 评判问题的反事实推理质量。"""
        sg = subgraph.graph
        nodes_brief = [
            f"  {nid} [{n.dimension.value}]: {n.text[:150]}"
            for nid, n in sg.nodes.items()
        ]
        edges_brief = [
            f"  {e.source} --[{e.relation_type}]--> {e.target}"
            for e in sg.edges
        ]
        ctx = (
            "节点:\n" + "\n".join(nodes_brief) + "\n"
            "边:\n" + "\n".join(edges_brief)
        )

        user_prompt = LLMJudgeMixin._build_criterion_judge_user_prompt(
            question_text=question.text,
            subgraph_context=ctx,
            criteria=[
                {
                    "criterion_id": "cf_03",
                    "title": "Counterfactual Framing",
                    "category": "Explicit Criteria",
                    "weight": 0.70,
                    "criterion": (
                        "The question requires considering how the conclusion "
                        "would change if a key premise, evidence item, mechanism, "
                        "or condition were absent, altered, or invalid."
                    ),
                },
                {
                    "criterion_id": "cf_04",
                    "title": "Non-trivial Reasoning",
                    "category": "Implicit Criteria",
                    "weight": 0.70,
                    "criterion": (
                        "Answering the question requires multi-step reasoning "
                        "across more than one node or edge, not merely extracting "
                        "one fact from a single node."
                    ),
                },
                {
                    "criterion_id": "cf_05",
                    "title": "Alternative Explanations",
                    "category": "Implicit Criteria",
                    "weight": 0.70,
                    "criterion": (
                        "The question encourages considering alternative "
                        "explanations, competing hypotheses, confounders, or "
                        "ways to rule out a non-target explanation."
                    ),
                },
            ],
        )

        try:
            resp = _call_with_retries(
                lambda: self.client.chat.completions.create(
                    model=self._llm_config.model_name,
                    temperature=0.0,
                    max_tokens=1024,
                    messages=[
                        {"role": "system", "content": CRITERION_JUDGE_SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                )
            )
            raw = (resp.choices[0].message.content or "").strip()
            return self._parse_judge_output(raw)
        except Exception as e:
            return {
                "cf_03": {"passed": False, "reason": f"LLM 调用失败: {e}"},
                "cf_04": {"passed": False, "reason": f"LLM 调用失败: {e}"},
                "cf_05": {"passed": False, "reason": f"LLM 调用失败: {e}"},
            }

    @staticmethod
    def _parse_judge_output(raw: str) -> dict[str, dict[str, Any]]:
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not json_match:
            return {
                "cf_03": {"passed": False, "reason": "LLM 输出无法解析"},
                "cf_04": {"passed": False, "reason": "LLM 输出无法解析"},
                "cf_05": {"passed": False, "reason": "LLM 输出无法解析"},
            }
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            return {
                "cf_03": {"passed": False, "reason": "JSON 解析失败"},
                "cf_04": {"passed": False, "reason": "JSON 解析失败"},
                "cf_05": {"passed": False, "reason": "JSON 解析失败"},
            }

        result = {}
        for key in ("cf_03", "cf_04", "cf_05"):
            item = data.get(key, {})
            verdict = str(item.get("verdict", "")).lower()
            raw_score = item.get("score")
            try:
                numeric_score = float(raw_score)
            except (TypeError, ValueError):
                numeric_score = 1.0 if item.get("passed", False) else 0.0
            passed = (
                bool(item.get("passed", False))
                or verdict == "satisfied"
                or numeric_score >= 0.5
            )
            reasoning = item.get("reasoning", item.get("reason", "无理由"))
            result[key] = {
                "passed": passed,
                "reason": str(reasoning),
                "score": max(0.0, min(1.0, numeric_score)),
                "confidence": item.get("confidence"),
                "evidence_quotes": item.get("evidence_quotes", []),
                "missing_elements": item.get("missing_elements", []),
            }
        return result

    @staticmethod
    def _keyword_fallback(question: GeneratedQuestion) -> dict[str, dict[str, Any]]:
        """无 LLM 时的关键词回退。"""
        text = question.text

        has_cf = bool(CF_KEYWORD_PATTERN.search(text))
        has_alt = bool(ALTERNATIVE_PATTERN.search(text))

        # 多步推理的粗略判断：问题长度 + 含多个子句
        clause_count = len(re.split(r"[，,；;？?]", text))
        multi_step = clause_count >= 3

        return {
            "cf_03": {
                "passed": has_cf,
                "reason": (
                    "含反事实/条件变更标记" if has_cf
                    else "未检测到反事实思维标记（关键词回退）"
                ),
            },
            "cf_04": {
                "passed": multi_step,
                "reason": (
                    f"含 {clause_count} 个子句，需多步推理" if multi_step
                    else f"仅 {clause_count} 个子句，可能单步可答（关键词回退）"
                ),
            },
            "cf_05": {
                "passed": has_alt,
                "reason": (
                    "含替代解释/竞争假说标记" if has_alt
                    else "未检测到替代解释考虑（关键词回退）"
                ),
            },
        }

    @staticmethod
    def _count_components(
        node_ids: set[str],
        edges: list,
    ) -> int:
        if not node_ids:
            return 0
        adj: dict[str, set[str]] = {nid: set() for nid in node_ids}
        for e in edges:
            s = e.source if hasattr(e, "source") else e["source"]
            t = e.target if hasattr(e, "target") else e["target"]
            if s in adj and t in adj:
                adj[s].add(t)
                adj[t].add(s)
        visited: set[str] = set()
        components = 0
        for start in node_ids:
            if start in visited:
                continue
            components += 1
            q: deque[str] = deque([start])
            while q:
                cur = q.popleft()
                if cur in visited:
                    continue
                visited.add(cur)
                for nb in adj.get(cur, set()):
                    if nb not in visited:
                        q.append(nb)
        return components
