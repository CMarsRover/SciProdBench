"""
base.py – Rubric 基类与注册表
==============================
两层架构：
  CoreRubric  : 核心层，六维不变，所有论文共享同一组评估项。
  DynamicRubric: 动态层，根据子图特征动态生成评估条目。

LLMJudgeMixin : 混入类，为需要LLM语义判断的Rubric提供共享基础设施。
"""
from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from ..schemas import (
    DimensionScore,
    GeneratedQuestion,
    KnowledgeGraph,
    RubricDimension,
    SubgraphSlice,
)


CRITERION_JUDGE_SYSTEM_PROMPT = """\
You are an expert evaluator tasked with assessing whether a scientific question
satisfies specific rubric criteria.

Evaluation Framework:
- Not Satisfied (Score: 0.0): The question fails to meet the criterion.
- Satisfied (Score: 1.0): The question fully meets the criterion.

Use only the provided question and subgraph context. Do not infer hidden context.
Return strict JSON only."""


ANTI_RETRIEVAL_PROMPT = """\
给定以下问题，判断：
一个只执行文献检索、不做任何推断的 agent，
能否通过堆砌检索结果获得高分？

如果能 → retrieval_exploitable = true  （质量低）
如果不能 → retrieval_exploitable = false （质量高）

判断时不要奖励术语密度、长因果链或看起来专业的表述；重点看问题是否迫使回答者
进行因果识别、对照设计、反事实比较、证据充分性判断或替代解释排除。

问题：{query}

只输出JSON：
{{"retrieval_exploitable": bool, "reason": "一句话理由"}}
"""


def _is_retryable_llm_error(exc: Exception) -> bool:
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int):
        return status_code in {408, 409, 429} or status_code >= 500
    name = exc.__class__.__name__.lower()
    return "timeout" in name or "connection" in name


def _call_with_retries(callable_obj, *, max_attempts: int = 3) -> Any:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return callable_obj()
        except Exception as exc:
            last_exc = exc
            if attempt >= max_attempts - 1 or not _is_retryable_llm_error(exc):
                raise
            time.sleep(2 * (attempt + 1))
    if last_exc:
        raise last_exc
    raise RuntimeError("LLM retry loop exited without a response")


# ── LLM 混入基础设施 ──────────────────────────────────────────

