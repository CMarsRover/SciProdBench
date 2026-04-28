"""
Question Rewriter: rewrite/rescue questions based on rubric feedback.

优先级1护栏：
- 禁止引入原问题中不存在的专有名词/实体
- 只做结构调整、消歧、拆分，不得添加信息
- 返回改写后需做泄漏检测
"""

import json
import re
from dataclasses import dataclass
from openai import AsyncOpenAI


REWRITE_SYS = """\
You are a scientific question rewriting expert.

🚨 CRITICAL CONSTRAINTS (non-negotiable):
1. You may ONLY use entities/terms that already appear in the original question.
2. You MUST NOT introduce ANY new:
   - Gene/protein names (e.g., p53, BRCA1, LINE-1)
   - Drug/compound names (e.g., efavirenz, rapamycin)
   - Organism names not in original (e.g., C. elegans, zebrafish)
   - Technique acronyms not in original (e.g., CRISPR, ChIP-seq)
   - Author-named systems/assays (e.g., Western blot, ELISA)
   - Dataset/benchmark names (e.g., ImageNet, GLUE)
3. Your job is ONLY to:
   - Clarify ambiguous phrasing
   - Split compound questions
   - Remove hidden assumptions
   - Improve searchability (rephrase, NOT add)
4. If the feedback asks for something that would require adding new entities,
   respond with: "CANNOT_REWRITE: [reason]"
"""

REWRITE_WITH_FEEDBACK = """\
根据具体的 rubric feedback，对当前问题做最小化定向修复。

## 当前问题
{question}

## Rubric Feedback
{feedback}

## 护栏规则（必须遵守）
1. 只能使用原问题中已存在的实体/术语
2. 禁止引入任何新的基因名、蛋白名、药物名、生物名、技术缩写
3. 只做结构调整（消歧、拆分、改述），不添加新信息
4. 如果 feedback 要求的修改会引入新实体，返回 "CANNOT_REWRITE: [原因]"

## 输出要求
- 长度 20-200 词
- 直接输出改写后的问题文本
- 不要添加任何解释
- 如无法安全改写，返回 "CANNOT_REWRITE: ..."
"""

REWRITE_RESCUE = """\
前一次改写已失败，回到原始问题的语义意图重新构造。

## 原问题
{original}

## 上一轮失败的改写
{candidate}

## 失败原因
{failure_reason}

## 护栏规则（必须遵守）
1. 只能使用原问题中已存在的实体/术语
2. 禁止引入任何新的基因名、蛋白名、药物名、生物名、技术缩写
3. 重新构造问题，保持同一研究对象和核心机制
4. 如果无法安全改写，返回 "CANNOT_REWRITE: [原因]"

## 输出要求
- 长度 20-200 词
- 直接输出问题文本
- 如无法安全改写，返回 "CANNOT_REWRITE: ..."
"""

# 用于检测泄漏的正则模式
ENTITY_PATTERNS = [
    # 基因/蛋白名: 大写字母+数字组合, 如 TP53, BRCA1, IL-6
    r'\b[A-Z]{2,}[0-9]*[A-Za-z]*\b',
    # 酶名: 以 -ase 结尾
    r'\b\w+ase\b',
    # 受体/转录因子: 以 -or/-er/-in 结尾的专有名词
    r'\b[A-Z][a-z]*(?:or|er|in)\b',
    # 药物名: 以 -mab/-nib/-vir/-statin 等结尾
    r'\b\w+(?:mab|nib|vir|statin|pril|sartan|zole|cycline)\b',
    # 技术缩写: 3-6个大写字母
    r'\b[A-Z]{3,6}\b',
]


@dataclass
class RewriteResult:
    """改写结果，包含泄漏检测信息"""
    text: str
    success: bool
    leaked_entities: list[str]
    leakage_count: int
    original_entities: set[str]
    new_entities: set[str]


def extract_entities(text: str) -> set[str]:
    """从文本中提取可能的专有名词/实体"""
    entities = set()
    for pattern in ENTITY_PATTERNS:
        matches = re.findall(pattern, text)
        entities.update(m.lower() for m in matches if len(m) > 2)
    return entities


