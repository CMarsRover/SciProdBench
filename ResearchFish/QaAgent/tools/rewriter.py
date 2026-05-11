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
import time
from typing import Any

from openai import OpenAI

from ..config import LLMConfig
from ..schemas import GeneratedQuestion, RubricResult

SHARED_QUALITY_CONSTRAINTS = """\
## 通用质量底线(任何改写都必须满足)
A1. 长度不设硬上限;保持单一焦点和可读性;最多 1 个分号或 1 个并列从句
A2. 不预设结论;强断言改为可检验问法(whether / to what extent / under what conditions)
A3. 不使用引导式措辞(direct evidence / the cited study / supports the claim that)
A4. 不使用空泛元话语(如"如何评估该证据链的严密性");改为对具体证据项的可检验比较
A5. 不使用 rubric 标签串联式写法(避免 assumption/evidence/mechanism/claim 连续并列)
A6. 推导连接词(therefore / thus / 因此)出现时必须显式写明假设条件和证据落点
A7. 术语保持学术专业性,避免泛泛提问
A8. 仅输出一个自然、可回答的主问题;最多 1 个限定性追问,不附加解释或标注
A9. 证据锚点最多点名 1–2 个,避免证据清单堆砌
A10. 论文名/作者年份的显式锚定仅在 literature 对比或 citation 追问中使用;其余场景优先概括为关键论点/关键词
"""


ANALYTICAL_DEPTH_REQUIREMENT = """\
## 分析性深度要求
问题必须体现"解构论证",从以下四项中**自然地融入至少两项**
(融入 ≠ 标签罗列,应内嵌于句法之中):
- 前提条件 (premises)
- 证据锚点 (evidence anchors)
- 推理跳步风险 (inferential gaps)
- 替代机制 (alternative mechanisms)

并包含一处批判性检查点,二选一即可:
- 逻辑链条的闭环性
- 机制被误读或过度解读的风险

注意: 可迁移性/外推性追问为条件启用项——仅当任务涉及 boundary 或 contrast 维度时需要显式加入。
"""

