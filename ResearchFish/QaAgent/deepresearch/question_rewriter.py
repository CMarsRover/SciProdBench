"""
Question Rewriter: rewrite/rescue questions based on rubric feedback.
"""

import json
from openai import AsyncOpenAI


REWRITE_SYS = "You are a scientific question rewriting expert."

REWRITE_WITH_FEEDBACK = """\
根据具体的 rubric feedback,对当前问题做最小化定向修复.

## 当前问题
{question}

## Rubric Feedback
{feedback}

只修改 feedback 指出的部分; feedback 未涉及的内容保持原样.
长度 20-200 词. 直接输出改写后的问题文本,不要添加任何解释.
"""

REWRITE_RESCUE = """\
前一次改写已失败,回到原始问题的语义意图重新构造.

## 原问题
{original}

## 上一轮失败的改写
{candidate}

## 失败原因
{failure_reason}

不要在失败版本上修补. 重新构造一个新问题,保持同一研究对象和核心机制.
长度 20-200 词. 直接输出问题文本.
"""


class QuestionRewriter:

    def __init__(self, config):
        base_url = getattr(config, "OPENAI_BASE_URL", "") or None
        self.client = AsyncOpenAI(api_key=config.OPENAI_API_KEY, base_url=base_url)
        self.model = config.OPENAI_MODEL

    async def rewrite_with_feedback(self, question: str, feedback: dict) -> str:
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": REWRITE_SYS},
                {"role": "user", "content": REWRITE_WITH_FEEDBACK.format(
                    question=question,
                    feedback=json.dumps(feedback, ensure_ascii=False),
                )},
            ],
            temperature=0.4,
            max_tokens=500,
        )
        return resp.choices[0].message.content.strip()

    async def rescue(self, original: str, failed_candidate: str, failure_reason: str) -> str:
        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": REWRITE_SYS},
                {"role": "user", "content": REWRITE_RESCUE.format(
                    original=original,
                    candidate=failed_candidate,
                    failure_reason=failure_reason,
                )},
            ],
            temperature=0.5,
            max_tokens=500,
        )
        return resp.choices[0].message.content.strip()
