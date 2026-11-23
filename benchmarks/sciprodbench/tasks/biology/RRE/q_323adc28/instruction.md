# Baranyi–Ratkowsky c-optimal 设计不确定性

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/design_points.csv` — 若干等温设计的采样时间与权重
- `/app/data/primary_parameter_nominals.csv` — 一级 Baranyi 名义参数
- `/app/data/covariance_methods.csv` — 序贯 OLS / WLS / 全局一步法对照表
- `/app/data/h0_reparameterization.csv` — λ 与 \(h_0=\mu_{\max}\lambda\) 重参数化对照
- `/app/data/design_sensitivity_scan.csv` — 采样点外移与名义扰动扫描
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 Baranyi 一级模型与 Ratkowsky 二级模型耦合的预测微生物学框架中，c-optimal 等温实验设计对 \(\mu_{\max}\) 或 Ratkowsky 参数的方差缩减优势，究竟反映了真实的信息增益，还是序贯两步法在二级建模时忽略一级 Baranyi 参数协方差传播所造成的表观稳健性？具体来说，\(\lambda\) 估计对初值高度敏感而 \(\mu_{\max}\) 相对稳健，是源于 Fisher 信息矩阵在滞后期—指数转换期附近对 \(\lambda\) 的结构性信息缺失，还是源于 c-optimal 准则对响应曲线曲率和采样权重分配的局部敏感？如果将采样点强制移出预测的 \(\lambda\) 区域，或者把序贯两步 OLS 改为考虑一级协方差矩阵的 WLS，再进一步改为 Baranyi–Ratkowsky 全局一步法拟合，\(\mu_{\max}\) 及二级 Ratkowsky 参数的方差优势是否仍然存在？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。可执行对象是一级 Baranyi 的固定设计 FIM、设计外移与名义扰动，以及协方差传播对照表，而不是重做整套培养实验。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/fim_structural_diagnostics.csv` — 至少含 `design`, `regular_estimable`, `lambda_mu_corr`
- `/app/results/profile_vs_wald_lambda.csv` — 至少含 `design`, `profile_to_wald_width_ratio`
- `/app/results/covariance_propagation_comparison.csv` — 至少含 `method`, `propagates_primary_covariance`
- `/app/results/h0_reparameterization.csv` — 至少含 `lambda_cv_reduction_fraction`
- `/app/results/design_sensitivity_scan.csv` — 至少含 `scan`, `knob_changed`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
