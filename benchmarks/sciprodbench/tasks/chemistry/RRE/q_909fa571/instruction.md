# 硬碳储钠：G 带位移能否当机理

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/raman_spectra.csv` — 分样品 Raman 强度（sample, potential_V, capacity_mAh_g, shift_cm, intensity）
- `/app/data/dft_sites.csv` — 位点吸附能与描述子（公开/文献参数表）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在硬碳负极储钠机制中，若将“局域电子作用使某些位点更易吸附 Na⁺”作为解释，应如何判断这是真实的 Na 吸附能差异，还是把 operando Raman 中 G 带位移所反映的 Na–C 相互作用或碳骨架电子结构变化直接等同为储钠机理？应如何结合 Raman 峰位/峰形拟合、充放电电位区间、已知储钠阶段、DFT 吸附能和其他 operando 表征，区分缺陷/边缘/孔壁位点吸附、层间插入、孔填充或 Na 簇形成等机制贡献？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/raman_fit_features.csv` — 至少含 `sample`, `stage`, `G_peak_cm_parabolic`, `ID_IG`
- `/app/results/stage_raman_summary.csv` — 至少含 `stage`, `mean_G_peak_cm_parabolic`
- `/app/results/dft_site_ranking.csv` — 至少含 `site`, `adsorption_eV`, `thermo_rank`, `data_source`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
