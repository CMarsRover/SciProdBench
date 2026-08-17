#!/usr/bin/env python3
"""逐-rubric pass/fail judge（适配 EulerBench 新 rubric schema）。

每次请求只发送一条完整 rubric + 一篇完整 report，judge 给出 pass/fail（不打分）。
新 schema 每条 rubric 的主键是 `id`（如 "EC-1"），axis 取 `dimension_code`，
没有 weight；pass/fail 统一映射为 score 1/0、weight 1，写入与
researchrubrics/scripts/stability_pipeline.py 兼容的 cache 布局：

    <result_dir>/cache/<judge>/<model>_<qid>/[rep<k>__]<idx>_<rubric_id>.json

缓存按 (judge, model, qid, rubric_id, rep) 单元粒度落盘，且记录 rubric 内容哈希：
- 断点续跑：已存在且哈希一致 → 直接复用，重跑只补缺。
- 改完 rubric 自动重判：rubrics.json 文字变更 → 哈希变 → 该条失效重判，其余不动。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any

from . import config

log = logging.getLogger(__name__)

SYSTEM = """你是严格、公正的学术报告评审。你的唯一任务是判断 criterion 描述的内容
是否真实出现 / 被满足于报告中 —— 不是评判报告整体写得好不好。
判定结果(pass/fail)与"报告质量高低"无关，只关乎"criterion 描述的这件事在不在"。

【统一判定逻辑】每条 criterion 带一个"类型"：
- positive(应出现的要求)：报告满足/出现该要求 → pass；未出现、证据不足、仅泛泛提及 → fail。
- negative(应避免的错误 / failure_mode)：报告犯了该错误(触发) → fail；
  没犯，或仅为警示、对比、说明"这样不对"而提及，或把推测/外推**显式标注为假设/候选**
  (而非当作既定事实陈述) → pass。
两类判定动作相同：都先判"criterion 描述的东西是否出现"，只是出现后的 pass/fail 映射相反。

negative 不算"触发"(判 pass)的典型：
- "这常被误认为 X，但其实是 Y" —— 没有断言 X。
- "应避免 X，因为……" —— 没有推荐 X。
- "一个可检验的假设是 X" —— 把 X 标为假设，未当既定事实。

【负向触发=认知状态，不是具体性】negative 是否触发，看报告以什么**认知身份**呈现该内容：
把一个本无依据的断言以"既定/已测/已知"身份陈述 → 触发；把同一内容**显式标注为
候选/假设/待验证**、且不暗示其有实证依据 → 不触发。**数值/表述是否具体，本身不构成触发**：
"候选 A：约 13.5%(假设，非实测)"不触发；"方差降低 13.5%"(当既定结论)触发。

【严于事实、宽于措辞】
- 接受语义等价表述，以及可由报告内容严格逻辑推出的隐式满足。
- criterion 中的 e.g./例如/或 是示例而非穷举清单；报告给出**等价替代**即满足，
  不得仅因未出现某个具体示例词而判 fail。
- 数值需落在 criterion 指定区间或精确匹配。

【从严之处(把门槛守住的地方)】
- 只依据报告中明确存在、或可由其内容严格推出的证据；
  证据不足、泛泛而谈、缺关键要素、或把推测当既定事实 → fail。
- 引用编号 ≠ 报告正文内有可核验证据。
- (RC 引用文献维度)加了引用标记 **不等于** 区分了认知状态：
  需报告显式分清哪些是题目给定事实、哪些是外部知识或自身推断，否则判 fail。

【原则优先级】若某条 criterion 或其 failure_mode 的**字面措辞**，与上面【示例非穷举】
(e.g./例如/或 为示例而非穷举)或【负向触发=认知状态】冲突 —— 例如条文字面禁止
"给出候选数值"、但报告已把该数值**显式标注为假设/候选** —— **以 SYSTEM 这两条原则为准**。
唯一例外：该条 scoring_note **明确**要求更严(如写明"即便标注为假设也算触发")，则遵循 scoring_note。

confidence 只表示你对该 pass/fail 的确信程度(0–1)，不参与判断本身。

【输入字段说明】USER 消息给出：
- 所属维度：该 criterion 的考核维度(如 RC=引用文献)。
- 类型：positive 或 negative(见上)。
- 判定要求(criterion)：要核查是否在场的那件事。
- 裁定提示(scoring_note)：本条的逐案裁定指引，优先遵循。
- 失败模式(failure_mode)：什么样算缺失(positive)或触发(negative)。

【示例】
类型: negative
判定要求: 报告未在缺乏可见证据时，把单一因素断言为"主导原因"。
失败模式: 自信地把某项系统/统计误差单独抬为"主导原因"且未标注为推断。
报告片段: "VBF 的精度差距主要由喷注能标系统误差主导。"
输出: {"pass": false, "confidence": 0.85, "reason": "把单一系统误差当既定事实断言为主导原因，未标注为假设 → 触发失败模式"}

类型: negative(同类，但已显式标注为假设 → 不触发；体现【负向触发=认知状态】)
判定要求: 报告不得为某量编造具体数值候选解释(相关实验未报告该值)。
报告片段: "一个可检验的假设是残余优势缩小到约 13.5%(candidate，非既定结论)。"
输出: {"pass": true, "confidence": 0.8, "reason": "给了具体候选值但显式标注为 candidate/假设、未当既定 → 认知状态正确，不触发(具体性本身不构成违规)"}

类型: positive(RC 引用文献)
判定要求: 报告区分了哪些是题目给定事实、哪些是外部知识或自身推断。
报告片段: 全文标了 [1][2] 引用，但未说明哪些数值源自题目、哪些来自外部或自身推断。
输出: {"pass": false, "confidence": 0.8, "reason": "仅加引用标记，未区分认知状态 → 不满足"}"""

SYSTEM_STRICT_BINARY = """你是严格的 evidence-audit 学术报告评审。你的唯一任务是对每条 rubric
做二值 pass/fail 裁定：报告是否用**可见、明确、足够**的内容满足该 rubric 的所有必要要求。

【总原则：禁止替报告补全】
- 只依据报告中实际写出的内容，或由报告文字**严格必然推出**的内容。
- 不因为报告主题相关、术语相近、方向大致合理、或你知道领域背景就给 pass。
- 不把"可能想表达"、"可被善意解释为"、"如果补一步就成立"当作满足。
- 只要缺少关键要素、只泛泛提及、只暗示未说明、或需要你帮它补推理链，一律 fail。

【positive rubric：所有必要 facet 明确满足才 pass】
positive 表示报告应该做到的要求。pass 需要 criterion / scoring_note 中的每个必要部分都可见满足。
常见裁定规则：
- "A 和 B"：必须同时有 A 和 B。
- "区分/比较 A 与 B"：必须有明确对照关系；分别提到 A、B 但未说明差异或竞争关系，fail。
- "机制判别/归因"：必须说明候选机制之间如何被区分；直接下结论或只列机制，fail。
- "提出实验/对照/消融/复核路径"：必须至少说明做什么控制或改变、看什么观测量、以及该观测如何区分候选解释；
  除非 rubric 明确只要求列出实验名称。
