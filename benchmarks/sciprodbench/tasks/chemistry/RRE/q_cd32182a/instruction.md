# 钴交叉偶联：20:1 能否证明还原步控制

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/observations.csv` — 底物组合网格（yield_pct, log_cross_homo, oa_rate_ratio, coIII_Ered 等）
- `/app/data/models.csv` — 竞争机理特征列
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在钴催化电化学不对称芳基卤化物交叉偶联中，若某一芳基溴/芳基碘组合给出 72% 收率和 20:1 的交叉/均偶联比，这是否足以证明选择性主要来自芳基钴(III)中间体的阴极还原步骤？还是仍需通过氧化加成速率、芳基钴(III)中间体还原电位、独立中间体电解、底物交换、交叉/均偶联竞争实验和电位依赖性，排除两个有机卤化物本征反应性、卤素离去能力或吸附/传质差异造成的选择性？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/model_fit_aic.csv` — 至少含 `model`, `aic`, `n`, `evidence_needed`
- `/app/results/model_coefficients.csv` — 至少含 `model`, `term`, `coefficient`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
