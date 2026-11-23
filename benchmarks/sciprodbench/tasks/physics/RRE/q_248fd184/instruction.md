# Earendel 微透镜：Σ* 敏感性

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/lens_models.csv` — 列 `model`, `Sigma_star_Msun_pc2`, `kappa`, `gamma`, `critical_curve_shift_mas`, `observed_arc_pc`
- `/app/data/source_observations.csv` — 列 `source_fact`, `value`
- `/app/data/paper_lens_models.csv` — 列 `lens_model`, `mu0`, `Dcrit_arcsec`, `two_mu_nominal`, `two_mu_lo68`, `two_mu_hi68`, `delensed_flux_nJy`, `delensed_mag_AB`, `M_UV`, `axis_ratio`, `radius_upper_pc`, `source`
- `/app/data/paper_sigma_star_icl.csv` — 列 `imf`, `Sigma_star_ml_Msun_pc2`, `Sigma_star_lo68`, `Sigma_star_hi68`, `includes`, `source`
- `/app/data/hst_photometry.csv` — 列 `camera`, `filter`, `exp_s_go14096`, `exp_s_go15842`, `depth_5sig_ABmag`, `sunrise_arc_nJy`, `sunrise_arc_err_nJy`, `earendel_nJy`, `earendel_err_nJy`
- `/app/data/microlensing_setup.csv` — 列 `parameter`, `value`, `unit`
- `/app/data/mast_archive_inventory.csv` — 列 `archive`, `doi`, `program`, `contents`, `fits_in_sandbox`
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 WHL0137–08 星系团对 Earendel 的微引力透镜模拟中，研究者分别采用了恒星面质量密度 Σ* = 10 M⊙ pc⁻² 和 Σ* = 1 M⊙ pc⁻² 两种参数设置——这两个量级的差异对最终推断的放大倍数（量级为数千倍）的不确定性范围影响有多大？如果真实的 ICL 恒星密度落在这两个值之外，结论会不会发生质变？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/magnification_by_sigma_star.csv` — 至少含 `Sigma_star_Msun_pc2`, `mu_total`, `delensed_radius_pc`, `single_star_consistent`
- `/app/results/microlensing_monte_carlo_sigma_scan.csv` — 至少含 `Sigma_star_Msun_pc2`, `mu_p16`, `mu_p84`, `qualitative_change_risk`
- `/app/results/sigma_star_uncertainty_ratios.csv`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