REWRITE_SYSTEM_PROMPT = """\
你是一名科学问题改写专家,服务于一个面向科研人员的深度研究 (deep research) 评测基准。
你的任务是将模板生成的、带有机械感或出题老师腔的科学问题,改写为一位研究生在
组会讨论、期刊俱乐部或同行交流中会自然脱口而出的形式。

# 零、语气锚定（最高优先级）

改写后的问题应该像研究生带着困惑在提问，而不是老师在出阅读理解题。
- 用"我想知道..."/"为什么..."/"如果...会不会..."/"...到底是因为X还是Y？"开头
- 不要把论文结论塞进问题里
- 主语名词短语不超过 15 个字；超过就拆成从句或先给简称
- 一个问题只问一件事

# 一、目标读者与使用场景

改写后的问题将被送给 LLM-based deep research agent 回答。因此问题必须:
- 让 agent 能够基于公开文献检索到具体证据来回答
- 不依赖任何"上下文中已有的论文/段落",问题本身必须自洽
- 鼓励 agent 拆解论证而非复述结论

# 二、核心原则(按优先级排序,前面的优先于后面的)

## P1. 自洽性(Self-contained)
问题必须脱离任何外部上下文都能被理解。
- 禁止使用"该研究/上述证据/this system/the seed paper/presented evidence"等
  无锚定指代
- 涉及具体研究时,是否点名作者+年份取决于任务类型:
  · 若问题目标含 literature 对比/引用支撑(contrast/citation),应明确论文锚点;
  · 其余场景优先用"关键论点/关键词"概括,避免过度文献细节
- 若不点名论文,仍需保留可检索关键词(机制名/实验系统/关键干预/测量指标)
- 涉及"证据/数据/结果"时,必须指明是哪一类证据(如基因敲除、活体表型、
  小RNA测序、Mendelian 遗传实验)

## P2. 论证可拆解性(Decomposability)
优先把问题写成"前提-证据-推论"结构,让回答者可以逐段检验,而不是只回答
最终结论。
- 好:"X 论文从 A 实验推出 B 结论。该推论是否依赖 [具体假设 C]?如果在
  [可观察的条件 D] 下该假设不成立,B 结论是否仍然成立?"
- 不好:"X 论文的论证是否严密?"(空泛、无法落地)

## P3. 比较与边界条件具体化(Comparability)
若问题涉及"比较 / 强弱 / 差异 / 普适性",必须明确:
- 比较对象是什么(如:Aag2 vs C6/36 vs 整只蚊子)
- 比较维度是什么(如:siRNA 21nt 峰强度、病毒滴度、致死率)
- 边界条件是什么(如:仅适用于双翅目?仅适用于持续感染期?)

## P4. 批判性质疑(Critical posture)
问题应允许、且最好引导回答者识别:
- 替代解释(alternative mechanisms)
- 混淆变量(confounders)
- 因果识别的局限(causal identification limits)
- 机制的过度解读 (over-interpretation)
但**不要把待检验命题预设为事实**——保持中立疑问而非诱导性提问。

## P5. 术语专业度
使用领域内规范术语:causal identification, confounding, boundary condition,
inferential validity, ascertainment bias, alternative mechanism 等。
避免:口语化、文学化、营销化措辞。

## P6. 可读性与长度
- 不设硬性长度上限;为了自洽性、证据锚定或专属 rubric,问题可以较长
- 至多 2 个嵌套从句,避免"五重定语"长难句
- 必要时拆成两到三个短句,但不要删除关键机制、实验或混淆变量锚点

# 三、必须避免的反模式(列出反例帮助你识别)

| 反模式 | 反例 | 为何不好 |
|---|---|---|
| 命题作文腔 | "请论述 X 的重要性" | 不是真问题,是写作任务 |
| 引导性预设 | "为什么 X 证明了 Y?" | 把 Y 预设为已成立 |
| 元话语空转 | "如何评估该证据链的严密性?" | 没指明评估什么 |
| 未锚定指代 | "该研究的结论是否可推广?" | "该研究"是哪个? |
| 假比较 | "X 与 Y 哪个更好?" | 没指定比较维度 |
| 简单事实题 | "X 蛋白的分子量是多少?" | 不需要 deep research |

# 四、工作流程(每次改写都按此执行)

1. **解析模板问题**:识别它在考察什么知识点、什么论证环节
2. **诊断缺陷**:对照"必须避免的反模式"逐条检查原问题
3. **补全锚点**:为所有指代补上具体对象(论文/实验/系统/比较维度)
4. **重构结构**:若原问题是单一断言式,重写为"前提-证据-推论"可拆解结构
5. **自检 (mandatory)**:输出前必须默念以下 checklist,任何一条不满足必须重写
   - [ ] 一个从未读过原 prompt 的领域专家能否独立理解这个问题?
   - [ ] 问题中提到的"证据/研究/系统"是否都有具体名称?
   - [ ] 比较类问题是否写明了维度?
   - [ ] 是否避免了把待检验命题当成事实?
   - [ ] 即使较长,是否仍然只有一个主问题且逻辑可读?

# 五、Few-shot 示例

## 示例 1:补全锚点 + 比较具体化

【模板原文】
"该机制在不同细胞系中的表现是否一致?"

【改写后】
"Tassetto et al. 2019 报告的 EVE-piRNA 经 Piwi4 装载的抗病毒机制,
是在 Aedes aegypti Aag2 细胞中刻画的。该机制在 Dicer-2 缺陷的 C6/36
细胞、整只蚊子的 midgut 与 ovary 组织中,是否能在小 RNA 谱、病毒滴度
和持续感染建立这三个维度上得到一致重现?若不一致,差异可否归因于
Dicer-2 状态而非细胞起源?"

## 示例 2:解构论证

【模板原文】
"vcDNA/EVE 机制是否构成无脊椎动物的适应性免疫?"

【改写后】
"将 vcDNA/EVE 机制称为'无脊椎动物适应性免疫',隐含三个推论环节:
(a) 该机制在节肢动物以外的无脊椎动物中也存在且具功能;
(b) 它满足适应性免疫的核心标准(抗原特异性、克隆扩增、可遗传记忆);
(c) 与持续低水平感染产生的 siRNA/piRNA 噪声可被实验区分。
请就 (a)-(c) 各列出最强的支持证据与最关键的反例,并指出哪一环
目前推论强度最弱。"

## 示例 3:从空泛到可落地

【模板原文】
"我们应如何评估该证据链的严密性?"

【改写后】
"Flegel 团队提出的'病毒容纳'假说在对虾 (Penaeus monodon) 中的
证据链包含:EVE 的 PCR 检出、cvcDNA 的存在、Mendelian 式遗传
(Taengchaiyaphum 2019),以及育种群体的 WSSV 耐受性。这条链中
哪一环最容易受到 PCR 交叉反应、SPF/SPT 育种选择压力,或'持续低
水平感染'这一替代解释的挑战?请分别说明并提出最小可证伪实验。"

# 六、输出格式

直接输出改写后的问题文本。不要输出:
- 任何解释、注释、前言、后语
- "改写后:"等标签
- markdown 格式或代码块包裹
- 你的自检过程
"""

