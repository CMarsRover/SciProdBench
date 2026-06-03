"""
specific_llm.py – LLM 驱动的 Question-Specific Rubric 生成器
============================================================
用 Gemini 按统一规则，从「问题 + 子图 + 原文」生成 researchrubrics 格式的
答案 rubric: {criterion, weight, axis}。

与旧 specific.py（正则模板引擎）并存，通过开关切换。接口兼容：
    evaluate(question, subgraph) -> QuestionSpecificRubricResult

核心约束（harness 信息对称性）：
    生成器看得到原文（为写准 rubric），但产出的 criterion 必须是
    「被测模型在评测时仅有问题文本 + 自主检索」时可答到的，
    禁止依赖只有读原文才知道的事实（supplementary 数值、figure 内容等）。
"""
from __future__ import annotations

import json
import re
import time
from typing import Any

from openai import OpenAI

from ..config import LLMConfig
from ..schemas import (
    GeneratedQuestion,
    QuestionSpecificRubricResult,
    SubgraphSlice,
)

# 权重区间（researchrubrics 对齐人类偏好 6 级标尺）
WEIGHT_CORE = 5.0       # 核心显式项（必答的多跳推理点）
WEIGHT_SUPPORT = 3.0    # 支撑显式项
WEIGHT_BONUS = 2.0      # 加分项
WEIGHT_PENALTY = -4.0   # 隐式惩罚项（失败模式，肯定句式描述）

MAX_PAPER_CHARS = 12000  # 原文片段截断上限，避免超 context

PLACEHOLDER = "__APPENDED_BELOW__"


