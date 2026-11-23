# 对称双质量轨道漂移归因

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/sim_params.json`
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 交卷纪律

- 必须对 `/app/data/sim_params.json` 里的轨道做**真实数值积分**（自行推进时间步，或调用积分器），CSV 中的量须从积分轨迹算出。禁止用假数据、手填表、常数占位、复制示例、或 mock/stub/placeholder 结果冒充。
- 禁止在积分未跑完、必交 CSV 与 `/app/report.md` 未写好之前调用 `task_complete`，或提前宣告完成。

## 目标任务

在对称双质量体系的时空弛豫数值模拟中，初始条件被设定为满足稳定牛顿轨道——如果模拟过程中轨道出现漂移或能量不守恒，应该优先归因于弛豫方程本身的数值离散误差，还是角度参数 φ_A 的几何参数化引入的近似？

请在沙盒中以可复核的方式检验：应优先归因于弛豫方程数值离散误差，还是角度参数 φ_A 的几何参数化近似；并通过多 integrator 对比、步长/容差收敛与 φ_A 微扰敏感性给出归因判据，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/A_time_discretization.csv` — 至少含 `integrator`, `energy_drift`, `attribution`
- `/app/results/B_phi_parameterization.csv` — 至少含 `phi_A_ratio`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