def detect_leakage(original: str, rewritten: str, threshold: int = 3) -> tuple[bool, list[str]]:
    """
    检测改写是否引入了新实体（泄漏检测）

    Returns:
        (has_leakage, leaked_entities)
    """
    orig_entities = extract_entities(original)
    new_entities = extract_entities(rewritten)

    leaked = new_entities - orig_entities
    # 过滤掉常见的非实体词
    common_words = {'the', 'and', 'for', 'with', 'from', 'this', 'that', 'which',
                    'are', 'was', 'were', 'been', 'being', 'have', 'has', 'had',
                    'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might',
                    'can', 'not', 'but', 'also', 'such', 'how', 'why', 'what', 'when'}
    leaked = {e for e in leaked if e.lower() not in common_words}

    return len(leaked) >= threshold, list(leaked)


class QuestionRewriter:

    # 泄漏阈值：超过此数量的新实体视为泄漏
    LEAKAGE_THRESHOLD = 3

    def __init__(self, config):
        base_url = getattr(config, "OPENAI_BASE_URL", "") or None
        self.client = AsyncOpenAI(api_key=config.OPENAI_API_KEY, base_url=base_url)
        self.model = config.OPENAI_MODEL

    async def rewrite_with_feedback(
        self, question: str, feedback: dict, check_leakage: bool = True
    ) -> RewriteResult:
        """
        根据反馈改写问题，返回带有泄漏检测的结果。

        Args:
            question: 原始问题
            feedback: rubric 反馈
            check_leakage: 是否检测泄漏

        Returns:
            RewriteResult 包含改写文本和泄漏检测信息
        """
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
        rewritten = resp.choices[0].message.content.strip()

        # 检查是否返回了 CANNOT_REWRITE
        if rewritten.startswith("CANNOT_REWRITE"):
            return RewriteResult(
                text=question,  # 返回原问题
                success=False,
                leaked_entities=[],
                leakage_count=0,
                original_entities=extract_entities(question),
                new_entities=set(),
            )

        # 泄漏检测
        orig_entities = extract_entities(question)
        new_entities = extract_entities(rewritten)
        leaked = list(new_entities - orig_entities)

        has_leakage, leaked_list = detect_leakage(
            question, rewritten, self.LEAKAGE_THRESHOLD
        )

        return RewriteResult(
            text=rewritten if not has_leakage else question,  # 泄漏时返回原问题
            success=not has_leakage,
            leaked_entities=leaked_list,
            leakage_count=len(leaked_list),
            original_entities=orig_entities,
            new_entities=new_entities,
        )

    async def rescue(
        self, original: str, failed_candidate: str, failure_reason: str,
        check_leakage: bool = True
    ) -> RewriteResult:
        """
        紧急改写：完全重构问题。

        Returns:
            RewriteResult 包含改写文本和泄漏检测信息
        """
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
        rewritten = resp.choices[0].message.content.strip()

        # 检查是否返回了 CANNOT_REWRITE
        if rewritten.startswith("CANNOT_REWRITE"):
            return RewriteResult(
                text=original,
                success=False,
                leaked_entities=[],
                leakage_count=0,
                original_entities=extract_entities(original),
                new_entities=set(),
            )

        # 泄漏检测（rescue 时对原始问题检测）
        orig_entities = extract_entities(original)
        new_entities = extract_entities(rewritten)
        leaked = list(new_entities - orig_entities)

        has_leakage, leaked_list = detect_leakage(
            original, rewritten, self.LEAKAGE_THRESHOLD
        )

        return RewriteResult(
            text=rewritten if not has_leakage else original,
            success=not has_leakage,
            leaked_entities=leaked_list,
            leakage_count=len(leaked_list),
            original_entities=orig_entities,
            new_entities=new_entities,
        )

    # 兼容旧接口的简化方法
    async def rewrite_simple(self, question: str, feedback: dict) -> str:
        """简化接口：只返回文本，用于向后兼容"""
        result = await self.rewrite_with_feedback(question, feedback)
        return result.text

    async def rescue_simple(
        self, original: str, failed_candidate: str, failure_reason: str
    ) -> str:
        """简化接口：只返回文本，用于向后兼容"""
        result = await self.rescue(original, failed_candidate, failure_reason)
        return result.text