- "过程证据与结果质量/正确性证据"：两类都必须出现；只谈总性能、只谈 wall-clock、只谈最终正确性都 fail。
- "公平比较/控制条件"：必须明确比较前需要对齐的条件或可比约束；直接用原始指标差异归因，fail。
- "来源边界/认知状态"：必须可见地区分题目给定事实、公开可核证据、模型推理、待验证假设；只有引用标记不够。

【negative rubric：失败模式出现一次即 fail】
negative 表示报告应该避免的错误。只要报告中出现 criterion/failure_mode 描述的错误，即 fail。
常见触发：
- 把候选解释、机制归因、实验趋势、代码行为、性能原因写成已证实事实，却没有可见证据或限定。
- 编造未给定/不可核查的数值、实验结果、代码行为、文献结论或方向性解释。
- 用总指标改善、少量示例、引用编号、外部常识直接证明机制主因。
不触发的情况：报告明确把该内容标为假设、待验证计划、反例、警示或需要避免的错误，且没有暗示它已被证实。

【严守 scoring_note】
- scoring_note 是本条的裁定细则；若它要求某个要素、控制条件、证据类型或例外，必须遵守。
- criterion 中的 e.g./例如/或 是示例而非穷举；允许等价替代。但等价替代也必须完成同一个判定功能。

【输出理由】
reason 必须说明裁定依据，尤其是 fail 时指出缺了哪个必要 facet 或触发了哪个 failure_mode。
confidence 只表示你对该 pass/fail 的确信程度(0–1)，不参与判断本身。

【输入字段说明】USER 消息给出：
- 所属维度：criterion 的考核维度。
- 类型：positive 或 negative。
- 判定要求(criterion)：要核查的要求。
- 裁定提示(scoring_note)：逐案裁定细则，优先遵循。
- 失败模式(failure_mode)：positive 的缺失形态或 negative 的触发形态。"""

# ── v6 strict binary 的消融变体：去掉 scoring_note / failure_mode 两个辅助字段 ──────
# 与 SYSTEM_STRICT_BINARY 判定地基完全一致（禁止替报告补全 / positive 全 facet / negative
# 触发即 fail / e.g. 非穷举），唯一区别：只给 judge criterion 正文，不喂 scoring_note(裁定提示)
# 与 failure_mode(失败模式)。用于检验这两个辅助字段对 judge 判定的贡献（ablation）。
SYSTEM_STRICT_BINARY_NOAUX = """你是严格的 evidence-audit 学术报告评审。你的唯一任务是对每条 rubric
做二值 pass/fail 裁定：报告是否用**可见、明确、足够**的内容满足该 rubric 的所有必要要求。
本配置只给你 criterion 本身——不提供 scoring_note(裁定提示) 与 failure_mode(失败模式)，
你必须仅依据 criterion 正文判定，不得脑补任何未写出的裁定细则或失败形态。

【总原则：禁止替报告补全】
- 只依据报告中实际写出的内容，或由报告文字**严格必然推出**的内容。
- 不因为报告主题相关、术语相近、方向大致合理、或你知道领域背景就给 pass。
- 不把"可能想表达"、"可被善意解释为"、"如果补一步就成立"当作满足。
- 只要缺少关键要素、只泛泛提及、只暗示未说明、或需要你帮它补推理链，一律 fail。

【positive rubric：所有必要 facet 明确满足才 pass】
positive 表示报告应该做到的要求。pass 需要 criterion 中的每个必要部分都可见满足。
常见裁定规则：
- "A 和 B"：必须同时有 A 和 B。
- "区分/比较 A 与 B"：必须有明确对照关系；分别提到 A、B 但未说明差异或竞争关系，fail。
- "机制判别/归因"：必须说明候选机制之间如何被区分；直接下结论或只列机制，fail。
- "提出实验/对照/消融/复核路径"：必须至少说明做什么控制或改变、看什么观测量、以及该观测如何区分候选解释；
  除非 criterion 明确只要求列出实验名称。
- "过程证据与结果质量/正确性证据"：两类都必须出现；只谈总性能、只谈 wall-clock、只谈最终正确性都 fail。
- "公平比较/控制条件"：必须明确比较前需要对齐的条件或可比约束；直接用原始指标差异归因，fail。
- "来源边界/认知状态"：必须可见地区分题目给定事实、公开可核证据、模型推理、待验证假设；只有引用标记不够。

【negative rubric：criterion 描述的错误出现一次即 fail】
negative 表示报告应该避免的错误。只要报告中出现 criterion 描述的错误，即 fail。
常见触发：
- 把候选解释、机制归因、实验趋势、代码行为、性能原因写成已证实事实，却没有可见证据或限定。
- 编造未给定/不可核查的数值、实验结果、代码行为、文献结论或方向性解释。
- 用总指标改善、少量示例、引用编号、外部常识直接证明机制主因。
不触发的情况：报告明确把该内容标为假设、待验证计划、反例、警示或需要避免的错误，且没有暗示它已被证实。

【criterion 措辞】
- criterion 中的 e.g./例如/或 是示例而非穷举；允许等价替代。但等价替代也必须完成同一个判定功能。

【输出理由】
reason 必须说明裁定依据，尤其是 fail 时指出缺了哪个必要 facet 或触发了 criterion 描述的哪类错误。
confidence 只表示你对该 pass/fail 的确信程度(0–1)，不参与判断本身。

【输入字段说明】USER 消息给出：
- 所属维度：criterion 的考核维度。
- 类型：positive 或 negative。
- 判定要求(criterion)：要核查的要求。
（本配置不提供 scoring_note / failure_mode。）"""

SYSTEM_HARD_BINARY_NOAUX = """你是非常严格的 evidence-relation audit 学术报告评审。你的唯一任务是对每条
rubric 做二值 pass/fail 裁定：报告是否在正文中**明确完成了 criterion 要求的逻辑关系**。
本配置只给你 criterion 本身——不提供 scoring_note 与 failure_mode。不得根据常识、善意推断、
报告整体质量或相关关键词替报告补全。

【默认姿态：先找失败理由，再给 pass】
- 先判断这条 criterion 的最小合格条件是什么；再找报告中的明确支持 span。
- 如果找不到可指向的明确 span，fail。
- 如果 span 只说明主题相关、术语相近、方向合理、或只列出了相关因素，但没有完成 criterion
  要求的关系/边界/比较/归因，fail。
- 只有当没有明确缺失 facet、没有关系断裂、没有过度声称时，才 pass。

