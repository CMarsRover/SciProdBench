# TPPFe/PhOH CO₂ CV 表观级数歧义

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/kinetics.csv` — 分机理的催化电流网格（model, co2_mM, acid_mM, scan_mVs, potential_V, current_uA）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 TPPFe/PhOH 催化 CO₂ 电还原的 CV 机理分析中，仅观察到对 CO₂ 的一级表观反应级数，是否足以唯一支持将伴随 PhO⁻ 生成的质子转移或 PCET 步骤处理为不可逆？还是说 CO₂ 结合限速、CO₂ 预平衡后酸相关步骤限速、或可逆 PT 后接不可逆 ET/C–O 断裂等情形，也可能给出相同的 CO₂ 一级依赖？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/apparent_orders.csv` — 至少含 `model`, `co2_order`, `acid_order`, `co2_r2`, `n_co2`。`n_co2` 是该模型拟合 CO₂ 级数所用的浓度点数，每个模型至少 4
- `/app/results/summary.md`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
