# DVS SUPG：原始变量 vs 守恒/熵变量

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/interface_scan.csv` — 列 `case`, `variable_basis`, `kappa`, `dx`, `Re`, `Ca`, `a_bulk`, `b_bulk`, `free_energy_rate`, `mass_error`, `stabilization_entropy_prod`
- `/app/data/model_boundary_matrix.csv` — 列 `mechanism`, `DVS`, `Rayleigh_Plesset`
- `/app/data/source_supg_variants.csv` — 列 `source_variant`, `paper_operator`, `reported_behavior`, `sandbox_implication`
- `/app/data/source_repo_inventory.csv` — 列 `repo_item`, `value`, `local_path`
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 DVS（direct van der Waals simulation）框架中，SUPG 算子的稳定矩阵 τ_SUPG 是针对原始变量（primitive variables）构造的。对于液-气相变流动，界面附近密度和压力的剧烈梯度会导致残差项数量级突变——这种情况下，基于原始变量的残差稳定方案是否仍然能保证数值耗散的方向性正确？还是说应该像 Hauke & Hughes 在可压缩 Euler/N-S 方程有限元格式中那样，改用守恒变量或熵变量来构造 τ？

请在沙盒中以可复核的方式检验：液–气相变流体由带非局部梯度项的非凸 Helmholtz 自由能和 Navier–Stokes–Korteweg 方程描述，其中 Korteweg 毛细系数 (κ) 控制界面能与弥散界面厚度，而数值实现依赖针对强相变梯度的残差稳定化或 SUPG 类算子。如何判断这个非局部项是否足以在高 Reynolds 数工程空化模拟中保持物理解析的界面厚度，而不是让界面被压缩到网格尺度并由数值耗散主导？进一步地，(κ) 是否能由表面张力、界面厚度或平衡密度剖面等独立实验量标定，SUPG 稳定矩阵在相界面附近密度和压力剧变时是否仍保持正确耗散方向，以及在这些条件不满足时，DVS 相比 Rayleigh–Plesset 类空化模型的不可替代优势还是否成立？并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/interface_resolution_energy_checks.csv` — 至少含 `variable_basis`, `ell_over_dx`, `passes_interface_resolution`, `passes_directional_dissipation`
- `/app/results/tau_variable_basis_comparison.csv` — 至少含 `recommendation`
- `/app/results/source_supg_variant_checks.csv`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