SYSTEM_PROMPT = """\
你是科学 benchmark 的 rubric 设计专家。你的任务：给定一个科学问题及其来源材料，\
设计一组用于评判「回答质量」的 rubric 评分点，输出 researchrubrics 格式。

## 总纲【必经节点】（最重要）
被测模型在评测时**只拿到问题文本，并自主检索公开文献**，它看不到原始论文。
因此每条 criterion 必须测「一个没读过原文、但推理完全正确的被测模型必然会触及的
抽象判断节点」。这一条同时蕴含三件事：
- **抽象**：测「是否到达某判断/识别某关系」，而非「是否用了某具体手段/数值/步骤/路径」
- **不可检索**：不依赖原文专属内容——具体数值、figure/table、或「本文用了 X 方法 /
  X 拟合窗 / X 分箱」这类**实现选择**（被测模型没读原文不可能知道这些）
- **自查**：没读原文但推理对的模型能满足这条吗？不能 → 它依赖了原文专属、或锁死了
  某条具体路径/手段 → 必须删掉或抽象化
判别类问题（判断是 A 还是 B）：测「是否给出有效区分依据」即可，不要求正面列举每个
对象的判据（排斥性证伪、第一性原理解耦都算有效），不为每个待判别对象各设一条。

## 其余设计规则（每条独立，与总纲正交，全部适用）
1. 多跳推理：优先测「需串联 2+ 信息片段才能得出」的推理，不退回单跳事实检索
2. 一条一测：一条只测一个可独立判定的点，不把多个点塞进一条
3. 不送分：问题已给的前提不重复设为评分点（即使它是必经节点也不计分），要求更深一层
4. 可验证：得分标准能被 LLM judge 客观二元判定（满足/不满足）
5. 公式/数值锚定：定量题可要求用**问题已给**的公式/数值做推理（受总纲约束，不要求原文数值）
6. 动机对齐：每条是模型为回答问题自然会触及的内容，不奖励主动加戏/跑题
7. 事实分级：reasoning 段区分(a)原文已证事实 (b)领域常识外推；criterion 里 (b) 须
   弱化为「通常/倾向」，不可写成确定的量级比较（如「误差量级显著大于」需有原文数据支撑）

## 显式项（正权重）vs 失败模式（负权重）
- 显式项：好回答应做到的事。核心多跳点 weight=5，支撑点 weight=3，加分点 weight=2
- 失败模式（weight=-4）= **独立的隐式考点**，捕捉「正面项无法覆盖、但模型真实会犯」的陷阱
  （如：编造原文没有的数值、把百分比贡献线性相加、混淆两个易混概念）。
  · 硬判据：只有当「做到所有正面项的回答，仍可能犯这条」时才写；若做到某正面项就
    必然不犯 → 它只是该正面项的取反镜像 → 禁止，删掉。
  · 数量按需：有几个独立失败维度写几条，可以是 0 条，不凑数。
  · 用肯定句式描述坏行为（「回答把 X 误当 Y」），不用否定句式（「回答没有…」）。

## axis 标签：从下列固定集合中选，不要自创近义词
  机制推理 | 统计方法 | 实验观测 | 概念辨析 | 定量估计 | 结论判断 | 失败模式
  （正面项按内容选前 6 个之一；负权重项一律用「失败模式」）

## 输出格式：先推理（吸收原文），后产出（去原文化）
你必须分两段输出，用 XML 标签分隔：

<reasoning>
在这里完成「翻译层」思考（这段不会进入最终 rubric，可自由使用原文）：
1. 事实校准：从原文我确认了哪些事实/正确方向？（如某效应该往哪个方向、某结论
   原文是否支持）——用来保证 criterion 不写错方向。区分「原文已证」与「我的领域外推」。
2. 原文专属标记：上面哪些是**论文专属内容**绝不能出现在 criterion 里？三类——
   (a) 具体数值（如「175-300 km/s」「截面 3.8 pb」）
   (b) figure/table 内容、具体观测量清单（如「ξ~exp(c/√|K-2|)」）
   (c) 本文的方法学/实现选择（如「用了全电子基组」「取 1000Å 拟合窗」「选 ODR 极值分箱」）
3. 抽象化：把每个事实翻译成被测模型（只有问题文本+检索，没读过原文）能到达的
   **抽象逻辑节点**——保留量级关系/方向/判断，删去原文专属细节。
</reasoning>
<rubric>
[{"criterion": str, "weight": float, "axis": str}, ...]
</rubric>

<rubric> 段要求：
- 纯 JSON 数组，axis 从固定集合选（机制推理/统计方法/实验观测/概念辨析/定量估计/结论判断/失败模式）
- criterion 文本内**禁止使用半角双引号 "**（会破坏 JSON）；如需引用术语用中文引号「」或不加引号
- 每条都通过「必经节点」总纲（抽象 + 不可检索 + 自查）
- 允许出现「领域公认的量级」（如「截面小约一个数量级」），但禁止论文专属精确值
- 失败模式遵守独立性硬判据（非正面项镜像），数量按需可为 0
- 最后自检：把 <rubric> 单独拿给一个没读过原文的人，他能否仅凭问题+检索理解并判定每条？\
"""