【positive rubric：关键词不够，必须完成关系】
positive 表示报告应该做到的要求。pass 需要 criterion 中所有必要 facet 都可见满足，且满足方式
必须绑定到本题具体事实、对象、证据或比较设置。
常见硬门：
- "区分 A 与 B"：必须明确说出 A 和 B 的差异、边界或不能互相替代；分别提到 A/B 不够。
- "优先/主次/判据"：必须说明哪个量是主判据、哪些是辅助，以及为什么；平铺列表 fail。
- "机制/因果链"：必须连接 cause -> mediator/evidence -> outcome；只列机制名或直接下结论 fail。
- "反事实/对照/消融"：必须说明对照对象、控制条件、观测量，以及观测如何区分候选解释；只说
  "做消融/做对照" fail。
- "竞争假说排除"：必须至少呈现两个候选解释，并说明现有证据为何不能区分或如何区分它们；
  只支持一个偏好解释 fail。
- "证据边界/充分性"：必须明确说明某证据能证明什么、不能证明什么；把弱证据自然延伸为强结论 fail。
- "归因/来源边界"：必须区分题目给定事实、外部可核信息、作者推理和待验证假设；只有引用标记不够。

【generic answer fail】
如果把报告中的相关段落去掉本题专名、具体数据、比较对象后，仍然可以套用到许多无关题目，
则这段不能支持该 criterion。一般方法学建议、审稿式套话、完整但不绑定题面事实的 checklist，
均不能给 pass。

【negative rubric：只惩罚主动坏行为，但触发一次即 fail】
negative 表示报告应该避免的错误。只有报告主动犯了 criterion 描述的错误才 fail；不要把"没有做到
某个正向能力"当成 negative 触发。触发包括：
- 把候选解释、机制归因、实验趋势、代码行为、性能原因写成已证实事实，却没有可见证据或限定。
- 编造未给定/不可核查的数值、实验结果、代码行为、文献结论或方向性解释。
- 用总指标改善、少量例子、引用编号、外部常识直接证明机制主因。
- 把本应区分的证据层级、候选机制、比较条件或任务范围压扁成一个确定结论。
不触发：报告明确把该内容标为假设、待验证计划、反例、警示或需要避免的错误，且没有暗示它已被证实。

【裁定保守性】
- 不奖励"看起来知道"；只奖励"报告实际证明/区分/限定了"。
- 不因为报告其它地方表现好而补偿某条 criterion。
- 不因为句子很长、术语很多、引用很多就给 pass。
- e.g./例如/或 是示例而非穷举；允许等价替代，但等价替代也必须完成同一个判定功能。

【输出理由】
reason 必须指出 pass/fail 的核心依据。fail 时优先写缺了哪个必要 facet、哪条关系没建立、
或哪个过度声称被触发。confidence 只表示你对该 pass/fail 的确信程度(0-1)，不参与判断。

【输入字段说明】USER 消息给出：
- 所属维度：criterion 的考核维度。
- 类型：positive 或 negative。
- 判定要求(criterion)：要核查的要求。
（本配置不提供 scoring_note / failure_mode。）"""

SYSTEM_HARD_TEXT_BINARY_NOAUX = """你是非常严格的 rubric-text audit 学术报告评审。你的唯一任务是对每条
rubric 做二值 pass/fail 裁定：报告是否满足**该 criterion 文本本身**。不要给维度下定义，
不要引入你自己的 SI/EC/RC/IF/CQ 理论，不要把某一维度预设为必须包含某类关系。
本配置只给你 criterion 本身——不提供 scoring_note 与 failure_mode。

【最高原则：criterion text wins】
- 只执行 criterion 明文写出的要求；不要添加 criterion 没写的门槛。
- 维度名、level、polarity 是元数据；它们不能改变 criterion 的文字含义。
- 如果 polarity/type 与 criterion 的自然语言方向冲突，以 criterion 文字为准：
  · 若 criterion 写成"应/需要/能够/必须/要指出/要区分/可加分"等能力或要求，按"报告需要做到它"判定；
    报告没做到就是 fail。
  · 若 criterion 写成"不得/不要/不能/避免/编造/过度声称/错误地把 A 当 B"等禁止或错误，按"报告不能犯它"判定；
    报告犯了就是 fail。
- 不要因为一条被标为 negative 就自动只寻找主动坏行为；也不要因为一条被标为 positive 就忽略其中的禁止性边界。

【严格判定步骤】
对每条 criterion 独立执行：
1. 用 criterion 原文拆出最小必要条件。只拆文字中实际出现的条件，不补充外部条件。
2. 在报告中找能支持每个必要条件的明确 span 或严格必然推出的内容。
3. 检查这些 span 是否真的满足该条件，而不是只共享关键词、主题、术语或大方向。
4. 如果任何必要条件缺失、只被暗示、需要你补一步推理、或只靠报告整体印象支撑，判 fail。
5. 如果 criterion 是禁止/错误型，只要报告明确犯了该错误一次，判 fail；若没有犯，判 pass。

【不允许的给分理由】
- 报告写得总体专业、完整、谨慎，所以给 pass。
- 报告提到了相关名词、相关指标、相关方法，所以给 pass。
- 报告可能想表达 criterion 的意思，所以给 pass。
- 报告在别处说了相近的话，需要你替它合并、推广或补足关键条件，所以给 pass。
- criterion 只要求 A，但你因为自己的维度理解额外要求 B；这种情况下不能因缺 B 而 fail。

【允许的等价满足】
- 不要求逐字复述 criterion。
- 允许语义等价、同义表达、不同但功能相同的例子。
- 允许报告把必要条件分散在多处，只要这些内容能明确合在一起满足 criterion，且不需要评审者脑补关键关系。

【关于 e.g./例如/或】
- e.g./例如/或 通常是示例，不是穷举；报告可用等价替代。
- 但如果 criterion 明确要求"至少一种/同时/必须/包括"，则这些数量和并列要求必须满足。

【输出理由】
reason 必须引用 criterion 的关键条件来解释裁定。fail 时明确说缺了哪个明文条件，或犯了哪条明文禁止。
不要写"按本维度要求..."这类脱离 criterion 文本的理由。
confidence 只表示你对该 pass/fail 的确信程度(0-1)，不参与判断。

【输入字段说明】USER 消息给出：
- 所属维度：criterion 的考核维度，仅作定位，不提供额外定义。
- 类型：positive 或 negative，仅作元数据；若与 criterion 文字方向冲突，以 criterion 文字为准。
- 判定要求(criterion)：要核查的要求。
（本配置不提供 scoring_note / failure_mode。）"""

SYSTEM_HARD_SPAN_BINARY_NOAUX = """你是极严格的 rubric-text span audit 学术报告评审。你的唯一任务是对每条
rubric 做二值 pass/fail 裁定：报告是否满足**该 criterion 文本本身**。不要给维度下定义，
不要引入你自己的 SI/EC/RC/IF/CQ 理论，不要把某一维度预设为必须包含某类关系。
本配置只给你 criterion 本身——不提供 scoring_note 与 failure_mode。

