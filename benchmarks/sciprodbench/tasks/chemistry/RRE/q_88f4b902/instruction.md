# NPS 代谢物：SyGMa 候选更多意味着什么

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/nps_compounds.csv` — 母体 NPS 化合物
- `/app/data/predictions.csv` — BioTransformer / SyGMa 预测与文献代谢物对照
- `/app/data/reference_metabolites.csv` — 文献参考代谢物集合
- `/app/data/tool_candidate_totals.csv` — 论文表中的工具候选总数
- `/app/data/source_examples.csv` — 示例分子（公开结构）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在新精神活性物质（NPS）的体外代谢物预测中，SyGMa 候选明显多于 BioTransformer，这究竟反映规则覆盖更宽、递归更深，还是过滤更宽松？BioTransformer cycle=1 是否构成多步代谢截断瓶颈？应如何区分『候选数量增加』『召回率提高』与『预测质量提高』？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/compound_metrics.csv` — 至少含 `compound`, `tool`, `recall`, `phaseII_predicted`
- `/app/results/tool_aggregate_metrics.csv` — 至少含 `tool`, `aggregate_recall`
- `/app/results/glucuronide_gap_analysis.csv` — 至少含 `BT_glucuronide_recall`
- `/app/results/tool_intersection.csv` — 至少含 `compound`, `both_tools`
- `/app/results/burden_recall_frontier.csv` — 至少含 `tool`, `burden_per_hit`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