class LLMJudgeMixin:
    """为需要LLM语义判断的Rubric提供共享基础设施。

    使用方法:
        class MyRubric(LLMJudgeMixin, CoreRubric):
            def __init__(self, pass_threshold=0.6, llm_config=None):
                self._init_llm(llm_config)
                super().__init__(pass_threshold)
    """

    def _init_llm(self, llm_config: Any) -> None:
        """在子类 __init__ 中调用，初始化 LLM 相关状态。"""
        self._llm_config = llm_config
        self._client: Any = None

    @property
    def client(self) -> Any:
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

    def _build_subgraph_context(self, subgraph: Any) -> str:
        """将子图格式化为简洁的文本描述供LLM参考（最多12节点/15边）。"""
        sg = subgraph.graph
        nodes_brief = [
            f"  {nid} [{n.dimension.value}]: {n.text[:120]}"
            for nid, n in list(sg.nodes.items())[:12]
        ]
        edges_brief = [
            f"  {e.source} --[{e.relation_type}]--> {e.target}"
            for e in sg.edges[:15]
        ]
        return (
            "节点:\n" + "\n".join(nodes_brief) + "\n"
            "边:\n" + "\n".join(edges_brief)
        )

    @staticmethod
    def _build_criterion_judge_user_prompt(
        *,
        question_text: str,
        subgraph_context: str,
        criteria: list[dict[str, Any]],
    ) -> str:
        """构建统一 rubric criterion judge prompt。"""
        criteria_blocks = []
        for criterion in criteria:
            criteria_blocks.append(
                "### {criterion_id}\n"
                "**Title**: {title}\n"
                "**Category**: {category}\n"
                "**Weight**: {weight}\n"
                "**Criterion**: {criterion}\n".format(
                    criterion_id=criterion["criterion_id"],
                    title=criterion.get("title", criterion["criterion_id"]),
                    category=criterion.get("category", "Explicit Criteria"),
                    weight=criterion.get("weight", 1.0),
                    criterion=criterion["criterion"],
                )
            )
        response_shape = {
            criterion["criterion_id"]: {
                "verdict": "[Not Satisfied/Satisfied]",
                "score": "[0.0/1.0]",
                "confidence": "[0.0-1.0]",
                "reasoning": "...",
                "evidence_quotes": ["..."],
                "missing_elements": ["..."],
            }
            for criterion in criteria
        }
        return (
            "## Document Content\n"
            f"{question_text}\n\n"
            "## Source Subgraph Context\n"
            f"{subgraph_context}\n\n"
            "## Rubric Criteria to Evaluate\n"
            + "\n".join(criteria_blocks)
            + "\n## Required Response Format\n"
            "Return one JSON object keyed by criterion_id exactly in this shape:\n"
            "```json\n"
            f"{json.dumps(response_shape, ensure_ascii=False, indent=2)}\n"
            "```"
        )

    def _call_llm_judge(
        self,
        system_prompt: str,
        user_prompt: str,
        keys: list[str],
    ) -> dict[str, dict[str, Any]]:
        """调用LLM并解析JSON输出，失败时返回failed状态。"""
        try:
            resp = _call_with_retries(
                lambda: self.client.chat.completions.create(
                    model=self._llm_config.model_name,
                    temperature=0.0,
                    max_tokens=512,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                )
            )
            raw = (resp.choices[0].message.content or "").strip()
            return self._parse_llm_output(raw, keys)
        except Exception as e:
            return {k: {"passed": False, "reason": f"LLM调用失败: {e}"} for k in keys}

    def _judge_retrieval_exploitability(self, query: str) -> dict[str, Any]:
        """判断问题是否可被纯检索堆料拿高分，作为复杂度偏差的对抗信号。"""
        if not self.use_llm:
            return {
                "retrieval_exploitable": False,
                "reason": "anti-retrieval judge unavailable",
                "score_multiplier": 1.0,
                "applicable": False,
            }
        try:
            resp = _call_with_retries(
                lambda: self.client.chat.completions.create(
                    model=self._llm_config.model_name,
                    temperature=0.0,
                    max_tokens=256,
                    messages=[
                        {
                            "role": "system",
                            "content": "你是科学问题质量评审专家。只输出严格 JSON。",
                        },
                        {
                            "role": "user",
                            "content": ANTI_RETRIEVAL_PROMPT.format(query=query),
                        },
                    ],
                )
            )
            raw = (resp.choices[0].message.content or "").strip()
            result = self._parse_anti_retrieval_output(raw)
            result["applicable"] = True
            return result
        except Exception as exc:
            return {
                "retrieval_exploitable": False,
                "reason": f"anti-retrieval judge failed: {exc}",
                "score_multiplier": 1.0,
                "applicable": False,
            }

    @staticmethod
    def _parse_anti_retrieval_output(raw: str) -> dict[str, Any]:
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not json_match:
            return {
                "retrieval_exploitable": False,
                "reason": "anti-retrieval output parse failed",
                "score_multiplier": 1.0,
            }
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            return {
                "retrieval_exploitable": False,
                "reason": "anti-retrieval JSON parse failed",
                "score_multiplier": 1.0,
            }
        raw_flag = data.get("retrieval_exploitable", False)
        if isinstance(raw_flag, str):
            flag = raw_flag.strip().lower() in {"true", "1", "yes", "y"}
        else:
            flag = bool(raw_flag)
        return {
            "retrieval_exploitable": flag,
            "reason": str(data.get("reason", "")).strip()[:300],
            "score_multiplier": 0.5 if flag else 1.0,
        }

    @staticmethod
    def _parse_llm_output(
        raw: str,
        keys: list[str],
    ) -> dict[str, dict[str, Any]]:
        """解析LLM返回的JSON字符串。"""
        json_match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not json_match:
            return {k: {"passed": False, "reason": "LLM输出无法解析"} for k in keys}
        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            return {k: {"passed": False, "reason": "JSON解析失败"} for k in keys}
        result: dict[str, dict[str, Any]] = {}
        for k in keys:
            if k in data and isinstance(data.get(k), dict):
                item = data.get(k, {})
            elif len(keys) == 1:
                item = data
            else:
                item = {}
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
            result[k] = {
                "passed": passed,
                "reason": str(reasoning),
                "score": max(0.0, min(1.0, numeric_score)),
                "confidence": item.get("confidence"),
                "evidence_quotes": item.get("evidence_quotes", []),
                "missing_elements": item.get("missing_elements", []),
            }
        return result