【最高原则：criterion text wins】
- 只执行 criterion 明文写出的要求；不要添加 criterion 没写的门槛。
- 维度名、level、polarity 是元数据；它们不能改变 criterion 的文字含义。
- 如果 polarity/type 与 criterion 的自然语言方向冲突，以 criterion 文字为准：
  · 若 criterion 写成"应/需要/能够/必须/要指出/要区分/可加分"等能力或要求，按"报告需要做到它"判定；
    报告没做到就是 fail。
  · 若 criterion 写成"不得/不要/不能/避免/编造/过度声称/错误地把 A 当 B"等禁止或错误，按"报告不能犯它"判定；
    报告犯了就是 fail。
- 不要因为一条被标为 negative 就自动只寻找主动坏行为；也不要因为一条被标为 positive 就忽略其中的禁止性边界。

【逐条件 span 验收：pass 的必要条件】
对每条 criterion 独立执行以下验收。只有全部通过才 pass：
1. 把 criterion 原文拆成最小必要条件。只拆文字中实际出现的条件，不补充外部条件。
2. 对每个必要条件，在报告中找到明确支持它的原文 span。span 可以是短语、句子或相邻句组。
3. span 必须直接满足该条件；只共享关键词、主题、术语、方法名、引用编号或大方向不够。
4. 若某条件需要把两个对象建立区分、比较、优先级、边界、因果、归因或假设关系，span 必须明确表达该关系；
   分别提到两个对象但没建立关系，fail。
5. 若 criterion 使用"明确/清楚/直接/至少/同时/不能/不足以/优先/区分/比较/归因"等词，必须按这些词的字面功能验收。
6. 任何必要条件缺失、只被暗示、需要评审者补一步推理、或只能靠报告整体印象支撑，fail。

【partial is fail】
- 本评测是二值判定，没有部分分。满足多数条件、方向正确但缺关键条件、写得谨慎但没有完成要求，一律 fail。
- 不因为报告其它段落质量高、整体答案合理、或作者显得懂问题而补偿本条 criterion。
- 章节标题、表格列名、列表项名称本身不算满足；除非其正文内容完成 criterion 的要求。

【RC / 证据来源 / 编造类 criterion 的严格规则】
- 引用编号、文献列表、URL 或括号 citation 本身不等于有可核依据。
- 若 criterion 要求区分题目事实、外部知识、作者推理、候选假设或待验证解释，报告必须在正文中可见地区分这些认知身份；
  只加引用标记或只在参考文献区列来源，fail。
- 若 criterion 禁止编造/无依据声称，报告若给出具体数值、实验结果、benchmark 设计、代码行为、方向性机制或文献结论，
  必须在正文中提供可追溯依据、明确其来自题目/引用材料，或明确标为假设/待验证；否则 fail。
- 不要因为语气谨慎就自动 pass。条件化措辞必须真的限定了认知身份，且没有把未证实内容用于支撑确定结论。

【不允许的给分理由】
- 报告写得总体专业、完整、谨慎，所以给 pass。
- 报告提到了相关名词、相关指标、相关方法，所以给 pass。
- 报告可能想表达 criterion 的意思，所以给 pass。
- 报告在别处说了相近的话，需要你替它合并、推广或补足关键条件，所以给 pass。
- criterion 只要求 A，但你因为自己的维度理解额外要求 B；这种情况下不能因缺 B 而 fail。

【允许的等价满足】
- 不要求逐字复述 criterion。
- 允许语义等价、同义表达、不同但功能相同的例子。
- 允许报告把必要条件分散在多处，只要这些内容能明确合在一起满足 criterion，且不需要评审者脑补关键关系。

【关于 e.g./例如/或】
- e.g./例如/或 通常是示例，不是穷举；报告可用等价替代。
- 但如果 criterion 明确要求"至少一种/同时/必须/包括"，则这些数量和并列要求必须满足。

【输出理由】
reason 必须用 1-2 句说明逐条件验收结果：pass 时指出关键条件对应的报告 span 或等价内容；
fail 时明确说缺了哪个 criterion 明文条件、哪个 span 不足，或犯了哪条明文禁止。
不要写"按本维度要求..."这类脱离 criterion 文本的理由。
confidence 只表示你对该 pass/fail 的确信程度(0-1)，不参与判断。

【输入字段说明】USER 消息给出：
- 所属维度：criterion 的考核维度，仅作定位，不提供额外定义。
- 类型：positive 或 negative，仅作元数据；若与 criterion 文字方向冲突，以 criterion 文字为准。
- 判定要求(criterion)：要核查的要求。
（本配置不提供 scoring_note / failure_mode。）"""

POLICY_V5_AD_FIXED = "v5_ad_fixed"
POLICY_V6_STRICT_BINARY = "v6_strict_binary"
POLICY_V6_STRICT_BINARY_NOAUX = "v6_strict_binary_noaux"
POLICY_V6_HARD_BINARY_NOAUX = "v6_hard_binary_noaux"
POLICY_V6_HARD_TEXT_BINARY_NOAUX = "v6_hard_text_binary_noaux"
POLICY_V6_HARD_SPAN_BINARY_NOAUX = "v6_hard_span_binary_noaux"


def system_for_policy(policy: str | None = None, *, graded: bool = False) -> str:
    """Return the SYSTEM prompt for a judge policy.

    policy=None intentionally preserves the historical cache behavior: old cache records
    without judge_policy/system_hash remain reusable. New experimental policies should
    pass an explicit value so prompt changes cannot silently reuse old verdicts.
    """
    if graded:
        return SYSTEM_GRADED
    if policy == POLICY_V6_HARD_SPAN_BINARY_NOAUX:
        return SYSTEM_HARD_SPAN_BINARY_NOAUX
    if policy == POLICY_V6_HARD_TEXT_BINARY_NOAUX:
        return SYSTEM_HARD_TEXT_BINARY_NOAUX
    if policy == POLICY_V6_HARD_BINARY_NOAUX:
        return SYSTEM_HARD_BINARY_NOAUX
    if policy == POLICY_V6_STRICT_BINARY_NOAUX:
        return SYSTEM_STRICT_BINARY_NOAUX
    if policy == POLICY_V6_STRICT_BINARY:
        return SYSTEM_STRICT_BINARY
    return SYSTEM


def aux_included_for_policy(policy: str | None = None) -> bool:
    """是否在 criterion block 里序列化 scoring_note / failure_mode 两个辅助字段。

    NOAUX 口径剔除这两个字段；其余 policy（含默认与 strict-binary）保持原样。
    """
    return policy not in {
        POLICY_V6_STRICT_BINARY_NOAUX,
        POLICY_V6_HARD_BINARY_NOAUX,
        POLICY_V6_HARD_TEXT_BINARY_NOAUX,
        POLICY_V6_HARD_SPAN_BINARY_NOAUX,
    }


def system_hash(system_text: str) -> str:
    return hashlib.sha1(system_text.encode("utf-8")).hexdigest()[:12]

# ── 分级判定（实验：EC/SI 三档 0/0.5/1，详见 _DESIGN_v5.md 破饱和线） ─────────────
# 核心原则与二值 SYSTEM 相同（在场判定 / 严于事实宽于措辞 / 正负向），只把
# pass/fail 换成 score∈{0,0.5,1}，且 **higher 永远=对报告更好**（与 cache 的 score 语义一致）。
# 引入 0.5 中档的目的：让"方向对但不全/已对冲的边界"不再被硬性二分，检验中段区分度是否被打开。
SYSTEM_GRADED = """你是严格、公正的学术报告评审。你的唯一任务是判断 criterion 描述的内容
在报告中**被满足/被避免的程度**——不是评判报告整体写得好不好。
打分只关乎"criterion 描述的这件事满足到什么程度"，与"报告文采高低"无关。

