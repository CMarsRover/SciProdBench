# 最终 Judge 使用字段核查

最终策略为 `v6_hard_span_binary_noaux`，映射到 `SYSTEM_HARD_SPAN_BINARY_NOAUX`。不能用同文件内其他旧策略的规则替代它。

## 哪些字段有用

| 字段 | 最终用途 | 整理建议（尚未执行） |
|---|---|---|
| `criterion` | 判定正文是否满足要求，裁定语义的首要依据 | 保留，重点审查 |
| `id` | 对应判定结果、缓存和追溯 | 保留 |
| `dimension_code` / `dimension` | Judge 定位及后续分轴计分 | 保留一个规范维度标识，兼容映射另存 |
| `polarity` | 传入 Judge；冲突时以正文为准；后续 AXIS75 使用正负标签 | 保留并检查一致性，不能据标签冲突直接宣称判分反转 |
| `level` (`must` / `nice`) | 不给 Judge，后续门槛与权重计分使用 | 保留 |
| `scoring_note` / `failure_mode` | noaux 下不传给 Judge | 不纳入本轮主要审查；精简发布时可移至生成溯源档案 |
| `primary_scoring_behavior`、`rubric_intent`、`constraint_strength`、`openness_level`、anchors / evidence / repairs 等 | 不进入该策略的 rubric prompt | 不是最终判定必需字段；源档案中保留追溯 |
| 题目 `query`、题号、学科、任务模式 | 任务运行和题目-rubric 对齐所需 | 数据集保留；Judge builder 不单独追加 query，报告本身可能含题目 |

## 已核实的行为

- system 明确规定 `criterion text wins`：正负标签与自然语言冲突时，以正文为准。
- 正文中的“不得编造”“不混淆”等禁止性规范配 negative 不自动构成错误。
- prompt 为研究报告全文加 rubric 条目。`level` 在 `_criterion_block` 中被剔除。
- q_98cfad67 的 60 份实际请求均核对，system 与冻结源码的最终策略一致，rubric 块不含辅助评分说明。此抽查证明该批请求，不冒充逐个核对所有历史请求。
- 当前 Code 采用 0.5 × 报告 AXIS75 + 0.5 × 同 trial verifier；rubric 未另设代码运行项，不必然构成遗漏，应先看 verifier。
- 旧结果已有负向布尔判定与理由一致性修订层；本次不修改历史判定、不重算分数、不改论文结果。

## 本轮边界

只提出待确认的数据修订。标签一致性、题干版本对齐、执行覆盖建议与正文确认错误分开统计。未发现问题表示本轮未识别明显错误，不代表全部专业事实已完成文献穷尽验证。

生物 45 题按用户 2026-10-29 的最新指示跳过，之前草稿不纳入正式验收。

## 依据

- [仓库 Judge 源码](../../../../EulerFlow/eval_rubric/judge.py)（最终 system 文本与被审查冻结版一致）。
- [评分说明](../../../../EulerFlow/eval_rubric/README.md)。
- [逐请求核查记录](judge_field_scope.json)。