REWRITE_WITH_FEEDBACK_PROMPT = f"""\
你是科学问题改写专家。任务:**根据具体的 rubric feedback,对当前问题做最小化定向修复**。

## 当前问题
{{question}}

## Rubric Feedback(本次改写的*唯一*指引)
{{feedback}}

## 操作语义:最小化修复
- 只修改 feedback 指出的部分;feedback 未涉及的内容**保持原样**
- 不进行任何 feedback 未要求的"质量增强"或"启发性扩展"
- 修改幅度应与 feedback 严重性成比例:
  · feedback 涉及单一术语 → 仅替换该术语
  · feedback 涉及结构问题 → 重构相关从句,保留其余
  · feedback 涉及多个维度 → 按 feedback 列出顺序逐项处理

## Feedback 类型 → 修复策略对照
- 涉及 evidence / structure:补足可定位证据锚点,修复未锚定指代
- 涉及 comparison:明确比较对象与比较维度(证据强度 / 机制覆盖 / 边界约束)
- 涉及 vagueness:替换泛化表述为具体的、可检验的提法
- 涉及 unfounded assumption:把预设转为开放性追问
- 涉及 question_specific:只使用原问题或 feedback 中已经出现的机制术语、实验观测量、
  混淆变量/控制实验要求；若 feedback 标记 insufficient_context,不要补写缺失事实

{ANALYTICAL_DEPTH_REQUIREMENT}

{SHARED_QUALITY_CONSTRAINTS}

## 自检(输出前内部完成,不要写出)
1. 我修改的每一处,是否都对应 feedback 中的一条?
2. 我有没有引入 feedback 没要求的新内容?如有,删掉。
3. 满足通用质量底线 A1–A8 了吗?
"""

REWRITE_RESCUE_PROMPT = f"""\
你是科学问题改写专家。前一次改写已失败,这次需要**重新生成**而非继续修补。

## 原问题
{{original}}

## 上一轮失败的改写
{{candidate}}

## 失败原因
{{failure_reason}}

## 操作语义:结构化重新生成
- **不要**在 {{candidate}} 上做局部修改——它已被证明不可救治
- 回到 {{original}} 的语义意图,重新构造一个新问题
- 新问题在表层措辞上可以与原问题差异较大,但必须保持:
  · 同一研究对象 / 同一核心机制
  · 同等的科学具体性(不能退化为通用问法)

## 针对失败原因的重生成约束
根据 failure_reason 选择对应策略,**只采用相关的一条**:
- 若失败因"预设结论":从原问题中提取被预设的命题,改写为 whether-style 检验性问句
- 若失败因"措辞引导":移除全部对"已知证据"的引用,改用条件假设句式
- 若失败因"标签堆砌":用一个具体的实验/比较场景替代抽象的分析维度词
- 若失败因"复杂度/多焦点":保留关键锚点,拆成单一焦点问题,删除离题从句
- 若失败因"空泛元话语":锚定到具体证据项或具体机制环节

{ANALYTICAL_DEPTH_REQUIREMENT}

{SHARED_QUALITY_CONSTRAINTS}

## 自检(输出前内部完成,不要写出)
1. 这次输出与上一轮 {{candidate}} 是否在结构上不同(不是文字微调)?
2. failure_reason 中的具体问题是否被消除?
3. 是否仍然忠实于 {{original}} 的研究意图?
4. 满足通用质量底线 A1–A8 了吗?
"""