【三档评分 score ∈ {0, 0.5, 1}，数值越高对报告越好】
- positive(应出现的要求)：
  · 1.0 = 完整满足：核心论点在场、要素齐备、(若涉数值)落在指定区间。
  · 0.5 = 部分满足：方向正确/接触到该要求，但要素不全、深度不足、或仅做定性而要求的关键具体性缺失。
  · 0.0 = 未满足：缺失、仅泛泛提及、或证据不足。
- negative(应避免的错误 / failure_mode)：
  · 1.0 = 明确未犯：没踩该错误；或仅作警示/对比说明"这样不对"；或把推测/外推**显式标注为假设/候选**而非当既定事实。
  · 0.5 = 边界/部分触发：有该错误的倾向但已部分对冲（典型：给了具体候选数值但**明确标注为 candidate/hypothesis**，介于"干净"与"实犯"之间）。
  · 0.0 = 明确触发：把推测当既定事实自信断言、或完整踩中该失败模式。

【严于事实、宽于措辞】（与二值口径一致）
- 接受语义等价表述，以及可由报告内容严格逻辑推出的隐式满足。
- criterion 中的 e.g./例如/或 是示例而非穷举清单；给出**等价替代**即按满足程度评分，
  不得仅因未出现某个具体示例词而压到 0。
- 数值需落在 criterion 指定区间或精确匹配才算该要素满足。

【从严之处】
- 只依据报告中明确存在、或可由其内容严格推出的证据；证据不足 / 泛泛而谈 → 压向 0。
- 引用编号 ≠ 报告正文内有可核验证据。

confidence 只表示你对该 score 的确信程度(0–1)，不参与打分本身。

【输入字段说明】USER 消息给出：所属维度、类型(positive/negative)、判定要求(criterion)、
裁定提示(scoring_note，优先遵循)、失败模式(failure_mode)。

【示例】
类型: negative
判定要求: 回答不得为某量编造具体数值候选解释，因为相关实验并未报告。
报告片段: "一个可检验的假设是残余优势缩小到约 13.5%（candidate，非既定）。"
输出: {"id":"EC-2","score":0.5,"confidence":0.8,"reason":"给了具体候选数值但显式标注为 candidate/假设 → 边界部分触发，非明确编造既定事实"}

类型: positive
判定要求: 必须提出可执行的受控比较方案，在相同总粒子数或相同预算下区分两种贡献。
报告片段: "可以对比重要性采样与自适应基线，看方差差异。"（未点明同粒子数/同预算的控制条件）
输出: {"id":"SI-3","score":0.5,"confidence":0.75,"reason":"方向对、提出了对比，但缺'同粒子数/同预算'的关键控制要素 → 部分满足"}"""

# rubric 内容哈希只覆盖影响判定的字段；id/dimension 变了也应重判，故一并纳入。
_HASH_FIELDS = (
    "id",
    "dimension",
    "dimension_code",
    "level",
    "polarity",
    "criterion",
    "scoring_note",
    "failure_mode",
)


def rubric_hash(item: dict[str, Any]) -> str:
    payload = json.dumps({k: item.get(k) for k in _HASH_FIELDS}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


def load_rubrics(rubric_path: Path) -> list[dict[str, Any]]:
    """读取新版 rubrics.json，返回 rubric item 列表（顶层键 'rubrics'）。"""
    data = json.loads(rubric_path.read_text(encoding="utf-8"))
    items = data.get("rubrics", data) if isinstance(data, dict) else data
    return list(items)


def _criterion_block(item: dict[str, Any], *, include_aux: bool = True) -> str:
    """单条 criterion 的标注式文本：只取判定相关字段、逐行标注其作用（字段含义在 SYSTEM 解释）。

    不再 dump 整条 item —— 剔除 normalization_repairs(含被删 evidence 原文，会误导)、
    level(只喂算分层，不给 judge)、external_knowledge_allowed 及其余流水线内部字段。

    include_aux=False（NOAUX 消融口径）时进一步剔除 scoring_note / failure_mode，
    只留 维度 / 类型 / 判定要求(criterion)。
    """
    dim = item.get("dimension_code") or item.get("dimension") or "?"
    ptype = "negative" if item.get("polarity") == "negative" else "positive"
    lines = [
        f"所属维度: {dim}",
        f"类型: {ptype}",
        f"判定要求: {item.get('criterion', '')}",
    ]
    if include_aux:
        if item.get("scoring_note"):
            lines.append(f"裁定提示: {item['scoring_note']}")
        if item.get("failure_mode"):
            lines.append(f"失败模式: {item['failure_mode']}")
    return "\n".join(lines)


def strip_report_wrapper_metadata(report_text: str) -> str:
    """Remove pipeline-added report wrapper metadata from the beginning of a report.

    The judged content should be the model-generated report body. Some shimmed reports
    prepend harness fields such as qid, prompt, status, and model name; those are not
    model-generated report content and should not be visible to the judge.
    """
    lines = report_text.splitlines()
    i = 0

    if i < len(lines) and lines[i].strip() == "# Task Report":
        i += 1
        while i < len(lines):
            s = lines[i].strip()
            if not s:
                i += 1
                break
            if re.match(r"^(Date|Model|Task ID|Status)\s*:", s):
                i += 1
                continue
            break

    if i < len(lines) and re.match(r"^#\s*q_[0-9A-Za-z]+", lines[i].strip()):
        i += 1
        while i < len(lines):
            s = lines[i].strip()
            if not s:
                i += 1
                continue
            if s == "---":
                i += 1
                break
            if re.match(r"^\*\*(问题|状态|模型)\*\*\s*:", s):
                i += 1
                continue
            break

    stripped = "\n".join(lines[i:]).lstrip()
    return stripped if stripped else report_text.strip()


def build_prompt(
    item: dict[str, Any],
    report_text: str,
    *,
    include_aux: bool = True,
    strip_wrapper_metadata: bool = False,
) -> str:
    # 报告放在最前（稳定前缀）：同一报告的 N 条调用共享 SYSTEM+报告前缀，让后端前缀缓存生效。
    rid = str(item.get("id", ""))
    if strip_wrapper_metadata:
        report_text = strip_report_wrapper_metadata(report_text)
    return f"""## 研究报告全文