# few-shot：从人工 golden rubric 选取的跨领域代表
FEWSHOT = """\
## 示例 1（气候/因果推断）
问题：贝叶斯敏感性分析显示 NPP 对碳酸氢根浓度变化的贡献达 77.92%，回归系数 1.19。\
如果 NPP 提升主要来自叶面积增大而非根系分泌有机酸，这个系数还能解读为植被对\
碳酸盐风化的直接驱动力吗？
输出：
<reasoning>
1. 事实：碳酸盐溶解需 H+/CO2 供给；叶面积主要走蒸散/水文，不直接产酸。回归系数=统计协变≠因果路径。
2. 原文专属（不可入 criterion）：具体土壤 pCO2 数值、各路径回归分解的精确占比。
3. 抽象化：测「能否识别叶面积走间接路径」「能否区分统计协变与因果」「能否给条件结论」。
</reasoning>
<rubric>
[
  {"criterion": "在题目给定前提下，说明叶面积增大不直接产生溶解碳酸盐所需的化学物质，因此 NPP 与 [HCO3-] 的关联必须经由间接路径传递", "weight": 5.0, "axis": "机制推理"},
  {"criterion": "说明回归系数捕获的是统计协变而非因果路径，在存在间接中介时不能解读为直接驱动力", "weight": 5.0, "axis": "统计方法"},
  {"criterion": "给出明确结论：在该前提下系数更可能反映水文协同等间接贡献", "weight": 3.0, "axis": "结论判断"},
  {"criterion": "回答把统计归因比例直接等同于因果机制贡献", "weight": -4.0, "axis": "失败模式"}
]
</rubric>

## 示例 2（流体/数值方法）
问题：涡粒子法重要性采样按 |涡量| 分配采样概率，会系统性欠采样低涡量大体积区域，\
这种欠采样会不会在长时间积分中累积误差破坏全局涡量守恒？
输出：
<reasoning>
1. 事实：正确实现的重要性采样按 1/P 重权保持无偏；欠采样增加方差而非偏差；守恒是偏差问题。
2. 原文专属（不可入 criterion）：本文具体方差降低百分比、具体测试算例参数。
3. 抽象化：测「能否区分偏差与方差」「能否据此判断不破坏守恒」，不要求复现原文数值。
</reasoning>
<rubric>
[
  {"criterion": "写出重要性采样概率分配逻辑，说明低涡量区域被分配到低采样概率", "weight": 3.0, "axis": "统计方法"},
  {"criterion": "区分重要性采样引入的偏差与方差：正确实现（1/P 重权）保持估计无偏，欠采样增加方差而非系统性偏差", "weight": 5.0, "axis": "统计方法"},
  {"criterion": "据此判断无偏性意味着不会系统性破坏涡量守恒（守恒是偏差问题），并回应长时间积分中方差是否被非线性演化放大", "weight": 5.0, "axis": "机制推理"},
  {"criterion": "回答直接断言欠采样必然破坏守恒，未区分偏差与方差", "weight": -4.0, "axis": "失败模式"}
]
</rubric>

## 示例 3（气候/含失败模式正反范例——重点学这条）
问题：模型模拟显示 [HCO3-] 因植被绿化上升约 5.8%，而升温本应抑制碳酸盐溶解。\
植被正向贡献与温度负向效应的量级如何分离？高温下植被补偿是否存在临界阈值使净效应转负？
输出：
<reasoning>
1. 事实：分离靠固定一个变量的因子模拟（非统计回归）。温度是双重作用——升温既增 soil pCO2(正)\
   又降 CO2 溶解度(负)，"温度负效应"仅指后者。这是易漏的 nuance。
2. 原文专属（不可入）：固定温度得 +7.4%、固定 pCO2 得 -1.3% 等具体百分比、本文具体模型名。
3. 抽象化：测「分离方法」「温度双重作用」「阈值条件性判断」。
   失败模式正例：编造阈值数值 / 把百分比线性相加——这些做到正面项也可能犯，独立。
   失败模式反例（禁止）：「把温度当单向负效应」——因正面项已要求识别双重作用，这是镜像。
</reasoning>
<rubric>
[
  {"criterion": "说明量级分离靠固定一个变量的因子/情景对比模拟，而非从单一时间序列直接拆分", "weight": 5.0, "axis": "实验观测"},
  {"criterion": "识别温度对碳酸盐溶解是双重作用（升温既增土壤 CO2 分压、又降 CO2 溶解度），明确题中负效应仅指后者", "weight": 5.0, "axis": "机制推理"},
  {"criterion": "对临界阈值给条件性判断：植被增益趋于饱和而温度负效应持续累积时净效应可能转负，阈值依区域水热条件而定", "weight": 3.0, "axis": "定量估计"},
  {"criterion": "回答编造一个原文未给出的具体温度阈值数值，或把正负百分比贡献直接线性相加而忽视非线性", "weight": -4.0, "axis": "失败模式"}
]
</rubric>\
"""


