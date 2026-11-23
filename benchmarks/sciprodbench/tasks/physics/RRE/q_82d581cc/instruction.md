# 增暖不对称性：参考期敏感性

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/source_temperature_series.csv` — 列 `dataset`, `year`, `anomaly_C`, `source_reference_period`
- `/app/data/source_facts.csv` — 列 `source_fact`, `value`, `use_in_sandbox`
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

CMIP6历史情景（1850–2014）与SSP1-2.6、SSP2-4.5、SSP5-8.5三条排放路径的模拟结果被用来支撑'增暖不对称性随排放非线性加速'这一结论，但分析中假设结论对气候态参考期的选取不敏感——这个假设在高排放情景（SSP5-8.5）下是否仍然成立？换不同的参考期（比如1961–1990 vs 1981–2010）会不会改变不对称性加速的量级或出现的时间节点？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/reference_period_comparison.csv` — 至少含 `scenario`, `emergence_shift_years_0p20`, `sensitive`
- `/app/results/asymmetry_acceleration_sensitivity.csv` — 至少含 `scenario`, `reference_period`, `nonlinear_acceleration`
- `/app/results/baseline_offsets.csv` — 至少含 `scenario`, `reference_period`, `temp_baseline_C`
- `/app/results/reference_period_anomalies.csv`
- `/app/results/observed_temperature_source_baselines.csv` — 至少含 `asym_index_formula`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
