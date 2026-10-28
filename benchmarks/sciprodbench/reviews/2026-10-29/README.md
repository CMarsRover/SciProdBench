# SciProdBench rubric 审查结果

完成日期：2026-10-29。目录日期20261028是本轮审查启动日期。

已逐条审查化学45题、计算机50题、物理44题，共 **139题 / 2378条**；按用户最新指示，**生物45题 / 1217条跳过**。原始367份题干/rubric文件哈希全部保持不变，没有重跑Judge或修改成绩。

## 先看这些文件

- [优先确认清单](CONFIRMATION.md)：10组正文问题与2组题干问题，附原文和拟修改方向。
- [全部逐题结论](QUESTION_REVIEW.md)：139题均有记录。
- [全部问题和证据](ISSUES.md)：以最终复核结论为准。
- [逐条确认表 CSV](rubric_decisions.csv)：3595行；2378条正式审查，1217条标记跳过，可筛选proposal/issue_ids并填写决定。
- [最终Judge使用字段](JUDGE_FIELDS.md)：正文优先；辅助评分文字不使用；标签与level仍有后续计分用途。

## 统计

| 类别 | 问题组数 |
|---|---:|
| 正文确认问题 | 85 |
| 题干确认问题 | 2 |
| 事实或逻辑待核实 | 10 |
| 题干版本待对齐 | 14 |
| 措辞澄清建议 | 3 |
| 标签一致性 | 30 |
| 覆盖建议（先核对verifier） | 18 |
| 仅辅助字段 | 19 |

正文确认问题涉及 **63题 / 146个去重rubric ID**。问题组数不同于条目数；一组可以涉及多条，一条也可能有多组问题。上述数量不表示整题不可用。

正文确认问题按性质：logical 29组、factual 18组、query_mismatch 2组、corrupted_text 36组。

## 如何理解结果

- `criterion` 是Judge裁定语义的依据。最终policy的最高规则是criterion text wins，不能因标签冲突就认定裁定反向。
- 主要建议为修改后保留，而不是删除整题。标签整理、题干版本、覆盖建议均单列；所有修改尚待用户确认。
- RRE的执行要求还可能由独立verifier检查，因此未在报告rubric重复写出，不直接算评分缺陷。
- 这是全量文本/逻辑审查加主要疑点的来源核对，不是对所有学科事实做穷尽文献证明。未发现问题表示本轮未识别明显错误。
- 每一条主统计都来自实际criterion或题干；仅scoring_note/failure_mode损坏不计主错误。
- 本目录只发布正式汇总与复核记录；未验收的生物草稿和各学科中间草稿未收录。请引用本README、audit_final.json、issues_final.json。

## 追溯文件

[机器可读全量审查](audit_final.json) · [问题JSON](issues_final.json) · [统计JSON](summary.json) · [撤回记录](withdrawn_findings.json) · [源文件哈希校验](source_integrity_final.json) · [60份实际Judge请求核查](judge_field_scope.json)

未改动冻结bench、运行产物、原始判定或论文数值。

## 仓库中的审查入口

- [原始184题清单](../../original/manifest.json)与[题目包说明](../../original/README.md)。
- [历次审查索引](../README.md)。继续审查时保留本轮结论，以新日期建目录记录新增意见与用户决定。
- JSON中的 `benchmarks/...` 路径以仓库根目录为基准；`source://...` 是外部历史来源标识，对应运行产物未随本次上传。
- [发布与来源说明](publication_provenance.json)记录本轮路径转换及所保留的内容。