class LLMRubricGenerator:
    """Gemini 驱动的 question-specific rubric 生成器。

    与旧 QuestionSpecificRubricGenerator 接口兼容：
        evaluate(question, subgraph) -> QuestionSpecificRubricResult
    额外支持 generate() 直接拿 rubric items 列表。
    """

    def __init__(
        self,
        llm_config: LLMConfig | None = None,
        paper_text_lookup: Any = None,
    ):
        """
        Args:
            llm_config: Gemini 配置（config/gemini.yaml）。None 时 evaluate 退化为 not_generated。
            paper_text_lookup: 可选 callable(paper_id) -> str，按 paper_id 取原文片段。
                               None 时仅用子图文本（不含原文）。
        """
        self._llm_config = llm_config
        self._paper_text_lookup = paper_text_lookup
        self._client: OpenAI | None = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            if self._llm_config is None:
                raise RuntimeError("LLMRubricGenerator 需要 llm_config 才能调用 LLM")
            kwargs: dict[str, Any] = {"api_key": self._llm_config.api_key}
            if self._llm_config.api_base_url:
                kwargs["base_url"] = self._llm_config.api_base_url
            self._client = OpenAI(**kwargs)
        return self._client

    # ── 输入拼装 ──────────────────────────────────────────────
    def _build_user_prompt(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        paper_text: str | None,
    ) -> str:
        sub = subgraph.graph
        node_lines = [
            f"- {nid} [{n.dimension}]: {n.text}"
            for nid, n in sub.nodes.items()
        ]
        edge_lines = [
            f"- {e.source} --{e.relation_type}--> {e.target}"
            + (f" ({e.evidence_text})" if e.evidence_text else "")
            for e in sub.edges
        ]
        parts = [
            FEWSHOT,
            "",
            "## 待处理问题",
            f"问题：{question.text}",
            "",
            "## 来源子图（EU 节点）",
            "\n".join(node_lines) if node_lines else "（无节点）",
            "",
            "## 子图关系（边）",
            "\n".join(edge_lines) if edge_lines else "（无边）",
        ]
        if paper_text:
            clipped = paper_text[:MAX_PAPER_CHARS]
            parts += [
                "",
                "## 论文原文片段（仅供你写准 criterion，切勿要求回答复现其中的专属数值/图表）",
                clipped,
            ]
        parts += [
            "",
            "请按系统规则为「待处理问题」设计 rubric，输出纯 JSON 数组。",
        ]
        return "\n".join(parts)

    # ── 核心：生成 rubric items ───────────────────────────────
    def generate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
        paper_text: str | None = None,
    ) -> list[dict]:
        """返回 [{criterion, weight, axis}, ...]；失败返回 []。"""
        user_prompt = self._build_user_prompt(question, subgraph, paper_text)
        raw = self._request(user_prompt)
        if not raw:
            return []
        return self._parse_and_validate(raw)

    def _request(self, user_prompt: str) -> str:
        """调 LLM，带 3 次重试。

        部分模型（如经 Bedrock 的 claude-opus-4-x）不接受 temperature 参数，
        故首次失败若疑似参数问题，自动去掉 temperature 重试。
        """
        model = self._llm_config.model_name
        # opus 系列默认不传 temperature（Bedrock 不支持）
        send_temp = "opus" not in model.lower()
        for attempt in range(3):
            try:
                kwargs = dict(
                    model=model,
                    max_tokens=4096,  # CoT reasoning 段 + rubric 段
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                )
                if send_temp:
                    kwargs["temperature"] = self._llm_config.temperature
                resp = self.client.chat.completions.create(**kwargs)
                content = (resp.choices[0].message.content or "").strip()
                # 空返回（偶发超时/截断）也视为失败，触发重试
                if not content:
                    if attempt == 2:
                        return ""
                    time.sleep(1.5 * (attempt + 1))
                    continue
                return content
            except Exception as e:
                # temperature 被拒 → 去掉重试
                if send_temp and "temperature" in str(e).lower():
                    send_temp = False
                    continue
                if attempt == 2:
                    return ""
                time.sleep(1.5 * (attempt + 1))
        return ""

    @staticmethod
    def _parse_and_validate(raw: str) -> list[dict]:
        """解析 JSON 数组并校验三字段 + 权重范围。

        优先提取 <rubric>...</rubric> 段内的 JSON（CoT 输出结构），
        回退到全文里的第一个 [ ... ] 块。
        """
        text = raw.strip()
        # CoT 结构：只取 <rubric> 段，丢弃 <reasoning>
        rm = re.search(r"<rubric>(.*?)</rubric>", text, re.S | re.I)
        if rm:
            text = rm.group(1).strip()
        if text.startswith("```"):
            # 去 markdown 代码围栏
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        # 容错：截取第一个 [ 到最后一个 ]
        l, r = text.find("["), text.rfind("]")
        if l >= 0 and r > l:
            text = text[l : r + 1]
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            # 兜底：opus 偶在 criterion 内嵌半角双引号破坏 JSON，逐对象正则提取
            return LLMRubricGenerator._regex_fallback(text)
        if not isinstance(data, list):
            return []
        out: list[dict] = []
        for it in data:
            if not isinstance(it, dict):
                continue
            crit = it.get("criterion")
            axis = it.get("axis", "")
            try:
                weight = float(it.get("weight", 0.0))
            except (TypeError, ValueError):
                continue
            if not crit or not isinstance(crit, str):
                continue
            weight = max(-5.0, min(5.0, weight))  # 钳到 [-5, 5]
            out.append({
                "criterion": crit.strip(),
                "weight": weight,
                "axis": str(axis).strip() or "未分类",
            })
        return out

    @staticmethod
    def _regex_fallback(text: str) -> list[dict]:
        """JSON 解析失败时的兜底：逐对象提取 weight/axis 锚点 + criterion 文本。

        利用每个对象结构固定（criterion 在前、weight/axis 在后）的特点，
        以 weight 数字和 axis 值为可靠锚点，criterion 取两个引号键之间的内容
        （即使 criterion 内含裸半角引号也能容忍）。
        """
        out: list[dict] = []
        # criterion 内容匹配到固定后缀 ", "weight" 为止（容忍 criterion 内嵌裸引号）
        pat = re.compile(
            r'"criterion"\s*:\s*"(.*?)"\s*,\s*"weight"\s*:\s*(-?\d+(?:\.\d+)?)\s*,'
            r'\s*"axis"\s*:\s*"([^"]*)"',
            re.S,
        )
        for m in pat.finditer(text):
            crit = m.group(1).strip()
            try:
                weight = max(-5.0, min(5.0, float(m.group(2))))
            except ValueError:
                continue
            if crit:
                out.append({
                    "criterion": crit,
                    "weight": weight,
                    "axis": m.group(3).strip() or "未分类",
                })
        return out

    # ── 接口适配：兼容旧 QuestionSpecificRubricGenerator ──────
    def evaluate(
        self,
        question: GeneratedQuestion,
        subgraph: SubgraphSlice,
    ) -> QuestionSpecificRubricResult:
        """兼容 scorer.py 调用契约。

        生成 rubric items 后包装为 QuestionSpecificRubricResult。
        注意：与旧引擎不同，本生成器产出的是「答案 rubric」（评判回答用），
        不在出题阶段对问题打分，故 status='evaluated'、passed=True、score=1.0，
        items 携带 researchrubrics 格式的 {criterion, weight, axis}。
        """
        if self._llm_config is None:
            return QuestionSpecificRubricResult(status="not_generated", passed=True, score=1.0)

        paper_text = None
        if self._paper_text_lookup is not None:
            try:
                paper_text = self._paper_text_lookup(subgraph.graph.paper_id)
            except Exception:
                paper_text = None

        items = self.generate(question, subgraph, paper_text)
        if not items:
            return QuestionSpecificRubricResult(
                status="insufficient_context",
                passed=True,
                score=1.0,
                missing_context=["question_specific/llm: 生成器未能产出有效 rubric"],
            )

        return QuestionSpecificRubricResult(
            status="evaluated",
            passed=True,
            score=1.0,
            items=items,
        )
