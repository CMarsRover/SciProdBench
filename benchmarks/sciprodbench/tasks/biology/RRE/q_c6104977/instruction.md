# Streptomyces foraging 碳源因果

## 环境

- 操作系统：Linux 容器。
- 基础镜像：`python:3.12-slim`，带编译工具链（`build-essential`、常见压缩/SSL 头文件、`git`/`curl`/`wget`）。
- **未预装** numpy / pandas / scipy 等科学栈。需要这些包时，请在容器内自行 `pip install`。
- 工作目录：`/app`。
- 评测脚本在运行时挂载到 **`/tests`**（你看不到、也不应依赖该目录里的实现细节）。
- 验证器会把 0/1 奖励写到 `/logs/verifier/reward.txt`。

## 可用数据（均在 `/app`）

- `/app/data/carbon_timecourse.csv` — 菌落边缘葡萄糖/果糖、生物量、pH、TMA 与 foraging 时序
- `/app/data/perturbation_controls.csv` — 碳源补回、非代谢类似物、pH/VOC/生物量对照
- `/app/data/pathway_mutant_controls.csv` — adpA / c-di-GMP 通路扰动
- `/app/data/fam_medium.csv` — FAM 培养基组分
- 代码写到：`/app/coding/<name>.py`（必须是普通文件，禁止建成同名目录；禁止放到 `/app` 根目录或 `results/` 内）
- 可复核结果写到：`/app/results/`（只用复数目录；图写到 `/app/results/figures/`）
- 最终报告：`/app/report.md`
- **禁止**使用 `/app/result/`（单数目录）

## 目标任务

在 Streptomyces coelicolor 的 FAM 贫营养培养或 exploratory/foraging growth 体系中，菌落边缘及邻近培养基中葡萄糖和果糖浓度下降与 foraging 起始同步出现，这是否足以证明低分子碳源耗尽是驱动表型切换的直接因果信号？还是这种碳源动态可能只是生物量积累、空间代谢分层、局部 pH/VOC 改变、群体密度、代谢副产物积累或经典 AdpA/c-di-GMP 发育程序延迟表达的伴随结果？应如何通过碳源补回、非代谢类似物、空间代谢成像、pH/VOC 缓冲、代谢中间产物稳态控制、adpA 与 c-di-GMP 通路突变体、时间序列转录/代谢组和形态学标记，区分“低分子碳源耗尽直接触发 foraging”与“局部微环境或既有发育程序改变间接导致 foraging”这两类解释？

请在沙盒中以可复核的方式检验上述问题，并明确结论成立与失效的条件。可执行对象是时序相关、补回/类似物与通路突变对照表，而不是重做整套菌落培养。

请同时完成：

1. 沙盒定量分析（代码在 `/app/coding/`，结果在 `/app/results/`）。
2. 完整论证报告（`/app/report.md`）：明确回答核心判断，并给出结论成立与失效的条件。

主产物必须包含：

- `/app/results/microenvironment_confound_checks.csv` — 至少含 `comparison`, `pearson_r`
- `/app/results/carbon_rescue_tests.csv` — 至少含 `condition`, `foraging_score`
- `/app/results/pathway_mutant_epistasis.csv` — 至少含 `strain`, `developmental_program_required`
- `/app/results/causality_decision_matrix.csv` — 至少含 `hypothesis`, `claim_strength`

## 评分

产物只应出现在 `/app`。评分分两层，都会计入结果：（1）程序检查必交 CSV/结果表是否由真实计算得到、关键列是否齐全；（2）`/app/report.md` 会交给独立 LLM judge，按论证质量打分——核心判断是否写清、计算证据是否被正确解释成结论、结论成立与失效的条件是否可复核。交卷回执、待办清单、「文件已写好」或把正文只留在对话里，都不算完整报告。
