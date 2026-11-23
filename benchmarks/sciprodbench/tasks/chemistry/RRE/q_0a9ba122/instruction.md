# AgCu CO₂RR：*CO 覆盖度与界面因果

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/source_figshare/figure_4a.csv` — AgCu NW operando Raman（界面水，约 3100–3300 cm⁻¹）
- `/app/data/source_figshare/figure_4b.csv` — Ag1Cu NW operando Raman（界面水）
- `/app/data/source_figshare/figure_4c.csv` — P2/P1 水带比与 *OH 强度
- `/app/data/source_figshare/figure_4d.csv` — AgCu NW ATR-SEIRAS（含 CO 伸缩区）
- `/app/data/source_figshare/figure_4e.csv` — Ag1Cu NW ATR-SEIRAS
- `/app/data/source_figshare/figure_4f.csv` — *COCO / *COCHO 中间体强度 vs 电位
- `/app/data/source_figshare/manifest.json` — Figure 4 表清单（仅相对文件名）
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 AgCu NW 催化 CO₂RR 中，operando Raman 显示较高 *CO 覆盖度并与乙烯/C₂+ 选择性相关，但这种相关性是否足以证明高 *CO 覆盖度主导对称 *CO–*CO 偶联？还是可能由 Ag–Cu 界面位点、局域电场、阳离子环境或 CO spillover 同时改变 *CO 覆盖度和偶联过渡态？应如何通过等 *CO 覆盖度、CO 共进料、阳离子/局部电场调控和 operando *COCO/*COCHO 定量关联来区分这些机制？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/raman_peak_fit.csv` — 至少含 `catalyst`, `potential_V`, `co_coverage_proxy`
- `/app/results/figshare_figure4_correlations.csv` — 至少含 `potential_V`, `COCO_intensity`
- `/app/results/figshare_figure4_summary.csv` — 至少含 `co_coverage_proxy`, `COCO_intensity`
- `/app/results/coverage_correlation.csv` — 至少含 `comparison`, `pearson_r`。`comparison` 必须包含 `co_coverage_proxy_vs_COCO_simple`、`potential_vs_COCO`、`partial_co_coverage_vs_COCO_controlling_potential`
- `/app/results/co2rr_model_aic.csv` — 至少含 `model`, `aic`
- `/app/results/equal_coverage_pairs.csv` — 至少含 `design`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