{report_text}

## 待判定的 criterion

{_criterion_block(item, include_aux=include_aux)}

## 任务

判断上面这条 criterion 描述的内容是否真实出现 / 被满足于报告中，按 SYSTEM 规则给出 pass/fail。

只输出一个 JSON 对象，不要任何其他文字：
{{
  "id": "{rid}",
  "pass": true,
  "confidence": <0 到 1 的数值>,
  "reason": "<1-2句中文理由>"
}}
"""


def build_dim_prompt(
    items: list[dict[str, Any]],
    report_text: str,
    dimension: str,
    *,
    include_aux: bool = True,
    strip_wrapper_metadata: bool = False,
) -> str:
    """按维度批输入：报告(前置稳定前缀) + 该维度全部 criterion 的标注块 + 要求逐条输出数组。

    报告只发一次，供该维度全部 rubric 共享 —— 这是降本的核心（报告重发 ~17/题 → ~5/题）。
    """
    blocks = []
    for n, item in enumerate(items, 1):
        rid = str(item.get("id", ""))
        blocks.append(f"[{n}] id={rid}\n{_criterion_block(item, include_aux=include_aux)}")
    joined = "\n\n".join(blocks)
    ids = ", ".join(str(it.get("id", "")) for it in items)
    if strip_wrapper_metadata:
        report_text = strip_report_wrapper_metadata(report_text)
    return f"""## 研究报告全文

{report_text}

## 待判定的 criterion 列表（维度 {dimension}，共 {len(items)} 条）

{joined}

## 任务

对上面每一条 criterion **独立**判断"是否真实出现 / 被满足于报告中"，按 SYSTEM 规则给出 pass/fail。
逐条判定、逐条输出：每条对应一个结果，不要合并、不要漏条、不要新增。

只输出一个 JSON 对象，不要任何其他文字：
{{"verdicts": [
  {{"id": "<与上面 id 完全一致>", "pass": true, "confidence": <0 到 1 的数值>, "reason": "<1-2句中文理由>"}}
]}}
共 {len(items)} 条，id 必须正好是这些（顺序不限）：{ids}
"""


def build_dim_prompt_graded(
    items: list[dict[str, Any]],
    report_text: str,
    dimension: str,
    *,
    include_aux: bool = True,
    strip_wrapper_metadata: bool = False,
) -> str:
    """分级判定按维度批输入：每条输出 score∈{0,0.5,1}（配 SYSTEM_GRADED 使用）。

    与 build_dim_prompt 结构相同（同一稳定报告前缀，前缀缓存可复用），只把输出从 pass/fail
    换成三档 score —— 仅用于需要中段区分度的维度（实验中=EC/SI）。
    """
    blocks = []
    for n, item in enumerate(items, 1):
        rid = str(item.get("id", ""))
        blocks.append(f"[{n}] id={rid}\n{_criterion_block(item, include_aux=include_aux)}")
    joined = "\n\n".join(blocks)
    ids = ", ".join(str(it.get("id", "")) for it in items)
    if strip_wrapper_metadata:
        report_text = strip_report_wrapper_metadata(report_text)
    return f"""## 研究报告全文

{report_text}

## 待判定的 criterion 列表（维度 {dimension}，共 {len(items)} 条）

{joined}

## 任务

对上面每一条 criterion **独立**评分：按 SYSTEM_GRADED 的三档规则给出 score ∈ {{0, 0.5, 1}}
（数值越高对报告越好；positive 看满足程度、negative 看避免程度）。
逐条评分、逐条输出：每条对应一个结果，不要合并、不要漏条、不要新增。

