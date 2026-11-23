# 聚合物湍流弹性区间

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/spectral_budget.csv` — 列 `case`, `De`, `N`, `dt`, `k`, `kmax`, `Pi_f`, `Pi_p`, `E`, `diss_f`, `diss_p`, `num_diss`, `input`
- `/app/data/constitutive_model_terms.csv` — 列 `model`, `pure_dissipation_term`, `pure_elastic_flux_term`, `extra_nonlinear_residual`
- `/app/data/source_methods.csv` — 列 `source_fact`, `value`
- `/app/data/data_quality.csv` — 列 `field`, `status`
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 (N = 1024^3) 周期立方盒的黏弹性湍流 DNS 中，聚合物应力贡献被分解为纯耗散部分和纯弹性能量通量部分，弹性区间上界 (k_p) 则由流体能量通量 (\Pi_f(k)) 与聚合物能量通量 (\Pi_p(k)) 的交叉波数定义，并随 Deborah 数或 Weissenberg 数变化而表现出非单调行为。如何判断这种分解是来自 FENE-P 或 Oldroyd-B 本构方程的严格能量预算结构，还是依赖特定谱空间尺度分解；如果换用 Giesekus 等不同本构模型，分解形式和 (k_p) 判据是否仍然成立？进一步地，应如何在沙盒中通过改变空间分辨率、时间步长、时间推进格式和通量诊断方式，检验高 (De) 下 (k_p) 向低波数漂移及“弹性能量通量主导弹性区间”的结论是真实物理尺度分离，而不是数值耗散、有限分辨率或 Adams–Bashforth 相位误差造成的伪影？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/elastic_range_diagnostics.csv` — 至少含 `kp_crossing`, `energy_slope_xi`, `N`
- `/app/results/resolution_timestep_sensitivity.csv` — 至少含 `De`, `kp_resolution_invariant`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