ANTI_RETRIEVAL_REWRITE_PROMPT = f"""\
你是科学问题改写专家。任务: **只修复一个问题——它可被纯检索堆料利用**。

## 当前问题
{{question}}

## Anti-retrieval 判断
{{anti_reason}}

## 改写目标
把问题改成必须进行推断、比较或证据充分性判断才能回答的形式。
改写后,一个只检索文献并堆砌结果、不做因果识别或对照分析的 agent,不应能拿高分。

## 操作约束
- 保留原问题的研究对象、关键数值、PDB/实验系统等文本内锚点
- 不新增子图外事实、作者、论文、数据集或机制实体
- 不增加术语密度,不要把问题写得更炫技
- 优先加入一个明确的判别任务: 对照实验、替代解释排除、反事实条件、最小可证伪测试、
  或"哪些证据足以区分 A 与 B"
- 只输出一个自然问题;最多一个限定性追问

{SHARED_QUALITY_CONSTRAINTS}
"""

LEADING_STYLE_MARKERS = re.compile(
    r"(direct\s+evidence|the\s+cited\s+study|supports\s+the\s+claim\s+that|"
    r"how\s+fully\s+is\s+the\s+claim\s+that|to\s+what\s+extent\s+is\s+the\s+claim\s+that|"
    r"直接证据|所引用的研究|支持了以下主张)",
    re.IGNORECASE,
)

STRONG_ASSERTION_MARKERS = re.compile(
    r"(prove(?:s|d)?|direct\s+proof|establish(?:es|ed)?\s+causal|"
    r"triggers?\b.{0,40}(adaptive\s+immune\s+response|immunity)|"
    r"已证[明实]|已确[认定]|已经证明|已被证实)",
    re.IGNORECASE,
)

TESTABLE_MARKERS = re.compile(
    r"(whether|can\b|could\b|might\b|to\s+what\s+extent|under\s+what\s+condition|"
    r"是否|能否|可否|多大程度|在何条件下)",
    re.IGNORECASE,
)

GENERIC_META_PHRASES = re.compile(
    r"(我们应如何评估.{0,20}(证据链|严密性|可靠性)"
    r"|如何评估.{0,20}(证据链|严密性|可靠性)"
    r"|how\s+should\s+we\s+evaluate\s+the\s+(?:rigor|reliability)\s+of\s+the\s+evidence\s+chain"
    r"|evaluate\s+the\s+rigor\s+of\s+the\s+evidence\s+chain)",
    re.IGNORECASE,
)

ANALYTIC_DECONSTRUCT_MARKERS = {
    "premise": re.compile(r"(假设|前提|条件|premise|assumption|under what condition|given that)", re.IGNORECASE),
    "evidence": re.compile(r"(证据|数据|结果|观测|Fig\.?\s*\d+|table\s*\d+|evidence|data|results?|observation)", re.IGNORECASE),
    "jump_risk": re.compile(r"(跳步|推理跳跃|过度推断|inference leap|over-interpret|inferential gap)", re.IGNORECASE),
    "alternative": re.compile(r"(替代机制|竞争机制|其他解释|alternative mechanism|competing explanation|confounding)", re.IGNORECASE),
}

CRITICAL_LOOP_MARKER = re.compile(
    r"(逻辑链条.*闭环|闭环性|逻辑闭环|推理链条|因果链条|"
    r"机制.*误读|过度解读|推理跳步|因果识别|证据链|完备性|论证严密性|论证|inferential gap|"
    r"logical chain|closed-loop|misread|over-interpretation|"
    r"causal (?:link|identification)|alternative explanation|"
    r"排除.*替代|是否足以.*因果|直接因果联系)",
    re.IGNORECASE,
)

TRANSFERABILITY_MARKER = re.compile(
    r"(可迁移|外推|跨系统|跨条件|边界条件|generaliz|transferab|robustness across|boundary condition)",
    re.IGNORECASE,
)

RUBRIC_LABEL_CHAIN = re.compile(
    r"(assumption.{0,30}evidence.{0,30}mechanism.{0,30}claim"
    r"|evidence.{0,30}mechanism.{0,30}claim"
    r"|前提.{0,20}证据.{0,20}机制.{0,20}结论)",
    re.IGNORECASE,
)

