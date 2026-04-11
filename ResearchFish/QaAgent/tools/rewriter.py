"""
rewriter.py – LLM 改写器
===========================
将模板生成的问题改写为流畅自然的科学问题。
支持：
  - 根据 rubric 反馈做定向改写
  - 保持科学精确性同时提升可读性
  - 支持多轮迭代改写
"""
from __future__ import annotations

import json
import re
from typing import Any

from openai import OpenAI

from ..config import LLMConfig
from ..schemas import GeneratedQuestion, RubricResult


REWRITE_SYSTEM_PROMPT = """\
你是一个科学问题改写专家。你的任务是将模板生成的科学问题改写为流畅、自然、精确的形式。

## 改写原则
1. **保持科学精确性**：不改变问题的核心语义和所考察的知识点
2. **提升可读性**：消除模板感，使问题读起来像人类专家提出的
3. **保留关键术语**：保留专业术语和关键概念
4. **适当上下文化**：如果问题过于抽象，可以添加必要的背景信息
5. **控制长度**：改写后的问题应在 20-200 词之间
6. **避免未锚定指代**：不要使用“该研究体系/上述证据/this system/presented evidence”等未给出指代对象的表达
7. **证据指代要落地**：若提到“证据/数据/结果”，应点名至少1-2个可定位的实验或观测线索
8. **比较要具体**：若问题涉及“比较/强弱/差异”，必须写出比较对象与比较维度

## 输出格式
直接输出改写后的问题文本，不要添加任何解释或标注。
"""

REWRITE_WITH_FEEDBACK_PROMPT = """\
你是一个科学问题改写专家。请根据以下 rubric 评估反馈，改写问题以提升质量。

## 当前问题
{question}

## Rubric 反馈
{feedback}

## 改写要求
1. 针对反馈中指出的问题进行定向修改
2. 保持科学精确性
3. 提升可读性
4. 改写后的问题应在 20-200 词之间
5. 若反馈涉及 evidence/structure，请优先修复未锚定指代，并补足可定位证据锚点
6. 若反馈涉及比较表达，请明确比较对象和比较维度（例如证据强度/机制覆盖/边界约束）

## 输出格式
直接输出改写后的问题文本，不要添加任何解释或标注。
"""


class Rewriter:
    """LLM 改写器：将模板问题改写为流畅自然的科学问题。"""

    def __init__(self, config: LLMConfig):
        client_kwargs: dict[str, Any] = {"api_key": config.api_key}
        if config.api_base_url:
            client_kwargs["base_url"] = config.api_base_url
        self.client = OpenAI(**client_kwargs)
        self.model = config.model_name
        self.temperature = config.temperature

    def rewrite(self, question: GeneratedQuestion) -> GeneratedQuestion:
        """改写单个问题，返回新的 GeneratedQuestion。"""
        user_prompt = f"请改写以下科学问题：\n\n{question.text}"

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature + 0.1,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        choice = response.choices[0]
        # 若因 token 超限被截断，直接保留原问题
        if getattr(choice, "finish_reason", None) == "length":
            return question
        rewritten = (choice.message.content or "").strip()
        rewritten = self._clean_output(rewritten)

        if not rewritten or len(rewritten) < 10:
            return question

        new_q = GeneratedQuestion(
            question_id=question.question_id,
            text=rewritten,
            source_subgraph=question.source_subgraph,
            target_dimensions=question.target_dimensions,
            expected_answer_elements=question.expected_answer_elements,
            metadata={
                **question.metadata,
                "original_text": question.text,
                "rewrite_count": question.metadata.get("rewrite_count", 0) + 1,
            },
        )
        return new_q

    def rewrite_with_feedback(
        self,
        question: GeneratedQuestion,
        rubric_result: RubricResult,
    ) -> GeneratedQuestion:
        """根据 rubric 反馈做定向改写。"""
        feedback_parts = []
        for dim, score in rubric_result.scores.items():
            if not score.passed:
                feedback_parts.append(f"- {dim.value}: {score.details}")
                for sub in score.sub_items:
                    if not sub.get("passed"):
                        feedback_parts.append(f"  - {sub.get('item', '')}: {sub.get('detail', '')}")

        if not feedback_parts:
            return self.rewrite(question)

        feedback_text = "\n".join(feedback_parts)
        user_prompt = REWRITE_WITH_FEEDBACK_PROMPT.format(
            question=question.text,
            feedback=feedback_text,
        )

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature + 0.1,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        choice = response.choices[0]
        # 若因 token 超限被截断，直接保留原问题
        if getattr(choice, "finish_reason", None) == "length":
            return question
        rewritten = (choice.message.content or "").strip()
        rewritten = self._clean_output(rewritten)

        if not rewritten or len(rewritten) < 10:
            return question

        new_q = GeneratedQuestion(
            question_id=question.question_id,
            text=rewritten,
            source_subgraph=question.source_subgraph,
            target_dimensions=question.target_dimensions,
            expected_answer_elements=question.expected_answer_elements,
            metadata={
                **question.metadata,
                "original_text": question.metadata.get("original_text", question.text),
                "rewrite_count": question.metadata.get("rewrite_count", 0) + 1,
                "feedback_applied": True,
            },
        )
        return new_q

    @staticmethod
    def _clean_output(text: str) -> str:
        text = re.sub(r"^[\"']|[\"']$", "", text.strip())
        text = re.sub(r"^(改写后的?问题[:：]\s*)", "", text, flags=re.IGNORECASE)
        text = text.strip()

        # 轻量兜底：减少常见未锚定表述，避免“上文依赖”问题直接漏出
        text = re.sub(r"\bthis system\b", "the explicitly described experimental setup", text, flags=re.IGNORECASE)
        text = re.sub(r"\bpresented evidence\b", "the explicitly stated evidence", text, flags=re.IGNORECASE)
        text = re.sub(r"该研究体系", "本文所述具体实验体系", text)
        text = re.sub(r"所呈现的实验证据", "题干中明确列出的实验与观测证据", text)
        return text