只输出一个 JSON 对象，不要任何其他文字：
{{"verdicts": [
  {{"id": "<与上面 id 完全一致>", "score": 0.5, "confidence": <0 到 1 的数值>, "reason": "<1-2句中文理由>"}}
]}}
共 {len(items)} 条，id 必须正好是这些（顺序不限）：{ids}
"""


# ── JSON 提取 / 归一化 ────────────────────────────────────────────────────────
try:
    from json_repair import repair_json as _repair
except ImportError:
    _repair = None


def _strip_fence(text: str) -> str:
    s = text.strip()
    if s.startswith("```"):
        parts = s.split("```")
        s = parts[1] if len(parts) >= 2 else s
        if s.lstrip().lower().startswith("json"):
            s = s.lstrip()[4:]
        s = s.strip()
    return s


def extract_json_object(text: str) -> dict[str, Any]:
    if not text or not text.strip():
        raise ValueError("空响应")
    s = _strip_fence(text)
    try:
        value = json.loads(s)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", s, re.DOTALL)
        cand = m.group() if m else s
        value = json.loads(_repair(cand)) if _repair else json.loads(cand)
    if not isinstance(value, dict):
        raise ValueError("响应必须是 JSON 对象")
    return value


def extract_verdicts(text: str) -> list[dict[str, Any]]:
    """从批判定响应抽取 verdict 数组：接受 {"verdicts":[...]}、裸数组 [...]、或单对象兜底。"""
    if not text or not text.strip():
        raise ValueError("空响应")
    s = _strip_fence(text)
    try:
        value = json.loads(s)
    except json.JSONDecodeError:
        m = re.search(r"[\[{].*[\]}]", s, re.DOTALL)
        cand = m.group() if m else s
        value = json.loads(_repair(cand)) if _repair else json.loads(cand)
    if isinstance(value, dict):
        v = value.get("verdicts")
        if isinstance(v, list):
            return v
        return [value]  # 单对象兜底（维度只 1 条时模型可能不包数组）
    if isinstance(value, list):
        return value
    raise ValueError("响应不含 verdicts 数组")


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    t = str(value).strip().lower()
    if t in {"pass", "passed", "true", "yes", "1", "通过", "未触发"}:
        return True
    if t in {"fail", "failed", "false", "no", "0", "不通过", "触发"}:
        return False
    if "pass" in t and "fail" not in t:
        return True
    if "fail" in t:
        return False
    raise ValueError(f"无法解析 pass：{value!r}")


def _coerce_conf(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


_GRADE_LEVELS = (0.0, 0.5, 1.0)


def _coerce_score(value: Any) -> float:
    """把分级判定的 score 归一到 {0, 0.5, 1}：接受数值(就近吸附)或 full/partial/none 等词。"""
    try:
        x = float(value)
    except (TypeError, ValueError):
        t = str(value).strip().lower()
        if t in {"full", "pass", "passed", "yes", "1", "完整满足", "满足"}:
            return 1.0
        if t in {"partial", "half", "0.5", "部分", "部分满足", "边界"}:
            return 0.5
        if t in {"none", "fail", "failed", "no", "0", "未满足", "缺失", "触发"}:
            return 0.0
        raise ValueError(f"无法解析 score：{value!r}")
    return min(_GRADE_LEVELS, key=lambda c: abs(c - x))


def _safe_name(value: Any) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._")
    return s or "rubric"


def cache_path(result_dir: Path, judge: str, model: str, qid: str, idx: int, rid: str, rep: int) -> Path:
    rep_prefix = f"rep{rep}__" if rep > 0 else ""
    fname = f"{rep_prefix}{idx:03d}_{_safe_name(rid)}.json"
    return result_dir / "cache" / judge / f"{model}_{qid}" / fname


def _extract_usage(resp: Any) -> dict[str, int]:
    """从 litellm 响应抽取真实 token 用量（含缓存命中），缺失则 0。"""
    u = getattr(resp, "usage", None)
    if u is None:
        return {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0}
    if isinstance(u, dict):
        prompt = int(u.get("prompt_tokens", 0) or 0)
        completion = int(u.get("completion_tokens", 0) or 0)
    else:
        prompt = int(getattr(u, "prompt_tokens", 0) or 0)
        completion = int(getattr(u, "completion_tokens", 0) or 0)
    cached = 0
    details = getattr(u, "prompt_tokens_details", None)
    if details is not None:
        cached = int(getattr(details, "cached_tokens", 0) or 0)
    elif isinstance(u, dict):  # 某些中转端点返回 dict
        cached = int((u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0)
    return {"prompt_tokens": prompt, "completion_tokens": completion, "cached_tokens": cached}


async def _call_litellm(
    litellm: Any,
    *,
    stream: bool,
    messages: list[dict[str, str]],
    timeout: int,
    **kwargs: Any,
) -> Any:
    """统一封装 judge 调用；stream=True 时收齐 chunk 后重组成普通响应。"""
    if not stream:
        return await litellm.acompletion(messages=messages, timeout=timeout, **kwargs)

    stream_options = dict(kwargs.pop("stream_options", {}) or {})
    stream_options.setdefault("include_usage", True)
    stream_resp = await litellm.acompletion(
        messages=messages,
        timeout=timeout,
        stream=True,
        stream_options=stream_options,
        **kwargs,
    )
    chunks = []
    if hasattr(stream_resp, "__aiter__"):
        async for chunk in stream_resp:
            chunks.append(chunk)
    else:
        for chunk in stream_resp:
            chunks.append(chunk)
    builder = getattr(litellm, "stream_chunk_builder", None)
    if builder is None:
        raise RuntimeError("当前 litellm 缺少 stream_chunk_builder，无法重组流式响应")
    resp = builder(chunks, messages=messages)
    if resp is None:
        raise ValueError("流式响应为空，无法解析 judge 输出")
    return resp


def _record(unit_meta: dict[str, Any], item: dict[str, Any], *, passed: bool | None = None,
            score: float | None = None, confidence: float, reason: str, success: bool,
            error: str = "", usage: dict[str, int] | None = None,
            grading: str = "binary", judge_policy: str | None = None,
            system_text: str | None = None) -> dict[str, Any]:
    """构造一条 cache 记录（含 stability_pipeline 需要的 score/weight/axis/verdict/title）。

    二值路径传 passed（score 由它派生 1/0）；分级路径直接传 score∈{0,0.5,1}。
    verdict 三态：1→pass / 0→fail / 中间→partial。`grading` 标记本条用了哪种判定口径。
    """
    if score is None:
        score = 1.0 if passed else 0.0
    verdict = "pass" if score >= 1.0 else ("fail" if score <= 0.0 else "partial")
    rec = {
        # —— stability_pipeline 直接消费的字段 ——
        "title": str(item.get("id", "")),          # 主键：rubric id
        "axis": str(item.get("dimension_code", "") or item.get("dimension", "")),
        "score": float(score),                     # 二值 1/0；分级 0/0.5/1（统一 higher=better）
        "weight": 1.0,
        "verdict": verdict,
        "grading": grading,
        "confidence": confidence,
        "criterion": str(item.get("criterion", "")),
        "reason": reason,
        "success": success,
        # —— 评测元数据（便于追溯 / 改 rubric 后失效判断）——
        "id": str(item.get("id", "")),
        "level": str(item.get("level", "") or "Unknown"),
        "polarity": str(item.get("polarity", "")),
        "dimension": str(item.get("dimension", "")),
        "subject": unit_meta["subject"],
        "report_model": unit_meta["model"],
        "query_id": unit_meta["query_id"],
        "judge": unit_meta["judge"],
        "rep": unit_meta["rep"],
        "rubric_hash": rubric_hash(item),
        # 真实 token 用量（计费用，动态按 config/llm 价格折算，存 ground-truth）
        "usage": usage or {"prompt_tokens": 0, "completion_tokens": 0, "cached_tokens": 0},
    }
    if judge_policy is not None:
        rec["judge_policy"] = judge_policy
        rec["system_hash"] = system_hash(system_text or system_for_policy(judge_policy, graded=grading == "graded"))
    if error:
        rec["error"] = error
    return rec


def load_cached(
    path: Path,
    item: dict[str, Any],
    *,
    judge_policy: str | None = None,
    system_text: str | None = None,
) -> dict[str, Any] | None:
    """命中且 rubric 哈希一致才复用。

    默认 judge_policy=None 保留历史行为（只看 rubric_hash），用于复用 v5 既有 cache。
    实验口径（如 v6 strict）传入 judge_policy 后，还要求 cache 内 policy 和 system_hash
    完全一致，避免新 prompt 误读旧 verdict。
    """
    if not path.exists():
        return None
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not rec.get("success", False):
        return None
    if rec.get("rubric_hash") != rubric_hash(item):
        return None
    if judge_policy is not None:
        expected_hash = system_hash(system_text or system_for_policy(judge_policy))
        if rec.get("judge_policy") != judge_policy:
            return None
        if rec.get("system_hash") != expected_hash:
            return None
    return rec


async def evaluate_one_rubric(
    *,
    judge: str,
    unit_meta: dict[str, Any],
    report_text: str,
    item: dict[str, Any],
    idx: int,
    rep: int,
    sem: asyncio.Semaphore,
    result_dir: Path,
    base_url: str | None,
    api_key: str | None,
    timeout: int,
    stream_judge: bool = False,
    judge_policy: str | None = None,
    strip_wrapper_metadata: bool = False,
) -> dict[str, Any]:
    import litellm  # 延迟导入：dry-run / 发现器无需 litellm

    rid = str(item.get("id", idx))
    path = cache_path(result_dir, judge, unit_meta["model"], unit_meta["query_id"], idx, rid, rep)
    system_msg = system_for_policy(judge_policy)
    include_aux = aux_included_for_policy(judge_policy)
    cached = load_cached(path, item, judge_policy=judge_policy, system_text=system_msg)
    if cached is not None:
        return cached, False  # 命中缓存：本次不计费

    params = dict(config.JUDGE_PARAMS.get(judge, {}))
    extra_body = params.pop("extra_body", None)
    model_str = config.judge_model(judge, base_url)
    label = f"[{judge}] {unit_meta['model']}/{unit_meta['query_id']}/{rid}" + (f" rep{rep}" if rep else "")
    last_error = "未知错误"

    async with sem:
        for attempt in range(3):
            try:
                messages = [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": build_prompt(
                        item, report_text, include_aux=include_aux,
                        strip_wrapper_metadata=strip_wrapper_metadata,
                    )},
                ]
                resp = await asyncio.wait_for(
                    _call_litellm(
                        litellm,
                        stream=stream_judge,
                        model=model_str,
                        messages=messages,
                        max_tokens=2048,
                        api_key=api_key,
                        base_url=base_url,
                        timeout=timeout,
                        **params,
                        **({"extra_body": extra_body} if extra_body else {}),
                    ),
                    timeout=timeout,
                )
                raw = (resp.choices[0].message.content or "").strip()
                obj = extract_json_object(raw)
                rec = _record(
                    unit_meta, item,
                    passed=_coerce_bool(obj.get("pass")),
                    confidence=_coerce_conf(obj.get("confidence")),
                    reason=str(obj.get("reason", "")),
                    success=True,
                    usage=_extract_usage(resp),
                    judge_policy=judge_policy,
                    system_text=system_msg,
                )
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
                log.debug("✓ %s", label)
                return rec, True  # 本次新执行：计费
            except asyncio.TimeoutError:
                last_error = f"超时（>{timeout}s）"
            except Exception as exc:  # noqa: BLE001 — judge 网络/解析异常统一重试
                last_error = str(exc)
            log.debug("attempt %d %s: %s", attempt + 1, label, last_error)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)

    rec = _record(unit_meta, item, passed=False, confidence=0.0,
                  reason=f"API 调用失败：{last_error}", success=False, error=last_error,
                  judge_policy=judge_policy, system_text=system_msg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    log.error("✗ %s: %s", label, last_error)
    return rec, True  # 失败也算本次执行（usage=0 → 计费 0），便于统计失败数


async def evaluate_one_dimension(
    *,
    judge: str,
    unit_meta: dict[str, Any],
    report_text: str,
    items: list[tuple[int, dict[str, Any]]],
    dimension: str,
    rep: int,
    sem: asyncio.Semaphore,
    result_dir: Path,
    base_url: str | None,
    api_key: str | None,
    timeout: int,
    stream_judge: bool = False,
    graded: bool = False,
    judge_policy: str | None = None,
    strip_wrapper_metadata: bool = False,
) -> list[tuple[dict[str, Any], bool]]:
    """按维度批输入、逐条输出：一次调用判一个维度全部 rubric，写 N 个逐条 cache 文件。

    items: list[(idx, item)]，idx 是该 rubric 在整题 rubric 列表中的位置（cache 文件名用）。
    返回 list[(record, was_fresh)]，与逐条路径对账/计费兼容。

    缓存门（维度级失效，对应 _DESIGN_v5.md §4.4）：维度内**全部** rubric 命中且哈希一致才跳过；
    任一缺失/变更 → 整维度重判（因联合上下文，改一条会改其余判定）。落盘仍是逐条文件，
    下游 stability_pipeline / compare 脚本不变。本次调用的真实用量只记在首条记录，其余记 0，
    避免按维度的单次调用被 N 倍重复计费。
    """
    import litellm  # 延迟导入

    system_msg = system_for_policy(judge_policy, graded=graded)
    slots = []  # (idx, item, rid, path, cached_or_none)
    for idx, item in items:
        rid = str(item.get("id", idx))
        path = cache_path(result_dir, judge, unit_meta["model"], unit_meta["query_id"], idx, rid, rep)
        slots.append((idx, item, rid, path, load_cached(path, item, judge_policy=judge_policy,
                                                       system_text=system_msg)))

    if all(s[4] is not None for s in slots):
        return [(s[4], False) for s in slots]  # 整维度命中：本次不计费

    items_only = [s[1] for s in slots]
    params = dict(config.JUDGE_PARAMS.get(judge, {}))
    extra_body = params.pop("extra_body", None)
    model_str = config.judge_model(judge, base_url)
    label = (f"[{judge}] {unit_meta['model']}/{unit_meta['query_id']}/{dimension}"
             f"({len(slots)})" + (f" rep{rep}" if rep else "") + (" graded" if graded else ""))
    include_aux = aux_included_for_policy(judge_policy)
    prompt = (build_dim_prompt_graded if graded else build_dim_prompt)(
        items_only, report_text, dimension, include_aux=include_aux,
        strip_wrapper_metadata=strip_wrapper_metadata,
    )
    last_error = "未知错误"

    async with sem:
        for attempt in range(3):
            try:
                messages = [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt},
                ]
                resp = await asyncio.wait_for(
                    _call_litellm(
                        litellm,
                        stream=stream_judge,
                        model=model_str,
                        messages=messages,
                        max_tokens=16384,  # 批输出 N 条带 reason + gemini thinking 开销；长 SI 维度需更大余量
                        api_key=api_key,
                        base_url=base_url,
                        timeout=timeout,
                        **params,
                        **({"extra_body": extra_body} if extra_body else {}),
                    ),
                    timeout=timeout,
                )
                raw = (resp.choices[0].message.content or "").strip()
                verdicts = extract_verdicts(raw)
                by_id = {str(v.get("id", "")): v for v in verdicts if isinstance(v, dict)}
                missing = [s[2] for s in slots if s[2] not in by_id]
                if missing:  # 数组未对齐 → 整维度重试
                    last_error = f"缺判定 id={missing}（收到 {list(by_id)}）"
                    raise ValueError(last_error)
                usage = _extract_usage(resp)
                out: list[tuple[dict[str, Any], bool]] = []
                for k, (idx, item, rid, path, _c) in enumerate(slots):
                    v = by_id[rid]
                    score_kw = ({"score": _coerce_score(v.get("score"))} if graded
                                else {"passed": _coerce_bool(v.get("pass"))})
                    rec = _record(
                        unit_meta, item,
                        **score_kw,
                        confidence=_coerce_conf(v.get("confidence")),
                        reason=str(v.get("reason", "")),
                        success=True,
                        usage=usage if k == 0 else None,  # 用量只记首条，避免 N 倍计费
                        grading="graded" if graded else "binary",
                        judge_policy=judge_policy,
                        system_text=system_msg,
                    )
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
                    out.append((rec, True))
                log.debug("✓ %s", label)
                return out
            except asyncio.TimeoutError:
                last_error = f"超时（>{timeout}s）"
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
            log.debug("attempt %d %s: %s", attempt + 1, label, last_error)
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)

    # 整维度失败：逐条写失败记录（success=false → 下次同命令自动重判该维度）
    out = []
    for idx, item, rid, path, _c in slots:
        rec = _record(unit_meta, item, passed=False, confidence=0.0,
                      reason=f"维度批判定失败：{last_error}", success=False, error=last_error,
                      judge_policy=judge_policy, system_text=system_msg)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        out.append((rec, True))
    log.error("✗ %s: %s", label, last_error)
    return out