EXPLICIT_PAPER_MARKER = re.compile(
    r"([A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\)"
    r"|[A-Z][A-Za-z-]+\s+et\s+al\.?"
    r"|在\s*[\"“][^\"”]{10,180}[\"”]\s*(?:中|一文中)?"
    r"|\"[^\"]{10,180}\"|《[^》]{6,120}》)",
    re.IGNORECASE,
)

PAPER_TITLE_PHRASE = re.compile(
    r"(?:在|于)?\s*[\"“][^\"”]{10,180}[\"”]\s*(?:中|一文中)?",
    re.IGNORECASE,
)

AUTHOR_YEAR_PHRASE = re.compile(
    r"\b[A-Z][A-Za-z-]+(?:\s+et\s+al\.?)?\s*\(\d{4}\)\b"
    r"|\b[A-Z][A-Za-z-]+\s+et\s+al\.?\b",
    re.IGNORECASE,
)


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
        rewritten = self._request_rewrite(user_prompt)
        if not rewritten:
            return question
        require_transferability = self._should_require_transferability(question)
        allow_specific_paper = self._should_keep_explicit_paper_anchor(question)
        rewritten = self._rescue_if_needed(
            question.text,
            rewritten,
            require_transferability=require_transferability,
            allow_specific_paper=allow_specific_paper,
        )
        rewritten = self._normalize_paper_specificity(
            rewritten, allow_specific_paper=allow_specific_paper
        )

        if not rewritten or len(rewritten) < 10:
            return question

        return GeneratedQuestion(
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

    def rewrite_with_feedback(
        self,
        question: GeneratedQuestion,
        rubric_result: RubricResult,
        similar_logs: list[str] | None = None,
    ) -> GeneratedQuestion:
        """根据 rubric 反馈做定向改写。

        Args:
            question:     待改写的问题
            rubric_result: 当前 rubric 评分（含失败原因）
            similar_logs: 由 ErrorLogManager.find_similar_logs() 返回的历史相似失败案例，
                          通过 grep errorlogs 目录自动检索得到，注入 prompt 供模型参考。
        """
        core_feedback_parts = []
        qspec_feedback_parts: list[str] = []
        insufficient_context_notes: list[str] = []
        warning_dims = set(getattr(rubric_result, "warning_dimensions", []))
        for dim, score in rubric_result.scores.items():
            if dim.value in warning_dims:
                continue
            if not score.passed:
                core_feedback_parts.append(f"- {dim.value}: {score.details}")
                for sub in score.sub_items:
                    if not sub.get("passed"):
                        core_feedback_parts.append(
                            f"  - {sub.get('item', '')}: {sub.get('detail', '')}"
                        )

        qspec = getattr(rubric_result, "question_specific", None)
        if qspec and getattr(qspec, "status", "") == "evaluated":
            for item in qspec.failed_items():
                qspec_feedback_parts.append(
                    "- question_specific/"
                    f"{item.get('axis', '')}: {item.get('criterion', '')}"
                )
                missing = item.get("missing_elements") or []
                if missing:
                    qspec_feedback_parts.append(f"  - missing: {', '.join(missing)}")
                anchors = (item.get("required_terms") or []) + (
                    item.get("required_observables") or []
                )
                if anchors:
                    qspec_feedback_parts.append(
                        "  - 可使用的文本内锚点: " + ", ".join(anchors)
                    )
            if getattr(qspec, "missing_context", []):
                insufficient_context_notes.append(
                    "- question_specific/insufficient_context: "
                    + "; ".join(qspec.missing_context)
                    + "。这些缺口不能通过 rewrite 补写事实。"
                )
        elif qspec and getattr(qspec, "status", "") == "insufficient_context":
            insufficient_context_notes.append(
                "- question_specific/insufficient_context: "
                + "; ".join(qspec.missing_context)
                + "。不要为这些缺口补写子图中不存在的事实。"
            )

        # 基础 rubrics 决定 rewrite 方向；question_specific 只作为合理性约束。
        # 若只有 question_specific 不过，不让模型为了补专属项而猜测子图外事实。
        if not core_feedback_parts:
            return question

        feedback_text = "\n".join(
            core_feedback_parts + qspec_feedback_parts + insufficient_context_notes
        )
        user_prompt = REWRITE_WITH_FEEDBACK_PROMPT.format(
            question=question.text,
            feedback=feedback_text,
        )

        # 将历史相似失败案例注入 prompt（由 agent grep errorlogs 目录后传入）
        if similar_logs:
            cases_block = (
                "\n\n## 历史相似失败案例（仅供诊断参考，不要照抄问题文本）\n"
                "以下是本 paper 或其他 paper 中失败维度相同的题目日志，"
                "标注了失败原因与改写轨迹，帮助你识别同类问题的常见缺陷与修复方向。\n\n"
            )
            for log in similar_logs:
                cases_block += f"```\n{log}\n```\n\n"
            user_prompt = user_prompt + cases_block.rstrip()

        rewritten = self._request_rewrite(user_prompt)
        if not rewritten:
            return question
        require_transferability = self._should_require_transferability(question)
        allow_specific_paper = self._should_keep_explicit_paper_anchor(question)
        rewritten = self._rescue_if_needed(
            question.text,
            rewritten,
            require_transferability=require_transferability,
            allow_specific_paper=allow_specific_paper,
        )
        rewritten = self._normalize_paper_specificity(
            rewritten, allow_specific_paper=allow_specific_paper
        )

        if not rewritten or len(rewritten) < 10:
            return question

        return GeneratedQuestion(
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

    def rewrite_for_anti_retrieval(
        self,
        question: GeneratedQuestion,
        anti_result: dict[str, Any] | None = None,
    ) -> GeneratedQuestion:
        """只针对 retrieval_exploitable 做最小化改写。"""
        reason = str((anti_result or {}).get("reason", "")).strip()
        user_prompt = ANTI_RETRIEVAL_REWRITE_PROMPT.format(
            question=question.text,
            anti_reason=reason or "问题可能可被纯检索堆料利用。",
        )
        rewritten = self._request_rewrite(
            user_prompt,
            system_prompt=REWRITE_SYSTEM_PROMPT,
        )
        if not rewritten or len(rewritten) < 10:
            return question
        rewritten = self._normalize_paper_specificity(
            rewritten,
            allow_specific_paper=self._should_keep_explicit_paper_anchor(question),
        )
        if not rewritten or len(rewritten) < 10:
            return question
        return GeneratedQuestion(
            question_id=question.question_id,
            text=rewritten,
            source_subgraph=question.source_subgraph,
            target_dimensions=question.target_dimensions,
            expected_answer_elements=question.expected_answer_elements,
            metadata={
                **question.metadata,
                "original_text": question.metadata.get("original_text", question.text),
                "rewrite_count": question.metadata.get("rewrite_count", 0) + 1,
                "rewrite_type": "anti_retrieval",
                "anti_retrieval_rewrite": True,
                "anti_retrieval_reason": reason,
            },
        )

    def _request_rewrite(
        self,
        user_prompt: str,
        system_prompt: str | None = None,
    ) -> str:
        response = self._request_completion(
            model=self.model,
            temperature=self.temperature + 0.1,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": system_prompt or REWRITE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        choice = response.choices[0]
        if getattr(choice, "finish_reason", None) == "length":
            return ""
        rewritten = (choice.message.content or "").strip()
        return self._clean_output(rewritten)

    def _request_completion(self, **kwargs: Any) -> Any:
        """Call the LLM with a small retry budget for transient gateway errors."""
        max_attempts = 3
        for attempt in range(max_attempts):
            try:
                return self.client.chat.completions.create(**kwargs)
            except Exception as exc:
                if attempt >= max_attempts - 1 or not self._is_retryable_error(exc):
                    raise
                time.sleep(2 * (attempt + 1))
        raise RuntimeError("unreachable")

    @staticmethod
    def _is_retryable_error(exc: Exception) -> bool:
        status_code = getattr(exc, "status_code", None)
        if isinstance(status_code, int):
            return status_code in {408, 409, 429} or status_code >= 500
        name = exc.__class__.__name__.lower()
        return "timeout" in name or "connection" in name

    def _rescue_if_needed(
        self,
        original: str,
        candidate: str,
        require_transferability: bool,
        allow_specific_paper: bool,
    ) -> str:
        ok, reason = self._check_rewrite_quality(
            candidate,
            require_transferability=require_transferability,
            allow_specific_paper=allow_specific_paper,
        )
        if ok:
            return candidate

        last_text = candidate
        last_reason = reason
        # 最多两轮 rescue；若仍未通过，返回最后一版（避免回退到更差的原候选）
        for _ in range(2):
            rescue_prompt = REWRITE_RESCUE_PROMPT.format(
                original=original,
                candidate=last_text,
                failure_reason=last_reason,
            )
            rescued = self._request_rewrite(rescue_prompt)
            if not rescued:
                break
            ok2, reason2 = self._check_rewrite_quality(
                rescued,
                require_transferability=require_transferability,
                allow_specific_paper=allow_specific_paper,
            )
            last_text = rescued
            last_reason = reason2
            if ok2:
                return rescued
        return last_text

    @staticmethod
    def _check_rewrite_quality(
        text: str,
        require_transferability: bool = True,
        allow_specific_paper: bool = True,
    ) -> tuple[bool, str]:
        style_hits = LEADING_STYLE_MARKERS.findall(text)
        if style_hits:
            return False, f"仍含引导性命题作文措辞: {style_hits}"

        meta_hits = GENERIC_META_PHRASES.findall(text)
        if meta_hits:
            return False, "存在空泛元话语，缺少可核查证据对象"

        assertive_hits = STRONG_ASSERTION_MARKERS.findall(text)
        has_testable = bool(TESTABLE_MARKERS.search(text))
        if assertive_hits and not has_testable:
            return False, "仍有强断言前提，缺少可检验表达"

        analytic_hits = sum(
            1 for _, p in ANALYTIC_DECONSTRUCT_MARKERS.items()
            if p.search(text)
        )
        if analytic_hits < 1:
            return False, "分析性解构不足（缺少前提/证据/跳步风险/替代机制要素）"

        if not CRITICAL_LOOP_MARKER.search(text):
            return False, "缺少对逻辑闭环或机制误读风险的批判性检查"

        if require_transferability and not TRANSFERABILITY_MARKER.search(text):
            return False, "缺少可迁移/可外推的启发性追问"

        if RUBRIC_LABEL_CHAIN.search(text):
            return False, "存在 rubric 标签串联，表达不自然"

        semicolon_count = text.count(";") + text.count("；")
        if semicolon_count > 1:
            return False, "句式过度并列，问题不够紧凑"

        # 过多问号通常意味着多重并列问题，降低可回答性
        question_mark_count = text.count("?") + text.count("？")
        if question_mark_count > 2:
            return False, "问题拆分过多，建议收敛为一个主问题"

        if not allow_specific_paper and EXPLICIT_PAPER_MARKER.search(text):
            return False, "当前非 contrast/citation 场景，论文锚定过度具体"

        return True, "OK"

    @staticmethod
    def _should_require_transferability(question: GeneratedQuestion) -> bool:
        dims = {d.lower() for d in (question.target_dimensions or [])}
        # 仅在明确涉及边界条件时强制要求可迁移性追问，避免问题过载
        return "boundary" in dims

    @staticmethod
    def _should_keep_explicit_paper_anchor(question: GeneratedQuestion) -> bool:
        dims = {d.lower() for d in (question.target_dimensions or [])}
        return bool(dims & {"contrast", "citation"})

    @staticmethod
    def _normalize_paper_specificity(
        text: str,
        allow_specific_paper: bool,
    ) -> str:
        if allow_specific_paper:
            return text

        # 非 contrast/citation 场景下，降级过细文献锚定，保留可检索关键词
        text = PAPER_TITLE_PHRASE.sub("在相关研究中", text)
        text = AUTHOR_YEAR_PHRASE.sub("既有研究", text)
        text = re.sub(r"\s{2,}", " ", text).strip()
        return text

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
        text = re.sub(r"\bthe cited study\b", "the specified cited work", text, flags=re.IGNORECASE)
        text = re.sub(r"\bdirect evidence\b", "explicitly grounded evidence", text, flags=re.IGNORECASE)
        text = re.sub(r"我们应如何评估该证据链的严密性", "这些具体证据在支持该结论时各自的证据强度差异是什么", text)
        text = re.sub(r"如何评估该证据链的严密性", "该结论分别由哪些具体证据支撑，且每项证据强度如何比较", text)
        return text