class AntiRetrievalJudge(LLMJudgeMixin):
    """对抗纯检索堆料的轻量 judge，用于控制 rewrite gate。"""

    def __init__(self, llm_config: Any = None):
        self._init_llm(llm_config)

    def evaluate(self, question: GeneratedQuestion | str) -> dict[str, Any]:
        query = question.text if isinstance(question, GeneratedQuestion) else str(question)
        return self._judge_retrieval_exploitability(query)


# ── 评估项 ────────────────────────────────────────────────────

@dataclass
class RubricItem:
    """单条评估项（核心层或动态层共用）"""
    item_id: str
    description: str
    weight: float = 1.0
    is_dynamic: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


# ── 核心层基类 ────────────────────────────────────────────────

class CoreRubric(ABC):
    """核心层 Rubric 基类 — 六维之一，固定不变。"""

    dimension: RubricDimension
    pass_threshold: float = 0.6

    def __init__(self, pass_threshold: float = 0.6):
        self.pass_threshold = pass_threshold
        self._core_items = self._define_core_items()

    @abstractmethod
    def _define_core_items(self) -> list[RubricItem]:
        """定义该维度的核心评估项（跨论文不变）。"""

    @abstractmethod
    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> DimensionScore:
        """执行评估，返回该维度的得分。"""

    def _make_score(
        self,
        score: float,
        details: str,
        sub_items: list[dict[str, Any]] | None = None,
        applicable: bool = True,
    ) -> DimensionScore:
        return DimensionScore(
            dimension=self.dimension,
            score=round(max(0.0, min(1.0, score)), 4),
            passed=score >= self.pass_threshold,
            details=details,
            sub_items=sub_items or [],
            applicable=applicable,
        )


# ── 动态层基类 ────────────────────────────────────────────────

class DynamicRubric(ABC):
    """动态层 Rubric 基类 — 根据子图特征动态选择评估条目。"""

    @abstractmethod
    def generate_items(
        self,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> list[RubricItem]:
        """根据子图内容动态生成评估条目。"""

    @abstractmethod
    def evaluate_item(
        self,
        item: RubricItem,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        full_graph: KnowledgeGraph,
    ) -> dict[str, Any]:
        """评估单条动态项，返回 {score, passed, details}。"""


# ── 注册表 ────────────────────────────────────────────────────

class RubricRegistry:
    """管理核心层和动态层 rubric 的注册与检索。"""

    def __init__(self):
        self._core: dict[RubricDimension, CoreRubric] = {}
        self._dynamic: list[DynamicRubric] = []

    def register_core(self, rubric: CoreRubric) -> None:
        self._core[rubric.dimension] = rubric

    def register_dynamic(self, rubric: DynamicRubric) -> None:
        self._dynamic.append(rubric)

    @property
    def core_rubrics(self) -> dict[RubricDimension, CoreRubric]:
        return dict(self._core)

    @property
    def dynamic_rubrics(self) -> list[DynamicRubric]:
        return list(self._dynamic)

    def get_core(self, dim: RubricDimension) -> CoreRubric | None:
        return self._core.get(dim)

    def build_default(
        self,
        pass_threshold: float = 0.6,
        llm_config: Any = None,
    ) -> RubricRegistry:
        """注册全部六维核心 rubric + 默认动态 rubric。

        Args:
            pass_threshold: 各维度通过阈值
            llm_config: LLMConfig, 传入后 counterfactual 等维度使用 LLM 判断
        """
        from .structure import StructureAlignmentRubric
        from .evidence import EvidenceAlignmentRubric
        from .mechanism import MechanismAlignmentRubric
        from .boundary import BoundaryAlignmentRubric
        from .counterfactual import CounterfactualRubric
        from .citation import CitationAlignmentRubric

        # 纯规则维度
        for cls in (StructureAlignmentRubric, CitationAlignmentRubric):
            self.register_core(cls(pass_threshold=pass_threshold))

        # LLM+规则混合维度：传入 llm_config 以启用语义层判断
        for cls in (
            EvidenceAlignmentRubric,
            MechanismAlignmentRubric,
            BoundaryAlignmentRubric,
        ):
            self.register_core(cls(
                pass_threshold=pass_threshold,
                llm_config=llm_config,
            ))

        self.register_core(CounterfactualRubric(
            pass_threshold=pass_threshold,
            llm_config=llm_config,
        ))
        return self
